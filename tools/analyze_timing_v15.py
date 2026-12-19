#!/usr/bin/env python3
"""Offline V15 timing, DMA and filter selection evidence; not CPU emulation."""
import argparse, hashlib, json, struct
from pathlib import Path
from extract_scpi_tree import decode
from analyze_subsystems_v12 import listing, write_csv
V='01.01.00.01.11.00.00'
RANGES={'candidate_selection':(0x126aa,0x12856),'comparison_helper':(0xffa0fe48,0xffa0fea8),'filter_index_consumer':(0x119f6,0x11b30),'dma_descriptor_builder':(0xffa0dff0,0xffa0e0e8),'dma_setup':(0xffa0e4dc,0xffa0e61c),'sport_setup':(0x10a80,0x10c60),'dma_callers':(0x10640,0x10860),'tag_5':(0xffa08fe6,0xffa091a0),'tag_27':(0xffa09e70,0xffa09ed0),'line_frequency_auto':(0xffa0a026,0xffa0a098),'line_frequency_parser':(0x98726,0x98820),'nplc_parser':(0xa49b2,0xa4bcc),'nplc_config':(0x7ec24,0x7ee00)}
def signed48(low,high):
    x=((high&0xffffff)<<24)|(low&0xffffff)
    return x-(1<<48) if x&(1<<47) else x

def select_model(means,target=2.0001,minimum=2.,best=255,alternate=255):
    # Observed sequential compare/update against SAME minimum, not intended algorithm.
    for i,m in enumerate(means):
        e=abs(m-target)
        if e<minimum: minimum,best=e,i
        if e<minimum and m<target: alternate=i
    return alternate if alternate!=255 and target<means[alternate] else best

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--firmware',type=Path,required=True);p.add_argument('--listing',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    data=a.firmware.read_bytes();assert data[28:48].decode()==V
    m,_=decode(a.firmware);ins,raw=listing(a.listing);assert all(m.read(k,len(v))==v for k,v in raw.items())
    focus=[dict(subject=s,address=hex(k),machine_bytes=raw[k].hex(),instruction=ins[k][1]) for s,(lo,hi) in RANGES.items() for k in sorted(x for x in ins if lo<=x<hi)]
    const=[]
    for name,addr,fmt in [('target',0x2e8840,'d'),('minimum_initial',0x187d54,'d'),('best_index_initial',0x187d5c,'B'),('alternate_minimum_initial',0x187d60,'d'),('alternate_index_initial',0x187d68,'B'),('sign48_mask',0x2e5b98,'Q'),('sign48_extend',0x2e5ba0,'Q')]:
        b=m.read(addr,struct.calcsize('<'+fmt));const.append(dict(name=name,address=hex(addr),bytes=b.hex(),value=struct.unpack('<'+fmt,b)[0]))
    assert const[0]['value']==2.0001 and const[1]['value']==2.0 and const[2]['value']==255
    assert const[-2]['value']==1<<47 and const[-1]['value']==0xffff000000000000
    assert [signed48(0,0),signed48(0xffffff,0x7fffff),signed48(0,0x800000),signed48(0xffffff,0xffffff)]==[0,2**47-1,-2**47,-1]
    assert select_model([2.01,2.0002,1.9])==1
    nplc=[dict(nplc_thousandths=n,nominal_nplc=n/1000,parser_parameter=c,nominal_ms_50Hz=n/50,nominal_ms_60Hz=n/60,derived_count_50Hz=600*n//1000,derived_count_60Hz=500*n//1000) for n,c in zip([6,20,60,200,1000,2000,10000,100000],[600,300,150,70,30,20,10,3])]
    desc=[dict(index=i,descriptor=hex(0xff905504+16*i),next_descriptor=hex(0xff905504+16*((i+1)%240)),data_address=hex(0xff804110+20*i),config='0x758b',x_count=5,x_modify=4) for i in range(240)]
    for name,rows in [('focused_instructions.csv',focus),('constants.csv',const),('nplc_timing_model.csv',nplc),('dma_descriptor_model.csv',desc)]:write_csv(a.output/name,rows)
    meta=dict(version=V,firmware_sha256=hashlib.sha256(data).hexdigest(),listing_sha256=hashlib.sha256(a.listing.read_bytes()).hexdigest(),verified_listing_byte_records=len(raw),focused_records=len(focus),descriptor_model_records=len(desc),nplc_settings=len(nplc),scope='Static evidence and derived models; actual ADC sample rate and hardware operation unverified.')
    (a.output/'summary.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta,indent=2))
if __name__=='__main__':main()
