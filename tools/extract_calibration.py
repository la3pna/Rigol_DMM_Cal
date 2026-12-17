"""Offline decoder for locally obtained SnipeCalVER files. No instrument I/O."""
import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path
from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
from cryptography.hazmat.primitives.ciphers import Cipher, modes
from cryptography.hazmat.primitives import padding

KEY = b'COYOTE85'
OLE = bytes.fromhex('D0CF11E0A1B11AE1')

def decode(data):
    # A single 8-byte TripleDES key implements DES (EDE with equal keys).
    d = Cipher(TripleDES(KEY), modes.CBC(KEY)).decryptor()
    padded = d.update(data) + d.finalize()
    p = padding.PKCS7(64).unpadder()
    plain = p.update(padded) + p.finalize()
    if not plain.startswith(OLE):
        raise ValueError('Decoded file lacks OLE workbook signature')
    return plain

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--output', type=Path, default=Path('decoded'))
    p.add_argument('--csv', action='store_true')
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    manifest = []
    files = sorted(f for f in a.source.rglob('*') if f.is_file() and (f.suffix.lower() in ('.cas','.vpf') or f.name == 'DM3068_Standard_Point.xls'))
    if not files:
        p.error('No source files found')
    for f in files:
        original = f.read_bytes()
        plain = original if f.suffix.lower()=='.xls' else decode(original)
        dest = a.output / (f.stem + '.xls')
        if dest.exists() and dest.read_bytes()!=plain:
            raise FileExistsError(f'Conflicting output: {dest}')
        dest.write_bytes(plain)
        entry = dict(source=str(f.relative_to(a.source)), output=dest.name, source_sha256=hashlib.sha256(original).hexdigest(), decoded_sha256=hashlib.sha256(plain).hexdigest(), decoded_bytes=len(plain))
        if a.csv:
            import xlrd
            book = xlrd.open_workbook(str(dest))
            entry['sheets'] = []
            for i,s in enumerate(book.sheets()):
                target = a.output / 'csv' / dest.stem / f'{i:02d}.csv'
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('w',encoding='utf-8-sig',newline='') as h:
                    csv.writer(h).writerows(s.row_values(r) for r in range(s.nrows))
                entry['sheets'].append(dict(name=s.name,rows=s.nrows,columns=s.ncols,csv=str(target.relative_to(a.output))))
        manifest.append(entry)
    (a.output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Processed {len(manifest)} files')
if __name__=='__main__':
    main()
