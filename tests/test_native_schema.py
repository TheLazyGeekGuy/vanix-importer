import json,subprocess,tempfile,unittest
from pathlib import Path
from test_organize import preset
from preset_filenames import preset_filename
from vanix_categories import NATIVE_CATEGORIES
from platform_paths import native_bundle

def native_fixture(name='Fixture'):
    doc=preset(name)
    doc['revision']=doc['id'];doc['collection']={'id':doc['id'],'name':'Fixture bank'}
    doc['origin'].update(bank=0,collectionId=doc['id'],sourceFile='Fixture.syx')
    doc['metadata'].update(author='',comments='',createdAt=None,modifiedAt=None)
    return doc

class NativeSchemaTests(unittest.TestCase):
    def run_validator(self,documents):
        bundle=native_bundle()
        if not bundle:self.skipTest('Native vendor bundle unavailable')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for n,doc in enumerate(documents):
                (root/preset_filename(str(n),doc['id'])).write_text(json.dumps(doc))
            result=subprocess.run(['node',str(Path(__file__).resolve().parents[1]/'validate_native.cjs'),str(root),str(bundle)],capture_output=True,text=True)
            return result.returncode,result.stdout+result.stderr

    def test_all_native_category_identifiers_are_accepted(self):
        documents=[]
        for n,(category,label) in enumerate(NATIVE_CATEGORIES.items()):
            doc=native_fixture('Valid'+str(n));doc['metadata']['categories']=[category];doc['metadata']['tags']=[label];documents.append(doc)
        code,text=self.run_validator(documents);self.assertEqual(code,0,text)
        self.assertIn('"nativeDocumentValidation":true',text)

    def test_invented_category_is_rejected(self):
        doc=native_fixture();doc['metadata']['categories']=['custom-french-family']
        code,text=self.run_validator([doc]);self.assertNotEqual(code,0);self.assertIn('Unsupported preset category',text)

    def test_duplicate_tags_rejected_by_vendor_schema(self):
        doc=native_fixture();doc['metadata']['tags']=['Bass','bass']
        code,text=self.run_validator([doc]);self.assertNotEqual(code,0);self.assertIn('Duplicate tags',text)

    def test_wrong_date_and_sound_checksum_are_rejected(self):
        doc=native_fixture();doc['metadata']['createdAt']='2026-99-99'
        code,text=self.run_validator([doc]);self.assertNotEqual(code,0);self.assertIn('creation date',text)
        doc=native_fixture();doc['sound']['sha256']='0'*64
        code,text=self.run_validator([doc]);self.assertNotEqual(code,0);self.assertIn('sound checksum failed',text)
