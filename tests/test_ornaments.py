import unittest

import numpy as np

from guitar_poc.live_ornaments import for_chart
from guitar_poc.ornaments import analyze_ornaments


class OrnamentTests(unittest.TestCase):
    rate = 16000

    def example(self, mode):
        t = np.arange(self.rate*2)/self.rate
        a, b = (64, 62) if mode == 'pull' else (62, 64)
        notes = [(.25, a, .45), (.7, b, .6)]
        p = np.where(t < .7, a, b)
        if mode == 'slide':
            p = a + (b-a)*np.clip((t-.61)/.09, 0, 1)
        if mode in ('static', 'vibrato'):
            notes = [(.05, a, 1.4)]
            depth = .16 if mode == 'vibrato' else 0.
            p = a + depth*np.sin(2*np.pi*5.5*t)
        phase = np.cumsum(440*2**((p-69)/12))*2*np.pi/self.rate
        x = sum(np.sin(h*phase)/h for h in range(1, 5)) * np.exp(-t*.48)
        if mode == 'gap':
            x[(t > .6) & (t < .7)] = 0
        return x, notes

    def test_glide_and_quiet_step(self):
        for mode in ('slide', 'hammer', 'pull'):
            with self.subTest(mode=mode):
                x, notes = self.example(mode)
                moves = analyze_ornaments(x, self.rate, notes)
                self.assertEqual([m['kind'] for m in moves.values()], [mode])

    def test_vibrato_and_steady_sustain(self):
        x, notes = self.example('vibrato')
        v = analyze_ornaments(x, self.rate, notes)['500-62']
        self.assertEqual(v['kind'], 'vibrato')
        self.assertAlmostEqual(v['hz'], 5.5, delta=.3)
        self.assertTrue(0 < v['cents'] <= 21)
        x, notes = self.example('static')
        self.assertFalse(analyze_ornaments(x, self.rate, notes))

    def test_no_sound_or_ambiguous_attack(self):
        x, notes = self.example('gap')
        self.assertFalse(analyze_ornaments(x, self.rate, notes))
        self.assertFalse(analyze_ornaments(x*0, self.rate, notes))
        x, notes = self.example('slide')
        notes.append((.701, 50, .15))
        self.assertFalse(analyze_ornaments(x, self.rate, notes))

    def test_overlapping_prior_note_before_upload_fingering(self):
        x, notes = self.example('pull')
        notes[0] = (.25, 64, .65)
        self.assertFalse(analyze_ornaments(x, self.rate, notes))
        hints = for_chart(x, self.rate, notes, {})
        self.assertEqual(hints['2500-64/7000-62']['kind'], 'pull')
        self.assertFalse(for_chart(x, self.rate, notes, {'2500-64': [.2]}))
