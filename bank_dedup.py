"""Consolidate complete equal banks; preserve partial overlaps and all context."""
import csv,json,re
from collections import Counter,defaultdict
from pathlib import Path
from dedup_identity import canonical_identity
from dedup_audit import independent_identity
from organize_presets import catalogue_rows,sha

def bank_plan(documents,preferences=None):
    banks=defaultdict(list);identities={};independent={}
    for pid,doc in documents.items():
        banks[doc['collection']['id']].append(pid)
        identities[pid]=canonical_identity(doc)[0]
        independent[pid]=independent_identity(doc)
    grouped=defaultdict(list)
    for bank,pids in banks.items():grouped[tuple(sorted(identities[p] for p in pids))].append(bank)
    favorites=set((preferences or {}).get('favorites',[]));bank_map={};preset_map={};groups=[]
    def rank(bank):
        name=documents[banks[bank][0]]['collection']['name']
        letters=sum(c.isalpha() for c in name)
        return (bool(letters),letters,sum(p in favorites for p in banks[bank]),name.casefold(),bank)
    for bank_ids in grouped.values():
        if len(bank_ids)<2:continue
        keep=max(bank_ids,key=rank);reference=Counter(independent[p] for p in banks[keep])
        for bank in bank_ids:
            if Counter(independent[p] for p in banks[bank])!=reference:
                raise ValueError('Independent comparison rejected a whole-bank merge')
        keep_by_sound=defaultdict(list)
        for pid in sorted(banks[keep]):keep_by_sound[identities[pid]].append(pid)
        for bank in sorted(bank_ids):
            if bank==keep:continue
            bank_map[bank]=keep;offsets=Counter()
            for pid in sorted(banks[bank]):
                identity=identities[pid];destination=keep_by_sound[identity][offsets[identity]]
                offsets[identity]+=1;preset_map[pid]=destination
        groups.append({'kept_bank':documents[banks[keep][0]]['collection'],
                       'retired_banks':[documents[banks[b][0]]['collection'] for b in sorted(bank_ids) if b!=keep],
                       'presets_per_bank':len(banks[keep])})
    return {'bank_aliases':bank_map,'preset_aliases':preset_map,'groups':groups}

def write_catalogue(output,rows):
    with (output/'catalogue.jsonl').open('w',encoding='utf-8') as stream:
        for row in rows:stream.write(json.dumps(row,ensure_ascii=False)+'\n')
    with (output/'catalogue.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.writer(stream);writer.writerow(['Bank','Name','File','Copies','Aliases','Source banks','Identity'])
        for row in rows:
            writer.writerow([row['collection']['name'],row['name'],row['output'],row['copies'],' | '.join(row['aliases']),
                             ' | '.join(sorted({s['collection']['name'] for s in row['sources']})),row['key']])

def consolidate(output,preferences=None,previous_aliases=None):
    output=Path(output);rows=list(catalogue_rows(output/'catalogue.jsonl'));documents={};by_id={}
    for row in rows:
        doc=json.loads((output/row['output']).read_bytes());documents[doc['id']]=doc;by_id[doc['id']]=row
    plan=bank_plan(documents,preferences)
    for retired,kept in plan['preset_aliases'].items():
        source=by_id[retired];target=by_id[kept]
        target['sources'].extend(source['sources']);target['copies']+=source['copies']
        target['aliases']=sorted(set(target['aliases'])|set(source['aliases']))
    surviving=[row for pid,row in by_id.items() if pid not in plan['preset_aliases']]
    # Only generated, independently matched output copies are removed here.
    for pid in plan['preset_aliases']:(output/by_id[pid]['output']).unlink()
    for folder in output.iterdir():
        if folder.is_dir() and not any(folder.iterdir()):folder.rmdir()
    write_catalogue(output,surviving)
    manifest_path=output/'manifest.json';manifest=json.loads(manifest_path.read_bytes())
    # Historical aliases are provenance, not permission to merge a changed bank.
    aliases=dict(plan['bank_aliases'])
    for bank,destination in list(aliases.items()):
        seen={bank}
        while destination in aliases:
            if destination in seen:raise ValueError('Collection alias cycle')
            seen.add(destination);destination=aliases[destination]
        aliases[bank]=destination
    manifest.update(bank_mode='merged-original',bank_alias_map=aliases,merge_identical_banks=True,
                    historical_bank_alias_map=dict(previous_aliases or {}),
                    unique_presets=len(surviving),banks=dict(Counter(str(Path(r['output']).parent) for r in surviving)),
                    duplicate_copies_consolidated=sum(r['copies']-1 for r in surviving))
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'bank-merges.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return plan
