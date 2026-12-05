import copy,unittest
from preset_text import clean_text,sanitize_preset
from test_organize import preset

class PresetTextTests(unittest.TestCase):
    def test_del_and_c0_removed_from_name_only(self):
        doc=preset();doc['metadata']['name']='BrokenName<\x7f';old=copy.deepcopy(doc)
        changes=sanitize_preset(doc)
        self.assertEqual(len(changes),1);self.assertEqual(doc['metadata']['name'],'BrokenName<')
        self.assertEqual(old['sound'],doc['sound']);self.assertEqual(old['id'],doc['id'])
        self.assertEqual(sanitize_preset(doc),[])

    def test_embedded_nuls_do_not_survive_export(self):
        self.assertEqual(clean_text('\x04\x10\0\0\0\0'+'4444'),'4444')

    def test_filename_does_not_keep_del(self):
        from organize_presets import safe_name
        self.assertEqual(safe_name('BrokenName<\x7f'),'BrokenName__')

    def test_valid_notes_and_unicode_are_preserved(self):
        doc=preset();doc['metadata']['name']='Été';doc['metadata']['comments']='  Notes\n\tline 2\r\n'
        before=copy.deepcopy(doc);self.assertEqual(sanitize_preset(doc),[]);self.assertEqual(doc,before)

    def test_repair_does_not_trim_unaffected_fields(self):
        doc=preset();doc['metadata']['name']='Bad\x7f';doc['metadata']['comments']='  important  '
        sanitize_preset(doc);self.assertEqual(doc['metadata']['comments'],'  important  ')

    def test_large_alias_tag_set_is_capped_and_semantic_tags_kept(self):
        doc=preset();doc['metadata']['tags']=['bank:alias-'+str(i) for i in range(100)]+['bass','category:Bass']
        self.assertTrue(sanitize_preset(doc));self.assertEqual(len(doc['metadata']['tags']),32)
        self.assertIn('bass',doc['metadata']['tags']);self.assertIn('category:Bass',doc['metadata']['tags'])

if __name__=='__main__':unittest.main()
