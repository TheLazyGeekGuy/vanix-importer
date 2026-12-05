import contextlib,copy,io,json,os,subprocess,sys,tempfile,unittest,uuid
from pathlib import Path
from import_library import main
from test_native_schema import native_fixture
from unittest.mock import patch
from convert_batch import digest

class ImportWorkflowTests(unittest.TestCase):
    def setUp(self):
        process=patch('activate_organized_library.vanix_running',return_value=False)
        process.start();self.addCleanup(process.stop)
    def test_category_layout_migration_recovers_all_archived_bank_memberships(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir();library=root/'User Library'
            active=library/'Presets';active.mkdir(parents=True);old=root/'old';old.mkdir()
            a=native_fixture('Bass A');b=native_fixture('Bass B')
            a['collection']['name']='Original A';b['collection']['name']='Original B'
            paths=[]
            for n,doc in enumerate([a,b]):
                path=source/f'{n}.vanixpreset';path.write_text(json.dumps(doc))
                paths.append({'path':str(path),'file_sha256':digest(path.read_bytes()),'id':doc['id'],'collection':doc['collection']})
            current=copy.deepcopy(a);current['collection']={'id':str(uuid.uuid5(uuid.NAMESPACE_URL,'vanix-organized-native:basses')),'name':'Bass'}
            (active/'current.vanixpreset').write_text(json.dumps(current))
            (old/'manifest.json').write_text(json.dumps({'bank_mode':'categories'}))
            (old/'catalogue.jsonl').write_text(json.dumps({'sources':paths})+'\n')
            with patch('import_library.DEFAULT_VANIX',library),patch('import_library.read_state',return_value={'organized_root':str(old)}),contextlib.redirect_stdout(io.StringIO()):
                report=main(['--source',paths[0]['path'],'--output',str(root/'run'),'--library',str(library),'--prepare-only'])
            self.assertEqual(report['banks'],2);self.assertEqual(report['historical_sources_recovered'],2)
            docs=[json.loads(p.read_text()) for p in (root/'run'/'library').rglob('*.vanixpreset')]
            self.assertEqual({d['collection']['name'] for d in docs},{'Original A','Original B'})

    def test_portable_bundle_imports_without_project_modules(self):
        bundle=Path(__file__).resolve().parents[1]/'vanix-importer.pyz'
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);portable=root/'import.pyz';portable.write_bytes(bundle.read_bytes())
            source=root/'source';source.mkdir()
            (source/'single.vanixpreset').write_text(json.dumps(native_fixture('Bass')))
            result=subprocess.run([sys.executable,str(portable),'--source',str(source),'--output',str(root/'run'),
                                   '--library',str(root/'User Library'),'--validation','portable','--process-check','off'],cwd=root,
                                   env={**os.environ,'PATH':''},capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            report=json.loads((root/'run'/'import-report.json').read_text())
            self.assertTrue(report['installed']);self.assertEqual(report['banks'],1)

    def test_one_command_preserves_banks_tags_edits_and_repeated_import(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir();library=root/'User Library'
            a=native_fixture('Bass A');b=native_fixture('Bass B');c=native_fixture('Bass C')
            a['collection']['name']='Yamaha VINTAGE';b['collection']['name']='Original London'
            c['collection']=copy.deepcopy(a['collection'])
            for n,doc in enumerate([a,b,c]):(source/f'{n}.vanixpreset').write_text(json.dumps(doc))
            with contextlib.redirect_stdout(io.StringIO()):
                first=main(['--source',str(source),'--output',str(root/'run1'),'--library',str(library)])
            self.assertTrue(first['installed']);self.assertEqual(first['presets'],2);self.assertEqual(first['banks'],2)
            files=list((library/'Presets').glob('*.vanixpreset'))
            docs=[json.loads(p.read_text()) for p in files]
            self.assertEqual({d['collection']['name'] for d in docs},{'Yamaha VINTAGE','Original London'})
            self.assertTrue(all(d['metadata']['categories']==['basses'] for d in docs))
            self.assertTrue(all(d['metadata']['tags']==['Bass'] for d in docs))
            edited=json.loads(files[0].read_text());edited['metadata']['comments']='My notes'
            edited['revision']=str(uuid.uuid4());files[0].write_text(json.dumps(edited))
            with contextlib.redirect_stdout(io.StringIO()):
                second=main(['--source',str(source),'--output',str(root/'run2'),'--library',str(library)])
            self.assertEqual(second['presets'],2)
            current=[json.loads(p.read_text()) for p in (library/'Presets').glob('*.vanixpreset')]
            self.assertIn('My notes',[d['metadata']['comments'] for d in current])
            self.assertEqual(len(list(Path(second['activation']['archive']).joinpath('Presets').glob('*.vanixpreset'))),2)

    def test_invalid_native_schema_never_replaces_library(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir();library=root/'User Library'
            bad=native_fixture();bad['metadata']['createdAt']='invalid-date'
            (source/'bad.vanixpreset').write_text(json.dumps(bad))
            with self.assertRaises(Exception),contextlib.redirect_stdout(io.StringIO()):
                main(['--source',str(source),'--output',str(root/'run'),'--library',str(library)])
            self.assertFalse(library.exists())

if __name__=='__main__':unittest.main()
