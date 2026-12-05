"""Synthetic AN200 controls anchored to Yamaha's named MIDI table fields."""
import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from convert_batch import bulk
from legacy_formats import adapt_voice, modify_scene


class AN200OverlayTests(unittest.TestCase):
    def scene(self):
        value = bytearray([85] * 116)
        value[0x29:0x2d] = bytes([100, 80, 60, 37])
        return value

    def overlay(self, balance=64):
        value = bytearray(range(24))
        value[0:2] = bytes([0, 84])
        value[13] = 37
        value[14] = 2
        value[16] = 25
        value[17:19] = bytes([1, 32])
        value[19] = balance
        value[21:24] = bytes([64, 0, 0])
        return value

    def test_named_overlay_controls_and_unrelated_bytes(self):
        # AN200 tables 1-10/1-11 -> AN1x table 1-4, hex scene offsets.
        source = self.scene()
        mod = self.overlay()
        expected = bytearray(source)
        expected[0x0a:0x0c] = mod[0:2]   # LFO1 speed
        expected[0x3a:0x3e] = mod[2:6]   # amplifier ADSR
        expected[0x2d:0x31] = mod[6:10]  # filter ADSR
        expected[0x07] = mod[10]         # portamento
        expected[0x10] = mod[11]         # sync pitch
        expected[0x14] = mod[12]         # FM depth
        expected[0x2c] = mod[13]         # noise
        expected[0x32] = mod[14]         # filter type
        expected[0x33] = mod[15]         # cutoff
        expected[0x34] = mod[16]         # resonance
        expected[0x35:0x37] = mod[17:19] # FEG depth
        expected[0x3f] = mod[20]         # volume
        actual = bytearray(source)
        modify_scene(actual, mod, set())
        self.assertEqual(actual, expected)
        self.assertEqual(source, self.scene())

    def test_balance_targets_only_the_two_oscillators(self):
        # Manual endpoints: raw 0 = VCO1 only, 64 = neutral, 127 = VCO2 only.
        # Intermediate values specify this importer's provisional linear rule.
        for balance, levels in [(0, (100, 0)), (32, (100, 40)),
                                (64, (100, 80)), (96, (49, 80)),
                                (127, (0, 80))]:
            with self.subTest(balance=balance):
                scene = self.scene()
                warnings = set()
                modify_scene(scene, self.overlay(balance), warnings)
                self.assertEqual(tuple(scene[0x29:0x2b]), levels)
                self.assertEqual(scene[0x2b], 60, 'ring modulation must not change')
                self.assertEqual(scene[0x2c], 37)
                self.assertEqual(any('balance' in w and 'approximat' in w
                                     for w in warnings), balance != 64)

    def test_both_voice_scenes_receive_their_own_overlay(self):
        payload = bytearray(1864)
        payload[1640:1756] = self.scene()
        payload[1640 + 117] = 64  # octave neutral
        payload[1640 + 119] = 5   # default LFO2 wave
        payload[1640 + 121] = 3   # FM default
        original = bytes(payload)
        warnings = set()
        output = adapt_voice(original, {0x40: self.overlay(0),
                                       0x41: self.overlay(127)}, warnings)
        self.assertEqual(len(output), 1942)
        self.assertEqual(tuple(output[1640 + 0x29:1640 + 0x2c]), (100, 0, 60))
        self.assertEqual(tuple(output[1756 + 0x29:1756 + 0x2c]), (0, 80, 60))
        self.assertEqual(bytes(payload), original)

    def test_unsupported_overlay_controls_still_report_loss(self):
        for offset in (21, 22, 23):
            with self.subTest(offset=offset):
                mod = self.overlay()
                mod[offset] = 1
                warnings = set()
                modify_scene(self.scene(), mod, warnings)
                self.assertTrue(any('pan/effect' in w for w in warnings))

    def test_source_and_copied_bundle_convert_synthetic_an200(self):
        project = Path(__file__).resolve().parents[1]
        payload = bytearray(1864)
        payload[:10] = b'TestBass  '
        payload[1640 + 0x29:1640 + 0x2d] = bytes([100, 80, 60, 37])
        payload[1640 + 117] = 64
        payload[1640 + 119] = 5
        payload[1640 + 121] = 3
        data = (bulk([0x20, 0, 0], bytes(payload)) +
                bulk([0x40, 0, 0], self.overlay(0)) +
                bulk([0x41, 0, 0], self.overlay(127)))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'Synthetic.an2'
            source.write_bytes(data)
            portable = root / 'importer.pyz'
            portable.write_bytes((project / 'vanix-importer.pyz').read_bytes())
            for label, script in [('source', project / 'import_library.py'),
                                  ('bundle', portable)]:
                with self.subTest(entrypoint=label):
                    run = root / label
                    result = subprocess.run(
                        [sys.executable, str(script), '--source', str(source),
                         '--output', str(run), '--library', str(root / 'unused'),
                         '--validation', 'portable', '--prepare-only'],
                        cwd=root, env={**os.environ, 'PATH': ''},
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    report = json.loads((run / 'import-report.json').read_text())
                    self.assertEqual(report['presets'], 1)
                    self.assertFalse(report['installed'])
                    docs = list((run / 'library').rglob('*.vanixpreset'))
                    self.assertEqual(len(docs), 1)
                    doc = json.loads(docs[0].read_text())
                    raw = base64.b64decode(doc['sound']['data'])[9:1951]
                    self.assertEqual(tuple(raw[1640 + 0x29:1640 + 0x2c]), (100, 0, 60))
                    self.assertEqual(tuple(raw[1756 + 0x29:1756 + 0x2c]), (0, 80, 60))
                    self.assertIn('unmeasured linear attenuation', doc['metadata']['comments'])
            self.assertEqual(source.read_bytes(), data)
            self.assertFalse((root / 'unused').exists())


if __name__ == '__main__':
    unittest.main()
