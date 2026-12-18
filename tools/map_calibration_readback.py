#!/usr/bin/env python3
"""Offline extraction of DM3068 diagnostic print fields and flash-copy evidence.
Version-specific, no hardware access; not a complete Blackfin disassembler.
"""
import argparse, collections, csv, hashlib, json, re, struct
from pathlib import Path
from extract_scpi_tree import decode
from trace_calibration_calls import call_target
from map_calibration_dispatch import unpack_map
BASE=0xff904cc4
SIZE=0x840
FLASH=0x201f0000
PROFILES={
 '01.01.00.01.10.00.00':dict(copy=0xe0982,print_helper=0xd5ce,initial=0x3fde),
 '01.01.00.01.11.00.00':dict(copy=0xe24f2,print_helper=0xdaba,initial=0x411c),
}
# Observed identical copy routine, including its return sequence. The data
# below are verification signatures of this particular routine, not a patch.
COPY_PREFIX=bytes.fromhex('00e8030003e1000043e11f20e3bb02e1c44c42e190ffd2bb0160f1bbf0b923e1400898090c100832eab98a5a5299d8b9085a029bf1b90964f1bbf12f012078ac01e800005000')

def imm(m,p):
 b=m.read(p,8)
 if len(b)!=8:return None
 w,lo,h,hi=struct.unpack('<4H',b)
 if w&0xfff0==0xe100 and h==w+0x40:return w&15,lo|(hi<<16)
 return None

def literal(m,a):
 s=m.read(a,128).partition(b'\0')[0]
 if s and all(c in (9,10,13) or 32<=c<127 for c in s):return s.decode('ascii')
 return ''

def ld32(w):
 # LDSTii with W=0, op=0, unsigned 4-byte-scaled displacement.
 if w&0xfc00==0xa000:return (w>>3)&7,w&7,((w>>6)&15)*4
 return None

