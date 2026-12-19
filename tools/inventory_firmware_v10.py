#!/usr/bin/env python3
"""Offline candidate inventory and analysis-only Blackfin ELF export.
No hardware access. This is NOT a disassembler. Local ELF images contain vendor bytes.
"""
import argparse, bisect, collections, hashlib, json, re, struct, subprocess
from pathlib import Path
from inspect_firmware import blocks
from extract_scpi_tree import Memory, decode, trees, vectors, csv_write
from trace_calibration_calls import call_target

def sha(b): return hashlib.sha256(b).hexdigest()
def hx(v): return f'0x{v:08x}'
def code_candidate(a): return a<0x180000 or 0xffa00000<=a<0xffb00000

def elf_export(mem, path):
    # ELF32 LE ET_EXEC/EM_BLACKFIN; no program headers or known entry point.
    data=bytearray(52); strings=bytearray(b'\0'); sections=[(0,)*10]
    for a,b in mem.regions:
        name=('.candidate_text_' if code_candidate(a) else '.memory_')+f'{a:08x}'
        idx=len(strings); strings.extend(name.encode()+b'\0')
        data.extend(b'\0'*((-len(data))%4)); off=len(data);data.extend(b)
        sections.append((idx,1,6 if code_candidate(a) else 3,a,off,len(b),0,0,1,0))
    idx=len(strings);strings.extend(b'.shstrtab\0');off=len(data);data.extend(strings)
    sections.append((idx,3,0,0,off,len(strings),0,0,1,0))
    data.extend(b'\0'*((-len(data))%4)); shoff=len(data)
    for sec in sections:data.extend(struct.pack('<10I',*sec))
    ident=b'\x7fELF\x01\x01\x01'+b'\0'*9
    data[:52]=struct.pack('<16sHHIIIIIHHHHHH',ident,2,106,1,0,0,shoff,0,52,0,0,40,len(sections),len(sections)-1)
    path.write_bytes(data)
    raw=path.read_bytes(); assert struct.unpack_from('<H',raw,18)[0]==106
    for i,(a,b) in enumerate(mem.regions,1):
        s=struct.unpack_from('<10I',raw,shoff+40*i)
        assert s[3]==a and s[5]==len(b) and raw[s[4]:s[4]+s[5]]==b
    return sha(raw)

