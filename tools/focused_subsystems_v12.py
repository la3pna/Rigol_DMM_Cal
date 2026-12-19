#!/usr/bin/env python3
"""Extract focused instruction evidence, cross-version mode IDs, and boot hashes.
Offline only; addresses are analytical anchors, not instrument command recipes.
"""
import argparse, csv, hashlib, re, struct, json
from pathlib import Path
from analyze_subsystems_v12 import listing,calls_and_pairs,write_csv,hx
from extract_scpi_tree import decode,Memory
from inspect_firmware import blocks

V='01.01.00.01.11.00.00'
MODES=[('VOLTage:DC',0),('VOLTage:AC',1),('CURRent:DC',2),('CURRent:AC',3),('RESistance',4),('FRESistance',5),('CONTinuity',6),('DIODe',7),('FREQuency',9),('PERiod',10),('CAPacitance',11)]
COMMON={'01.01.00.01.10.00.00':0x9cabc,V:0x9e0fc,'01.01.00.02.03.01.00':0x92422,'01.01.00.04.24.29.00':0x94886}
RANGES=[
 ('correction_dispatch_normal_and_cal',0x63e0,0x6d42),
 ('correction_caller',0x8043e,0x80500),
 ('output_format',0xdaba,0xdb74),('output_completion',0xdf66,0xe082),
 ('measurement_shared',0x9e0fc,0x9e202),('range_query',0x9e202,0x9e2e6),('range_set',0x9e2e6,0x9e500),
 ('nplc',0xa4808,0xa4c00),('aperture',0xa4348,0xa45d0),('autozero',0xa56b2,0xa57e0),
 ('fetch',0x92112,0x9220c),('init',0x97772,0x97900),('read',0x97a0c,0x97c00),
 ('trigger_count',0x9618e,0x96350),('trigger_source',0x970dc,0x97300),
 ('stats',0x7741c,0x77db0),('stats_caller',0x7817c,0x78260),
 ('screen_bitmap',0x8ee8e,0x8ef3e),('idn',0x9cd20,0x9ce50),('scpi_version',0xe65c,0xe690),
 ('ethernet_probe',0x47d90,0x47e70),('external_bus_read_write',0x1aa9c,0x1aaf0),
 ('binary64_comparison_subtraction',0xf5008,0xf5076),('binary64_division',0xffa0f838,0xffa0f9cc),('binary64_multiplication',0xffa0fc40,0xffa0fe48)]
BOOT_RANGES=[('stage1',0xffa08000,0xffa08278),('ldr_loader',0xd00dd2,0xd00f34),('startup_and_upgrade',0xd04b0c,0xd05100),('metadata',0xd01620,0xd01720),('flash_helpers',0xd020e8,0xd02480)]
def extract(rows,ins,regions,version,stage):
 for name,start,end in regions:
  for ad in sorted(x for x in ins if start<=x<end):
   rows.append(dict(version=version,stage=stage,subject=name,address=hx(ad),instruction=ins[ad][1]))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--firmware',nargs='+',type=Path,required=True);p.add_argument('--listings',type=Path,required=True);p.add_argument('--boot-listings',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 a=p.parse_args();a.output.mkdir(exist_ok=True,parents=True)
 commands=list(csv.DictReader((a.output/'scpi_handler_calls.csv').open())); modes=[];focus=[];boot_hashes=[];families={};pieces=[]
 for fw in a.firmware:
  raw=fw.read_bytes();v=raw[28:48].decode();mem,_=decode(fw);ins,_=listing(a.listings/v/'application_disassembly.txt');calls,pairs=calls_and_pairs(ins)
  cr=[r for r in commands if r['version']==v]
  for r in cr:
   family=r['path'].split(':')[1].upper()
   families.setdefault((v,family),[]).append(r)
  for path,mode in MODES:
   prefix=':SENSe:MEASure:' if v.endswith('24.29.00') else ':MEASure:'
   cmd=next(r for r in cr if r['path'].casefold()==(prefix+path+'?').casefold())
   service=[int(c,16) for c in cmd['calls'].split(';') if c not in ('','?') and int(c,16) not in [0x7cb6,0xdf66,0x77fe,0xda0a,0xa08a,0x10296,0x7bee,0x847a]]
   assert len(service)==1,(v,path,service)
   svc=service[0]
   sites=[k for k,(t,kind) in calls.items() if svc<=k<svc+0x300 and t==COMMON[v]]
   candidates=[]
   for x in sites:
    prev=[(k,ins[k][1]) for k in sorted(ins) if max(svc,x-32)<=k<x]
    vals=[(k,q) for k,q in prev if re.match(r'^R0 = 0x[0-9a-f]+ \(X\);',q)]
    if vals:
     k,q=vals[-1]
     if int(q.split('0x')[1].split()[0],16)==mode:candidates.append((k,x))
   assert candidates,(v,path,mode,sites)
   k,x=candidates[0]
   modes.append(dict(version=v,path=cmd['path'],mode=mode,handler=cmd['handler'],service=hx(svc),mode_assignment=hx(k),call_site=hx(x),shared_service=hx(COMMON[v])))
   extract(focus,ins,[(path,svc,x+4)],v,'application')
  if v==V:
   extract(focus,ins,RANGES,v,'application')
   for n,addr,count in [('active_calibration_jump_table',0x2e5c98,48),('normal_correction_jump_table',0x2e5cc8,48),('bmp_header',0x2e33e8,62),('binary64_zero_and_one',0x2e5be0,16),('aperture_minimum',0xa809f8,8),('aperture_maximum',0xa807e8,8),('aperture_default',0xa80500,8)]:
    b=mem.read(addr,count);assert len(b)==count
    pieces.append(dict(subject=n,address=hx(addr),length=count,hex=b.hex()))
  if (a.boot_listings/v/'boot_expanded_disassembly.txt').exists():
   r,_=blocks(raw,49);boot=Memory(raw,r)
   for addr,b in boot.regions:
    boot_hashes.append(dict(version=v,address=hx(addr),length=len(b),sha256=hashlib.sha256(b).hexdigest()))
   if v==V:
    insb,_=listing(a.boot_listings/v/'boot_expanded_disassembly.txt');extract(focus,insb,BOOT_RANGES,v,'boot')
 write_csv(a.output/'measurement_modes.csv',modes)
 write_csv(a.output/'focused_subsystems.csv',focus)
 write_csv(a.output/'boot_region_hashes.csv',boot_hashes)
 write_csv(a.output/'scpi_families.csv',[dict(version=v,family=f,terminal_records=len(rs),unique_paths=len({r['path'].casefold() for r in rs}),unique_handlers=len({r['handler'] for r in rs})) for (v,f),rs in sorted(families.items())])
 (a.output/'focused_data.json').write_text(json.dumps(pieces,indent=2)+'\n')
 print(f'{len(modes)} mode mappings, {len(focus)} focused records, {len(boot_hashes)} boot regions')
if __name__=='__main__':main()
