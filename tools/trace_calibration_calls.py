#!/usr/bin/env python3
"""Offline candidate CALLa extraction in SCPI wrappers. Not full disassembly.
A halfword scan may match embedded immediates; prologue and cross-version
agreement are supporting evidence, not proof of a control-flow edge.
"""
import argparse, struct, collections
from pathlib import Path
from extract_scpi_tree import decode, trees, vectors, csv_write

def call_target(pc, raw):
    hi,lo=struct.unpack('<HH',raw)
    if hi&0xff00 != 0xe300:return None
    d=((hi&0xff)<<16)|lo
    if d&0x800000:d-=1<<24
    return (pc+2*d)&0xffffffff

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('files',type=Path,nargs='+');p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    calls=[];comparisons=[]
    for path in a.files:
        mem,_=decode(path); version=path.read_bytes()[28:48].decode('ascii');vs=list(vectors(mem));mapped=[]
        for base,rr in sorted(trees(mem)):
            vc=[(v,ar) for v,ar in vs if len(ar)==1+max(r['index'] for r in rr)]
            if len(vc)!=1:continue
            v,ar=vc[0]; mapped.append((base,{r['long_path']:ar[r['index']] for r in rr if r['flags']&0x100}))
            for r in rr:
                if not r['flags']&0x100 or not r['long_path'].startswith(':CALIbration:'):continue
                start=ar[r['index']];ends=[x for x in ar if x>start];end=min(ends) if ends else start
                if not 0<end-start<=4096:continue
                for pc in range(start,end-3,2):
                    raw=mem.read(pc,4)
                    if len(raw)!=4:continue
                    target=call_target(pc,raw)
                    if target is None:continue
                    prefix=mem.read(target,4)
                    calls.append(dict(version=version,table=hex(base),command=r['long_path'],wrapper=hex(start),scan_end=hex(end),call_site=hex(pc),target=hex(target),target_prefix=prefix.hex(),link_prologue=prefix.startswith(b'\x00\xe8'),candidate_only=True))
        for i,(base,x) in enumerate(mapped):
            for base2,y in mapped[i+1:]:
                common=set(x)&set(y);same=sum(x[k]==y[k] for k in common);cal={k for k in common if k.startswith(':CALIbration:')};comparisons.append(dict(version=version,table1=hex(base),table2=hex(base2),common_terminal_paths=len(common),same_candidate_handler=same,common_calibration_paths=len(cal),same_calibration_handler=sum(x[k]==y[k] for k in cal)))
    csv_write(a.output/'calibration_call_candidates.csv',calls);csv_write(a.output/'cross_tree_comparison.csv',comparisons)
if __name__=='__main__':main()
