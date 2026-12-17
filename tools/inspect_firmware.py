#!/usr/bin/env python3
"""Offline inventory of Rigol DM3 LDR and DM800 GEL. No instrument I/O.
Usage: python inspect_firmware.py --output evidence/firmware_v3 file.ldr ... file.GEL
Optional --extract writes local decoded LDR streams (not for redistribution).
"""
import argparse, csv, hashlib, io, json, lzma, re, struct, tarfile, zipfile
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()

def blocks(b, start=0):
    p=start; out=[]
    while p+10<=len(b):
        a,n,f=struct.unpack_from('<IIH',b,p)
        if f not in (0,1,8,16,32768): raise ValueError(f'Unexpected flags {f:#x} at {p:#x}')
        size=0 if f&1 else n
        if p+10+size>len(b): raise ValueError('Truncated block')
        out.append(dict(offset=p,address=a,count=n,flags=f,stored=size))
        p+=10+size
        if f&0x8000: return out,p
    raise ValueError('No final block')

def mapped(rows,off):
    return next((r['address']+off-r['offset']-10 for r in rows if not r['flags']&0x11 and r['offset']+10<=off<r['offset']+10+r['stored']),None)

def dump_csv(path, rows):
    if not rows: return
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def ldr(path,out,extract):
    b=path.read_bytes(); magic=b'RIGOL:DM3:SYSTEM UPDATE FILE'
    if not b.startswith(magic) or b[48]!=0: raise ValueError('Unexpected Rigol wrapper')
    v=b[len(magic):48].decode('ascii'); tag=path.stem+'_'+v
    first,end=blocks(b,49)
    dump_csv(out/(tag+'_boot_blocks.csv'),first)
    d=b; rs=first; kind='direct'; app_end=end
    rec=dict(file=path.name,version=v,bytes=len(b),sha256=sha(b),wrapper_bytes=49,boot_blocks=len(first),boot_end=end,boot_sha256=sha(b[49:end]))
    if b[0x50031:0x50036]==b'\x5d\0\0\x80\0':
        o=0x50031; n,c=struct.unpack_from('<II',b,o+5)
        if n>16*1024*1024 or o+13+c>len(b): raise ValueError('Implausible compressed size')
        dec=lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=[dict(id=lzma.FILTER_LZMA1,dict_size=0x800000,lc=3,lp=0,pb=2)])
        d=dec.decompress(b[o+13:o+13+c],max_length=n)
        if len(d)!=n: raise ValueError('Wrong decoded size')
        rs,app_end=blocks(d)
        if app_end!=n: raise ValueError('Final block does not match declared size')
        kind='compressed'; rec.update(compressed_offset=o,compressed_bytes=c,declared_decoded_bytes=n,compressed_end=o+13+c,decoded_sha256=sha(d),lzma_eof=dec.eof)
        if extract: (out/(tag+'_decoded.ldr')).write_bytes(d)
        dump_csv(out/(tag+'_app_blocks.csv'),rs)
    rec.update(application_kind=kind,application_blocks=len(rs),application_end=app_end,application_address_min=min(r['address'] for r in rs),fpga_sync_offsets=[m.start() for m in re.finditer(b'\xaa\x99\x55\x66',b)])
    words=[b'CALIbration',b'CALibration',b'CALI',b'STEP',b'STATus?',b'GAIN',b'ZERO',b'DATA',b'DATA?',b'LINEar',b'RESet',b'FRAM?',b'FLASh?',b'SDRAM?',b'BOARdtest',b'MEMory',b'PASSword',b'SNIPE',b'SWALLOW']
    hits=[]; refs=[]
    for word in words:
        for m in re.finditer(re.escape(word)+b'\x00',d):
            i=m.start(); a=mapped(rs,i)
            if a is None: continue
            hits.append(dict(token=word.decode(),stream_offset=hex(i),load_address=hex(a)))
            for x in re.finditer(re.escape(struct.pack('<I',a)),d):
                j=x.start(); ad=mapped(rs,j)
                if ad is not None: refs.append(dict(token=word.decode(),string_address=hex(a),reference_offset=hex(j),reference_address=hex(ad)))
    dump_csv(out/(tag+'_tokens.csv'),hits);dump_csv(out/(tag+'_pointer_candidates.csv'),refs)
    rec['mapped_token_hits']=len(hits);rec['pointer_candidates']=len(refs)
    return rec

def gel(path,out):
    rows=[]
    with tarfile.open(path,'r:gz') as t:
        for m in t:
            if not m.isfile(): continue
            d=t.extractfile(m).read();rows.append(dict(name=m.name,bytes=m.size,sha256=sha(d)))
            if m.name=='app/BlueDamsel.apk':
                with zipfile.ZipFile(io.BytesIO(d)) as z:
                    dump_csv(out/'dm800_apk_inventory.csv',[dict(name=i.filename,bytes=i.file_size) for i in z.infolist()])
    dump_csv(out/'dm800_tar_inventory.csv',rows)
    return dict(file=path.name,bytes=path.stat().st_size,sha256=sha(path.read_bytes()),members=len(rows))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('files',nargs='+',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--extract',action='store_true');a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    results=[ldr(f,a.output,a.extract) if f.suffix.lower()=='.ldr' else gel(f,a.output) for f in a.files]
    (a.output/'firmware_manifest.json').write_text(json.dumps(results,indent=2)+'\n');print(json.dumps(results,indent=2))
if __name__=='__main__': main()
