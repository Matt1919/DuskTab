import unittest
from unittest.mock import patch
import numpy as np

from guitar_poc.attacks import evidence, verify
from guitar_poc.performance import select_attacks
from guitar_poc.score import grid
from guitar_poc.extensions import refine
from guitar_poc.score import LABELS
from guitar_poc.studio import checked_level


def notes(pitches):
    return [[time, m, .91,.8,.31] for time in (.1,.6) for m in pitches]


class AttackTests(unittest.TestCase):
    def test_boundary_and_highest_harmonic(self):
        x = np.zeros(16000)
        data = [[0,38,.6,.6,.2],[.999,88,.8,.65,.1]]
        result = evidence(data,x)
        self.assertEqual(result.shape,(2,21))
        self.assertTrue(np.isfinite(result).all())
        self.assertEqual(verify([], x,'solo'),([],{}))
        self.assertEqual(verify(data,x,'band'),(data,{}))

    def test_tail_is_not_a_new_strike(self):
        axis = np.arange(16000)/16000
        x = np.sin(2*np.pi*220*axis)
        proposed=[[.1,57,.95,.9,.7],[.8,57,.56,.66,.2]]
        result,extra=verify(proposed,x,'solo')
        self.assertEqual(extra['attack_review']['echo'],1)
        self.assertEqual(len(result),1)
        self.assertAlmostEqual(result[0][-1],.9)
        self.assertEqual(proposed[0][-1],.7)

    def test_protect_loud_real_octaves(self):
        axis=np.arange(16000)/16000
        x=np.sin(2*np.pi*220*axis)+np.sin(2*np.pi*440*axis)
        data=notes([57,69])
        result,_=verify(data,x,'solo')
        self.assertEqual(result,data)

    def test_recovery_is_explicit_and_tuning_specific(self):
        data=[[.03,38,.44,.39,.35]]
        x=np.zeros(16000)
        with patch('guitar_poc.attacks.evidence',return_value=np.ones((1,21))*.3), \
             patch('guitar_poc.attacks.WEIGHTS',np.zeros(21)),patch('guitar_poc.attacks.BIAS',0):
            result,extra=verify(data,x,'drop_d')
        raw=dict(guitar_notes=result,**extra)
        self.assertEqual(extra['recovered'],[[.03,38]])
        self.assertEqual(select_attacks(raw,'drop_d')[0][0][1],38)
        self.assertFalse(select_attacks(raw,'solo'))


class MeterTests(unittest.TestCase):
    def test_displaced_regular_pulse_has_no_terminal_fragment(self):
        data=dict(duration=16,beats=np.arange(0,16,.5),downbeats=np.arange(1,16,2),scene='solo')
        bars,m=grid(data)
        self.assertEqual(m,4)
        self.assertEqual([b[0] for b in bars],list(range(0,16,2)))
        self.assertEqual(bars[-1][-1],16)

    def test_manual_three_and_continuous_bounds(self):
        data=dict(duration=13,beats=np.arange(0,13,.5),
                  downbeats=[0.,1.5,3.,3.3,4.5,6.,7.5,9.,10.5,12.],scene='solo')
        bars,m=grid(data,3)
        self.assertEqual(m,3)
        self.assertTrue(all(a[-1]==b[0] for a,b in zip(bars,bars[1:])))
        self.assertTrue(all(np.all(np.diff(row)>0) for row in bars))


class ExtensionTests(unittest.TestCase):
    def color(self, label, ns):
        bar=dict(end=1.,beats=[dict(chord=label,time=t) for t in [0.,.5]])
        refine([bar],np.array(ns),LABELS)
        return [b.get('color') for b in bar['beats']]

    def test_seventh_shells_and_ninth(self):
        for name, pitches, quality in [('C',[48,52,58],'7'),('Cm',[48,51,58],'7'),
                                       ('C',[48,52,59],'maj7'),('C',[48,52,58,62],'9')]:
            with self.subTest(name=name,quality=quality):
                self.assertEqual(self.color(name,notes(pitches)),[quality]*2)

    def test_single_passing_note_and_doubled_octave(self):
        ns=notes([48,52,55])+[[.8,59,.9,.9,.3],[.81,71,.9,.9,.3]]
        self.assertEqual(self.color('C',ns),[None,None])
        self.assertEqual(self.color('N',notes([48,52,55])),[None,None])

    def test_new_profile_symbols(self):
        data=dict(enabled=True,barre=False,seconds=.4,missing='root',known=['F#m9','Eb7','C6','Gmaj7'])
        self.assertEqual(checked_level(data),data)
        with self.assertRaises(ValueError):
            checked_level(dict(data,known=['N','C13']))


if __name__=='__main__':
    unittest.main()
