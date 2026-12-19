#!/usr/bin/env python3
"""Offline, byte-verified measurement command/response and timing analysis.
Run with three supplied DM3068 LDRs and V11 application listings. No I/O to meter.
"""
import argparse, bisect, collections, hashlib, json, struct
from pathlib import Path
from extract_scpi_tree import decode
from analyze_subsystems_v12 import listing, calls_and_pairs, write_csv

V = '01.01.00.01.11.00.00'
QUERIES = {0x42: (2,24), 0x5e:(0x1e,8), 0x5f:(0x1f,8), 0x62:(0x22,24)}
# All ranges are exclusive at upper end. These are local evidence windows, not a CFG.
FOCUS = {'configuration_worker': (0x1024c,0x108f4),
         'aperture_nplc':(0x7eaec,0x7ee5a),
         'send_constructors':(0xf04a,0xf490),
         'query_helpers':(0xf710,0xf970),
         'query_dma':(0xffa0e2e8,0xffa0e41a),
         'query_completion':(0xffa0dea0,0xffa0df3a),
         'rx_descriptor_restore':(0xffa0e4dc,0xffa0e63a),
         'ac_count_normalization':(0x80590,0x805d8)}
FIELDS = [(0x08,4,'92/93','27-bit split',0x105a8,0x105aa),
          (0x10,4,'8A','low 24 bits',0x105b4,0x105b6),
          (0x14,4,'AA','low 24 bits',0x105b0,0x105b6),
          (0x18,2,'89','unsigned 16-bit count',0x1064a,0x1064c),
          (0x1a,1,'8E','bits 0–2',0x108b0,0x108b4),
          (0x1b,1,'8E','bit 3 if byte == 1',0x108a8,0x108b4),
          (0x1c,1,'8E','bit 4 if byte == 1',0x108a0,0x108b4),
          (0x1d,1,'8E','bit 5 if byte == 1',0x10898,0x108b4),
          (0x1e,1,'8E','bits 6–8; also branch selector 1–6',0x10890,0x108b4),
          (0x1f,1,'8E','bit 11 if byte == 1',0x10888,0x108b4),
          (0x20,1,'8E','bit 12 if byte == 1',0x10880,0x108b4),
          (0x22,1,'8B','bits 0–1, other argument determines bit 2',0x106a8,0x106ac),
          (0x23,1,'83','low 8 bits, selector 4',0x10792,0x10796),
          (0x24,1,'B8','low 8 bits, selector 4',0x1079c,0x107a0),
          (0x25,1,'B7','low 8 bits, selector 4',0x107a6,0x107aa)]

