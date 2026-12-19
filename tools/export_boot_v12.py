#!/usr/bin/env python3
"""Private analysis-only boot ELF and disassembly including SDRAM code candidates."""
import argparse, hashlib, json, subprocess
from pathlib import Path
from inspect_firmware import blocks
from extract_scpi_tree import Memory
import inventory_firmware_v10 as prior
from analyze_subsystems_v12 import listing,calls_and_pairs,write_csv,hx
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--firmware',nargs='+',type=Path,required=True);p.add_argument('--objdump',type=Path,required=True);p.add_argument('--private-output',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);a=p.parse_args()
 a.private_output.mkdir(parents=True,exist_ok=True);a.evidence.mkdir(parents=True,exist_ok=True);summary=[];edges=[];refs=[]
 for fw in a.firmware:
  raw=fw.read_bytes()
  if raw[0x50031:0x50036]!=b'\x5d\0\0\x80\0':continue
  v=raw[28:48].decode();rows,_=blocks(raw,49);mem=Memory(raw,rows)
  # Boot-stage call targets in 0xd00000 are visible in V11's L1 startup stub.
  prior.code_candidate=lambda x:0xd00000<=x<0xd40000 or 0xffa00000<=x<0xffb00000
  dest=a.private_output/v;dest.mkdir(exist_ok=True);elf=dest/'boot_expanded.elf';prior.elf_export(mem,elf)
  fn=dest/'boot_expanded_disassembly.txt'
  with fn.open('w') as f:subprocess.run([str(a.objdump.resolve()),'-d','-z',str(elf)],stdout=f,check=True)
  ins,records=listing(fn);bad=[x for x,b in records.items() if mem.read(x,len(b))!=b];assert not bad,bad[:5]
  calls,pairs=calls_and_pairs(ins)
  for x,(t,k) in calls.items():edges.append(dict(version=v,site=hx(x),target=hx(t),kind=k,target_decoded=t in ins))
  for x,(r,val,z) in pairs.items():
   s=mem.string(val)
   if len(s)>=4 or 0x20000000<=val<0x20200000 or 0xffc00000<=val<0xffe00000:
    refs.append(dict(version=v,site=hx(x),value=hx(val),register=r,text=s if len(s)>=4 else ''))
  summary.append(dict(version=v,firmware_sha256=hashlib.sha256(raw).hexdigest(),listing_sha256=hashlib.sha256(fn.read_bytes()).hexdigest(),verified_bytes=sum(map(len,records.values())),decoded_records=len(ins),direct_calls=sum(k=='direct' for t,k in calls.values()),immediate_calls=sum(k=='adjacent_immediate' for t,k in calls.values()),unresolved_indirect=sum(t is None for t,k in calls.values())))
 write_csv(a.evidence/'boot_call_edges.csv',edges);write_csv(a.evidence/'boot_literal_refs.csv',refs);(a.evidence/'boot_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':main()
