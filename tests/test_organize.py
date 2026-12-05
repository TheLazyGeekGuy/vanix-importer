import base64,contextlib,io,json,tempfile,unittest,uuid
from pathlib import Path
from convert_batch import bulk
from organize_presets import fingerprint,classify,build,verify,sha

def preset(name='Bass A',slot=0,device=0,pattern=0,category=0):
    raw=bytearray(1942);raw[:10]=name.encode().ljust(10,b' ')[:10];raw[10]=category
    frame=bytearray(bulk([17,slot,0],bytes(raw)));frame[2]=device
    data=bytes(frame)+bulk([1,0,0],bytes([pattern])*70)
    identity=str(uuid.uuid5(uuid.NAMESPACE_URL,f'{name}:{slot}:{pattern}:{category}'))
    return {'format':'isla.vanix.preset','version':1,'kind':'voice','id':identity,'revision':'x',
            'origin':{'slot':slot,'sourceFile':name+'.syx'},'collection':{'id':name,'name':name},
            'metadata':{'name':name,'tags':[],'categories':[]},
            'sound':{'encoding':'an1x-sysex','data':base64.b64encode(data).decode(),'sha256':sha(data)}}

class OrganizeTests(unittest.TestCase):
    def test_alias_slot_device_category_are_not_sound_variants(self):
        self.assertEqual(fingerprint(preset())[0],fingerprint(preset('Other',12,7,category=5))[0])

    def test_pattern_context_is_preserved(self):
        self.assertNotEqual(fingerprint(preset(pattern=0))[0],fingerprint(preset(pattern=1))[0])

    def test_extended_synthesis_metadata_is_preserved(self):
        a=preset();b=preset();b['fine']={'cutoff':.25}
        self.assertNotEqual(fingerprint(a)[0],fingerprint(b)[0])

    def test_yamaha_category_precedes_name_guess(self):
        _,_,raw=fingerprint(preset('Bass',category=12))
        self.assertEqual(classify(raw,['Bass']),('pads','yamaha-category'))

    def test_complete_build_preserves_sources_and_context_variants(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir();out=root/'organized'
            for i,doc in enumerate([preset(),preset('Alias',7),preset(pattern=1)]):
                doc['collection']={'id':'same-bank','name':'Original Bank'}
                (source/f'{i}.vanixpreset').write_text(json.dumps(doc))
            before={p.name:p.read_bytes() for p in source.iterdir()}
            with contextlib.redirect_stdout(io.StringIO()):build(source,out);verify(out)
            summary=json.loads((out/'manifest.json').read_text())
            self.assertEqual(summary['input_presets'],3);self.assertEqual(summary['unique_presets'],2)
            self.assertEqual(summary['duplicate_copies_consolidated'],1)
            self.assertEqual(before,{p.name:p.read_bytes() for p in source.iterdir()})

    def test_equal_sounds_remain_in_both_original_banks(self):
        from dedup_audit import audit
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir();out=root/'organized'
            docs=[preset('Original A',category=5),preset('Original B',category=5)]
            for i,doc in enumerate(docs):(source/f'{i}.vanixpreset').write_text(json.dumps(doc))
            with contextlib.redirect_stdout(io.StringIO()):build(source,out);verify(out);result=audit(out)
            exported=[json.loads(p.read_text()) for p in out.rglob('*.vanixpreset')]
            self.assertEqual({d['collection']['name'] for d in exported},{'Original A','Original B'})
            self.assertTrue(all(d['metadata']['categories']==['basses'] for d in exported))
            self.assertTrue(all(d['metadata']['tags']==['Bass'] for d in exported))
            self.assertEqual(result['independent_groups'],2)

if __name__=='__main__':unittest.main()
