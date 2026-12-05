#!/usr/bin/env python3
"""Back up and repair only invalid preset text; keep every sound byte unchanged."""
import argparse,copy,csv,json,os,shutil
from datetime import datetime
from pathlib import Path
from preset_text import sanitize_preset,clean_text
from convert_batch import digest
from vanix_importer import DEFAULT_VANIX
from library_paths import organized_folder

def write_json(path,doc):
    temp=path.with_name(path.name+'.text-repair-tmp')
    with temp.open('x',encoding='utf-8') as out:json.dump(doc,out,ensure_ascii=False,indent=2);out.write('\n')
    os.replace(temp,path)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--apply',action='store_true');args=ap.parse_args()
    project=Path(__file__).parent
    organized=organized_folder()
    roots={'active':DEFAULT_VANIX/'Presets','converted':project/'converted/Presets',
           'converted-v2':project/'converted-v2/Presets','converted-extra':project/'converted-extra/Presets','organized':organized}
    plans=[]
    for label,root in roots.items():
        for path in root.rglob('*.vanixpreset'):
            data=path.read_bytes();doc=json.loads(data);old=copy.deepcopy(doc);changes=sanitize_preset(doc)
            if not changes:continue
            assert old['sound']==doc['sound'] and old['id']==doc['id']
            plans.append((label,root,path,data,doc,changes))
    summary={'affected_files':len(plans),'by_location':{label:sum(p[0]==label for p in plans) for label in roots}}
    if args.apply and plans:
        backup=project/'text-repair-backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f');backup.mkdir(parents=True)
        records=[];active_changes={};output_changes={}
        for label,root,path,data,doc,changes in plans:
            target=backup/label/path.relative_to(root);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        # Snapshot all affected files before writing the first repair.
        for label,root,path,data,doc,changes in plans:
            if path.read_bytes()!=data:raise ValueError('file changed concurrently: '+str(path))
        for label,root,path,data,doc,changes in plans:
            write_json(path,doc)
            records.append({'path':str(path),'id':doc['id'],'changes':changes,'before_sha256':digest(data),
                            'after_sha256':digest(path.read_bytes()),'sound_unchanged':True})
            if label=='active':active_changes[str(path)]=(digest(path.read_bytes()),doc['metadata'])
            if label=='organized':output_changes[str(path.relative_to(organized))]=digest(path.read_bytes())
        # Preserve the old catalog, then update its references to repaired files.
        catalogue=organized/'catalogue.jsonl'
        if catalogue.exists():
            shutil.copy2(catalogue,backup/'catalogue.jsonl')
            temp=catalogue.with_name('catalogue.jsonl.text-repair-tmp')
            with catalogue.open(encoding='utf-8') as inp,temp.open('x',encoding='utf-8') as out:
                for line in inp:
                    row=json.loads(line)
                    if row['output'] in output_changes:
                        row['output_sha256']=output_changes[row['output']]
                        row['name']=json.loads((organized/row['output']).read_text(encoding='utf-8'))['metadata']['name']
                    for source in row['sources']:
                        if source['path'] in active_changes:
                            h,metadata=active_changes[source['path']]
                            source['metadata_before_text_repair']=source['metadata']
                            source['file_sha256_before_text_repair']=source['file_sha256']
                            source['metadata']=metadata;source['file_sha256']=h
                    out.write(json.dumps(row,ensure_ascii=False)+'\n')
            os.replace(temp,catalogue)
            csv_path=organized/'catalogue.csv';shutil.copy2(csv_path,backup/'catalogue.csv')
            csv_temp=csv_path.with_name('catalogue.csv.text-repair-tmp')
            with catalogue.open(encoding='utf-8') as inp,csv_temp.open('x',newline='',encoding='utf-8') as out:
                writer=csv.writer(out);writer.writerow(['Famille','Nom','Fichier','Copies regroupees','Alias','Banques origine','Cle'])
                for line in inp:
                    row=json.loads(line)
                    writer.writerow([Path(row['output']).parent.name,row['name'],row['output'],row['copies'],
                        ' | '.join(clean_text(s) for s in row['aliases']),
                        ' | '.join(sorted({s['collection'].get('name','') for s in row['sources']})),row['key']])
            os.replace(csv_temp,csv_path)
            verification=organized/'verification.json'
            if verification.exists():
                shutil.copy2(verification,backup/'verification.json');v=json.loads(verification.read_text(encoding='utf-8'))
                v.update(text_repair_applied=True,source_files_intentionally_repaired=len(active_changes),
                         source_repair_scope='printable metadata only; original files backed up, sound bytes unchanged')
                write_json(verification,v)
        summary.update(backup=str(backup),records=records)
        (backup/'repair.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='records'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
