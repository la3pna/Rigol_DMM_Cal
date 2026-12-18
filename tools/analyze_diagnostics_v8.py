#!/usr/bin/env python3
"""Offline analysis of two known DM3068 builds. No hardware communication.
Extracts branch-local evidence, not a full disassembly. Source firmware stays local.
"""
import argparse, collections, hashlib, json, re, struct
from pathlib import Path
from extract_scpi_tree import decode, csv_write
from map_calibration_dispatch import unpack_map, short_jump
from map_calibration_readback import imm, literal, BASE, SIZE
from trace_calibration_calls import call_target
from analyze_output_and_defaults import PROFILES

INIT_START={'01.01.00.01.10.00.00':0x426c,'01.01.00.01.11.00.00':0x43b4}

def u16(m,a):return struct.unpack('<H',m.read(a,2))[0]
def init_tail(m,v):
    p=INIT_START[v];end=p+0x7a;ptr={};reg={};stores=[];words={}
    while p<end:
        q=imm(m,p); w=u16(m,p)
        if q:
            assert 8<=q[0]<=13;ptr[q[0]-8]=q[1];p+=8;continue
        if w&0xfc00 in (0xa000,0xb000):
            d=((w>>6)&15)*4;r=w&7;k=(w>>3)&7;a=ptr[k]+d
            if w&0xfc00==0xa000:
                reg[r]=m.read(a,4);assert len(reg[r])==4
            else:
                assert BASE<=a<=BASE+SIZE-4
                words[a]=reg[r];stores.append(dict(version=v,site=hex(p),address=hex(a),offset=hex(a-BASE),word_hex=reg[r].hex()))
        elif w==0x3241:ptr[0]=ptr[1] # P0=P1
        elif w&0xfff8==0xe600:p+=2 # observed FP-relative spill of Rn; does not change Rn or P0/P1
        else:raise ValueError(f'Unexpected instruction at {p:x}: {w:x}')
        p+=2
    assert p==end and len(words)==32
    doubles=[]
    for a in sorted(words):
        if (a-BASE)%8==0 and a+4 in words:
            raw=words[a]+words[a+4];doubles.append(dict(version=v,offset=hex(a-BASE),address=hex(a),raw=raw.hex(),binary64=struct.unpack('<d',raw)[0]))
    assert len(doubles)==16
    return stores,doubles

def branch_scan(m,v,steps):
    groups=[];refs=[];calls=[];returns=[]
    uniq=sorted(set(steps.values())|{PROFILES[v][1]});out=PROFILES[v][0];save=PROFILES[v][-1]
    for a in sorted(set(steps[s] for s in range(938,1000))):
        ss=[s for s in range(938,1000) if steps[s]==a];end=min(x for x in uniq if x>a)
        # A linear halfword-width walk is sufficient for the observed branch spans;
        # not a full Blackfin decoder, indirect calls and hidden paths not resolved.
        p=a;texts=[];targets=[]
        while p<end:
            w=u16(m,p);n=4 if w>=0xc000 else 2;q=imm(m,p)
            if q and p+8<=end:
                n=8;s=literal(m,q[1]);refs.append(dict(version=v,steps=';'.join(map(str,ss)),site=hex(p),register=q[0],value=hex(q[1]),text=s))
                if s:texts.append(s)
            elif n==4 and p+4<=end:
                t=call_target(p,m.read(p,4))
                if t is not None:
                    targets.append(t);calls.append(dict(version=v,steps=';'.join(map(str,ss)),site=hex(p),target=hex(t),role='format_helper' if t==out else 'calibration_save_candidate' if t==save else 'unclassified'))
            elif n==2 and w>>12==2:
                returns.append(dict(version=v,steps=';'.join(map(str,ss)),site=hex(p),target=hex(short_jump(m,p))))
            p+=n
        assert p==end
        groups.append(dict(version=v,steps=';'.join(map(str,ss)),entry=hex(a),next_entry=hex(end),span_bytes=end-a,direct_calls=len(targets),output_calls=targets.count(out),save_calls=targets.count(save),strings=' | '.join(texts)))
    return groups,refs,calls,returns

def selftests(m,v):
    rows=[]
    pat=rb'-330,"Self-test failed; (\d{3}) - ([ -~]+?)"\x00'
    for st,b in m.regions:
        for x in re.finditer(pat,b):rows.append(dict(version=v,error=int(x[1]),description=x[2].decode(),address=hex(st+x.start())))
    assert {x['error'] for x in rows}==set(range(601,629))
    return rows

