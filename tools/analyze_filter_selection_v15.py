#!/usr/bin/env python3
"""Static extraction and offline models for AC calibration and power smoothing."""
import argparse, cmath, hashlib, json, math, struct
from pathlib import Path
from analyze_subsystems_v12 import listing, calls_and_pairs, write_csv
from extract_scpi_tree import decode
from analyze_acquisition_v14 import SMOOTH, BANKS

TARGET=2.0001
RANGES={'selection':(0x124c4,0x12856),'polynomial':(0x3a04,0x3ae8),'ac_correction':(0x5044,0x5158),'compare':(0xffa0fe48,0xffa0feaa),'abs':(0xf55d8,0xf5610),'defaults_a':(0x3edc,0x3eea),'defaults_b':(0x431a,0x4328),'index_setter':(0x9fd7c,0x9fe12),'filter_loader':(0x1198c,0x11c58),'speed_query':(0x9e548,0x9e670),'cycle_counter':(0x116e4,0x11824),'dma_header':(0xffa08c78,0xffa08e64),'dma_tag5':(0xffa08fe6,0xffa091aa)}

def select_index(values, old=13, best_error=2., best_index=255, above_index=255, intended_policy=False):
    """Model finite nonnegative readings, initially loaded global state by default.
    Indices retained in RAM across this function unless reset elsewhere.
    Equal errors do not replace the previous record. The default models the
    sequential strict comparisons (no second update after a new minimum).
    intended_policy=True models an alternative, not verified policy.
    """
    if len(values)!=25 or any(not math.isfinite(x) or x<0 for x in values):
        raise ValueError('25 finite nonnegative corrected readings required')
    for i,x in enumerate(values):
        error=abs(x-TARGET)
        if error<best_error:
            best_error,best_index=error,i
            if intended_policy and x>TARGET: above_index=i
    selected=above_index if above_index!=255 and values[above_index]>TARGET else (best_index if best_index!=255 else old)
    return selected,best_error,best_index,above_index

def power_metrics(k,a,n=5):
    def gain(f):
        z=cmath.exp(-2j*math.pi*f)
        return abs((k*(1+z)/(1-a*z))**n)
    lo,hi=0.,.5
    for _ in range(70):
        mid=(lo+hi)/2
        if gain(mid)>gain(0)/math.sqrt(2):lo=mid
        else:hi=mid
    cut=(lo+hi)/2
    # step in power-domain input, initial filter states all zero
    prev_in=[0.]*n; prev_out=[0.]*n; milestones={.5:None,.9:None,.99:None,.999:None}
    for i in range(100000):
        x=1.
        for j in range(n):
            y=k*(x+prev_in[j])+a*prev_out[j];prev_in[j],prev_out[j]=x,y;x=y
        for threshold in milestones:
            if milestones[threshold] is None and x>=threshold:milestones[threshold]=i+1
        if all(v is not None for v in milestones.values()):break
    return dict(cutoff_f_over_fs=cut,dc_gain=gain(0),**{f'samples_to_{str(t).replace(".","p")}':v for t,v in milestones.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--firmware',type=Path,required=True);p.add_argument('--listing',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    assert a.firmware.read_bytes()[28:48]==b'01.01.00.01.11.00.00'
    m,_=decode(a.firmware);ins,raw=listing(a.listing);assert all(m.read(k,len(v))==v for k,v in raw.items())
    rows=[dict(subject=s,address=hex(k),machine_bytes=raw[k].hex(),instruction=ins[k][1]) for s,(lo,hi) in RANGES.items() for k in sorted(ins) if lo<=k<hi];write_csv(a.output/'focused_instructions.csv',rows)
    const=[]
    for name,addr in [('best_error_initial',0x187d54),('above_error_initial',0x187d60),('zero',0x2e87f8),('average_divisor',0x2e8830),('comparison_target',0x2e8840)]:
        b=m.read(addr,8);const.append(dict(name=name,address=hex(addr),raw=b.hex(),value=struct.unpack('<d',b)[0]))
    for name,addr in [('best_index_initial',0x187d5c),('above_index_initial',0x187d68)]:
        b=m.read(addr,1);const.append(dict(name=name,address=hex(addr),raw=b.hex(),value=b[0]))
    write_csv(a.output/'selection_constants.csv',const)
    assert [x['value'] for x in const]==[2.,2.,0.,2000.,TARGET,255,255]
    # Compare the first out-of-bank element with the next contiguous array.
    aliases=[]
    for j,base in enumerate(BANKS['calibration_search'][1]):
        addr=base+25*8;b=m.read(addr,8);aliases.append(dict(coefficient='cbagfd'[j],base=hex(base),index_25_address=hex(addr),value=struct.unpack('<d',b)[0],next_array=(hex(BANKS['calibration_search'][1][j+1]) if j<5 else 'capture_buffer_start')))
    write_csv(a.output/'index_25_aliases.csv',aliases)
    metrics=[]
    for i in range(3):
        k=struct.unpack('<d',m.read(0x187d9c+8*i,8))[0];alpha=struct.unpack('<d',m.read(0x187db4+8*i,8))[0]
        metrics.append(dict(index=i,k=k,alpha=alpha,**power_metrics(k,alpha)))
    write_csv(a.output/'power_filter_metrics.csv',metrics)
    # Synthetic examples, not meter observations.
    examples=[]
    for name,prefix in [('above_then_closer_below',[2.01,2.0000]),('below_then_worse_above',[2.0000,2.01]),('no_candidate',[5.0]),('exact_target',[TARGET])]:
        values=prefix+[5.]*(25-len(prefix));result=select_index(values);intended=select_index(values,intended_policy=True);examples.append(dict(case=name,prefix=json.dumps(prefix),selected_sequential_strict=result[0],selected_intended=intended[0],best_error=result[1],best_index=result[2],above_index_sequential=result[3],above_index_intended=intended[3]))
    assert [x['selected_sequential_strict'] for x in examples]==[1,0,13,0]
    assert [x['selected_intended'] for x in examples]==[0,0,13,0]
    write_csv(a.output/'selection_examples.csv',examples)
    _,pairs=calls_and_pairs(ins);refs=[dict(site=hex(k),register=r,address=hex(v),next_instruction=ins.get(end,(0,''))[1]) for k,(r,v,end) in pairs.items() if v in (0xff905384,0x187d54,0x187d5c,0x187d60,0x187d68,0xff9052d4,0x19bb8c,0x19bc54)]
    write_csv(a.output/'selection_references.csv',refs)
    result=dict(firmware_sha256=hashlib.sha256(a.firmware.read_bytes()).hexdigest(),listing_sha256=hashlib.sha256(a.listing.read_bytes()).hexdigest(),verified_listing_records=len(raw),focused_records=len(rows),reference_count=len(refs),scope='Static model, no device execution; compare semantics restricted to ordinary finite positive operands; physical sample rate unknown.')
    (a.output/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
