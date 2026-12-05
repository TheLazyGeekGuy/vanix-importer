#!/usr/bin/env python3
"""Build a separate categorized library; deduplicate exact voice + context data."""
import argparse,base64,csv,hashlib,json,re,shutil,struct,uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
from legacy_formats import block
from convert_batch import sysex
from vanix_importer import DEFAULT_VANIX
from preset_text import clean_text,sanitize_preset
from preset_filenames import preset_filename
from vanix_categories import FAMILIES,NATIVE_CATEGORIES
import dedup_identity

# Category IDs from the category table shipped in VANIX (La / Ar).
CATEGORY=[None,'piano','chromatic-percussion','organs','guitar','basses','strings',
          'ensemble','brass','reed','pipe','leads','pads','synth-fx','ethnic',
          'percussion','soundfx','drums','synth-comp','vocal','combination','material-wave','rhythms']

def sha(data):return hashlib.sha256(data).hexdigest()

def fingerprint_v1(doc):
    sound=doc['sound']
    if sound['encoding']!='an1x-sysex':raise ValueError('unsupported sound encoding')
    data=base64.b64decode(sound['data'],validate=True)
    if sound.get('sha256') and sha(data)!=sound['sha256']:raise ValueError('sound hash mismatch')
    frames=sysex(data)
    if sum(map(len,frames))!=len(data):raise ValueError('unparsed bytes outside SysEx frames')
    entries=[];voice=None
    for frame in frames:
        parsed=block(frame)
        if parsed is None:raise ValueError('unknown MIDI block cannot be safely normalized')
        address,payload=parsed
        if address[0]==17 and address[2]==0:
            if voice is not None or len(payload)!=1942:raise ValueError('expected one complete voice')
            voice=payload
            # Name and category describe the voice; neither changes synthesis.
            address=(17,0,0);payload=payload[11:]
        entries.append((address,payload))
    if voice is None:raise ValueError('missing voice')
    # Frame ordering does not matter with unique addresses. With repeated
    # addresses keep order, since the last message can override an earlier one.
    if len({a for a,_ in entries})==len(entries):entries.sort()
    h=hashlib.sha256()
    extra={k:v for k,v in doc.items() if k not in ('id','revision','origin','collection','metadata','sound')}
    extra['soundFields']={k:v for k,v in sound.items() if k not in ('data','sha256')}
    h.update(json.dumps(extra,sort_keys=True,separators=(',',':')).encode())
    for address,payload in entries:
        h.update(bytes(address));h.update(struct.pack('>I',len(payload)));h.update(payload)
    return h.hexdigest(),sha(voice[11:]),voice

def fingerprint_details(doc):
    identity,voice=dedup_identity.canonical_identity(doc)
    return dedup_identity.identity_hash(identity),sha(voice[11:]),voice,identity

def fingerprint(doc):return fingerprint_details(doc)[:3]

def name_score(name):
    words=re.sub(r'[^a-z0-9]','',name.lower())
    useful=bool(words) and not re.fullmatch(r'(init(normal)?|unnamed|noname|sansnom|default|empty)\d*',words)
    return (useful,any(c.isalpha() for c in name),sum(c.isalnum() for c in name)/max(1,len(name)),len(name))

def classify(voice,names):
    code=voice[10]
    if 0<code<len(CATEGORY):return CATEGORY[code],'yamaha-category'
    names=sorted(set(names),key=name_score,reverse=True)
    if names and not name_score(names[0])[0] and re.search(r'init|default|empty',names[0],re.I):
        return 'templates','name'
    patterns=[('basses',r'\b(bass|subbass|sub|bs|ba)\b|^(?:bs|ba)[ ._-]|bass'),
              ('pads',r'pad|strings?pad|napp'),('leads',r'lead|^ld[ ._-]'),
              ('organs',r'organ|hammond|b3'),('piano',r'piano|rhodes|wurl|clav|epiano'),
              ('strings',r'string|violin|cello|orchestr|mellotron'),
              ('brass',r'brass|trump|trombone|horn'),('pipe',r'flute|pipe|whistle'),('reed',r'sax|clarinet|oboe'),
              ('vocal',r'choir|vocal|vox|voice|aah|ooh'),
              ('guitar',r'guitar|guit|harp'),('plucks',r'pluck|plk'),('arps',r'arp'),('rhythms',r'seq|pattern|step'),
              ('drums',r'drum|kick|snare|hihat|hi.hat|cymbal|tom\b'),
              ('bells',r'bell'),('tuned-percussion',r'marimba|vibra|kalimba|xylo'),('percussion',r'perc'),
              ('chords',r'chord'),('splits-layers',r'split|layer'),('ambient',r'ambient|drone|atmos'),
              ('synth-fx',r'noise|sweep|sfx|fx\b|effect|laser|wind|storm|space|whale|explosion'),
              ('keys',r'keys|keyboard')]
    for name in names:
        for category,pattern in patterns:
            if re.search(pattern,name,re.I):return category,'name'
    if voice[80]==1:return ('arps' if voice[81]==0 else 'rhythms'),'arp-sequencer-enabled'
    return 'unclassified','unclassified'

