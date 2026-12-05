#!/usr/bin/env python3
"""Lossless AN1xEdit/raw SysEx/SMF to VANIX batch converter. Originals untouched."""
import argparse, base64, hashlib, json, re, struct, uuid
from pathlib import Path
from vanix_importer import collect, inferred_tags, DEFAULT_SOURCE, DEFAULT_VANIX
from collection_groups import single_collection
from preset_text import clean_text,sanitize_preset
from preset_filenames import preset_filename

def digest(b):
    return hashlib.sha256(b).hexdigest()

def bulk(address, payload):
    assert len(address) == 3 and all(x < 128 for x in payload)
    body = bytes([len(payload) >> 7, len(payload) & 127, *address]) + payload
    return b'\xf0\x43\x00\x5c' + body + bytes([-sum(body) & 127, 247])

def an1(data):
    if len(data) != 226230 or not data.startswith(b'1.00b\0'):
        raise ValueError('unsupported AN1xEdit layout')
    frames=[]
    for slot in range(128):
        i=9014+slot*1104
        packed=bytes(v for x in data[i+104:i+872] for v in (x>>7,x&127))
        voice=data[i:i+104]+packed+data[i+872:i+1104]+data[150326+slot*70:150326+(slot+1)*70]
        if len(voice)!=1942 or any(x>127 for x in voice):
            raise ValueError('invalid AN1 voice data')
        frames.append(bulk([17,slot,0],voice))
    return frames

def vlq(data, pos):
    value=0
    for _ in range(4):
        x=data[pos];pos+=1;value=(value<<7)|(x&127)
        if x<128:return value,pos
    raise ValueError('invalid MIDI variable length')

def midi(data):
    if data[:4]!=b'MThd':raise ValueError('not a standard MIDI file')
    pos=8+int.from_bytes(data[4:8],'big');out=[]
    while pos<len(data):
        kind=data[pos:pos+4];size=int.from_bytes(data[pos+4:pos+8],'big');track=data[pos+8:pos+8+size];pos+=8+size
        if kind!=b'MTrk':continue
        i=0;running=None;pending=b''
        while i<len(track):
            _,i=vlq(track,i);status=track[i]
            if status>=128:i+=1
            elif running is not None:status=running
            else:raise ValueError('invalid MIDI running status')
            if status==255:
                i+=1;n,i=vlq(track,i);i+=n;running=None
            elif status in (240,247):
                n,i=vlq(track,i);chunk=track[i:i+n];i+=n;running=None
                pending=(b'\xf0' if status==240 else pending)+chunk
                if pending.endswith(b'\xf7'):out.append(pending);pending=b''
            elif status<240:
                running=status;i+=1 if status>>4 in (12,13) else 2
            else:raise ValueError('unsupported MIDI system event')
        if pending:raise ValueError('incomplete MIDI SysEx')
    return out

def sysex(data):
    return re.findall(b'\xf0[^\xf0\xf7]*\xf7', data)

def voices(frames):
    out=[];edit={}
    for frame in frames:
        f=bytes(x for x in frame if x<248)
        if len(f)<11 or f[:2]!=b'\xf0\x43' or f[3]!=92 or f[2]>>4!=0:continue
        payload=f[9:-2];address=f[6:9]
        if any(x>127 for x in f[1:-1]) or len(payload)!=f[4]*128+f[5] or sum(f[4:-1])&127:
            raise ValueError('invalid AN1x checksum or block length')
        if address[0]==17 and address[2]==0:
            if len(payload)!=1942:raise ValueError('unexpected AN1x voice size')
            out.append((address[1],payload))
        elif address[0]==16 and address[2]==0:edit[address[1]]=payload
    if not out and all(k in edit for k in (0,16,17,14)):
        payload=b''.join(edit[k] for k in (0,16,17,14))
        if len(payload)==1942:out.append((0,payload))
    if not out:raise ValueError('no complete AN1x voices; other synth formats need a dedicated decoder')
    return out

def convert(path):
    from legacy_formats import decode
    return decode(path)[0]

