#!/usr/bin/env python3
"""Offline focused V13 evidence. No device communications or writes to firmware."""
import argparse,csv,hashlib,json,struct,re
from pathlib import Path
from analyze_subsystems_v12 import listing,write_csv,calls_and_pairs
from extract_scpi_tree import decode
V='01.01.00.01.11.00.00'
RANGES={
 'math_state':(0x772da,0x7741c),'dbm':(0x77d4e,0x77e0e),'db':(0x77e0e,0x77e3c),'limit':(0x77e3c,0x78148),'math_dispatch':(0x7817c,0x78328),'math_result':(0x7f7b4,0x7f7e4),
 'dbm_reference_set':(0x8d63a,0x8d866),'db_reference_set':(0x8d05e,0x8d3b6),'math_function_set':(0x908a6,0x90cf6),'relative_offset':(0x8c9b0,0x8cd46),'hold_mode':(0x8b2dc,0x8b4b0),'hold_sensitivity':(0x8b642,0x8ba10),'dual_value_queries':(0x8e4ba,0x8e604),'dual_setter_stubs':(0x87c62,0x87d12),'sensor_point_add':(0x9a5a8,0x9aa3a),'sensor_type':(0x9b080,0x9b1bc),'sensor_apply':(0x9b496,0x9b640),'sensor_conversion':(0x84282,0x849c0),'ac_processing':(0x8052c,0x80900),'ac_accumulation':(0x12856,0x12eb8),'correction_caller':(0x8043e,0x8052c),'external_bus_access':(0x1aa9c,0x1aaf4),'external_bus_init':(0x1acb4,0x1ad60),'external_bus_receive':(0x1b194,0x1b342),'external_bus_pointer_init':(0xfd82c,0xfd880),'log_candidate':(0xf5a04,0xf5d20)}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--firmware',type=Path,required=True);p.add_argument('--listings',type=Path,required=True);p.add_argument('--repo',type=Path,default=Path('.'));p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 mem,_=decode(a.firmware);assert a.firmware.read_bytes()[28:48].decode()==V
 ins,raw=listing(a.listings/V/'application_disassembly.txt');assert all(mem.read(k,len(b))==b for k,b in raw.items())
 rows=[]
 for name,(start,end) in RANGES.items():
  for k in sorted(x for x in ins if start<=x<end):rows.append(dict(subject=name,address=hex(k),machine_bytes=raw[k].hex(),instruction=ins[k][1]))
 write_csv(a.output/'focused_instructions.csv',rows)
 constants=[]
 def value(label,addr,fmt):
  b=mem.read(addr,struct.calcsize(fmt));v=struct.unpack(fmt,b)[0];constants.append(dict(label=label,address=hex(addr),format=fmt,hex=b.hex(),value=v));return v
 for i,n in enumerate(['zero','positive_sentinel','negative_sentinel','milliwatt_scale','log_multiplier','negative_db_sentinel']):value(n,0xa7e858+8*i,'<d')
 for i in range(21):value('impedance_table_'+str(i),0x2e0268+4*i,'<I')
 for i in range(4):value('hold_threshold_'+str(i),0xa7f640+8*i,'<d')
 for i in range(5):value('math_branch_'+str(i),0xa7e888+4*i,'<I')
 for i in range(13):value('log_constant_'+str(i),0xa8dd68+8*i,'<d')
 write_csv(a.output/'constants.csv',constants)
 strings=[]
 for addr in [0xa7f620,0xa7f624,0xa7f430,0xa7f450,0xa7f454,0xa7f45c,0xa7f460,0xa7f468,0xa7f46c,0xa7f748,0xa7f750,0xa7ff9c,0xa7ffa0,0xa7f770,0xa7f7c8,0xa7f6f8,0xa7f6f0,0xa7f7d0,0xa7f7d8,0xa7f70c,0xa7f710]:strings.append(dict(address=hex(addr),string=mem.string(addr)))
 write_csv(a.output/'strings.csv',strings)
 commands=list(csv.DictReader((a.repo/'evidence/firmware_v12/scpi_handler_calls.csv').open())); selected=[r for r in commands if re.match(r'^:(CALC|ANYS|FUNC2|HOLD|TRIG:AUTO:HOLD|FETC:.*(?:PEAK|PTP))',r['short_path'],re.I)]
 write_csv(a.output/'math_command_paths.csv',selected)
 # Strictly match the simple zero-return function body, not all possible stubs.
 stubs=[]
 for version in sorted({r['version'] for r in selected}):
  ii,_=listing(a.listings/version/'application_disassembly.txt') if version!=V else (ins,raw)
  for r in selected:
   if r['version']!=version:continue
   for t in r['calls'].split(';'):
    if not t or t=='?':continue
    k=int(t,16);ops=[];ad=k
    for j in range(6):
     if ad not in ii:break
     n,op=ii[ad];ops.append(op);ad+=n
    if len(ops)==6 and ops[0]=='LINK 0x0;' and ops[1]=='R0 = 0x0 (X);' and ops[2].startswith('JUMP.S ') and ops[3]=='P0 = [FP + 0x4];' and ops[4]=='UNLINK;' and ops[5]=='JUMP (P0);':
     stubs.append(dict(version=version,path=r['short_path'],handler=r['handler'],stub=t,instructions=' | '.join(ops)))
 write_csv(a.output/'zero_return_services.csv',stubs)
 meta=dict(version=V,firmware_sha256=hashlib.sha256(a.firmware.read_bytes()).hexdigest(),listing_sha256=hashlib.sha256((a.listings/V/'application_disassembly.txt').read_bytes()).hexdigest(),verified_listing_byte_records=len(raw),focused_instruction_records=len(rows),constants=len(constants),strings=len(strings),command_records=len(selected),stub_records=len(stubs),scope='Static evidence only; cross-version stub scan uses V12 verified listings.')
 (a.output/'summary.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta,indent=2))
if __name__=='__main__':main()
