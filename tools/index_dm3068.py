"""Index DM3068 case CSV exports, preserving source row, target and section.
Input: root of previous local_archive/csv. Output: directory of derived CSVs.
Offline only. The output is evidence, never an executable calibration plan.
"""
import csv, re, sys, collections
from pathlib import Path
src,out=map(Path,sys.argv[1:3]); out.mkdir(parents=True,exist_ok=True)
files=[('5520','DM3068校准校验_EN','02.csv'),('5560','DM3068校准校验5560_EN','05.csv')]
steps=[]; sections=[]; command_counts=collections.Counter(); flag_rows=[]
for source,folder,name in files:
    label=''; section_row=0; seq=[]; source_row=''; n=0
    def flush():
        if section_row: sections.append([source,section_row,label,n,','.join(str(s) for s in seq),int(1000 in seq),int(('校验' in label or label.endswith('VER')) and bool(seq))])
    with (src/folder/name).open(encoding='utf-8-sig',newline='') as f:
        for i,r in enumerate(csv.reader(f),1):
            if i==1:continue
            if r[1].strip():
                flush(); label=r[1]; section_row=i; seq=[]; n=0; source_row=''
            target=r[2].strip(); cmd=r[3].strip(); n+=bool(cmd)
            if not cmd:continue
            command_counts[(source,target,cmd)]+=1
            if target=='FLUKE' and cmd.startswith('OUT '):source_row=f'{i}: {cmd}'
            m=re.fullmatch(r'VAL_CMD_SEND\s+(\d+);(\d+)',cmd)
            if target=='SYSTEM' and m:
                step,delay=map(int,m.groups());seq.append(step)
                steps.append([source,i,section_row,label,step,delay,source_row,int(step==1000)])
                if '校验' in label or label.endswith('VER'):flag_rows.append([source,i,label,step,delay])
    flush()
def write(name,head,rows):
    with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(head);w.writerows(rows)
write('dm3068_steps.csv',['calibrator','excel_row','section_row','section_label_original','step','delay_ms','last_fluke_out_context_not_proof_of_applied_signal','save_step'],steps)
write('dm3068_sections.csv',['calibrator','section_row','section_label_original','command_rows','step_sequence','contains_save','verification_label_with_step'],sections)
write('dm3068_commands.csv',['calibrator','target','command','occurrences'],[(*k,v) for k,v in sorted(command_counts.items())])
write('verification_write_flags.csv',['calibrator','excel_row','section_label_original','step','delay_ms'],flag_rows)
for cal,_,_ in files:
    ss=[x for x in steps if x[0]==cal];print(cal,len(ss),len({x[4] for x in ss}),sum(x[7] for x in ss))
