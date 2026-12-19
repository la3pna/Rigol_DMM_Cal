#!/usr/bin/env python3
"""Reconstruct the DM3068U table without repairing the actual firmware.
The two out-of-bounds sibling edges are recorded and traversal stops there.
"""
import argparse,csv,json,struct
from pathlib import Path
from extract_scpi_tree import decode,vectors
from analyze_subsystems_v12 import listing,write_csv,hx
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('firmware',type=Path);p.add_argument('listing',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 m,_=decode(a.firmware);assert a.firmware.read_bytes()[28:48]==b'01.01.00.04.24.29.00'
 starts=[]
 for s in m.find(b'*CLS\0'):
  starts.extend(m.find(struct.pack('<II',s,s)+b'\xff\xff\x01\x00\x00\x00\x00\x01'))
 assert len(starts)==1; base=starts[0];rows=[]
 for i in range(4096):
  addr=base+i*16;b=m.read(addr,16)
  if len(b)!=16:break
  x,y,c,n,k,f=struct.unpack('<IIHHHH',b);long=m.string(x);short=m.string(y)
  if not long or not short or f&~0x111:break
  rows.append(dict(node=i,address=hx(addr),long=long,short=short,child=c,next=n,index=k,flags=f))
 seen=set();bad=[]
 def visit(i,parent,shortparent,from_i=None,edge='root'):
  while i!=65535:
   if i in seen or not 0<=i<len(rows):
    bad.append(dict(source=from_i,edge=edge,target=i,parent=parent));return
   seen.add(i);r=rows[i];r.update(long_path=parent+':'+r['long'],short_path=shortparent+':'+r['short'])
   if r['child']!=65535:visit(r['child'],r['long_path'],r['short_path'],i,'child')
   from_i=i;edge='next';i=r['next']
 visit(0,'','')
 assert len(seen)==len(rows)==561
 assert [(x['source'],x['edge'],x['target']) for x in bad]==[(560,'next',561),(548,'next',562)]
 count=1+max(r['index'] for r in rows);vs=[(v,x) for v,x in vectors(m) if len(x)==count];assert len(vs)==1
 vector,ptr=vs[0];assert vector==base+16*len(rows)
 ins,_=listing(a.listing)
 for r in rows:
  r['terminal']=bool(r['flags']&256);r['candidate_handler']=hx(ptr[r['index']]);r['table_base']=hx(base)
  if r['terminal']:assert ins[ptr[r['index']]][1].startswith('LINK ')
 a.output.mkdir(parents=True,exist_ok=True);write_csv(a.output/'u_scpi_tree.csv',rows)
 result=dict(base=hx(base),vector=hx(vector),nodes=len(rows),terminal_records=sum(r['terminal'] for r in rows),casefolded_unique_paths=len({r['long_path'].upper() for r in rows if r['terminal']}),all_nodes_reached=True,invalid_edges=bad,qualification='Partial tolerant traversal; original invalid links preserved; runtime parser termination not established.')
 (a.output/'u_scpi_summary.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
if __name__=='__main__':main()
