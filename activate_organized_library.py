#!/usr/bin/env python3
"""Archive the full library and activate its separately verified deduplicated copy."""
import argparse,copy,json,os,shutil,subprocess,uuid
from datetime import datetime
from pathlib import Path
from preset_text import sanitize_preset
from convert_batch import digest
from vanix_importer import DEFAULT_VANIX
from repair_preset_text import write_json
from organize_presets import catalogue_rows
from library_paths import organized_folder,STATE_FILE,SHARED_STATE
from dedup_audit import independent_identity
from platform_paths import vanix_running

def remap_preferences(prefs,preset_aliases,bank_aliases):
    prefs=copy.deepcopy(prefs);references={**bank_aliases,**preset_aliases}
    for key in ('favorites','recents','startHereOrder','bankOrder'):
        if isinstance(prefs.get(key),list):
            mapping=bank_aliases if key=='bankOrder' else references if key=='startHereOrder' else preset_aliases
            mapped=[mapping.get(v,v) if isinstance(v,str) else v for v in prefs[key]]
            prefs[key]=[v for i,v in enumerate(mapped) if v not in mapped[:i]]
    if isinstance(prefs.get('collections'),list):
        prefs['collections']=[c for c in prefs['collections'] if not isinstance(c,dict) or c.get('id') not in bank_aliases]
    return prefs

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=organized_folder())
    ap.add_argument('--library',type=Path,default=DEFAULT_VANIX)
    ap.add_argument('--process-check',choices=['required','off'],default='required')
    args=ap.parse_args(argv)
    if args.process_check=='required' and vanix_running():raise RuntimeError('Quit VANIX before activation; resume the prepared import after quitting')
    source=args.source
    audit=json.loads((source/'independent-audit.json').read_text(encoding='utf-8'))
    gates=json.loads((source/'validation-gates.json').read_text(encoding='utf-8'))
    if audit['unsafe_merges'] or audit['duplicate_groups'] or not (gates.get('nativeDocumentValidation') or gates.get('portableSchemaValidation')):
        raise ValueError('independent/native validation gates failed')
    if gates['presetsAccepted']!=audit['independent_groups']:raise ValueError('validation counts differ')
    root=args.library;stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    (root/'Presets').mkdir(parents=True,exist_ok=True)
    archive=root.parent/'Library Archives'/('before-import-'+stamp)
    archive.mkdir(parents=True)
    stage=archive/'activation-staging';stage.mkdir()
    originals=list((root/'Presets').glob('*.vanixpreset'))
    index={};banks={};alias_map={};catalogue=source/'catalogue.jsonl'
    for row in catalogue_rows(catalogue):
        path=source/row['output'];data=path.read_bytes()
        if digest(data)!=row['output_sha256']:raise ValueError('organized preset changed: '+str(path))
        doc=json.loads(data)
        if sanitize_preset(copy.deepcopy(doc)):raise ValueError('invalid text in organized preset')
        if doc['id'] in index:raise ValueError('duplicate identity in organized library')
        shutil.copy2(path,stage/path.name)
        if (stage/path.name).read_bytes()!=data:raise ValueError('copy verification failed')
        index[doc['id']]=path.name;banks[doc['id']]=doc['collection']['id']
        for alias in row['sources']:alias_map[alias['id']]=doc['id']
    original_ids={json.loads(path.read_text(encoding='utf-8'))['id'] for path in originals}
    guards_path=source/'activation-guards.json'
    guards=json.loads(guards_path.read_bytes()) if guards_path.exists() else None
    if guards is not None and set(guards)!=original_ids:raise ValueError('Active preset identities changed since preparation')
    if original_ids-set(alias_map):raise ValueError('active presets are missing from the audited source catalogue')
    if len(index)!=audit['independent_groups']:raise ValueError('staged count differs from audit')
    for path in originals:
        current=json.loads(path.read_text(encoding='utf-8'));destination=alias_map[current['id']]
        if guards is not None and digest(path.read_bytes())!=guards[current['id']]:
            raise ValueError('Active preset changed since preparation: '+str(path))
        candidate=json.loads((stage/index[destination]).read_text(encoding='utf-8'))
        if independent_identity(current)!=independent_identity(candidate):
            raise ValueError('active sound changed since the audited source snapshot: '+str(path))
        if current['id']==candidate['id']:
            if current['revision']!=candidate['revision']:raise ValueError('active preset revision changed; rebuild before activation')
            for key in ('name','author','comments','createdAt','modifiedAt'):
                if current['metadata'].get(key)!=candidate['metadata'].get(key):
                    raise ValueError('active user metadata changed; rebuild before activation: '+key)
    prefs_path=root/'library-preferences.json';prefs=json.loads(prefs_path.read_text(encoding='utf-8')) if prefs_path.exists() else {}
    manifest=json.loads((source/'manifest.json').read_bytes())
    prefs=remap_preferences(prefs,alias_map,manifest.get('bank_alias_map',{}))
    prefs['revision']=str(uuid.uuid4())
    for name in ('preset-files.json','preset-banks.json','library-preferences.json'):
        if (root/name).exists():shutil.copy2(root/name,archive/name)
    shutil.copy2(catalogue,archive/'catalogue-before-activation.jsonl')
    # Staged copies are complete before the active folder is exchanged.
    os.replace(root/'Presets',archive/'Presets')
    try:os.replace(stage,root/'Presets')
    except Exception:
        os.replace(archive/'Presets',root/'Presets');raise
    write_json(root/'preset-files.json',{'version':1,'presets':index})
    write_json(root/'preset-banks.json',{'version':1,'banks':banks})
    write_json(prefs_path,prefs)
    temp=catalogue.with_name('catalogue.jsonl.activation-tmp')
    with catalogue.open(encoding='utf-8') as inp,temp.open('x',encoding='utf-8') as out:
        for line in inp:
            row=json.loads(line)
            representative=Path(row['representative'])
            if representative.parent==root/'Presets':
                row['representative_before_activation']=row['representative']
                row['representative']=str(archive/'Presets'/representative.name)
            for alias in row['sources']:
                old=Path(alias['path'])
                if old.parent==root/'Presets':
                    alias['original_installed_path']=alias['path'];alias['path']=str(archive/'Presets'/old.name)
            out.write(json.dumps(row,ensure_ascii=False)+'\n')
    os.replace(temp,catalogue)
    report={'archived_presets':len(originals),'active_presets':len(index),'active_families':len(set(banks.values())),
            'archive':str(archive),'active_library':str(root),'original_files_preserved':True,
            'favorites_and_recents_remapped':True}
    write_json(archive/'activation.json',report)
    manifest_path=source/'manifest.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest['source_archive_current']=str(archive/'Presets');manifest['active_copy_installed']=report
    write_json(manifest_path,manifest)
    state={'organized_root':str(source),'source_archive':manifest['source'],'library':str(root),'bank_mode':manifest.get('bank_mode'),
                           'merge_identical_banks':manifest.get('merge_identical_banks',False),'bank_alias_map':manifest.get('bank_alias_map',{}),
                           'active_presets':len(index),'fingerprint_version':manifest.get('fingerprint_version'),
                           'previous_active_archive':str(archive)}
    write_json(root/'importer-state.json',state)
    if root==DEFAULT_VANIX:
        write_json(STATE_FILE,state);write_json(SHARED_STATE,state)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report

if __name__=='__main__':main()
