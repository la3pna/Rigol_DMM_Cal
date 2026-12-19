#!/usr/bin/env python3
"""Offline flash page inventory and immediate references to update/OS strings.
No instrument I/O, no inference of physical sector size or update safety.
"""
import argparse, collections, hashlib, re, struct
from pathlib import Path
from extract_scpi_tree import decode,csv_write
from inventory_firmware_v10 import code_candidate,hx

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('files',nargs='+',type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    pages=[];meta=[];refs=[];strings=[]
    for f in a.files:
        raw=f.read_bytes();assert len(raw)==0x200031;v=raw[28:48].decode();m,_=decode(f)
        for off in range(0,0x200000,0x10000):
            b=raw[49+off:49+off+0x10000];nonff=[i for i,x in enumerate(b) if x!=255]
            pages.append(dict(version=v,image_offset=hx(off),file_offset=hx(off+49),mapped_address_candidate=hx(0x20000000+off),non_ff_bytes=len(nonff),first_non_ff=hx(off+nonff[0]) if nonff else '',last_non_ff=hx(off+nonff[-1]) if nonff else '',sha256=hashlib.sha256(b).hexdigest()))
        b=raw[49+0x1e0000:49+0x1f0000]
        for off,n,label in [(0,16,'model_or_raw_id'),(0x10,16,'serial_like_template'),(0x20,21,'firmware_version'),(0x35,16,'unknown_string_1'),(0x45,16,'unknown_string_2'),(0x55,32,'date_and_calibration_like_metadata'),(0x75,10,'calibration_marker'),(0x7f,10,'vendor_marker'),(0x89,16,'unknown_binary_metadata'),(0x99,32,'vendor_name_candidate')]:
            d=b[off:off+n];s=d.split(b'\0',1)[0];value=s.decode('ascii') if s and all(32<=x<127 for x in s) and label!='unknown_binary_metadata' else ''
            # Deliberately omit individual serial-like template value from derived report.
            meta.append(dict(version=v,offset_in_page=hx(off),width_candidate=n,label=label,text=value if label!='serial_like_template' else '[serial-like text omitted]',raw_hex=d.hex() if label!='serial_like_template' else '',status='image observation; physical contents and semantic meaning unverified'))
        needles=[b'RIGOL:DM3:SYSTEM UPDATE FILE\0',b'RIGOL:DM3:FPGA UPDATE FILE\0',b'Update fail!\0',b'kADI_TOOLS_IOEThreadType\0',b'klwip_sysboot_threadtype\0',b'MDNS_RECV_THREAD\0',b'MDNS_MSMAIN_THREAD\0',b'MDNS_UDP_THREAD\0',b'Idle Thread\0']
        locations=collections.defaultdict(set)
        for n in needles:
            for addr in m.find(n):locations[addr].add(n[:-1].decode());strings.append(dict(version=v,address=hx(addr),text=n[:-1].decode()))
        for start,buf in m.regions:
            if not code_candidate(start):continue
            for i in range((-start)%2,len(buf)-7,2):
                w,lo,h,hi=struct.unpack_from('<4H',buf,i)
                if w&0xfff0!=0xe100 or h!=w+0x40:continue
                val=lo|(hi<<16)
                if val in locations:
                    refs.append(dict(version=v,site=hx(start+i),value=hx(val),text=';'.join(sorted(locations[val])),qualification='paired immediate candidate; no reachability proof'))
    for name,rows in [('flash_pages',pages),('metadata_fields',meta),('subsystem_strings',strings),('subsystem_string_references',refs)]:csv_write(a.output/(name+'.csv'),rows)
if __name__=='__main__':main()
