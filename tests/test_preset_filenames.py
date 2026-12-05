import re,unittest,uuid
from preset_filenames import filename_slug,preset_filename
from preset_text import compact_tag,clean_text

class PortableFilenameTests(unittest.TestCase):
    def test_accents_invisible_controls_and_punctuation(self):
        self.assertEqual(filename_slug(' ÉTÉ\u200b / Cœur\ufeff : Pad\x7f '),'ete-coeur-pad')

    def test_collision_safety_comes_from_identity(self):
        a=preset_filename('Pad:1',uuid.UUID(int=1));b=preset_filename('Pad/1',uuid.UUID(int=2))
        self.assertNotEqual(a,b);self.assertTrue(re.fullmatch(r'[a-z0-9-]+\.vanixpreset',a))

    def test_no_readable_name_has_stable_fallback(self):
        self.assertEqual(filename_slug('\0\u200b***'),'preset')

    def test_tags_are_bounded_in_bytes_and_disambiguated(self):
        a=compact_tag('bank:'+'é'*40+'A');b=compact_tag('bank:'+'é'*40+'B')
        self.assertLessEqual(len(a.encode()),32);self.assertNotEqual(a,b)

    def test_hidden_format_character_removed_from_visible_name(self):
        self.assertEqual(clean_text('Ba\u200bss\ufeff'),'Bass')

if __name__=='__main__':unittest.main()