def nplc_count(milli, line_hz):
    """Ordinary integer count formula; not a full device configuration emulator."""
    if line_hz not in (50,60) or milli < 0: raise ValueError('invalid input')
    return (30000//line_hz)*milli//1000

def encode_split(word, low_family, high_family):
    """Reconstruct F25C/F318 arithmetic only; no serial transport."""
    return ((low_family<<24)|(word&0xffffff),(high_family<<24)|((word>>24)&7))

def query_patterns(ins,calls,pairs,version):
    keys=sorted(ins); out=[]
    for request,(tag,width) in QUERIES.items():
        matches=[]
        for a,(reg,val,end) in pairs.items():
            if val!=request<<24:continue
            i=bisect.bisect_left(keys,a); window=keys[i:i+65];ops=[ins[x][1] for x in window]
            # Pattern-only candidate: adjacent request literal, tag mask, expected response tag and four local calls.
            tag_found=any(op.endswith(f'= 0x{tag:x}00;') for op in ops) or (tag==2 and 'BITSET (R0, 0x19);' in ops)
            if not tag_found or not any(op.endswith('= 0x3f00;') for op in ops):continue
            cc=[(x,calls[x][0]) for x in window if x in calls]
            if len(cc)<4 or cc[0][1] is None or cc[1][1] is None or cc[0][1]!=cc[2][1] or cc[1][1]!=cc[3][1]:continue
            matches.append(dict(version=version,request=f'0x{request:02X}000000',request_literal=hex(a),response_tag=hex(tag),payload_bits=width,transfer_helper=hex(cc[0][1]),completion_helper=hex(cc[1][1]),first_call=hex(cc[0][0]),retry_call=hex(cc[2][0]),basis='local pattern; retry condition and return semantics manually checked for 01.11'))
        if len(matches)!=1:raise ValueError((version,request,len(matches)))
        out.extend(matches)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--firmware',type=Path,nargs='+',required=True);p.add_argument('--listings',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    summaries=[]; queries=[]; fields=[]; dispatch=[]; timing=[]; contexts=[]; selected=[]; constants=[]
    for fw in a.firmware:
        data=fw.read_bytes();v=data[28:48].decode('ascii');mem,_=decode(fw);lf=a.listings/v/'application_disassembly.txt';ins,raw=listing(lf);assert all(mem.read(k,len(b))==b for k,b in raw.items()),v
        calls,pairs=calls_and_pairs(ins); queries.extend(query_patterns(ins,calls,pairs,v)); summaries.append(dict(version=v,firmware_sha256=hashlib.sha256(data).hexdigest(),listing_sha256=hashlib.sha256(lf.read_bytes()).hexdigest(),verified_records=len(raw),verified_bytes=sum(map(len,raw.values()))))
        if v!=V:continue
        for offset,width,family,sem,load,call in FIELDS:
            assert call in calls and load in ins
            fields.append(dict(base_candidate='0xAD4F1C',offset=hex(offset),width=width,family=family,encoding=sem,load_site=hex(load),load_instruction=ins[load][1],call_site=hex(call),target=hex(calls[call][0])))
        for i in range(7):
            target=struct.unpack('<I',mem.read(0x2e770c+4*i,4))[0];assert target in ins
            dispatch.append(dict(selector=i,table_entry=hex(0x2e770c+4*i),target=hex(target),notes={0:'not accepted by bounds check',1:'89; count from 0x19C02A; 16-byte pointer advance',2:'8B and 89; forces selector 6; 20-byte pointer advance',3:'not identified separately; default/tail',4:'89/83/B8/B7; 20-byte advance',5:'89; alternate RX setup',6:'8B/89; 20-byte pointer advance'}[i]))
        for i in range(3):
            k=0x187b3c+i*4; x=struct.unpack('<I',mem.read(k,4))[0];constants.append(dict(address=hex(k),type='u32',value=x,source='AC branch lookup used at 0x106D2–0x106E0'))
        constants.append(dict(address='0x7EB62/66',type='binary32 immediate',value=struct.unpack('<f',struct.pack('<I',0x46ea6000))[0],source='aperture multiplier'))
        for h in [50,60]:
            for n in [6,20,60,200,1000,2000,10000,100000]:
                timing.append(dict(line_hz=h,nplc_milli=n,nplc=n/1000,ordinary_count=nplc_count(n,h),nominal_aperture_s=n/1000/h,word_89=hex(0x89000000|nplc_count(n,h))))
        keys=sorted(ins)
        targets={0x1024c,0xf710,0xf7a4,0xf83e,0xf8d8,0xf04a,0xf25c,0xf2d2,0xf318,0xf38e,0xf0cc,0xf1aa}
        for k,(t,kind) in sorted(calls.items()):
            if t not in targets:continue
            i=bisect.bisect_left(keys,k);ctx=keys[max(i-8,0):i+1];contexts.append(dict(site=hex(k),target=hex(t),resolution=kind,preceding_instructions=' | '.join(f'{x:x}: {ins[x][1]}' for x in ctx)))
        # Compact selected exact instruction evidence, no complete manufacturer listing.
        for subject,(lo,hi) in FOCUS.items():
            for k in keys[bisect.bisect_left(keys,lo):bisect.bisect_left(keys,hi)]:
                if k in calls or k in pairs or (subject=='query_helpers' and ('CC =' in ins[k][1] or 'BITSET' in ins[k][1])):
                    selected.append(dict(subject=subject,address=hex(k),instruction=ins[k][1],bytes=raw[k].hex()))
    assert fields and timing and queries
    for name,rows in [('query_signatures.csv',queries),('configuration_fields.csv',fields),('configuration_dispatch.csv',dispatch),('timing_counts.csv',timing),('timing_constants.csv',constants),('call_contexts.csv',contexts),('selected_instructions.csv',selected)]:write_csv(a.output/name,rows)
    summary=dict(inputs=summaries,query_patterns=len(queries),configuration_fields=len(fields),dispatch_slots=len(dispatch),timing_rows=len(timing),call_contexts=len(contexts),selected_instruction_records=len(selected),limitations='Static local analysis; no physical sample rate, full wire framing, exact ADC identity, or hardware verification.')
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
