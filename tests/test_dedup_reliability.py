import base64,contextlib,copy,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from convert_batch import bulk
from organize_presets import fingerprint,build,sha
from dedup_audit import independent_identity
from test_organize import preset
from vanix_categories import NATIVE_CATEGORIES,FAMILIES

def with_data(doc,data):
    result=copy.deepcopy(doc);result['sound']['data']=base64.b64encode(data).decode();result['sound']['sha256']=sha(data)
    return result

class ReliabilityTests(unittest.TestCase):
    def test_every_synthesis_byte_affects_both_comparators(self):
        base=preset();blob=base64.b64decode(base['sound']['data']);raw=bytearray(blob[9:1951])
        h=fingerprint(base)[0];independent=independent_identity(base)
        for offset in range(11,1942):
            changed=bytearray(raw);changed[offset]=(changed[offset]+1)%128
            candidate=with_data(base,bulk([17,0,0],bytes(changed))+blob[1953:])
            with self.subTest(offset=offset):
                self.assertNotEqual(fingerprint(candidate)[0],h)
                self.assertNotEqual(independent_identity(candidate),independent)

    def test_every_pattern_and_system_byte_affects_both(self):
        base=preset();raw=base64.b64decode(base['sound']['data'])[:1953]
        original=with_data(base,raw+bulk([1,0,0],bytes(70))+bulk([0,0,0],bytes(28)))
        for section,size in [('pattern',70),('system',28)]:
            for offset in range(size):
                pattern=bytearray(70);system=bytearray(28)
                (pattern if section=='pattern' else system)[offset]=1
                changed=with_data(base,raw+bulk([1,0,0],bytes(pattern))+bulk([0,0,0],bytes(system)))
                self.assertNotEqual(fingerprint(original)[0],fingerprint(changed)[0])
                self.assertNotEqual(independent_identity(original),independent_identity(changed))

    def test_frame_order_is_conservatively_preserved(self):
        doc=preset();raw=base64.b64decode(doc['sound']['data']);reordered=with_data(doc,raw[1953:]+raw[:1953])
        self.assertNotEqual(fingerprint(doc)[0],fingerprint(reordered)[0])
        self.assertNotEqual(independent_identity(doc),independent_identity(reordered))

    def test_only_documented_descriptive_changes_are_ignored(self):
        a=preset();b=preset('Alias',slot=45,device=7,category=12)
        b['metadata']['author']='Different author';b['collection']['name']='Different bank'
        self.assertEqual(fingerprint(a)[0],fingerprint(b)[0])
        self.assertEqual(independent_identity(a),independent_identity(b))

    def test_unknown_fields_in_every_section_are_not_omitted(self):
        a=preset()
        for section in ('metadata','origin','collection','sound',None):
            b=copy.deepcopy(a);target=b if section is None else b[section]
            target['futureSynthesisSetting']={'enabled':True,'amount':0.125}
            self.assertNotEqual(fingerprint(a)[0],fingerprint(b)[0])
            self.assertNotEqual(independent_identity(a),independent_identity(b))

    def test_unknown_extension_types_do_not_conflate_bool_and_int(self):
        a=preset();b=preset();a['futureSetting']=True;b['futureSetting']=1
        self.assertNotEqual(fingerprint(a)[0],fingerprint(b)[0])
        self.assertNotEqual(independent_identity(a),independent_identity(b))

    def test_collision_bucket_requires_exact_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'in';source.mkdir()
            for n,p in enumerate([preset(),preset(pattern=1)]):(source/f'{n}.vanixpreset').write_text(json.dumps(p))
            with patch('dedup_identity.identity_hash',return_value='0'*64):
                with self.assertRaisesRegex(RuntimeError,'Hash collision'):
                    with contextlib.redirect_stdout(io.StringIO()):build(source,root/'out')

    def test_categories_are_exactly_native_and_english(self):
        self.assertEqual(set(FAMILIES),set(NATIVE_CATEGORIES))
        self.assertEqual(NATIVE_CATEGORIES['basses'],'Bass')
        self.assertEqual(NATIVE_CATEGORIES['splits-layers'],'Splits & Layers')
        self.assertNotIn('unclassified',FAMILIES)

if __name__=='__main__':unittest.main()