def dump_fields(m,version,steps):
 rows=[]; branches=[]
 for step in range(950,958):
  begin=steps[step]; next_entry=steps[step+1] if step<957 else steps[960]
  end=next_entry-(4 if step<=952 else 2)
  w=struct.unpack('<H',m.read(end,2))[0]
  if step<=952:
   assert w&0xff00==0xe200
   disp=((w&255)<<16)|struct.unpack('<H',m.read(end+2,2))[0];bits=24
  else:
   assert w>>12==2
   disp=w&4095;bits=12
  tail=end+2*(disp-(1<<bits) if disp&(1<<(bits-1)) else disp)
  assert tail==(0xa08f4 if version.endswith('10.00.00') else 0xa2024)
  group='';subgroup=''; pending=None; calls=collections.Counter(); headers=[]; spans=[]
  p=begin
  while p<end:
   pair=imm(m,p)
   if pair:
    reg,value=pair
    if BASE<=value<BASE+SIZE and reg==9:
     # Two 32-bit loads for printf float formats; one for integer formats.
     loads=[]
     for off in (8,10):
      w=struct.unpack('<H',m.read(p+off,2))[0]; q=ld32(w)
      if q and q[0]==1:loads.append((value+q[2],q[1],p+off))
      else:
       # AcLowFilterSite is accessed using a 16-bit zero-extending load.
       if off==8 and w==0x9909:loads.append((value,1,p+off))
       break
     pending=(p,value,loads);p+=8+2*len(loads);continue
    if reg==0 and 0xa00000<=value<0xb00000:
     s=literal(m,value); target=call_target(p+8,m.read(p+8,4))
     if s and target is not None:
      calls[target]+=1;spans.append((p,p+12))
      if re.fullmatch(r'[A-Za-z0-9_]+\n',s):group=s.strip().rstrip('_');subgroup='';headers.append(group)
      elif s.startswith('  |_') and not s.startswith('    ' ) and '%' not in s:subgroup=s.strip()[2:].strip('_');headers.append(subgroup)
      elif '%' in s and pending:
       site,ptr,loads=pending; label=s.strip().split(':')[0].removeprefix('|_').strip()
       fmt=s.strip().split(':',1)[1].strip()
       is_fp=fmt in ('%lf','%e'); is_short=struct.unpack('<H',m.read(site+8,2))[0]==0x9909
       assert len(loads)==(2 if is_fp else 1),(step,p,s,loads)
       if is_fp:
        assert [r for _,r,_ in loads]==[2,1] and loads[0][0]==loads[1][0]+4
        address=loads[1][0];width=8; kind='binary64_candidate'
       else:
        address=loads[0][0];width=2 if is_short else 4;kind='uint16_load' if is_short else 'word32_load'
       assert BASE<=address and address+width<=BASE+SIZE
       rows.append(dict(version=version,step=step,group=group,subgroup=subgroup,label=label,format=fmt,buffer_address=hex(address),buffer_offset=hex(address-BASE),width_bytes=width,encoding=kind,pointer_literal=hex(ptr),load_site=hex(site+8),format_address=hex(value),print_call=hex(p+8),print_target=hex(target)))
       pending=None
      else:pending=None
      p+=12;continue
   raise ValueError(f'unaccounted instruction at {p:x}, step {step}')
  assert p==end and len(calls)==1 and next(iter(calls))==PROFILES[version]['print_helper'],(step,calls)
  branches.append(dict(version=version,step=step,entry=hex(begin),branch_end=hex(end),completion_tail=hex(tail),headings='; '.join(headers),formatted_calls=sum(calls.values()),print_target=hex(next(iter(calls))),numeric_fields=sum(r['step']==step for r in rows)))
 return rows,branches

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('firmware',nargs='+',type=Path);p.add_argument('--host-index',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 host={int(r['step']) for r in csv.DictReader(a.host_index.open(encoding='utf-8-sig'))}; allfields=[];allbranches=[];copies=[];refs=[]; summaries=[]
 for f in a.firmware:
  raw=f.read_bytes();v=raw[28:48].decode();pr=PROFILES[v];m,_=decode(f);rr,_,_,_=unpack_map(f,host);steps={r['step']:int(r['target'],16) for r in rr}
  assert m.read(pr['copy'],len(COPY_PREFIX))==COPY_PREFIX
  # Check that the observed input buffer is zero in the loader image, and that
  # the corresponding candidate flash offset in the vendor container is erased.
  rb=m.read(BASE,SIZE); fb=raw[49+0x1f0000:49+0x1f0000+SIZE];assert len(rb)==len(fb)==SIZE
  copies.append(dict(version=v,copy_routine=hex(pr['copy']),source=hex(FLASH),destination=hex(BASE),bytes=SIZE,ram_nonzero=sum(x!=0 for x in rb),file_offset=hex(49+0x1f0000),file_bytes_not_ff=sum(x!=255 for x in fb),sha256=hashlib.sha256(raw).hexdigest()))
  fields,branches=dump_fields(m,v,steps);allfields+=fields;allbranches+=branches
  # Literal references and possible direct call sites. This is a halfword scan,
  # not proof of instruction boundaries or reachability.
  for st,b in m.regions:
   if st>=0x180000:continue
   for off in range((-st)%2,len(b)-7,2):
    w,x,h,y=struct.unpack_from('<4H',b,off);site=st+off
    if w&0xfff0==0xe100 and h==w+0x40:
     val=x+(y<<16)
     if BASE<=val<BASE+SIZE or val==FLASH:refs.append(dict(version=v,kind='literal_pair',site=hex(site),value=hex(val),note='candidate address reference, not proven access'))
    if w&0xff00==0xe300 and call_target(site,b[off:off+4])==pr['copy']:
     refs.append(dict(version=v,kind='copy_call_candidate',site=hex(site),value=hex(pr['copy']),note='candidate direct call'))
  coverage=set();counts=collections.Counter()
  for r in fields:
   off=int(r['buffer_offset'],16);coverage.update(range(off,off+r['width_bytes']));counts[(r['buffer_offset'],r['width_bytes'])]+=1
  summaries.append(dict(version=v,fields=len(fields),unique_locations=len(counts),covered_bytes=len(coverage),uncovered_bytes=SIZE-len(coverage),aliases=[dict(offset=o,width=w,count=n) for (o,w),n in sorted(counts.items()) if n>1],groups=dict(collections.Counter(r['group'] for r in fields))))
 def write(name,rows):
  with (a.output/name).open('w',encoding='utf-8',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 write('readback_fields.csv',allfields);write('readback_branches.csv',allbranches);write('flash_copy.csv',copies);write('buffer_references.csv',refs)
 if len(a.firmware)==2:
  v1,v2=[x['version'] for x in summaries]; k=lambda r:tuple(r[f] for f in ('step','group','subgroup','label','format','buffer_offset','width_bytes'))
  assert [k(r) for r in allfields if r['version']==v1]==[k(r) for r in allfields if r['version']==v2]
 (a.output/'summary.json').write_text(json.dumps(summaries,indent=2)+'\n'); print(json.dumps(summaries,indent=2))
if __name__=='__main__':main()
