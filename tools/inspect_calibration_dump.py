#!/usr/bin/env python3
"""Offline inspection only: no instrument interface and no output binary generator."""
import argparse,csv,hashlib,struct,sys
from pathlib import Path
SIZE=0x840
DEFAULT=Path(__file__).resolve().parents[1]/'evidence/calibration_v6/readback_fields.csv'
def inspect(data,fields,version):
    if len(data)!=SIZE:raise ValueError(f'Expected {SIZE} bytes; got {len(data)}')
    rows=[]
    for row in fields:
        if row['version']!=version:continue
        off=int(row['buffer_offset'],16);width=int(row['width_bytes'])
        if off<0 or off+width>SIZE:raise ValueError('Field outside buffer')
        raw=data[off:off+width]
        enc=row['encoding']
        if enc=='binary64_candidate' and width==8: value=repr(struct.unpack('<d',raw)[0])
        elif enc in ('word32_load','uint16_load') and width in (2,4):value=str(int.from_bytes(raw,'little',signed=False))
        else:raise ValueError(f'Unexpected field type {enc}/{width}')
        rows.append({**row,'raw_hex':raw.hex(),'provisional_value':value})
    if not rows:raise ValueError(f'No field map for {version}')
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dump',type=Path);p.add_argument('--fields',type=Path,default=DEFAULT)
    p.add_argument('--version',choices=['01.01.00.01.10.00.00','01.01.00.01.11.00.00'],required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.resolve() in (a.dump.resolve(),a.fields.resolve()):p.error('Output must not overwrite input')
    data=a.dump.read_bytes();fields=list(csv.DictReader(a.fields.open(encoding='utf-8')))
    rows=inspect(data,fields,a.version)
    if all(x==0 for x in data) or all(x==255 for x in data):print('WARNING: uniform zero/FF data; not evidence of real calibration',file=sys.stderr)
    print(f'Input SHA-256: {hashlib.sha256(data).hexdigest()}; interpretation provisional; no validation of checksum or calibration.',file=sys.stderr)
    with a.output.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':main()
