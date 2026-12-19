#!/usr/bin/env python3
"""Offline measurement-control evidence for DM3068 01.11. No instrument I/O."""
import argparse, bisect, collections, hashlib, json, struct
from pathlib import Path
from extract_scpi_tree import decode
from analyze_subsystems_v12 import listing, calls_and_pairs, write_csv
V='01.01.00.01.11.00.00'
RANGES={'receive_dispatch':(0xffa08c78,0xffa08ff8),'tag5_and_autozero':(0xffa08ff8,0xffa09e46),'tag27_and_line_frequency':(0xffa09e46,0xffa0a18c),'tag25':(0xffa0a18c,0xffa0a400),'control_constructors':(0xee38,0xf6ce),'control_b_families':(0xf970,0x1024c),'configuration_worker':(0x1024c,0x10890),'sport_setup':(0x10ba2,0x10c1e),'dma_initialization':(0x10d98,0x10e50),'transmit_completion':(0xffa0df3a,0xffa0dff0),'transmit_start':(0xffa0e176,0xffa0e1ec),'autozero_mode_index':(0x7f1a4,0x7f1d6),'autozero_scpi':(0xa56b2,0xa5820),'nplc_configuration':(0x7ec24,0x7ee00)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--firmware',type=Path,required=True);p.add_argument('--listing',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 data=a.firmware.read_bytes();assert data[28:48].decode()==V
 m,_=decode(a.firmware);ins,raw=listing(a.listing);assert all(m.read(k,len(b))==b for k,b in raw.items())
 calls,pairs=calls_and_pairs(ins);starts=sorted(k for k,(_,s) in ins.items() if s.startswith('LINK '));groups=collections.defaultdict(list)
 for k,(t,kind) in calls.items():
  if t in (0xffa0e1b2,0xffa0df3a,0xfb5c,0xfb92,0xfbc8):
   i=bisect.bisect_right(starts,k)-1
   if i>=0:groups[starts[i]].append((k,t,kind))
 out=[];fam=[]
 for start,cc in sorted(groups.items()):
  i=bisect.bisect_right(starts,start);end=starts[i] if i<len(starts) else start+0x1000
  for k,t,kind in cc:out.append(dict(link_candidate=hex(start),call_site=hex(k),target=hex(t),resolution=kind))
  if any(t==0xffa0e1b2 for _,t,_ in cc):
   for k,(r,x,e) in pairs.items():
    if start<=k<end and 0x80000000<=x<0xf0000000 and (x&0xffffff)==0:fam.append(dict(link_candidate=hex(start),literal_site=hex(k),family=hex(x>>24),word=hex(x),confidence='adjacent immediate; association not full dataflow'))
 tbl=[]
 for name,base,count in [('primary_mode_dispatch',0x2e7698,13),('sensor_subdispatch',0x2e76cc,4)]:
  for i in range(count):
   value=struct.unpack('<I',m.read(base+4*i,4))[0];tbl.append(dict(table=name,index=i,address=hex(base+4*i),target=hex(value),decoded_boundary=value in ins))
 az=[]
 for mode,base in [('DCV',0x19c6a4),('DCI',0x19c6b9),('2WR',0x19c6ce),('4WR',0x19c6e3)]:
  for i in range(7):
   b=m.read(base+3*i,3);az.append(dict(mode=mode,index=i,address=hex(base+3*i),byte0=b[0],byte1=b[1],byte2=b[2],packed_word=hex(int.from_bytes(b,'little'))))
 focus=[dict(subject=s,address=hex(k),machine_bytes=raw[k].hex(),instruction=ins[k][1]) for s,(lo,hi) in RANGES.items() for k in sorted(x for x in ins if lo<=x<hi)]
 for name,rows in [('control_call_sites.csv',out),('control_family_literals.csv',fam),('mode_dispatch.csv',tbl),('autozero_parameter_tables.csv',az),('focused_instructions.csv',focus)]:write_csv(a.output/name,rows)
 meta=dict(version=V,firmware_sha256=hashlib.sha256(data).hexdigest(),listing_sha256=hashlib.sha256(a.listing.read_bytes()).hexdigest(),verified_byte_records=len(raw),call_sites=len(out),link_groups=len(groups),family_literal_candidates=len(fam),autozero_table_rows=len(az),focus_records=len(focus),limitations='Static firmware analysis. No wire capture, physical ADC identification, measured sampling frequency, or hardware tests.')
 (a.output/'summary.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta,indent=2))
if __name__=='__main__':main()
