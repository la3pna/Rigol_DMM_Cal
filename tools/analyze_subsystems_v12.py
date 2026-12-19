#!/usr/bin/env python3
"""Offline analysis of GNU Blackfin objdump 2.44 listings and intact LDR inputs.
No firmware execution, instrument access, or binary modification.
LINK-bounded CFG is an under-approximation; indirect jumps remain unresolved.
"""
import argparse, bisect, collections as C, csv, hashlib, json, re
from pathlib import Path
from extract_scpi_tree import decode

LINE = re.compile(r'^\s*([0-9a-f]+):\s*((?:[0-9a-f]{2}\s+)+)(.*)$')
TARGET = re.compile(r'0x(?:0x)?([0-9a-f]+)')
IMM = re.compile(r'^([PR][0-7])\.([LH]) = 0x([0-9a-f]+);')
IND = re.compile(r'^CALL \((P[0-5])\);')
def hx(x): return hex(x) if x is not None else ''
def listing(path):
    ins={}; raw={}
    for ln in path.open():
        m=LINE.match(ln)
        if not m: continue
        a=int(m[1],16); b=bytes.fromhex(m[2]); op=m[3].split('/*',1)[0].strip()
        raw[a]=b
        if op: ins[a]=(len(b)+(4 if '||' in op else 0),op)
    return ins,raw
def calls_and_pairs(ins):
    calls={}; pairs={}
    for a,(n,op) in ins.items():
        m=IMM.match(op)
        if m and m[2]=='L':
            nxt=ins.get(a+n)
            if nxt:
                t=IMM.match(nxt[1])
                if t and t[1]==m[1] and t[2]=='H':
                    pairs[a]=(m[1],(int(t[3],16)<<16)|int(m[3],16),a+n+nxt[0])
        if op.startswith('CALL '):
            m=TARGET.search(op); i=IND.match(op)
            if m:calls[a]=(int(m[1],16),'direct')
            elif i:
                p=pairs.get(a-8)
                calls[a]=(p[1],'adjacent_immediate') if p and p[0]==i[1] and p[2]==a else (None,'unresolved_indirect')
    return calls,pairs
def trace(ins,start,limit):
    todo=[start]; visited=set(); stops=C.Counter()
    while todo:
        a=todo.pop()
        if a in visited: continue
        if a not in ins or not start<=a<limit:
            stops['outside_bound_or_unmapped']+=1;continue
        visited.add(a)
        n,op=ins[a]; m=TARGET.search(op)
        if op.startswith(('RTS','RTI','RTX','RTN','RTE','EMUEXCPT')):
            stops['return_or_exception']+=1;continue
        if op.startswith('JUMP'):
            if m:todo.append(int(m[1],16))
            else:stops['register_jump_return_or_dispatch']+=1
            continue
        if op.startswith('IF ') and 'JUMP' in op and m:todo.append(int(m[1],16))
        if op.startswith(('ILLEGAL','UNHANDLED')):stops['invalid']+=1;continue
        todo.append(a+n)
    return visited,stops
