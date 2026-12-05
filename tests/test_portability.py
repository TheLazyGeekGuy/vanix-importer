import contextlib,copy,io,json,os,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from platform_paths import data_home,library_candidates,discover_library,vanix_running
from portable_validation import validate,validate_folder
from test_native_schema import native_fixture
from import_library import main
from import_library import prepare

class PortabilityTests(unittest.TestCase):
    def test_overlapping_output_and_library_are_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source';source.mkdir();library=root/'library'
            with self.assertRaisesRegex(ValueError,'separate trees'):prepare([source],library/'runs',library)
            self.assertFalse(library.exists())
            with self.assertRaisesRegex(ValueError,'separate trees'):prepare([source],root/'run',source/'library')
            self.assertFalse((root/'run').exists())
    def test_platform_user_paths_and_environment(self):
        home=Path('/user')
        self.assertEqual(data_home('darwin',{},home),home/'Library/Application Support/vanix-importer')
        self.assertEqual(data_home('win32',{'LOCALAPPDATA':'/local'},home),Path('/local/vanix-importer'))
        self.assertEqual(data_home('linux',{'XDG_DATA_HOME':'/data'},home),Path('/data/vanix-importer'))
        for platform in ('darwin','win32','linux'):
            self.assertEqual(library_candidates(platform,{'VANIX_LIBRARY':'/custom'},home),[Path('/custom')])
            self.assertEqual(data_home(platform,{'VANIX_IMPORTER_HOME':'/custom'},home),Path('/custom'))

    def test_discovery_requires_a_unique_existing_library(self):
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{},clear=True):
            a=Path(temp)/'A';b=Path(temp)/'B'
            with patch('platform_paths.library_candidates',return_value=[a,b]):
                with self.assertRaisesRegex(ValueError,'no existing'):discover_library()
                (a/'Presets').mkdir(parents=True);self.assertEqual(discover_library(),a.resolve())
                (b/'Presets').mkdir(parents=True)
                with self.assertRaisesRegex(ValueError,'multiple existing'):discover_library()

    def test_windows_and_posix_process_detection(self):
        with patch('platform_paths.subprocess.run') as run:
            run.return_value.stdout='"VANIX.exe","123","Console","1","10 K"\n'
            self.assertTrue(vanix_running('win32'));self.assertEqual(run.call_args.args[0],['tasklist','/FO','CSV','/NH'])
            for platform in ('darwin','linux'):
                run.return_value.stdout='/path/to/VANIX\n/usr/bin/python3\n'
                self.assertTrue(vanix_running(platform))
                self.assertEqual(run.call_args.args[0],['ps','-A','-o','comm='])
            run.return_value.stdout='/usr/bin/python3\n';self.assertFalse(vanix_running('linux'))

    def test_config_paths_resolve_beside_file_and_cli_wins(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve();config=root/'config.json'
            config.write_text(json.dumps({'sources':['banks'],'library':'user library','output':'exports','validation':'native'}),encoding='utf-8')
            with patch('import_library.prepare',return_value={'installed':False}) as prepare,contextlib.redirect_stdout(io.StringIO()):
                main(['--config',str(config),'--prepare-only','--validation','portable'])
            args=prepare.call_args.args
            self.assertEqual(args[:4],([root/'banks'],root/'exports',root/'user library','portable'))

    def test_source_is_required_and_resume_cannot_change_target(self):
        with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):main([])
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'import-report.json').write_text(json.dumps({'installed':False,'target_library':str(root/'A')}))
            with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):main(['--resume',str(root),'--library',str(root/'B')])

    def test_portable_schema_accepts_standard_and_rejects_bad_fields(self):
        validate(native_fixture('Bass'))
        cases=[('revision',True),('version',True),('kind','bank')]
        for key,value in cases:
            doc=native_fixture();doc[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):validate(doc)
        for key,value in [('createdAt','2026-99-99'),('categories',['invented']),('tags',['Bass','bass'])]:
            doc=native_fixture();doc['metadata'][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):validate(doc)
        doc=native_fixture();doc['sound']['sha256']='0'*64
        with self.assertRaises(ValueError):validate(doc)
        doc=native_fixture();doc['sound']['fine']={'version':1,'values':{}}
        with self.assertRaisesRegex(ValueError,'extension'):validate(doc)

    def test_share_zip_has_no_user_data_and_source_launcher_works(self):
        archive=Path(__file__).resolve().parents[1]/'dist/vanix-importer-portable.zip'
        with zipfile.ZipFile(archive) as bundle,tempfile.TemporaryDirectory() as temp:
            names=bundle.namelist()
            self.assertTrue({'vanix-importer.pyz','importer.py','src/import_library.py','run-windows.cmd','run-linux.sh','run-macos.command'}<=set(names))
            self.assertFalse(any(n.endswith('.vanixpreset') or 'current_library' in n or 'import-report' in n for n in names))
            for name in names:
                if name.endswith(('.py','.json','.txt','.cjs')):
                    raw=bundle.read(name)
                    self.assertNotRegex(raw,rb'/(?:Users|home)/[A-Za-z0-9_.-]+/')
            bundle.extractall(temp)
            root=Path(temp);source=root/'banks été';source.mkdir()
            doc=native_fixture('Bass');doc['metadata']['name']='Été Pad';doc['collection']['name']='Vintage Éléments'
            (source/'été.vanixpreset').write_text(json.dumps(doc,ensure_ascii=False),encoding='utf-8')
            result=subprocess.run([sys.executable,str(root/'importer.py'),'--source',str(source),'--prepare-only',
                                   '--output',str(root/'exports'),'--validation','portable'],cwd=root,
                                   env={**os.environ,'PATH':'','PYTHONIOENCODING':'ascii:strict'},capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            report=json.loads((root/'exports/import-report.json').read_text(encoding='utf-8'))
            self.assertTrue(report['native_validation']['portableSchemaValidation'])
            self.assertFalse(report['native_validation']['nativeDocumentValidation'])

if __name__=='__main__':unittest.main()
