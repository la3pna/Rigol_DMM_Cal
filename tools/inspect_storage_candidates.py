#!/usr/bin/env python3
"""Offline verification of observed save-path literals and direct calls."""
import argparse, csv, struct
from pathlib import Path
from extract_scpi_tree import decode
from trace_calibration_calls import call_target
SAVE={'01.01.00.01.10.00.00':0xe117a,'01.01.00.01.11.00.00':0xe2cf4}

def main():
 p=argparse.ArgumentParser(description=__doc__); p.add_argument('firmware',nargs='+',type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args(); rows=[]
 for f in a.firmware:
  v=f.read_bytes()[28:48].decode('ascii');m,_=decode(f);s=SAVE[v]
  # Exact observed instruction pairs in both versions. Only CALL displacements vary.
  for off,expected,meaning in [(4,0x201f0000,'R0 immediate before first call'),(16,0xff904cc4,'R3 immediate before second call'),(32,0x001f0000,'R0 immediate before second call')]:
   w,lo,h,hi=struct.unpack('<HHHH',m.read(s+off,8));assert h==w+0x40 and (hi<<16|lo)==expected
   rows.append(dict(version=v,site=hex(s+off),kind='literal',value=hex(expected),note=meaning))
  assert m.read(s+24,8)==bytes.fromhex('f3b00a6021e14008')
  rows.append(dict(version=v,site=hex(s+30),kind='literal',value='0x840',note='R1 signed immediate; units unresolved'))
  for off in (12,40):
   t=call_target(s+off,m.read(s+off,4));assert t is not None
   rows.append(dict(version=v,site=hex(s+off),kind='direct_call',value=hex(t),note='candidate NOR erase or write helper; not hardware verified'))
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
