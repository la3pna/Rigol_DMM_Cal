#!/usr/bin/env python3
"""Reconstruct DM3 application memory and extract candidate SCPI dispatch trees.
Offline only. Requires inspect_firmware.py from the same directory.
Uses observed record/prologue patterns, not a general Blackfin disassembler.
"""
import argparse, bisect, csv, hashlib, json, lzma, re, struct
from pathlib import Path
from inspect_firmware import blocks

class Memory:
    def __init__(self, data, rows):
        ranges=[]
        for r in sorted(rows,key=lambda r:r['address']):
            if r['flags']&16 or not r['count']: continue
            a=r['address']; z=a+r['count']
            if ranges and a<=ranges[-1][1]: ranges[-1][1]=max(z,ranges[-1][1])
            else: ranges.append([a,z])
        self.starts=[a for a,z in ranges]
        self.regions=[(a,bytearray(z-a)) for a,z in ranges]
        for r in rows:
            if r['flags']&16 or not r['count']:continue
            a=r['address']; n=r['count']; i=bisect.bisect_right(self.starts,a)-1
            st,buf=self.regions[i]; off=a-st
            buf[off:off+n]=bytes(n) if r['flags']&1 else data[r['offset']+10:r['offset']+10+n]
    def read(self,a,n):
        i=bisect.bisect_right(self.starts,a)-1
        if i<0:return b''
        st,buf=self.regions[i];o=a-st
        return bytes(buf[o:o+n]) if 0<=o and o+n<=len(buf) else b''
    def string(self,a):
        i=bisect.bisect_right(self.starts,a)-1
        if i<0:return ''
        st,buf=self.regions[i];o=a-st
        if not 0<=o<len(buf):return ''
        d=bytes(buf[o:o+64]); s,sep,_=d.partition(b'\0')
        return s.decode('ascii') if sep and s and all(32<=x<127 for x in s) else ''
    def find(self,p):
        for st,buf in self.regions:
            for m in re.finditer(re.escape(p),buf):yield st+m.start()

def decode(path):
    data=path.read_bytes(); start=0
    if data.startswith(b'RIGOL:DM3:SYSTEM UPDATE FILE'):
        start=49
        if data[0x50031:0x50036]==b'\x5d\0\0\x80\0':
            n,c=struct.unpack_from('<II',data,0x50036)
            if n>16*1024*1024 or 0x5003e+c>len(data):raise ValueError('invalid compressed size')
            dec=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,dict_size=0x800000,lc=3,lp=0,pb=2)])
            data=dec.decompress(data[0x5003e:0x5003e+c],max_length=n)
            if len(data)!=n:raise ValueError('bad decoded size')
            start=0
    rows,end=blocks(data,start)
    return Memory(data,rows),rows

def read_tree(mem,base):
    records=[]
    for i in range(4096):
        a=base+16*i;b=mem.read(a,16)
        if len(b)!=16:break
        x,y,c,n,k,f=struct.unpack('<IIHHHH',b);long=mem.string(x);short=mem.string(y)
        if not long or not short or f & ~0x111:break
        records.append(dict(node=i,address=f'0x{a:08x}',long=long,short=short,child=c,next=n,index=k,flags=f))
    if not records:raise ValueError('empty tree')
    seen=set()
    def visit(i,p,q):
        while i!=65535:
            if i in seen or not 0<=i<len(records):raise ValueError('invalid/cyclic tree')
            seen.add(i);r=records[i];r['long_path']=p+':'+r['long'];r['short_path']=q+':'+r['short']
            if r['child']!=65535:visit(r['child'],r['long_path'],r['short_path'])
            i=r['next']
    visit(0,'','')
    if len(seen)!=len(records):raise ValueError('unreachable records')
    return records

def trees(mem):
    seen=set()
    for a in mem.find(b'*CLS\0'):
        for base in mem.find(struct.pack('<II',a,a)+b'\xff\xff\x01\x00\x00\x00\x00\x01'):
            if base in seen:continue
            try:r=read_tree(mem,base)
            except ValueError:continue
            seen.add(base);yield base,r

def vectors(mem):
    # All observed wrappers start with Blackfin LINK (first halfword 0xe800).
    # Match maximal aligned runs of pointers. Exact length alone is insufficient
    # to prove association; cross-tree agreement is checked separately.
    for st,buf in mem.regions:
        run=[];off=(-st)%4
        for i,(v,) in enumerate(struct.iter_unpack('<I', memoryview(buf)[off:off+(len(buf)-off)//4*4])):
            if 0x100<=v<0x200000 and not v%2 and mem.read(v,2)==b'\x00\xe8':run.append(v)
            else:
                if len(run)>=20:yield st+off+4*(i-len(run)),run
                run=[]
        if len(run)>=20:yield st+off+4*((len(buf)-off)//4-len(run)),run

def csv_write(path,rows):
    if rows:
        with path.open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('files',type=Path,nargs='+');p.add_argument('--output',type=Path,required=True);p.add_argument('--memory',action='store_true',help='Save local sparse binary memory regions for external disassembly (not included in public archive).');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for path in a.files:
        raw=path.read_bytes(); tag=raw[28:48].decode('ascii') if raw.startswith(b'RIGOL:DM3:SYSTEM UPDATE FILE') else path.stem
        out=a.output/tag;out.mkdir(exist_ok=True);mem,blocks_=decode(path); ts=sorted(trees(mem)); vs=list(vectors(mem));summary=[]; allrows=[]
        for base,rr in ts:
            count=1+max(r['index'] for r in rr); candidates=[(v,arr) for v,arr in vs if len(arr)==count]
            selected=candidates[0] if len(candidates)==1 else None
            for r in rr:
                r['terminal']=bool(r["flags"]&0x100)
                r['candidate_handler']=f'0x{selected[1][r["index"]]:08x}' if selected else ''
                r['table_base']=f'0x{base:08x}'
            summary.append(dict(base=hex(base),nodes=len(rr),terminal_nodes=sum(r['terminal'] for r in rr),handler_count=count,vector_candidates=[hex(v) for v,arr in candidates],selected_vector=hex(selected[0]) if selected else None))
            allrows.extend(rr)
        csv_write(out/'scpi_tree.csv',allrows)
        reg=[]
        for st,buf in mem.regions:
            name=f'memory_{st:08x}.bin';reg.append(dict(address=hex(st),exclusive_end=hex(st+len(buf)),bytes=len(buf),sha256=hashlib.sha256(buf).hexdigest(),file=name))
            if a.memory:(out/name).write_bytes(buf)
        csv_write(out/'memory_map.csv',reg)
        manifest.append(dict(file=path.name,version=tag,sha256=hashlib.sha256(raw).hexdigest(),trees=summary,vector_runs=[dict(base=hex(v),length=len(arr)) for v,arr in vs]))
        print(tag,summary,flush=True)
    (a.output/'dispatch_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__':main()
