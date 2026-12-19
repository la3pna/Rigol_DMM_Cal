#!/usr/bin/env python3
"""Extract DM3068 AC filter banks and normalized responses (offline only)."""
import argparse, cmath, csv, hashlib, json, math, struct
from pathlib import Path
from analyze_subsystems_v12 import listing, calls_and_pairs, write_csv
from extract_scpi_tree import decode
V='01.01.00.01.11.00.00'
# Order is the actual dataflow through the two first-order sections.
BANKS={'normal':(3,[0x187dcc,0x187de4,0x187dfc,0x187e14,0x187e2c,0x187e44]),'calibration_search':(25,[0x187e5c,0x187f24,0x187fec,0x1880b4,0x18817c,0x188244])}
NAMES=('c','b','a','g','f','d')
SMOOTH=[('power_k',0x187d9c),('power_alpha',0x187db4),('post_k',0x187d6c),('post_alpha',0x187d84)]
RANGES={'filter_loader':(0x1198c,0x11c58),'filter_setter':(0x1242c,0x124c4),'filter_bank_search':(0x124c4,0x12856),'filter_capture_and_power':(0x12856,0x12eb8),'ring_reset':(0x108f4,0x10978),'ring_consumer':(0x8052c,0x80610),'capture_dispatch':(0x9fc4c,0x9fc7e),'filter_parameter_parser':(0xa19b0,0xa1a1e),'ring_producer':(0xffa08c78,0xffa09b10),'dma_setup':(0xffa0e560,0xffa0e61c)}
def response(coeff,f):
    c,b,a,g,e,d=coeff; z=cmath.exp(-2j*math.pi*f)
    return (c+b*z)*(g+e*z)/((1-a*z)*(1-d*z))
def simulate(coeff, samples):
    c,b,a,g,f,d=coeff; u=w=0.; out=[]
    for x in samples:
        new_u=x+a*u; v=c*new_u+b*u
        new_w=v+d*w; y=g*new_w+f*w
        u,w=new_u,new_w; out.append(y)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--firmware',type=Path,required=True);p.add_argument('--compare',type=Path,nargs='*',default=[]);p.add_argument('--listing',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    m,_=decode(a.firmware);assert a.firmware.read_bytes()[28:48].decode()==V
    ins,raw=listing(a.listing);assert all(m.read(k,len(v))==v for k,v in raw.items())
    calls,pairs=calls_and_pairs(ins);coeffs=[];tables=[];resp=[];stats=[]
    for bank,(n,bases) in BANKS.items():
        for label,addr in zip(NAMES,bases):tables.append((bank,label,addr,n))
        for j in range(n):
            cs=[struct.unpack('<d',m.read(k+8*j,8))[0] for k in bases];assert all(math.isfinite(c) for c in cs)
            coeffs.append(dict(bank=bank,index=j,**dict(zip(NAMES,cs))))
            assert abs(cs[2])<1 and abs(cs[5])<1
            # Cross-check reconstructed recurrence against analytic DC gain.
            impulse=simulate(cs,[1.]+[0.]*16383);h0=response(cs,0).real
            assert abs(sum(impulse)-h0)<1e-9
            fs=[0.0]+[10**(-5+i*(math.log10(.5)+5)/400) for i in range(401)]
            for f in fs:
                h=response(cs,f);resp.append(dict(bank=bank,index=j,f_over_fs=f,magnitude=abs(h),db=20*math.log10(abs(h)),phase_deg=math.degrees(cmath.phase(h))))
            stats.append(dict(bank=bank,index=j,dc_gain=h0,nyquist_gain=abs(response(cs,.5)),nyquist_db=20*math.log10(abs(response(cs,.5))),pole_a=cs[2],pole_d=cs[5]))
    smooth=[]
    for name,base in SMOOTH:
        tables.append(('smoothing',name,base,3))
        for j in range(3):smooth.append(dict(name=name,index=j,address=hex(base+j*8),value=struct.unpack('<d',m.read(base+j*8,8))[0]))
    matches=[]
    for fw in [a.firmware]+a.compare:
        mm,_=decode(fw);version=fw.read_bytes()[28:48].decode()
        for bank,label,addr,n in tables:
            b=m.read(addr,n*8);hits=list(mm.find(b));matches.append(dict(version=version,bank=bank,coefficient=label,reference_address=hex(addr),bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),match_count=len(hits),matching_addresses=';'.join(map(hex,hits))))
    focused=[]
    for subject,(lo,hi) in RANGES.items():
        for k in sorted(x for x in ins if lo<=x<hi):focused.append(dict(subject=subject,address=hex(k),machine_bytes=raw[k].hex(),instruction=ins[k][1]))
    refs=[]
    for k,(reg,val,end) in pairs.items():
        if 0x187c20<=val<0x18830c or val in (0xa97ae0,0xa97ae4,0x9fffff,0xffc00ce4,0xff904ca4,0xff904ca8):refs.append(dict(site=hex(k),register=reg,address=hex(val),next_instruction=ins.get(end,(0,''))[1]))
    for fname,rows in [('filter_coefficients.csv',coeffs),('smoothing_coefficients.csv',smooth),('normalized_response.csv',resp),('response_summary.csv',stats),('cross_version_tables.csv',matches),('focused_instructions.csv',focused),('address_references.csv',refs)]:write_csv(a.output/fname,rows)
    meta=dict(version=V,firmware_sha256=hashlib.sha256(a.firmware.read_bytes()).hexdigest(),listing_sha256=hashlib.sha256(a.listing.read_bytes()).hexdigest(),verified_listing_byte_records=len(raw),focused_records=len(focused),coefficient_sets=len(coeffs),response_rows=len(resp),cross_version_table_rows=len(matches),address_references=len(refs),scope='Static extraction; recurrence model, not CPU emulation. Sample rate not established.')
    (a.output/'summary.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(meta,indent=2))
if __name__=='__main__':main()
