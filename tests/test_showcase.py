"""Regression checks for the three public studies and their guitar samples."""
import base64
import io
import json
from pathlib import Path
import re
import unittest

import soundfile as sf

from guitar_poc import __version__

ROOT = Path(__file__).resolve().parents[1]


class PublicStudies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = (ROOT / 'play/index.html').read_text(encoding='utf-8')
        data = page.split('<script id="data" type="application/json">', 1)[1].split('</script>', 1)[0]
        cls.songs = json.loads(data)

    def test_home_links_match_public_studies(self):
        home = (ROOT / 'index.html').read_text(encoding='utf-8')
        links = re.findall(r'<a class="demo" href="play/index.html#([^"]+)"', home)
        self.assertEqual(links, ['red-river', 'farewell', 'greensleeves'])
        self.assertEqual([song['study'] for song in self.songs], links)
        self.assertEqual([song['title'] for song in self.songs], ['Red River Valley', '送别', 'Greensleeves'])
        self.assertEqual([(song['meter'], len(song['bars'])) for song in self.songs],
                         [(4, 16), (4, 16), (3, 32)])
        self.assertAlmostEqual(self.songs[2]['bpm'], 114)

    def test_sample_banks(self):
        from guitar_poc.chart import offline_banks
        banks = json.loads(offline_banks())
        self.assertEqual(set(banks), {'steel', 'nylon', 'clean'})
        for name, bank in banks.items():
            with self.subTest(bank=name):
                self.assertEqual(set(map(int, bank)), set(range(38, 85)))
                for rows in bank.values():
                    velocities = set()
                    for low, high, encoded in rows:
                        velocities.update(range(low, high + 1))
                        info = sf.info(io.BytesIO(base64.b64decode(encoded, validate=True)))
                        self.assertEqual((info.format, info.samplerate, info.channels), ('FLAC', 24000, 1))
                        self.assertGreater(info.frames, 100)
                    self.assertTrue(set(range(1, 128)).issubset(velocities))

    def test_self_contained_guitar_studies(self):
        for song in self.songs:
            with self.subTest(study=song['study']):
                self.assertEqual(song['version'], __version__)
                self.assertEqual(song['scene'], 'solo')
                self.assertEqual(song['recognition']['attack_review']['model'], 'guitar08')
                self.assertTrue(song['performance'])
                self.assertFalse(song['lyrics'])
                self.assertIn('synthesized study', song['credit'])
                kind, encoded = song['recording'].split(',', 1)
                self.assertEqual(kind, 'data:audio/mpeg;base64')
                audio = sf.info(io.BytesIO(base64.b64decode(encoded, validate=True)))
                self.assertEqual(audio.format, 'MP3')
                self.assertAlmostEqual(audio.duration, song['duration'], delta=0.15)
