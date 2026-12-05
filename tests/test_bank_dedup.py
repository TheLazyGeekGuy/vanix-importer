import base64,contextlib,copy,io,json,tempfile,unittest,uuid
from pathlib import Path
from unittest.mock import patch
from bank_dedup import bank_plan
from activate_organized_library import remap_preferences
from import_library import main
from test_native_schema import native_fixture
from test_dedup_reliability import with_data
from convert_batch import bulk

def pair():
    a=native_fixture('Bass A');b=native_fixture('Bass B')
    a['collection']['name']='Original descriptive library';b['collection']['name']='100'
    return a,b

class BankDedupTests(unittest.TestCase):
    def test_prepare_only_cleanup_discovers_the_existing_library(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve();library=root/'User Library'
            with patch('import_library.discover_library',return_value=library) as discover,patch('import_library.prepare',return_value={'installed':False}) as prepare,contextlib.redirect_stdout(io.StringIO()):
                main(['--clean-banks','--prepare-only','--output',str(root/'run')])
            discover.assert_called_once();self.assertEqual(prepare.call_args.args[2],library)
            self.assertTrue(prepare.call_args.kwargs['cleanup_only'])

    def test_equal_banks_keep_one_original_name(self):
        a,b=pair();plan=bank_plan({a['id']:a,b['id']:b})
        self.assertEqual(plan['bank_aliases'],{b['collection']['id']:a['collection']['id']})
        self.assertEqual(plan['preset_aliases'],{b['id']:a['id']})

    def test_context_order_unknown_fields_and_multiplicity_prevent_merge(self):
        a,b=pair();raw=base64.b64decode(b['sound']['data'])
        variants=[with_data(b,raw[1953:]+raw[:1953]),with_data(b,raw[:1953]+bulk([1,0,0],bytes([1])*70))]
        unknown=copy.deepcopy(b);unknown['futureSetting']=True;variants.append(unknown)
        for variant in variants:
            self.assertFalse(bank_plan({a['id']:a,variant['id']:variant})['bank_aliases'])
        another=copy.deepcopy(a);another['id']=str(uuid.uuid4())
        self.assertFalse(bank_plan({a['id']:a,another['id']:another,b['id']:b})['bank_aliases'])

    def test_references_map_preset_and_bank_ids_without_losing_order(self):
        prefs={'favorites':['old','other','new'],'recents':['old','other'],
               'bankOrder':['oldbank','otherbank','newbank'],'startHereOrder':['oldbank','old'],
               'collections':[{'id':'oldbank','name':'Retired'},{'id':'newbank','name':'Original'}],
               'defaultAuthor':'Untouched'}
        result=remap_preferences(prefs,{'old':'new'},{'oldbank':'newbank'})
        self.assertEqual(result['favorites'],['new','other'])
        self.assertEqual(result['recents'],['new','other'])
        self.assertEqual(result['bankOrder'],['newbank','otherbank'])
        self.assertEqual(result['startHereOrder'],['newbank','new'])
        self.assertEqual(result['collections'],[{'id':'newbank','name':'Original'}])
        self.assertEqual(result['defaultAuthor'],'Untouched')
        collision=remap_preferences({'favorites':['shared-id'],'bankOrder':['shared-id']},
                                    {'shared-id':'preset-target'},{'shared-id':'bank-target'})
        self.assertEqual(collision['favorites'],['preset-target'])
        self.assertEqual(collision['bankOrder'],['bank-target'])

    def test_cleanup_keeps_documents_archives_aliases_and_prevents_reimport(self):
        with tempfile.TemporaryDirectory() as temp,patch('activate_organized_library.vanix_running',return_value=False):
            root=Path(temp).resolve();library=root/'User Library';presets=library/'Presets';presets.mkdir(parents=True)
            a,b=pair()
            for n,doc in enumerate([a,b]):(presets/f'{n}.vanixpreset').write_text(json.dumps(doc),encoding='utf-8')
            (library/'library-preferences.json').write_text(json.dumps({'favorites':[b['id']],'recents':[b['id']],
                      'bankOrder':[b['collection']['id'],a['collection']['id']]}),encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                result=main(['--clean-banks','--library',str(library),'--output',str(root/'clean'),'--validation','portable'])
            self.assertEqual(result['presets'],1);self.assertEqual(result['merged_banks'],1)
            remaining=json.loads(next(presets.glob('*.vanixpreset')).read_bytes());self.assertEqual(remaining,a)
            archived=Path(result['activation']['archive'])/'Presets';self.assertEqual(len(list(archived.glob('*.vanixpreset'))),2)
            preferences=json.loads((library/'library-preferences.json').read_bytes())
            self.assertEqual(preferences['favorites'],[a['id']]);self.assertEqual(preferences['bankOrder'],[a['collection']['id']])
            source=root/'incoming';source.mkdir();(source/'alias.vanixpreset').write_text(json.dumps(b))
            with contextlib.redirect_stdout(io.StringIO()):
                second=main(['--source',str(source),'--library',str(library),'--output',str(root/'again'),'--validation','portable'])
            self.assertEqual(second['presets'],1);self.assertEqual(second['banks'],1)
            data=base64.b64decode(b['sound']['data'])
            changed=with_data(b,data[:1953]+bulk([1,0,0],bytes([1])*70))
            (source/'alias.vanixpreset').write_text(json.dumps(changed))
            with contextlib.redirect_stdout(io.StringIO()):
                third=main(['--source',str(source),'--library',str(library),'--output',str(root/'changed'),'--validation','portable'])
            self.assertEqual(third['presets'],2);self.assertEqual(third['banks'],2)
            state=json.loads((library/'importer-state.json').read_bytes())
            self.assertNotIn(b['collection']['id'],state['bank_alias_map'])

    def test_live_change_to_retired_copy_aborts_before_swap(self):
        with tempfile.TemporaryDirectory() as temp,patch('activate_organized_library.vanix_running',return_value=False):
            root=Path(temp).resolve();library=root/'User Library';presets=library/'Presets';presets.mkdir(parents=True)
            a,b=pair()
            for n,doc in enumerate([a,b]):(presets/f'{n}.vanixpreset').write_text(json.dumps(doc))
            with contextlib.redirect_stdout(io.StringIO()):
                main(['--clean-banks','--library',str(library),'--output',str(root/'clean'),'--validation','portable','--prepare-only'])
            b['metadata']['comments']='New user note';(presets/'1.vanixpreset').write_text(json.dumps(b))
            with self.assertRaisesRegex(ValueError,'changed since preparation'),contextlib.redirect_stdout(io.StringIO()):
                main(['--resume',str(root/'clean'),'--library',str(library)])
            self.assertEqual(len(list(presets.glob('*.vanixpreset'))),2)
            self.assertEqual(json.loads((presets/'1.vanixpreset').read_bytes())['metadata']['comments'],'New user note')

if __name__=='__main__':unittest.main()
