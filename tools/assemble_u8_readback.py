#!/usr/bin/env python3
"""Offline ONLY: assemble an independently acquired, complete DM3068 U8 log.
This does not establish that STEP 940 can be invoked safely or that its output
is carried over SCPI. Never sends commands or changes a device.
"""
import argparse, hashlib, json, re
from pathlib import Path
SIZE=2112
BASES={'ram':0xff904cc4,'flash':0x201f0000}
LINE=re.compile(r'^Addr:0x([0-9a-fA-F]{8}),U8:\s*([+-]?\d+)\s*$')
def assemble(text,base):
    seen={}
    for number,line in enumerate(text.splitlines(),1):
        line=line.strip();m=LINE.fullmatch(line)
        if not m:
            if 'Addr:' in line:raise ValueError(f'malformed or non-U8 record at line {number}')
            continue
        address=int(m[1],16);value=int(m[2]);off=address-base
        if not 0<=off<SIZE:raise ValueError(f'out of range address {address:#x}')
        if not 0<=value<=255:raise ValueError(f'not a byte at line {number}')
        if off in seen and seen[off]!=value:raise ValueError(f'conflicting values at {address:#x}')
        seen[off]=value
    missing=sorted(set(range(SIZE))-seen.keys())
    if missing:raise ValueError(f'{len(missing)} missing bytes; first missing address {base+missing[0]:#x}')
    return bytes(seen[i] for i in range(SIZE))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=Path);p.add_argument('--region',choices=BASES,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    raw=a.log.read_bytes();data=assemble(raw.decode('ascii'),BASES[a.region]);
    with a.output.open('xb') as f:f.write(data)
    print(json.dumps(dict(bytes=len(data),base=hex(BASES[a.region]),sha256=hashlib.sha256(data).hexdigest(),source_sha256=hashlib.sha256(raw).hexdigest(),region=a.region,warning='Complete coverage is not proof of physical provenance or safe restoration.'),indent=2))
if __name__=='__main__':main()
