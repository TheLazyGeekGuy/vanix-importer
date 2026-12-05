"""Independent, hash-free comparison. Does not import production MIDI/identity code."""
import base64,json,math,struct

def typed(value):
    if value is None:return ('null',)
    if isinstance(value,bool):return ('bool',value)
    if isinstance(value,int):return ('int',str(value))
    if isinstance(value,float):
        if not math.isfinite(value):raise ValueError('non-finite extension value')
        return ('float',struct.pack('>d',value))
    if isinstance(value,str):return ('string',value)
    if isinstance(value,list):return ('array',tuple(typed(v) for v in value))
    if isinstance(value,dict):return ('object',tuple((k,typed(v)) for k,v in sorted(value.items())))
    raise ValueError('unsupported extension type')

def independent_identity(document):
    """Normalize only explicitly documented administrative fields, byte by byte."""
    sound=document['sound']
    if sound.get('encoding')!='an1x-sysex':raise ValueError('unsupported encoding')
    raw=base64.b64decode(sound['data'],validate=True)
    root_ignored={'id','revision','metadata','origin','collection','sound'}
    extension={k:v for k,v in document.items() if k not in root_ignored and k not in {'format','version','kind'}}
    # Independent declaration, intentionally not imported from the implementation.
    administrative={
        'metadata':('name','author','comments','categories','tags','createdAt','modifiedAt'),
        'origin':('slot','sourceFile','bank','collectionId'), 'collection':('id','name')}
    for name,keys in administrative.items():
        section=document.get(name,{})
        if not isinstance(section,dict):raise ValueError('invalid descriptive section')
        extra={k:v for k,v in section.items() if k not in keys}
        if extra:extension[name]=extra
    opaque=bool(extension or set(sound)-{'encoding','data','sha256'})
    pos=0;packets=[];voices=0
    while pos<len(raw):
        if pos+11>len(raw) or raw[pos:pos+2]!=bytes((240,67)) or raw[pos+3]!=92 or raw[pos+2]>=16:
            raise ValueError('invalid bulk framing')
        size=128*raw[pos+4]+raw[pos+5];end=pos+11+size
        if end>len(raw):raise ValueError('truncated packet')
        packet=bytearray(raw[pos:end]);pos=end
        if packet[-1]!=247 or any(v>=128 for v in packet[1:-1]) or sum(packet[4:-1])%128:
            raise ValueError('invalid payload/checksum')
        high,mid,low=packet[6:9]
        if high==17 and low==0:
            if size!=1942:raise ValueError('wrong voice size')
            voices+=1;packet[7]=0;packet[9:20]=bytes(11)
        elif not (high==1 and low==0 and size==70 or high==mid==low==0 and size==28):
            opaque=True
        packet[2]=0
        packet[-2]=(-sum(packet[4:-2]))%128
        packets.append(bytes(packet))
    if voices!=1:raise ValueError('not exactly one voice')
    envelope=typed(({'format':document.get('format'),'version':document.get('version'),
                     'kind':document.get('kind'),'encoding':sound['encoding'],'extensions':extension}))
    if opaque:return ('opaque',envelope,typed(sound))
    # Order is deliberately retained, including duplicate-address packets.
    return ('known-bulk',envelope,tuple(packets))

def audit(output):
    from pathlib import Path
    output=Path(output);groups=0;comparisons=0;seen=set()
    manifest=json.loads((output/'manifest.json').read_text(encoding='utf-8'))
    bank_scoped=manifest.get('bank_mode') in ('original','merged-original')
    bank_aliases=manifest.get('bank_alias_map',{})
    with (output/'catalogue.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line);doc=json.loads((output/row['output']).read_text(encoding='utf-8'))
            reference=independent_identity(doc)
            scoped=(doc['collection']['id'],reference) if bank_scoped else reference
            if scoped in seen:raise ValueError('independent audit found duplicate groups')
            seen.add(scoped)
            for source in row['sources']:
                candidate=json.loads(Path(source['path']).read_text(encoding='utf-8'))
                if independent_identity(candidate)!=reference:
                    raise ValueError('unsafe merge: '+source['path'])
                source_bank=candidate['collection']['id']
                if bank_scoped and bank_aliases.get(source_bank,source_bank)!=doc['collection']['id']:
                    raise ValueError('original bank was lost: '+source['path'])
                comparisons+=1
            groups+=1
    result={'independent_groups':groups,'direct_source_comparisons':comparisons,
            'hash_used_for_equality':False,'unsafe_merges':0,'duplicate_groups':0,
            'deduplication_scope':'original-bank' if bank_scoped else 'global'}
    (output/'independent-audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))
    return result

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('output');audit(ap.parse_args().output)
