#!/usr/bin/env python3
"""Build an offline command inventory from the extracted SCPI trees.
Risk categories are conservative triage, not verified command semantics.
"""
import argparse,csv,json,collections
from pathlib import Path

def classify(path):
    p=path.upper().lstrip(':'); root=p.split(':')[0]; query=p.endswith('?')
    if root=='CALIbration'.upper() or p.startswith('SYSTEM:CALIBRATION:'):
        return 'calibration_restricted'
    if root=='BOARDTEST' or p=='*TST?': return 'test_potential_side_effects'
    if p.startswith(('SYSTEM:PRODUCE:', 'SYSTEM:SECURITY:', 'SYSTEM:LOCK:','IDNSET')): return 'service_configuration_restricted'
    if root in ('SAVE','CALL','*RST') or p.startswith(('SYSTEM:CONFIGURE:','SYSTEM:PRESET')):return 'state_or_persistence'
    if p in ('*IDN?','CMDSET?','SYSTEM:VERSION?'):return 'identity_query_candidate'
    return 'other_query_unverified' if query else 'other_action_unverified'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('tree_dir',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    sets={}; summary={}; rows=[]
    for f in sorted(a.tree_dir.glob('*/scpi_tree.csv')):
        v=f.parent.name; source=list(csv.DictReader(f.open(encoding='utf-8-sig'))); paths=collections.defaultdict(list)
        for r in source:
            if r['terminal']=='True':paths[r['long_path'].upper()].append(r)
        sets[v]=set(paths); counts=collections.Counter()
        for path,entries in sorted(paths.items()):
            risk=classify(path);counts[risk]+=1
            rows.append(dict(version=v,long_path=entries[0]['long_path'],short_path=entries[0]['short_path'],tree_bases=';'.join(sorted({r['table_base'] for r in entries})),candidate_handlers=';'.join(sorted({r['candidate_handler'] for r in entries})),query_notation=path.endswith('?'),classification=risk,hardware_verified=False,arguments='not established',response='not established'))
        summary[v]=dict(tree_records=len(source),terminal_records=sum(len(x) for x in paths.values()),unique_paths=len(paths),classifications=dict(counts))
    old,new='01.01.00.01.10.00.00','01.01.00.01.11.00.00'; summary['ordinary_DM3068_diff']=dict(added=sorted(sets[new]-sets[old]),removed=sorted(sets[old]-sets[new]))
    with (a.output/'scpi_inventory.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (a.output/'scpi_inventory_summary.json').write_text(json.dumps(summary,indent=2)+'\n'); print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
