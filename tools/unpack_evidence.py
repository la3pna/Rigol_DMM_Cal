#!/usr/bin/env python3
"""Restore exact CSV/JSON/figure bytes from repository evidence archives."""
import argparse, hashlib, io, json, zipfile
from pathlib import Path

def digest(b): return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);p.add_argument('--verify-only',action='store_true');a=p.parse_args();root=a.root.resolve()
    meta=json.loads((root/'evidence/packed/index.json').read_text())
    for g in meta['archives']:
        data=b''.join((root/x['path']).read_bytes() for x in g['parts'])
        assert digest(data)==g['sha256'],g['name']
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            assert set(z.namelist())=={x['path'] for x in g['members']}
            for f in g['members']:
                b=z.read(f['path']);assert digest(b)==f['sha256'],f['path']
                dest=(root/f['path']).resolve();assert dest.is_relative_to(root/'evidence')
                if dest.exists() and dest.read_bytes()!=b:raise RuntimeError(f'Refusing to overwrite changed file: {dest}')
                if not a.verify_only:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
    print(f"Verified {sum(len(g['members']) for g in meta['archives'])} packed evidence files in {len(meta['archives'])} archives.")
if __name__=='__main__':main()