def safe_name(name):
    return re.sub(r'[\x00-\x1f\x7f-\x9f<>:"/\\|?*]','_',name).strip(' .')[:70] or 'Unnamed'

def build(source,output,overlay_library=None,bank_mode='original'):
    if output.exists():raise ValueError('output already exists; choose a fresh folder')
    files=sorted(source.glob('*.vanixpreset'));groups={};invalid=[];overlay={}
    if overlay_library:
        for path in overlay_library.glob('*.vanixpreset'):
            data=path.read_bytes();doc=json.loads(data);overlay[doc['id']]=(path,sha(data))
    if not files:raise ValueError('no presets in source')
    for path in files:
        data=path.read_bytes()
        try:
            doc=json.loads(data);key,core,voice,identity=fingerprint_details(doc)
            name=clean_text(doc.get('metadata',{}).get('name') or voice[:10].decode('ascii','replace')) or 'Unnamed'
            row={'path':str(path),'file_sha256':sha(data),'id':doc['id'],'name':name,
                 'origin':doc.get('origin',{}),'collection':doc.get('collection',{}),
                 'metadata':doc.get('metadata',{}),'category_code':voice[10]}
            collection=doc.get('collection',{})
            if bank_mode=='original' and not (collection.get('id') and collection.get('name')):
                raise ValueError('original collection identity and name are required')
            group_key=(collection.get('id'),key) if bank_mode=='original' else key
            group=groups.setdefault(group_key,{'key':key,'core':core,'rows':[],'voice':voice,'identity':identity})
            if group['identity']!=identity:raise RuntimeError('Hash collision: refusing to merge different canonical bytes')
            group['rows'].append(row)
        except (ValueError,KeyError,TypeError) as error:
            invalid.append({'path':str(path),'file_sha256':sha(data),'reason':str(error)})
    output.mkdir(parents=True)
    counts=Counter();methods=Counter();catalogue=[]
    for _,group in sorted(groups.items()):
        key=group['key']
        rows=group['rows'];frequency=Counter(r['name'] for r in rows)
        representative=max(rows,key=lambda r:(r['id'] in overlay,name_score(r['name']),frequency[r['name']],r['path']))
        path=Path(representative['path']);original=path.read_bytes()
        if sha(original)!=representative['file_sha256']:raise ValueError('source changed during build: '+str(path))
        doc=json.loads(original);_,_,voice=fingerprint(doc)
        if doc['id'] in overlay:
            overlay_path,overlay_hash=overlay[doc['id']];overlay_data=overlay_path.read_bytes()
            if sha(overlay_data)!=overlay_hash:raise ValueError('active preset changed during build')
            current=json.loads(overlay_data)
            if dedup_identity.canonical_identity(current)[0]!=group['identity']:
                raise ValueError('active sound differs from archive: '+str(overlay_path))
            doc=current
        # Prefer an explicit category among identical voices if the chosen
        # name came from an uncategorized copy. All category aliases are logged.
        codes=Counter(r['category_code'] for r in rows if 0<r['category_code']<len(CATEGORY))
        if codes:voice=voice[:10]+bytes([codes.most_common(1)[0][0]])+voice[11:]
        category,method=classify(voice,[r['name'] for r in rows])
        original_collection=representative['collection']
        if bank_mode=='original':
            folder=safe_name(clean_text(original_collection['name']))+'--'+original_collection['id']
        else:folder,_=FAMILIES.get(category,('Unclassified','Unclassified'))
        target=output/folder/preset_filename(representative['name'],doc['id'])
        target.parent.mkdir(exist_ok=True)
        if bank_mode=='original':
            doc['collection']=dict(original_collection)
        else:
            doc['collection']={'id':str(uuid.uuid5(uuid.NAMESPACE_URL,'vanix-organized-native:'+category)),
                               'name':NATIVE_CATEGORIES.get(category,'Unclassified')}
        metadata=doc['metadata'];metadata['name']=representative['name']
        categories=({CATEGORY[r['category_code']] for r in rows if 0<r['category_code']<len(CATEGORY)}|
                    {t for r in rows for t in r['metadata'].get('categories',[]) if t in NATIVE_CATEGORIES}|
                    ({category} if category in NATIVE_CATEGORIES else set()))
        metadata['categories']=sorted(categories,key=lambda c:(c!=category,c))[:32]
        metadata['tags']=[NATIVE_CATEGORIES[c] for c in metadata['categories']] or ['Unclassified']
        sanitize_preset(doc)
        assert doc['sound']==json.loads(original)['sound']
        with target.open('x',encoding='utf-8') as out:json.dump(doc,out,ensure_ascii=False,indent=2);out.write('\n')
        counts[folder]+=1;methods[method]+=1
        catalogue.append({'key':key,'voice_core_sha256':group['core'],'output':str(target.relative_to(output)),
                          'output_sha256':sha(target.read_bytes()),'representative':str(path),'name':metadata['name'],
                          'category':category,'classification_method':method,'copies':len(rows),
                          'collection':doc['collection'],
                          'aliases':sorted(frequency),'sources':rows})
    for row in invalid:
        target=output/'Review'/(safe_name(Path(row['path']).stem)+'--'+row['file_sha256'][:16]+'.vanixpreset')
        target.parent.mkdir(exist_ok=True);shutil.copy2(row['path'],target)
        row['output']=str(target.relative_to(output));counts['Review']+=1
    with (output/'catalogue.jsonl').open('x',encoding='utf-8') as out:
        for row in catalogue:out.write(json.dumps(row,ensure_ascii=False)+'\n')
    with (output/'catalogue.csv').open('x',newline='',encoding='utf-8') as out:
        writer=csv.writer(out);writer.writerow(['Category','Name','File','Copies','Aliases','Source banks','Identity'])
        for row in catalogue:
            writer.writerow([NATIVE_CATEGORIES.get(row['category'],'Unclassified'),row['name'],row['output'],row['copies'],' | '.join(row['aliases']),
                             ' | '.join(sorted({r['collection'].get('name','') for r in row['sources']})),row['key']])
    summary={'created_at':datetime.now().astimezone().isoformat(),'source':str(source),'output':str(output),'fingerprint_version':2,
             'input_presets':len(files),'unique_presets':len(groups),'duplicate_copies_consolidated':sum(len(g['rows'])-1 for g in groups.values()),
             'invalid_presets_preserved':invalid,'bank_mode':bank_mode,'banks':dict(sorted(counts.items())),
             'classification_methods':dict(methods),
             'deduplication':'SHA-256 buckets plus exact canonical bytes. Frame order preserved. Unknown fields are opaque and retained. Independent direct-comparison audit required.'}
    (output/'manifest.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'README.txt').write_text('VANIX organized native preset library\n\n'
        'Native VANIX category identifiers and English labels are used throughout.\n'
        'Unclassified presets retain an empty category list; no custom category is invented.\n'
        'Synthesis, all context blocks, their order, and unknown extensions are retained.\n'
        'Only documented descriptive fields, voice slot and MIDI device are normalized.\n'
        'Exact canonical bytes are compared inside each SHA-256 bucket.\n'
        'catalogue.csv: readable index. catalogue.jsonl: every alias and provenance.\n'
        'independent-audit.json: separate, hash-free source comparison. No audio comparison.\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='invalid_presets_preserved'},ensure_ascii=False,indent=2))

def catalogue_rows(path):
    with path.open(encoding='utf-8') as stream:
        for line in stream:yield json.loads(line)

def verify(output):
    summary=json.loads((output/'manifest.json').read_text(encoding='utf-8'))
    compare=fingerprint if summary.get('fingerprint_version')==2 else fingerprint_v1
    seen=set();sources=0
    for row in catalogue_rows(output/'catalogue.jsonl'):
        p=output/row['output'];doc=json.loads(p.read_bytes())
        assert sha(p.read_bytes())==row['output_sha256']
        key,core,_=compare(doc)
        scoped=(doc['collection']['id'],key) if summary.get('bank_mode') in ('original','merged-original') else key
        assert key==row['key'] and scoped not in seen;seen.add(scoped)
        rep=json.loads(Path(row['representative']).read_bytes());assert doc['sound']==rep['sound']
        for source in row['sources']:
            data=Path(source['path']).read_bytes();assert sha(data)==source['file_sha256']
            original=json.loads(data);assert compare(original)[0]==key;sources+=1
            if summary.get('bank_mode') in ('original','merged-original'):
                bank=original['collection']['id'];assert summary.get('bank_alias_map',{}).get(bank,bank)==doc['collection']['id']
    assert len(seen)==summary['unique_presets']
    assert sources+len(summary['invalid_presets_preserved'])==summary['input_presets']
    expected=len(seen)+len(summary['invalid_presets_preserved'])
    assert len(list(output.rglob('*.vanixpreset')))==expected
    for row in summary['invalid_presets_preserved']:
        assert sha((output/row['output']).read_bytes())==row['file_sha256']
        assert sha(Path(row['path']).read_bytes())==row['file_sha256']
    print(json.dumps({'verified_unique_presets':len(seen),'verified_source_files_unchanged':sources,'no_duplicate_keys':True}))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=DEFAULT_VANIX/'Presets')
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--overlay-library',type=Path,help='Preserve existing identities and user metadata when sound is identical')
    ap.add_argument('--bank-mode',choices=['original','categories'],default='original',help='Keep original banks (default) or use category banks')
    ap.add_argument('--verify',action='store_true');args=ap.parse_args()
    if args.verify:verify(args.output)
    else:build(args.source,args.output,getattr(args,'overlay_library',None),args.bank_mode)

if __name__=='__main__':main()
