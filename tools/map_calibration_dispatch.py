#!/usr/bin/env python3
"""Version-specific offline DM3068 CALI:STEP map (not an instruction emulator).
Reconstructs jump-table slots, verifies observed instruction signatures and
exports derived addresses. Never communicates with hardware.
"""
import argparse, csv, hashlib, json, struct
from pathlib import Path
from extract_scpi_tree import decode
from trace_calibration_calls import call_target

# Only the two ordinary firmware versions are supported; these addresses and
# switch bounds were established by manual analysis of the comparison tree.
PROFILES = {
 '01.01.00.01.10.00.00': dict(wrapper=0xb959c, stub=0x8d276, main=0x9d746, end=0xa0910, default=0xa08e6),
 '01.01.00.01.11.00.00': dict(wrapper=0xbaf0a, stub=0x8e604, main=0x9ed86, end=0xa2040, default=0xa2016),
}
# Relative offset to indirect JUMP; inclusive slot bounds, from comparison code.
TABLES=[(0x180,600,610),(0x1c4,938,1002),(0x200,500,530),
        (0x22c,199,225),(0x25e,299,326),(0x28c,0,32),(0x2ba,100,124)]
DIRECT={400:0x156,401:0x1d2,700:0x198,399:0x26c}

def u16(m,a): return struct.unpack('<H',m.read(a,2))[0]
def u32(m,a): return struct.unpack('<I',m.read(a,4))[0]
def short_jump(m,a):
 w=u16(m,a)
 if w>>12!=2: raise ValueError(f'not JUMP.S at {a:x}')
 d=w&0xfff
 return a+2*(d-4096 if d&0x800 else d)

def unpack_map(path, host_steps):
 version=path.read_bytes()[28:48].decode('ascii'); p=PROFILES[version]
 m,_=decode(path); a=p['main']; end=p['end']
 assert call_target(p['stub']+6,m.read(p['stub']+6,4))==a
 assert m.read(a,2)==b'\x00\xe8' and m.read(end-6,6)==bytes.fromhex('01e800005000')
 assert m.read(p['stub'],6)==bytes.fromhex('00e80300b8b0')
 assert m.read(p['stub']+10,12)==bytes.fromhex('0060012078ac01e800005000')
 tables=[]; rows=[]
 def add(step, target, site, slot=None):
  assert a<=target<end and target%2==0, (step,target)
  rows.append(dict(version=version,step=step,dispatch_site=hex(site),slot_address=hex(slot) if slot is not None else '',target=hex(target),offset_from_main=hex(target-a),target_kind='common_fallback' if target==p['default'] else 'other_branch_unverified',in_host_worksheet=step in host_steps))
 for off,lo,hi in TABLES:
  j=a+off; reg=u16(m,j)-0x50
  assert reg in (1,2,5)
  # Pointer-register low/high immediate, scaled index add, pointer load, indirect jump.
  low=u16(m,j-12); high=u16(m,j-8); scale=u16(m,j-4); load=u16(m,j-2)
  assert low==0xe108+reg and high==0xe148+reg
  assert scale=={1:0x5e41,2:0x5e82,5:0x5f45}[reg]
  assert load=={1:0xac09,2:0xac12,5:0xac2d}[reg]
  base=u16(m,j-10)|(u16(m,j-6)<<16)
  tables.append(dict(version=version,jump_site=hex(j),indexed_base=hex(base),first_step=lo,last_step=hi,first_slot=hex(base+4*lo),last_slot=hex(base+4*hi)))
  for s in range(lo,hi+1): add(s,u32(m,base+4*s),j,base+4*s)
 for s,off in DIRECT.items(): add(s,short_jump(m,a+off),a+off)
 rows.sort(key=lambda r:r['step']); assert len({r['step'] for r in rows})==len(rows)
 assert host_steps<=set(r['step'] for r in rows)
 special=[]
 for s in (1000,1001,1002):
  pc=int(next(r['target'] for r in rows if r['step']==s),16)
  for _ in range(5 if s==1000 else 1):
   w=u16(m,pc)
   if w>>8==0xe3:
    target=call_target(pc,m.read(pc,4)); special.append(dict(version=version,step=s,site=hex(pc),instruction='CALL',target=hex(target))); pc+=4
   elif w>>12==2:
    special.append(dict(version=version,step=s,site=hex(pc),instruction='JUMP.S',target=hex(short_jump(m,pc))));break
   else:raise ValueError('unexpected special-step instruction')
 meta=dict(version=version,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),**{k:hex(v) for k,v in p.items()},main_bytes=end-a,slots=len(rows),host_steps=len(host_steps))
 return rows,tables,special,meta

def write(path,rows):
 with path.open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('firmware',type=Path,nargs='+');p.add_argument('--host-index',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
 with args.host_index.open(encoding='utf-8-sig') as f: host={int(r['step']) for r in csv.DictReader(f)}
 rows=[];tables=[];special=[];meta=[]
 for file in args.firmware:
  a,b,c,d=unpack_map(file,host);rows.extend(a);tables.extend(b);special.extend(c);meta.append(d)
 args.output.mkdir(parents=True,exist_ok=True)
 write(args.output/'step_dispatch.csv',rows);write(args.output/'jump_tables.csv',tables);write(args.output/'special_steps.csv',special)
 (args.output/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
 if len(meta)==2:
  first,second=({r['step']:r for r in rows if r['version']==m['version']} for m in meta)
  assert first.keys()==second.keys()
  # Compare equivalence classes, not absolute addresses or a constant delta.
  def groups(d): return {s:tuple(k for k,r in d.items() if r['target']==v['target']) for s,v in d.items()}
  g1,g2=groups(first),groups(second)
  write(args.output/'cross_version.csv',[dict(step=s,target_0110=first[s]['target'],target_0111=second[s]['target'],same_alias_group=g1[s]==g2[s]) for s in first])
if __name__=='__main__':main()
