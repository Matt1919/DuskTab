import unittest

import numpy as np

from guitar_poc.expression import analyze, phrase_levels


class ExpressionTests(unittest.TestCase):
    def test_phrase_levels_10ms_with_partial_last_block(self):
        x = np.r_[np.ones(160), np.zeros(160), np.full(40, .5)]
        self.assertEqual(phrase_levels(x, 16000), [0., -70., -6.])
        self.assertEqual(phrase_levels(x*.01, 16000), phrase_levels(x, 16000))
        self.assertEqual(phrase_levels([], 16000), [])

    def test_separate_releases_and_dynamics_on_simultaneous_notes(self):
        t = np.arange(24000) / 24000
        loud = np.sin(2*np.pi*440*t) * (t >= .1) * (t < .43)
        soft = .19*np.sin(2*np.pi*329.628*t) * (t >= .1) * np.exp(-.4*t)
        controls = analyze(loud+soft, 24000, [(.1, 69, .8), (.1, 64, .32)])
        stop, strong, kind = controls['1000-69']
        sustain, weak, other = controls['1000-64']
        self.assertEqual(kind, 'damped')
        self.assertAlmostEqual(stop, .33, delta=.06)
        self.assertEqual(other, 'ring')
        self.assertGreater(sustain, .32)
        self.assertTrue(.24 <= weak < strong <= 1.2)

    def test_same_pitch_next_attack_and_end_of_recording_limit_holds(self):
        t = np.arange(16000) / 16000
        x = np.sin(2*np.pi*440*t)
        controls = analyze(x, 16000, [(0, 69, .6), (.25, 69, .8), (.98, 69, .7)])
        self.assertEqual([controls[k][0] for k in ('0-69', '2500-69', '9800-69')],
                         [.25, .73, .02])

    def test_graceful_fallback(self):
        notes = [(0., 69, .5)]
        self.assertEqual(analyze(np.zeros(16000), 16000, notes), {})
        self.assertEqual(analyze(np.ones(10), 16000, []), {})
        self.assertEqual(analyze(np.ones(10), 16000, [(.5, 69, .1)]), {})
        with self.assertRaises(ValueError):
            analyze([np.nan], 16000, notes)
