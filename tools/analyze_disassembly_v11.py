#!/usr/bin/env python3
"""Generate GNU Blackfin linear listings and audit the V10 pattern-based inventory.
No hardware access. A linear listing is not proof of executable code or reachability.
Keep full vendor-derived listings in a private local output directory.
"""
import argparse, collections, csv, hashlib, json, re, subprocess
from pathlib import Path
ROW = re.compile(r'^\s*([0-9a-f]+):\t([0-9a-f ]+)\t(.*)$',re.I)
CALL = re.compile(r'^CALL\s+(?:0x)+([0-9a-f]+)\b',re.I)
LO = re.compile(r'^([RP][0-7])\.L = 0x([0-9a-f]+);',re.I)
HI = re.compile(r'^([RP][0-7])\.H = 0x([0-9a-f]+);',re.I)
def hx(x):return f'0x{x:08x}'
def read_rows(path):
    for line in path.open(encoding='utf-8',errors='replace'):
        m=ROW.match(line)
        if m and m[3].strip():
            yield int(m[1],16),m[2].strip(),m[3].split('/*')[0].strip()
def write_csv(path, rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--objdump',required=True,type=Path);p.add_argument('--elf-dir',required=True,type=Path);p.add_argument('--listings',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--v10',required=True,type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    obj=str(a.objdump.resolve());ver=subprocess.check_output([obj,'--version'],text=True).splitlines()[0];formats=subprocess.check_output([obj,'-i'],text=True);assert 'elf32-bfin' in formats
    summaries=[]; flags=[]; trace=[]; audited=[]
    for elf in sorted(a.elf_dir.glob('*/*.elf')):
        v=elf.parent.name; stage=elf.stem; dest=a.listings/v;dest.mkdir(parents=True,exist_ok=True);listing=dest/(stage+'_disassembly.txt')
        with listing.open('w') as out:subprocess.run([obj,'-d','-z',str(elf.resolve())],stdout=out,check=True)
        rows=list(read_rows(listing));assert rows
        pcs={r[0] for r in rows};calls={r[0]:int(m[1],16) for r in rows if (m:=CALL.match(r[2]))};links={r[0] for r in rows if r[2].startswith('LINK ')}
        old=list(csv.DictReader((a.v10/(v+'_'+stage+'_calls.csv')).open()));oldmap={int(r['site'],16):int(r['target'],16) for r in old};matches=sum(calls.get(k)==t for k,t in oldmap.items()); wrong=sum(k in calls and calls[k]!=t for k,t in oldmap.items()); missing=len(set(oldmap)-set(calls));new=len(set(calls)-set(oldmap));
        summary=dict(version=v,stage=stage,elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),listing_sha256=hashlib.sha256(listing.read_bytes()).hexdigest(),decoded_instruction_records=len(rows),parallel_records=sum('||' in r[2] for r in rows),illegal_records=sum('ILLEGAL' in r[2] for r in rows),link_records=len(links),direct_call_records=len(calls),indirect_call_records=sum(r[2].startswith('CALL (') for r in rows),v10_call_patterns=len(old),matched_v10_calls=matches,v10_target_disagreement=wrong,v10_sites_not_direct_calls=missing,new_direct_call_sites=new,direct_call_targets_at_decoded_boundaries=sum(t in pcs for t in calls.values()))
        summaries.append(summary);print(json.dumps(summary),flush=True)
        for site,t in sorted(calls.items()):audited.append(dict(version=v,stage=stage,site=hx(site),target=hx(t),target_at_linear_boundary=t in pcs,target_is_link=t in links,v10_agrees=oldmap.get(site)==t))
        if stage=='application' and v in ('01.01.00.01.10.00.00','01.01.00.01.11.00.00'):
            # Only adjacent immediate construction, not arbitrary propagated register values.
            for i,(pc,raw,op) in enumerate(rows[:-1]):
                lo=LO.match(op);hi=HI.match(rows[i+1][2]);
                if not lo or not hi or lo[1]!=hi[1] or rows[i+1][0]!=pc+4:continue
                address=int(lo[2],16)|(int(hi[2],16)<<16)
                if address in (0x180114,0xa94fdc,0xa97a6b,0xa94dfc,0xa9788b):
                    flags.append(dict(version=v,site=hx(pc),address=hx(address),register=lo[1],next_instructions=' | '.join(x[2] for x in rows[i+2:i+5]),qualification='adjacent GNU-decoded literal pair, not full dataflow'))
            # Record actual instructions around previous evidence anchors, for independent review.
            spans={'01.01.00.01.10.00.00':[(0x42e8,0x45b6,'dcv_coefficient_worker'),(0x153d0,0x15494,'flash_program_loop'),(0x9e18a,0x9e1fc,'dcv_dispatch'),(0x8d28c,0x8d2b2,'status'),(0xe0982,0xe09c0,'flash_copy'),(0xe117a,0xe11b0,'flash_save'),(0x9ae34,0x9ae4c,'conversion_wrapper'),(0xf2378,0xf253c,'conversion_candidate'),(0x9e78a,0x9e932,'step940')], '01.01.00.01.11.00.00':[(0x4430,0x473a,'dcv_coefficient_worker'),(0x4740,0x4a60,'dci_candidate'),(0x9f812,0x9f884,'dcv_dispatch'),(0x8e61a,0x8e640,'status'),(0xe24f2,0xe2530,'flash_copy'),(0xe2cf4,0xe2d2a,'flash_save'),(0x15ab0,0x15b74,'flash_program_loop'),(0x9c450,0x9c468,'conversion_wrapper'),(0xf3fe0,0xf41a4,'conversion_candidate'),(0x9fe12,0x9ffc0,'step940'),(0xf5068,0xf5076,'binary64_subtract_candidate'),(0xffa0f838,0xffa0f878,'binary64_divide_candidate')]}
            for start,end,name in spans[v]:
                for pc,raw,op in rows:
                    if start<=pc<end:trace.append(dict(version=v,region=name,site=hx(pc),raw=raw,instruction=op))
    write_csv(a.output/'linear_summary.csv',summaries);write_csv(a.output/'direct_calls.csv',audited);write_csv(a.output/'state_references.csv',flags);write_csv(a.output/'focused_instructions.csv',trace)
    (a.output/'summary.json').write_text(json.dumps(dict(objdump=ver,images=summaries,limitations='Linear sweep through candidate executable sections; not a validated CFG. Parallel continuation lines are not separate instructions. Indirect targets are not resolved.'),indent=2)+'\n')
if __name__=='__main__':main()
