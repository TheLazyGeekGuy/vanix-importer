"""Keep public source trees separate from operational library data."""
import re,subprocess,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class PublicationTests(unittest.TestCase):
    def tracked(self):
        result=subprocess.run(['git','ls-files','-z'],cwd=ROOT,capture_output=True,check=True)
        files=[Path(n) for n in result.stdout.decode().split('\0') if n]
        self.assertTrue(files,'Stage the reviewed source files before publication checks')
        return files

    def test_only_source_documentation_and_examples_are_tracked(self):
        allowed={'.py','.cjs','.md','.txt','.json','.toml','.command','.sh','.cmd'}
        for path in self.tracked():
            with self.subTest(path=str(path)):
                self.assertTrue(path.suffix in allowed or path.name in {'.gitignore','.gitattributes','LICENSE'})
                self.assertFalse(any(p in {'dist','input','output','converted','backups','__pycache__'} for p in path.parts))
                self.assertNotIn(path.name,{'current_library.json','importer-state.json','bundle-manifest.json','AGENTS.md','CLAUDE.md','GEMINI.md'})
                self.assertLess((ROOT/path).stat().st_size,128*1024)

    def test_no_home_paths_local_volume_paths_or_private_key_material(self):
        for path in self.tracked():
            content=(ROOT/path).read_text(encoding='utf-8')
            with self.subTest(path=str(path)):
                self.assertNotRegex(content,r'/(?:Users|home)/[A-Za-z0-9_.-]+/')
                self.assertNotRegex(content,r'/Volumes/[A-Za-z0-9_. -]+/')
                self.assertNotRegex(content,r'[A-Z]:\\Users\\[A-Za-z0-9_.-]+\\')
                self.assertNotRegex(content,r'-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----')

    def test_commit_identity_is_neutral_if_history_exists(self):
        head=subprocess.run(['git','rev-parse','--verify','HEAD'],cwd=ROOT,capture_output=True)
        if head.returncode:self.skipTest('No initial commit yet')
        log=subprocess.check_output(['git','log','--format=%an|%ae|%cn|%ce'],cwd=ROOT,text=True)
        expected='VANIX Importer contributors|contributors@example.invalid|VANIX Importer contributors|contributors@example.invalid'
        self.assertTrue(all(line==expected for line in log.splitlines()))

if __name__=='__main__':unittest.main()