def fpga(raw,v):
    a=raw.find(bytes.fromhex('aa995566')); assert a==0x1cb035
    # Big endian Type-1 write to IDCODE (register 14), word count 1.
    marker=bytes.fromhex('3001c001');pos=raw.find(marker,a,a+256);assert pos>=0
    code=struct.unpack_from('>I',raw,pos+4)[0];assert code==0x01c10093
    # The host branch references length 0x124f8; hash a window only, not
    # an assertion of complete bitstream framing or update semantics.
    n=0x124f8;seg=raw[a:a+n]
    # Parse the single observed FDRI Type-2 payload, separate from trailing words.
    packet=a+0x48;assert raw[packet-4:packet]==bytes.fromhex('30004000')
    h=struct.unpack_from('>I',raw,packet)[0];assert h>>27==10 and (h&0x7ffffff)==0x46a1
    count=h&0x7ffffff;payload=raw[packet+4:packet+4+4*count];assert len(payload)==4*count
    return dict(version=v,sync_file_offset=hex(a),idcode_packet_file_offset=hex(pos),idcode=hex(code),identified_array='XC3S100E (UG332 Table 12-4)',window_bytes=n,window_sha256=hashlib.sha256(seg).hexdigest(),fdri_packet_offset=hex(packet),fdri_words=count,fdri_bytes=len(payload),fdri_sha256=hashlib.sha256(payload).hexdigest())

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('firmware',nargs='+',type=Path);ap.add_argument('--output',required=True,type=Path);a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    allrows=collections.defaultdict(list);manifest=[]
    for f in a.firmware:
        raw=f.read_bytes();v=raw[28:48].decode();m,_=decode(f);allrows['fpga_identity'].append(fpga(raw,v));manifest.append(dict(version=v,sha256=hashlib.sha256(raw).hexdigest()))
        # Resource strings are in the original container, not in the LDR memory map.
        for x in re.finditer(rb'[ -~]{5,}\x00',raw[0x198031:0x1cb031]):
            s0=x.group()[:-1].decode('ascii')
            if re.search(r'(?i)calibr|self.?test|password|factory|fpga',s0):
                allrows['service_resource_strings'].append(dict(version=v,file_offset=hex(0x198031+x.start()),text=s0))
        if v not in INIT_START:continue
        rows,_,_,_=unpack_map(f,set());steps={r['step']:int(r['target'],16) for r in rows}
        b,r,c,j=branch_scan(m,v,steps);s,d=init_tail(m,v);t=selftests(m,v)
        for k,ls in [('diagnostic_branches',b),('diagnostic_literals',r),('diagnostic_calls',c),('diagnostic_short_jumps',j),('initializer_tail_stores',s),('initializer_tail_doubles',d),('selftest_codes',t)]:allrows[k]+=ls
        # Check the 940 format set and the two branches that invoke save.
        memfmt=[x for x in r if x['steps']=='940' and x['text'].startswith('Addr:')];assert len(memfmt)==8
        # Selector comparisons are decoded only at individually inspected offsets
        # (same bytes relative to branch entry in both builds, checked below).
        p=steps[940]
        # Derive from sequence before each format, not an assumed address delta.
        labels=['U8','U16','U32','S32','f32','U64','S64','f64']; selectors=[1,2,41,42,43,81,82,83]
        for k,(r0,label,sel) in enumerate(zip(memfmt,labels,selectors)):
            assert ','+label+':' in r0['text'];site=int(r0['site'],16)
            # For selectors 1/2 compare immediate, for 41-43 COMPI2opD,
            # for 81-83 LDIMMhalf followed by register comparison. Find within
            # the previous case span; cross-check the literal opcode.
            expected=(0x0c09 if k==0 else 0x0c13 if k==1 else 0x6000|(sel<<3)|3 if k<5 else 0xe123)
            lo=max(p,site-42);matches=[]
            for at in range(lo,site,2):
                if u16(m,at)!=expected:continue
                if k>=5 and u16(m,at+2)!=sel:continue
                matches.append(at)
            assert matches,(v,label,hex(site))
            allrows['memory_read_selectors'].append(dict(version=v,step=940,format=label,selector_candidate=sel,compare_or_load_site=hex(matches[-1]),instruction_word=hex(expected),format_site=r0['site'],format_string=r0['text'],note='argument order, base, address validation and transport not verified'))
        for step in (974,990):assert any(x['steps']==str(step) and x['role']=='calibration_save_candidate' for x in c)
        for st,buf in m.regions:
            for x in re.finditer(rb'[ -~]{6,}\x00',buf):
                s0=x.group()[:-1].decode()
                if len(s0)>200:continue
                if re.search(r'(?i)(?:\b(?:ADSP|BF53[0-9]|FPGA|ADC|DAC|FRAM|SDRAM|FLASH|PGA|NVRAM|EEPROM|JTAG|LTC\d+|AD\d{4}|MAX\d+|REF\d+|self.test|boardtest|autozero|cal initial|calibrat|debug|bootloader|swallow|firmware|version|serial number)\b|\.c(?:pp)?$|\.bin$)',s0):allrows['architecture_strings'].append(dict(version=v,address=hex(st+x.start()),text=s0))
    if len([m for m in manifest if m['version'] in INIT_START])==2:
        ds=allrows['initializer_tail_doubles'];assert [(x['offset'],x['raw']) for x in ds[:16]]==[(x['offset'],x['raw']) for x in ds[16:]]
        tt=allrows['selftest_codes'];assert [(x['error'],x['description']) for x in tt[:28]]==[(x['error'],x['description']) for x in tt[28:]]
    for k,ls in allrows.items():csv_write(a.output/(k+'.csv'),ls)
    summary=dict(firmware=manifest,rows={k:len(ls) for k,ls in allrows.items()});(a.output/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