def companions(path):
    from legacy_formats import decode
    return decode(path)[1]

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=DEFAULT_SOURCE)
    ap.add_argument('--output',type=Path,default=Path(__file__).parent/'converted')
    ap.add_argument('--install',action='store_true')
    ap.add_argument('--retry-report',type=Path,help='Retry only rejected sources in a previous report')
    args=ap.parse_args(argv);args.output.mkdir(parents=True,exist_ok=True)
    from legacy_formats import decode, NoVoice
    records=[];seen=set();count=0;installed=0;existing=0;duplicates=0;ignored={};archive_events=[]
    index_path=args.vanix_library/'preset-files.json' if hasattr(args,'vanix_library') else DEFAULT_VANIX/'preset-files.json'
    installed_index=json.loads(index_path.read_text(encoding='utf-8')).get('presets',{}) if args.install and index_path.exists() else {}
    files=([Path(r['source']) for r in json.loads(args.retry_report.read_text(encoding='utf-8'))['records'] if r['status']!='converted']
           if args.retry_report else collect(args.source,args.output/'archives',archive_events))
    for p in files:
        if p.suffix.lower() not in {'.an1','.syx','.mid','.midi','.an2','.ans','.anp','.lib','.b01','.b02','.s2p','.vanixpreset'}:
            ext=p.suffix.lower() or '(no extension)';ignored[ext]=ignored.get(ext,0)+1;continue
        h=digest(p.read_bytes())
        if h in seen:duplicates+=1;continue
        seen.add(h)
        record={'source':str(p),'sha256':h}
        try:
            if p.suffix.lower()=='.vanixpreset':
                from organize_presets import fingerprint
                doc=json.loads(p.read_bytes());fingerprint(doc);sanitize_preset(doc)
                folder=args.output/'Presets';folder.mkdir(exist_ok=True)
                filename=preset_filename(doc['metadata']['name'],doc['id'])
                destination=folder/filename
                if destination.exists() and json.loads(destination.read_text(encoding='utf-8'))!=doc:
                    raise ValueError('conflicting native preset identity: '+doc['id'])
                destination.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                record.update(status='converted',voices=1,collection=doc['collection'],warnings=[])
                records.append(record);count+=1
                continue
            result,extra,warnings=decode(p);cid=str(uuid.uuid5(uuid.NAMESPACE_URL,h));record['voices']=len(result)
            record['warnings']=warnings
            group=single_collection(p,args.source,args.output) if len(result)==1 else {'id':cid,'name':p.stem}
            record['collection']=group
            folder=args.output/'Presets';folder.mkdir(exist_ok=True)
            for slot,raw in result:
                # AN1x name consists of the first ten bytes of the voice block.
                name=clean_text(raw[:10].decode('ascii',errors='replace')) or 'Unnamed'
                sound=bulk([17,slot,0],raw)+extra;pid=str(uuid.uuid5(uuid.NAMESPACE_URL,h+':'+str(slot)+':'+digest(raw)))
                doc={'format':'isla.vanix.preset','version':1,'kind':'voice','id':pid,'revision':pid,
                     'origin':{'slot':slot,'sourceFile':p.name,'bank':0,'collectionId':cid},
                     'collection':group,
                     'metadata':{'name':name,'author':'','comments':'Imported from '+p.name+(' | '+'; '.join(warnings) if warnings else ''),'categories':[], 'tags':[], 'createdAt':None,'modifiedAt':None},
                     'sound':{'encoding':'an1x-sysex','data':base64.b64encode(sound).decode(),'sha256':digest(sound)}}
                doc['metadata']['tags']=inferred_tags(p,doc)
                sanitize_preset(doc)
                filename=preset_filename(name,pid)
                text=json.dumps(doc,ensure_ascii=False,indent=2)+'\n'
                (folder/filename).write_text(text,encoding='utf-8')
                if args.install:
                    indexed=installed_index.get(pid)
                    dest=DEFAULT_VANIX/'Presets'/(indexed if indexed and Path(indexed).name==indexed else filename)
                    if not dest.exists():dest.write_text(text,encoding='utf-8');installed+=1
                    else:
                        previous=json.loads(dest.read_text(encoding='utf-8'))
                        if previous.get('id')!=pid or previous.get('sound')!=doc['sound']:
                            raise ValueError('destination already exists with different sound: '+str(dest))
                        existing+=1
                count+=1
            record['status']='converted'
        except (ValueError,IndexError,struct.error) as e:
            record.update(status=e.status if isinstance(e,NoVoice) else 'unsupported',reason=str(e))
        records.append(record)
    report={'source_root':str(args.source),'converted_presets':count,'installed_presets':installed,'already_installed_presets':existing,'duplicate_source_files':duplicates,'ignored_extensions':ignored,'archive_events':archive_events,'converted_files':sum(r['status']=='converted' for r in records),'unconverted_files':sum(r['status']!='converted' for r in records),'records':records}
    (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='records'},indent=2))
    return report

if __name__=='__main__':main()