def inventory(mem, version, stage):
    pro=set(); raw_calls=[]; mmio=[]; string_rows=[]; code_bytes=0
    for a,buf in mem.regions:
        if stage=='application':
            for match in re.finditer(rb'[ -~]{5,160}\x00',buf):
                s=match.group()[:-1].decode('ascii')
                if re.search(r'\.(c|cpp|asm|h)$|ThreadType|\bVDK\b|KernelPanic|LAN91|DM9000|LAN922|AX887|CS8900|BF53|SMSC|USB97|ISP176|TMS9914|NAT9914',s,re.I):
                    string_rows.append(dict(version=version,address=hx(a+match.start()),text=s))
        if not code_candidate(a):continue
        code_bytes+=len(buf)
        for i in range((-a)%2,len(buf)-1,2):
            w=struct.unpack_from('<H',buf,i)[0];pc=a+i
            if w==0xe800 and i+4<=len(buf):pro.add(pc)
            if w&0xff00==0xe300 and i+4<=len(buf):
                target=call_target(pc,buf[i:i+4]);raw_calls.append((pc,target))
            if w&0xfff0==0xe100 and i+8<=len(buf):
                lo,h,hi=struct.unpack_from('<3H',buf,i+2)
                if h!=w+0x40:continue
                val=lo|hi<<16
                if 0xffc00000<=val<0xffe00000 or 0x20000000<=val<0x30000000:
                    mmio.append(dict(version=version,stage=stage,site=hx(pc),register_index=w&15,value=hx(val),group='system_mmr_candidate' if val>=0xffc00000 else 'external_bus_candidate'))
    seed=collections.defaultdict(set)
    if stage=='application':
        vs=list(vectors(mem))
        for _,rows in trees(mem):
            selected=[ar for _,ar in vs if len(ar)==1+max(r['index'] for r in rows)]
            if len(selected)==1:
                for r in rows:
                    if r['flags']&0x100:seed[selected[0][r['index']]].add(r['long_path'])
    counts=collections.Counter(); edges=[]; ordered=sorted(pro)
    for site,t in raw_calls:
        mapped=bool(mem.read(t,2)); is_pro=t in pro; i=bisect.bisect_right(ordered,site)-1
        owner=ordered[i] if i>=0 else None
        if owner is not None and not any(a<=owner<=site<a+len(b) for a,b in mem.regions):owner=None
        if mapped:counts[t]+=1
        edges.append(dict(version=version,stage=stage,site=hx(site),target=hx(t),mapped_target=mapped,link_target=is_pro,preceding_link_candidate=hx(owner) if owner is not None else ''))
    funcs=[]
    for a in sorted(pro|set(counts)|set(seed)):
        funcs.append(dict(version=version,stage=stage,address=hx(a),link_signature=a in pro,incoming_call_patterns=counts[a],scpi_paths=';'.join(sorted(seed.get(a,[])))))
    rec=dict(version=version,stage=stage,region_bytes=sum(len(b) for _,b in mem.regions),candidate_code_region_bytes=code_bytes,link_patterns=len(pro),direct_call_patterns=len(edges),mapped_call_patterns=sum(r['mapped_target'] for r in edges),link_target_call_patterns=sum(r['link_target'] for r in edges),scpi_seed_addresses=len(seed),inventory_addresses=len(funcs),mmr_literal_patterns=sum(r['group']=='system_mmr_candidate' for r in mmio),external_literal_patterns=sum(r['group']=='external_bus_candidate' for r in mmio),source_string_hits=len(string_rows))
    return rec,funcs,edges,mmio,string_rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('firmware',nargs='+',type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--local-images',type=Path);p.add_argument('--objdump',type=Path);a=p.parse_args()
    if a.objdump and not a.local_images:p.error('--objdump requires --local-images')
    a.output.mkdir(parents=True,exist_ok=True);summary=[]; inventories=[]; refs=[];strings=[]; counts=[]
    for path in a.firmware:
        raw=path.read_bytes();assert raw.startswith(b'RIGOL:DM3:SYSTEM UPDATE FILE');v=raw[28:48].decode();app,rows=decode(path)
        stages=[('application',app)]
        if raw[0x50031:0x50036]==b'\x5d\0\0\x80\0':
            bootrows,_=blocks(raw,49);stages.insert(0,('boot',Memory(raw,bootrows)))
        for stage,mem in stages:
            r,f,c,m,s=inventory(mem,v,stage);r['source_sha256']=sha(raw)
            if a.local_images:
                dest=a.local_images/v;dest.mkdir(parents=True,exist_ok=True);elf=dest/(stage+'.elf');r['analysis_elf_sha256']=elf_export(mem,elf)
                if a.objdump:
                    with (dest/(stage+'_disassembly.txt')).open('w',encoding='utf-8') as out:
                        subprocess.run([str(a.objdump.resolve()),'-d','-z',str(elf)],stdout=out,check=True)
            summary.append(r);inventories+=f;refs+=m;strings+=s
            csv_write(a.output/(v+'_'+stage+'_calls.csv'),c)
            for (g,val),n in sorted(collections.Counter((x['group'],x['value']) for x in m).items()):counts.append(dict(version=v,stage=stage,group=g,address=val,occurrences=n))
            print(json.dumps(r),flush=True)
    csv_write(a.output/'function_candidates.csv',inventories);csv_write(a.output/'address_references.csv',refs);csv_write(a.output/'address_counts.csv',counts);csv_write(a.output/'library_strings.csv',strings)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':main()
