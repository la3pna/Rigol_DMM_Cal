#!/usr/bin/env python3
"""Offline, version-specific evidence for output helper and default initializer.
No device communication. This is not a general Blackfin disassembler.
"""
import argparse, csv, hashlib, json, struct
from pathlib import Path
from extract_scpi_tree import decode, csv_write
from map_calibration_readback import imm, literal, BASE, SIZE
from trace_calibration_calls import call_target

PROFILES={
 '01.01.00.01.10.00.00': (0xd5ce,0xa08f4,0x3fde,0x427c,0xe0982,0xe117a),
 '01.01.00.01.11.00.00': (0xdaba,0xa2024,0x411c,0x43c4,0xe24f2,0xe2cf4),
}
PATTERN=bytes.fromhex('08a080b100b200b080b000b149a0c1b141b241b0c1b041b1')

def analyze(path):
 raw=path.read_bytes(); v=raw[28:48].decode(); h,tail,ini,site,copy,save=PROFILES[v]; m,_=decode(path)
 assert m.read(h,4)==bytes.fromhex('00e80200') and m.read(h+0xb4,6)==bytes.fromhex('01e800005000')
 helper=bytearray(m.read(h,0xba)); calls=[]; refs=[]
 # Only explicitly identified instruction boundaries are used in these spans.
 for off in (0x26,0x60):
  target=call_target(h+off,helper[off:off+4]); assert target is not None
  calls.append(dict(version=v,role='output_helper',site=hex(h+off),target=hex(target)))
  helper[off:off+4]=b'\0'*4
 for off in (0x1c,0x2e,0x3c,0x54,0x6e,0x86,0x9c):
  q=imm(m,h+off); assert q is not None
  refs.append(dict(version=v,role='output_helper',site=hex(h+off),register=q[0],value=hex(q[1]),text=literal(m,q[1])))
 q=imm(m,tail+2); assert q and literal(m,q[1])==':CALIBRATION:STEP %d'
 assert call_target(tail+10,m.read(tail+10,4))==h
 refs.append(dict(version=v,role='completion_tail',site=hex(tail+2),register=q[0],value=hex(q[1]),text=literal(m,q[1])))
 calls.append(dict(version=v,role='completion_tail',site=hex(tail+10),target=hex(h)))
 q=imm(m,ini+6); assert q and literal(m,q[1])=='cal initial...\n'
 q=imm(m,ini+20); assert q and q[0]==8; table=q[1]
 defaults=m.read(table,15*8); values=struct.unpack('<15d',defaults)
 assert values==(0.,1.,-1.,.95,1.05,10.,.0006,50.,.06,329.,1e-5,60000.,600.,1e-11,1e-9)
 # A local, straight-line LDSTii sequence in the initializer: load 2 zero
 # words from P1, store to P0+scaled displacements. No loop extrapolation.
 assert m.read(site,len(PATTERN))==PATTERN
 assert imm(m,site-16)==(9,table) and imm(m,site-8)==(8,0xff905284)
 registers={}; stores=[]
 for p in range(site,site+len(PATTERN),2):
  w=struct.unpack('<H',m.read(p,2))[0]; ptr=(w>>3)&7; reg=w&7; disp=((w>>6)&15)*4
  assert w&0xfc00 in (0xa000,0xb000)
  if w&0xfc00==0xa000:
   assert ptr==1; registers[reg]=m.read(table+disp,4)
  else:
   assert ptr==0; a=0xff905284+disp; assert BASE<=a<=BASE+SIZE-4
   stores.append(dict(version=v,site=hex(p),address=hex(a),buffer_offset=hex(a-BASE),width_bytes=4,value_hex=registers[reg].hex(),source='literal table zero words'))
 assert len(stores)==10 and all(x['value_hex']=='00000000' for x in stores)
 # The remainder of the 2 MiB image is erased, not actual device data.
 sector=raw[49+0x1f0000:]; assert len(sector)==65536 and all(b==255 for b in sector)
 rows=[dict(version=v,address=hex(table+8*i),index=i,raw=defaults[i*8:i*8+8].hex(),binary64=v0) for i,v0 in enumerate(values)]
 info=dict(version=v,sha256=hashlib.sha256(raw).hexdigest(),output_helper=hex(h),helper_normalized_sha256=hashlib.sha256(helper).hexdigest(),completion_tail=hex(tail),default_initializer=hex(ini),default_table=hex(table),default_table_sha256=hashlib.sha256(defaults).hexdigest(),copy_routine=hex(copy),save_routine=hex(save),last_64k_non_ff=0,verified_zero_stores=len(stores))
 return info,calls,refs,rows,stores

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('firmware',nargs='+',type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 info=[];calls=[];refs=[];defaults=[];stores=[]
 for f in a.firmware:
  i,c,r,d,s=analyze(f);info.append(i);calls+=c;refs+=r;defaults+=d;stores+=s
 assert len({x['helper_normalized_sha256'] for x in info})==1
 assert len({x['default_table_sha256'] for x in info})==1
 for name,rows in [('output_calls',calls),('output_literals',refs),('initializer_constants',defaults),('initializer_zero_stores',stores)]:csv_write(a.output/(name+'.csv'),rows)
 (a.output/'output_defaults_summary.json').write_text(json.dumps(info,indent=2)+'\n')
 print(json.dumps(info,indent=2))
if __name__=='__main__':main()
