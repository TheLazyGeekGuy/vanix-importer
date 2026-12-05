#!/usr/bin/env python3
"""Verify the active cleaned library against the organized delivery."""
import copy,json,re
from pathlib import Path
from preset_text import sanitize_preset
from preset_filenames import preset_filename
from vanix_importer import DEFAULT_VANIX
from library_paths import organized_folder

def load(root):
    docs={}
    for path in root.rglob('*.vanixpreset'):
        doc=json.loads(path.read_text(encoding='utf-8'));identity=doc['id']
        assert identity not in docs
        assert path.name==preset_filename(doc['metadata']['name'],identity)
        assert re.fullmatch(r'[a-z0-9-]+\.vanixpreset',path.name)
        assert not sanitize_preset(copy.deepcopy(doc))
        docs[identity]=(path,doc)
    return docs

def verify_library(library,organized):
    active=load(library/'Presets');exported=load(organized)
    assert set(active)==set(exported)
    files=json.loads((library/'preset-files.json').read_text(encoding='utf-8'))['presets']
    banks=json.loads((library/'preset-banks.json').read_text(encoding='utf-8'))['banks']
    assert set(active)==set(files)==set(banks)
    for identity,(path,doc) in active.items():
        assert doc['sound']==exported[identity][1]['sound']
        assert doc['collection']==exported[identity][1]['collection']
        assert doc['metadata']==exported[identity][1]['metadata']
        assert files[identity]==path.name
        assert banks[identity]==doc['collection']['id']
    result={'active_presets':len(active),'organized_presets':len(exported),
                      'same_sounds_and_ids':True,'ascii_filenames':True,'text_and_tags_compatible':True,
                      'indexes_consistent':True,'original_banks':len(set(banks.values()))}
    print(json.dumps(result));return result

def main():verify_library(DEFAULT_VANIX,organized_folder())

if __name__=='__main__':main()
