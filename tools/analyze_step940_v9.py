#!/usr/bin/env python3
"""Offline instruction evidence for DM3068 STEP 940 and direct buffer accesses.
No instrument transport. Not a general Blackfin decoder or proof of reachability.
"""
import argparse, collections, hashlib, json, struct
from pathlib import Path
from extract_scpi_tree import decode, csv_write
from map_calibration_dispatch import unpack_map
from map_calibration_readback import imm, literal, BASE, SIZE
from trace_calibration_calls import call_target

def u16(m,p): return struct.unpack('<H',m.read(p,2))[0]
def signed(x,n): return x-(1<<n) if x&(1<<(n-1)) else x
def fp(w):
    assert w&0xfc00==0xb800
    return ('store' if w&0x200 else 'load', ('R'+str(w&7) if not w&8 else 'P'+str(w&7)), 4*(((w>>4)&31)-32))
def call(m,p):
    t=call_target(p,m.read(p,4));assert t is not None;return t

def scan(m,v,a,end):
    rows=[];p=a
    while p<end:
        w=u16(m,p); n=4 if w>=0xc000 else 2; q=imm(m,p); desc='unclassified';target='';text=''
        if q and p+8<=end:
            n=8; desc=f'paired immediate register {q[0]} = {q[1]:#010x}'; text=literal(m,q[1])
        elif w&0xfc00==0xb800:
            op,r,o=fp(w);desc=f'{op} {r}, FP{ o:+d}'
        elif w&0xf800==0x6000:
            desc=f'R{w&7} {"+=" if w&0x400 else "="} {signed((w>>3)&127,7)}'
        elif w&0xf800==0x0800 and not w&0x40 and ((w>>7)&7)<5:
            op=(w>>7)&7; y=(w>>3)&7; rhs=str(signed(y,3) if op<3 else y) if w&0x400 else f'R{y}';desc=f'CC = R{w&7} {("==","<","<=","< unsigned","<= unsigned")[op]} {rhs}'
        elif w&0xf000==0x1000:
            target=hex(p+2*signed(w&1023,10));desc='IF '+('CC' if w&0x800 else '!CC')+' JUMP'
        elif w&0xf000==0x2000:
            target=hex(p+2*signed(w&4095,12));desc='JUMP.S'
        elif w&0xfe00==0xe200:
            target=hex(p+2*signed(((w&255)<<16)|u16(m,p+2),24));desc='CALL' if w&0x100 else 'JUMP.L'
        elif w&0xf000==0x3000 and ((w>>9)&7)<2 and ((w>>6)&7)<2:
            desc=f'{"P" if w&0x200 else "R"}{(w>>3)&7} = {"P" if w&0x40 else "R"}{w&7}'
        elif w in (0x990a,0xa40a,0xa00a,0xa04b,0xa008):
            desc={0x990a:'R2 = B[P1] (zero extended)',0xa40a:'R2 = W[P1] (zero extended)',0xa00a:'R2 = [P1]',0xa04b:'R3 = [P1+4]',0xa008:'R0 = [P1]'}[w]
        elif w==0:desc='NOP'
        rows.append(dict(version=v,site=hex(p),relative=hex(p-a),raw=m.read(p,n).hex(),interpretation=desc,target=target,text=text));p+=n
    assert p==end;return rows

def direct_accesses(m,v):
    # Match adjacent immediate pointer + consecutive LDSTii word operations only.
    # Halfword scan: possible false positives, not guaranteed instruction boundaries.
    rows=[]
    for start,buf in m.regions:
        if start>=0x180000:continue
        for i in range((-start)%2,len(buf)-9,2):
            w,lo,h,hi=struct.unpack_from('<4H',buf,i)
            if not 0xe108<=w<=0xe10d or h!=w+0x40:continue
            base=lo|(hi<<16);reg=w&7
            if not BASE<=base<BASE+SIZE:continue
            j=i+8
            while j+2<=len(buf):
                x=struct.unpack_from('<H',buf,j)[0];kind=x&0xfc00
                if kind not in (0xa000,0xb000) or ((x>>3)&7)!=reg:break
                address=base+4*((x>>6)&15)
                if BASE<=address<=BASE+SIZE-4:
                    rows.append(dict(version=v,pointer_site=hex(start+i),access_site=hex(start+j),pointer=hex(base),offset=hex(address-BASE),operation='store' if kind==0xb000 else 'load',register='R'+str(x&7),width=4,raw=bytes(buf[j:j+2]).hex(),qualification='adjacent literal/load-store pattern; not verified reachable'))
                j+=2
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('firmware',type=Path,nargs='+');p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    evidence=collections.defaultdict(list);summary=[]
    for f in a.firmware:
        raw=f.read_bytes();v=raw[28:48].decode();m,_=decode(f);steps,_,_,_=unpack_map(f,set());s={x['step']:int(x['target'],16) for x in steps};b=s[940];end=s[948]
        # Exact relative signatures in both builds: index setup, bounded loop,
        # token 1 and 2 conversion and stack destinations, nonzero address check.
        signatures={0:'0e6076bb',0x10:'990c3b10',0x5c:'73b90b0c0710',0x62:'f0b8',0x68:'e0bb40bb',0x6e:'73b9130c0710',0x74:'f0b8',0x7a:'e0bbc0bb',0x80:'73b90b6473bbc42f',0x88:'42b9020c',0x8e:'c1b9090c',0x94:'0a320a994930',0xae:'49b90aa44930',0xca:'49b90aa04930',0xe6:'49b90aa04930'}
        for o,h in signatures.items():assert m.read(b+o,len(bytes.fromhex(h)))==bytes.fromhex(h),(v,hex(o))
        conv=call(m,b+0x64);assert call(m,b+0x76)==conv
        assert m.read(conv,10)==bytes.fromhex('00e80300b8b052600160') # R2=10; R1=0
        libc=call(m,conv+10)
        error=b+0x8c+2*signed(u16(m,b+0x8c)&1023,10)
        assert literal(m,imm(m,error)[1])=='ADDR Error!\n'
        trace=scan(m,v,b,end);evidence['step940_trace']+=trace
        evidence['argument_conversion_trace']+=scan(m,v,conv,conv+24)
        formats=[r for r in trace if r['text'].startswith('Addr:')];assert len(formats)==8
        for r,selector,width in zip(formats,[1,2,41,42,43,81,82,83],[1,2,4,4,4,8,8,8]):
            evidence['read_formats'].append(dict(version=v,selector=selector,width_bytes=width,format_site=r['site'],format_string=r['text'].strip(),note='format precision and transport not validated'))
        refs=direct_accesses(m,v);evidence['adjacent_buffer_accesses']+=refs
        read=set();write=set()
        for r in refs:
            off=int(r['offset'],16);(read if r['operation']=='load' else write).update(range(off,off+4))
        summary.append(dict(version=v,sha256=hashlib.sha256(raw).hexdigest(),step940=hex(b),branch_bytes=end-b,conversion_helper=hex(conv),conversion_callee=hex(libc),address_stack_offset=fp(u16(m,b+0x6a))[2],selector_stack_offset=fp(u16(m,b+0x7c))[2],address_error_branch=hex(error),local_trace_rows=len(trace),unclassified_trace_rows=sum(r['interpretation']=='unclassified' for r in trace),adjacent_candidate_accesses=len(refs),candidate_read_bytes=len(read),candidate_write_bytes=len(write),candidate_union_bytes=len(read|write)))
    for k,rows in evidence.items():csv_write(a.output/(k+'.csv'),rows)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
