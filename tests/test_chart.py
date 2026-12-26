import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import soundfile as sf

from guitar_poc.chart import generate, write_chart
from guitar_poc.lyrics import ctc_path, parse_lrc
from guitar_poc.score import LABELS, SHAPES, shape, build_score, recommend_capo


def example():
    post = np.zeros((200, 25))
    post[:100, LABELS.index('G')] = 1
    post[100:, LABELS.index('Am')] = 1
    return dict(duration=10., beats=np.arange(0, 10, .5).tolist(),
                downbeats=[0, 2, 4, 6, 8], probabilities=post.tolist(),
                chord_step=.05, strokes=[], source_sha256='fixture')


class ChartTests(unittest.TestCase):
    def test_dynamics_and_legacy_cache(self):
        x = example()
        x['strokes'] = [[.03, 'D', .7], [.23, 'U', .91]]
        old = build_score(x)['bars'][0]
        self.assertEqual(old['attacks'][0], {'time': .03, 'level': .5})
        x.update(guitar_db=[-55.]*80+[-12.]*120, level_step=.05)
        first, *_, last = build_score(x)['bars']
        self.assertLess(first['energy'], last['energy'])
        self.assertEqual(first['attacks'][1], {'time': .23, 'level': 0.})

    def test_auto_capo_and_rests(self):
        self.assertEqual(recommend_capo(build_score(example())['bars']), 0)
        section = [{'beats': [{'chord': c} for c in ('N','C','Dm','F','G','Bb')]}]
        # Capo 3 and 5 both require one barre here. Repeating the Dm
        # progression favors 5 because it puts both Dm changes on open Am.
        self.assertEqual(recommend_capo(section), 3)
        section.append({'beats': [{'chord': c} for c in ('C','Dm','F','G')]})
        self.assertEqual(recommend_capo(section), 5)
        self.assertEqual(recommend_capo([{'beats': [{'chord':'N'}]}]), 0)

    @unittest.skipUnless(shutil.which('node'), 'Node required to run the offline arranger')
    def test_browser_arranger(self):
        x = example()
        x.update(guitar_db=[-55.]*80+[-12.]*120, level_step=.05)
        x['strokes'] = [[i/8+.025, 'DUXD'[i%4], .75] for i in range(80)]
        script = Path(__file__).with_name('test_arranger.cjs')
        subprocess.run(['node', str(script)], check=True, input=json.dumps(build_score(x)), text=True)

    def test_fingerings_and_capo(self):
        for i, symbol in enumerate(LABELS[:-1]):
            for capo in range(13):
                fingering = SHAPES[LABELS.index(shape(symbol, capo))]
                pitches = {(p+int(f)+capo) % 12 for f, p in
                           zip(fingering, [40, 45, 50, 55, 59, 64]) if f != 'x'}
                self.assertEqual(pitches, {(i//2+d) % 12 for d in [0, 4-i%2, 7]}, (symbol, capo))
        self.assertEqual(shape('Dm', 5), 'Am')
        self.assertEqual(shape('N', 5), 'N')

    def test_chord_change_within_bar_and_empty_guitar(self):
        c = build_score(example())
        self.assertEqual((c['meter'], c['bpm'], len(c['bars'])), (4, 120, 5))
        b = c['bars'][2]
        self.assertEqual([t['chord'] for t in b['beats']], ['G', 'G', 'Am', 'Am'])
        self.assertTrue(b['suggested'])
        self.assertEqual((b['observed'], b['pattern']), ('--------', 'D-D-D-D-'))

    def test_sixteenths_and_weakest_duplicate(self):
        x = example()
        x['strokes'] = [[i/8, 'DU'[i%2], .75] for i in range(16)]
        x['strokes'].insert(1, [.02, 'U', .31])
        first = build_score(x)['bars'][0]
        self.assertEqual(first['observed'], 'DU'*8)
        self.assertEqual(first['subdivision'], 4)
        self.assertFalse(first['suggested'])

    def test_doubled_and_missing_beats(self):
        x = example()
        x['downbeats'] = [0, 2, 2.25, 4, 8]
        x['beats'] = sorted([v for v in x['beats'] if v != 6] + [2.25, 2.75])
        c = build_score(x)
        self.assertEqual([b['start'] for b in c['bars']], [0, 2, 4, 6, 8])

    def test_three_four_time_and_silent_gap(self):
        x = example()
        x['downbeats'] = np.arange(0, 10, 1.5).tolist()
        x['probabilities'][:30] = [[0]*24+[1]]*30
        c = build_score(x)
        self.assertEqual(c['meter'], 3)
        self.assertEqual(c['bars'][0]['pattern'], '------')
        self.assertEqual(c['bars'][-1]['end'], 10.)

    def test_no_estimated_pulse(self):
        x = example()
        x['beats'] = []
        with self.assertRaises(ValueError):
            build_score(x)

    def test_lrc_multitag_and_repeated_letters(self):
        rows = parse_lrc('[00:04.20][00:01.10]测试\n[01:00]a', 8.)
        self.assertEqual([x['time'] for x in rows], [1.1, 4.2])
        with self.assertRaises(ValueError):
            parse_lrc('bad lyrics', 3.)
        scores = np.log(np.eye(3)[[0, 1, 0, 1, 2]]+.001)
        np.testing.assert_array_equal(ctc_path(scores, [1, 1, 2]), [1, 3, 4])

    def test_portable_sheet_and_reuse_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/'tone.wav'
            sf.write(path, .05*np.sin(2*np.pi*220*np.arange(160000)/16000), 16000)
            write_chart(path, root, example(), '</script><b>test</b>', capo=2)
            page = (root/'index.html').read_text(encoding='utf8')
            self.assertNotIn('</script><b>test', page)
            self.assertNotIn('__SCORE__', page)
            for key in ('__ARRANGER__', '__PLAYER__', '__GUITAR__'):
                self.assertNotIn(key, page)
            self.assertIn('function guitarVoice', page)
            self.assertIn('id="fidelity"', page)
            bank_data = page.split('<script id="timbres" type="application/json">')[1].split('</script>')[0]
            self.assertEqual(set(json.loads(bank_data)), {'steel', 'nylon', 'clean'})
            self.assertIn('Copyright 2008 Gary Campion', page)
            self.assertIn('PolyForm Noncommercial License', page)
            self.assertIn('data:audio/mpeg;base64,', page)
            self.assertEqual(json.loads((root/'chart.json').read_bytes())['bars'][0]['beats'][0]['shape'], 'F')
            args = SimpleNamespace(input=path, reuse=root/'analysis.json', out=root/'new',
                                   lyrics=None, guitar=None)
            with self.assertRaisesRegex(ValueError, 'another recording'):
                generate(args)
