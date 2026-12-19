#!/usr/bin/env python3
"""Publish the exact documentation archive from a machine with GitHub access.
No force-push, no firmware upload, no stored credentials. Dry run unless --push.
"""
import argparse, hashlib, shutil, subprocess, tempfile, zipfile
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('--repo',default='https://github.com/la3pna/Rigol_DMM_Cal.git');p.add_argument('--push',action='store_true');a=p.parse_args()
    src=a.archive.resolve();assert src.name=='Rigol_DM3068_documentation_v15.zip', 'Expected V15 documentation ZIP'
    with zipfile.ZipFile(src) as z:
        assert z.testzip() is None
        assert not any(n.lower().endswith(('.ldr','.elf','.exe','.dll','.bin','.cas','.vpf','.xls','.xlsx')) for n in z.namelist()), 'Unexpected vendor binary in archive'
    digest=hashlib.sha256(src.read_bytes()).hexdigest()
    print(f'{src.name}: {src.stat().st_size} bytes SHA256 {digest}')
    if not a.push:
        print('Dry run: add --push to clone, commit and push this documentation ZIP.');return
    with tempfile.TemporaryDirectory(prefix='rigol-docs-') as temp:
        repo=Path(temp)/'repo'
        subprocess.run(['git','clone','--branch','main',a.repo,str(repo)],check=True)
        def git(*args):return subprocess.run(['git','-C',str(repo),*args],check=True)
        dest=repo/'archives'/src.name;dest.parent.mkdir(exist_ok=True)
        if dest.exists() and dest.read_bytes()!=src.read_bytes():raise SystemExit('Archive already exists with different contents; refusing overwrite.')
        shutil.copy2(src,dest);dest.with_suffix('.zip.sha256').write_text(f'{digest}  {src.name}\n')
        git('add','--',str(dest.relative_to(repo)),str(dest.with_suffix('.zip.sha256').relative_to(repo)))
        if subprocess.run(['git','-C',str(repo),'diff','--cached','--quiet']).returncode==0:
            print('Archive already present.');return
        git('commit','-m','Publish complete V15 documentation archive');git('push','origin','main');git('rev-parse','HEAD')
if __name__=='__main__':main()
