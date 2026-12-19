#!/usr/bin/env python3
"""Publish the reviewed documentation snapshot using your local Git credentials.
Default only prepares a commit in a fresh clone; --push pushes without force.
No deletion of remote files; no credentials read or saved by this script.
"""
import argparse, shutil, subprocess
from pathlib import Path
SOURCE=Path(__file__).resolve().parent
REMOTE='https://github.com/la3pna/Rigol_DMM_Cal.git'
EXCLUDE={'full_il.txt','__pycache__','.git','.gitignore'}
def git(*args,cwd=None):
    return subprocess.check_output(['git',*map(str,args)],cwd=cwd,text=True).strip()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--destination',type=Path,default=SOURCE.parent/'Rigol_DMM_Cal_publish');p.add_argument('--push',action='store_true');p.add_argument('--remote',default=REMOTE);a=p.parse_args();dest=a.destination.resolve()
    if dest.exists():p.error('destination must not exist; use a fresh clone to preserve remote work')
    git('clone','--branch','main','--single-branch',a.remote,dest)
    paths=[]
    for f in sorted(SOURCE.rglob('*')):
        if not f.is_file():continue
        rel=f.relative_to(SOURCE)
        if any(x in EXCLUDE for x in rel.parts) or f.suffix.lower() in {'.pyc','.ldr','.bin','.elf','.dll','.exe','.xlsx','.xls','.zip','.xz'}:continue
        target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,target);paths.append(rel.as_posix())
    git('add','-f','--',*paths,cwd=dest)
    print(git('diff','--cached','--stat',cwd=dest))
    if git('diff','--cached','--name-only',cwd=dest):
        git('commit','-m','Publish cumulative DM3068 firmware research V15',cwd=dest)
    head=git('rev-parse','HEAD',cwd=dest);print('Local HEAD:',head)
    if a.push:
        git('push','origin','HEAD:main',cwd=dest)
        remote=git('ls-remote','origin','refs/heads/main',cwd=dest).split()[0]
        if remote!=head:raise RuntimeError('Remote head differs after push; inspect remote history')
        print('Verified remote HEAD:',remote)
    else: print('Review commit, then run: git -C "'+str(dest)+'" push origin HEAD:main')
if __name__=='__main__':main()
