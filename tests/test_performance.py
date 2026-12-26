import unittest
import numpy as np
from guitar_poc.performance import select_attacks, review_harmony, check_repeats
from guitar_poc.score import LABELS


def note(pitch, t=0, confidence=.9):
    return [t, pitch, confidence, confidence, .25]


class PerformanceTests(unittest.TestCase):
    def test_fast_subdivisions_are_recoverable_for_direct_input(self):
        from guitar_poc.score import grid
        raw = dict(duration=6.4,beats=np.arange(0,6.4,.16).tolist(),downbeats=[0.,1.6,3.2,4.8])
        with self.assertRaises(ValueError):
            grid(raw)
        bars,_ = grid(dict(raw,scene='solo'))
        self.assertGreater(len(bars),1)
        self.assertTrue(all(np.all(np.diff(row)>0) for row in bars))

    def test_clean_and_drop_tuning(self):
        raw = dict(guitar_notes=[note(38),note(40),note(60),note(66,.3,.51)])
        self.assertEqual(len(select_attacks(raw,'solo')),2)
        self.assertEqual(len(select_attacks(raw,'folk')),1)
        self.assertEqual(select_attacks(raw,'drop_d')[0][0][1],38)
        self.assertEqual(select_attacks(raw,'solo')[0][0][1],40)

    def test_weak_harmonics_on_electric(self):
        raw = dict(guitar_notes=[note(45),note(57,0,.58),note(64,0,.82)])
        self.assertEqual([r[1] for r in select_attacks(raw,'electric')[0]],[45,64])
        self.assertEqual(len(select_attacks(raw,'solo')[0]),3)

    def test_band_outer_voices_and_limit(self):
        raw = dict(guitar_notes=[note(m) for m in [43,48,52,55,60,67,72]])
        chord = select_attacks(raw,'band')[0]
        self.assertEqual(len(chord),4)
        self.assertEqual((chord[0][1],chord[-1][1]),(43,72))

    def test_repeat_guard_preserves_a_strong_new_attack(self):
        x = np.sin(2*np.pi*220*np.arange(16000)/16000)
        notes = [note(57,.15),note(57,.4,.59),note(57,.65)]
        checked = check_repeats(notes,x)
        self.assertEqual([n[0] for n in checked],[.15,.65])
        self.assertEqual(checked[0][-1],.5)
        self.assertEqual(notes[0][-1],.25)

    def test_no_harmony_from_a_single_melody_note(self):
        bars = [dict(beats=[dict(chord='N',time=0,support=.7)],end=1)]
        melody = select_attacks(dict(guitar_notes=[note(48)]),'solo')
        self.assertFalse(review_harmony(bars,melody,LABELS,'solo'))
        triad = select_attacks(dict(guitar_notes=[note(48),note(52),note(55),note(48,.4)]),'solo')
        self.assertFalse(review_harmony(bars,triad,LABELS,'band'))
        self.assertEqual(review_harmony(bars,triad,LABELS,'solo'),1)
        self.assertEqual(bars[0]['beats'][0]['chord'],'C')