def write_csv(path,rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--listings',type=Path,required=True);p.add_argument('--firmware',type=Path,nargs='+',required=True);p.add_argument('--repo',type=Path,default=Path('.'));p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    summaries=[]; all_edges=[]; all_functions=[]; all_refs=[]; all_mmio=[]; all_handlers=[]; all_strings=[]
    for fw in args.firmware:
        data=fw.read_bytes();v=data[28:48].decode('ascii');mem,_=decode(fw)
        path=args.listings/v/'application_disassembly.txt';ins,raw=listing(path);calls,pairs=calls_and_pairs(ins)
        bad=[a for a,b in raw.items() if mem.read(a,len(b))!=b]
        if bad:raise ValueError(f'{v}: listing bytes not matching LDR: {len(bad)} first {hex(bad[0])}')
        links=sorted(a for a,(_,op) in ins.items() if op.startswith('LINK '))
        incoming=C.Counter(t for t,k in calls.values() if t is not None)
        def owner(a):
            i=bisect.bisect_right(links,a)-1
            if i<0:return None
            o=links[i]
            # Do not join disjoint mapped code regions.
            return o if a-o<=0x10000 else None
        ranges={}; trace_cache={}
        for i,a in enumerate(links):
            z=min(links[i+1] if i+1<len(links) else a+0x10000,a+0x10000)
            vis,st=trace(ins,a,z);ranges[a]=z;trace_cache[a]=vis
            local=[(x,calls[x]) for x in sorted(vis) if x in calls]
            all_functions.append(dict(version=v,entry=hx(a),next_link_bound=hx(z),local_cfg_instructions=len(vis),direct_calls=sum(k=='direct' for _,(t,k) in local),resolved_immediate_calls=sum(k=='adjacent_immediate' for _,(t,k) in local),unresolved_indirect_calls=sum(t is None for _,(t,k) in local),incoming_resolved_calls=incoming[a],stop_reasons=json.dumps(st,sort_keys=True)))
        for a,(t,k) in calls.items():
            o=owner(a)
            all_edges.append(dict(version=v,site=hx(a),target=hx(t),kind=k,target_decoded=t in ins,target_link=t in ranges,nearest_link=hx(o),in_local_cfg=a in trace_cache.get(o,set())))
        strings={}
        # Only literal strings at the address constructed, not arbitrary interior fuzzy matches.
        ref_count=C.Counter()
        for a,(reg,val,end) in pairs.items():
            o=owner(a); nextop=ins.get(end,(0,''))[1]
            if val in ins:kind='decoded_code_address'
            elif 0xffc00000<=val<0xffc10000:kind='system_mmr_candidate'
            elif 0x20000000<=val<0x30000000:kind='external_bus_candidate'
            elif mem.read(val,1):kind='mapped_memory'
            else:continue
            s=mem.string(val) if kind=='mapped_memory' else ''
            if len(s)>=4:
                strings[val]=s;ref_count[val]+=1
            else:s=''
            # A following direct load/store through the just-defined pointer (not propagated).
            m=re.search(r'\['+reg+r'(?:(?: \+ | -)(0x[0-9a-f]+))?\]',nextop) if reg.startswith('P') else None
            access=''; addr=None
            if m and ' = ' in nextop:
                left,right=nextop.split(' = ',1);access='write' if m.group() in left else 'read' if m.group() in right else ''
                offset=int(m[1],16) if m[1] else 0
                addr=val+(-offset if ' -' in m.group() else offset)
            rec=dict(version=v,site=hx(a),register=reg,value=hx(val),kind=kind,nearest_link=hx(o),in_local_cfg=a in trace_cache.get(o,set()),string=s,next_site=hx(end),adjacent_access=access,effective_address=hx(addr))
            all_refs.append(rec)
            if kind in ('system_mmr_candidate','external_bus_candidate') and access:
                all_mmio.append(dict(rec,operation=nextop))
        all_strings.extend(dict(version=v,address=hx(k),text=s,pair_references=ref_count[k]) for k,s in sorted(strings.items()))
        treefile=args.repo/'evidence/dispatch_v4'/v/'scpi_tree.csv'
        if v=='01.01.00.04.24.29.00' and not treefile.exists():treefile=out/'u_scpi_tree.csv'
        if treefile.exists():
            for r in csv.DictReader(treefile.open()):
                if r['terminal']!='True' or not r['candidate_handler']:continue
                a=int(r['candidate_handler'],16); vis=trace_cache.get(a,set())
                c=[(x,calls[x]) for x in sorted(vis) if x in calls]
                all_handlers.append(dict(version=v,path=r['long_path'],short_path=r['short_path'],table=r['table_base'],handler=hx(a),decoded_link=a in ranges,local_cfg_instructions=len(vis),calls=';'.join(hx(t) or '?' for x,(t,k) in c),call_sites=';'.join(hx(x) for x,_ in c),literal_strings=';'.join(sorted({strings[pairs[x][1]] for x in vis if x in pairs and pairs[x][1] in strings}))))
        summaries.append(dict(version=v,firmware_sha256=hashlib.sha256(data).hexdigest(),listing_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),verified_byte_records=len(raw),verified_bytes=sum(map(len,raw.values())),decoded_records=len(ins),link_seeds=len(links),direct_calls=sum(k=='direct' for t,k in calls.values()),immediate_resolved=sum(k=='adjacent_immediate' for t,k in calls.values()),unresolved_indirect=sum(t is None for t,k in calls.values()),resolved_targets_in_listing=sum(t in ins for t,k in calls.values()),linked_string_addresses=len(strings),local_cfg_union=len(set().union(*trace_cache.values()))))
        print(summaries[-1],flush=True)
    for name,rows in [('function_cfg_candidates',all_functions),('call_edges',all_edges),('address_pair_xrefs',all_refs),('adjacent_mmio_accesses',all_mmio),('scpi_handler_calls',all_handlers),('referenced_strings',all_strings)]:write_csv(out/(name+'.csv'),rows)
    (out/'summary.json').write_text(json.dumps(summaries,indent=2)+'\n')
if __name__=='__main__': main()
