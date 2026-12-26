import importlib.util
import json
from pathlib import Path
import unittest
import numpy as np

from guitar_poc.neural import decode, infer, transcribe
from guitar_poc.spectrum import features


class NeuralTests(unittest.TestCase):
    def test_spectrum_constants_and_silent_input(self):
        x = features(np.zeros(16000))
        self.assertEqual(x.shape,(50,51,27))
        self.assertTrue(np.isfinite(x).all())
        with self.assertRaises(ValueError):
            features(np.array([np.nan]))

    def test_independent_repick_and_duration(self):
        logits = np.zeros((50,51,8),dtype='f')
        logits[4:40,7,1] = .95
        logits[[4,17],7,0] = .94
        logits[:,7,3] = 7.
        notes,extra = decode(logits,[],'solo',.25,.65)
        self.assertEqual([n[0] for n in notes],[.08,.34])
        self.assertAlmostEqual(notes[0][4],.26)
        self.assertEqual(extra['recovered'],[[.08,45],[.34,45]])
        self.assertGreater(extra['string_probs'][0][3],.99)

    def test_drop_d_basic_support_and_duplicate(self):
        pred = np.zeros((40,51,8),'f')
        pred[10,0,0] = .95
        pred[10,0,1] = .98
        note = [[.222,38,.85,.8,.2]]
        self.assertFalse(decode(pred,note,'solo',.2,.5)[0])
        self.assertEqual(len(decode(pred,note,'drop_d',.2,.5)[0]),1)

    def test_mixed_routing(self):
        x = np.zeros(16000)
        for scene in ('mix','band','electric','folk'):
            self.assertEqual(transcribe([],x,scene),([],{}))

    def test_detuned_bass_does_not_need_network_confirmation(self):
        from guitar_poc.neural import reconcile
        pred = np.zeros((50,51,8),dtype='f')
        model = dict(weight=.2,threshold=.9554,guard=dict(weights=[0.]*21,bias=-9.))
        basic = [[.2,38,.38,.4,.4]]
        x = np.sin(2*np.pi*73.42*np.arange(16000)/16000)
        notes,details = reconcile(pred,basic,x,'drop_d',model)
        self.assertEqual([n[1] for n in notes],[38])
        self.assertEqual(details['attack_review']['model'],'guitar08')
        self.assertEqual(reconcile(pred,basic,x,'solo',model)[0],[])

    @unittest.skipUnless(importlib.util.find_spec('onnxruntime'),'optional chart dependencies')
    def test_export_and_chunk_equivalence(self):
        x = features(np.random.default_rng(8).normal(size=320*230))
        a,b = infer(x),infer(x,block=51)
        self.assertEqual(a.shape,(230,51,8))
        np.testing.assert_allclose(a,b,atol=2e-5)
        self.assertEqual(transcribe([],np.zeros(32000),'solo')[0],[])

    def test_split(self):
        root = Path(__file__).resolve().parents[1]/'evaluation'
        s = json.loads((root/'v08-split.json').read_bytes())
        self.assertEqual([len(s[k]) for k in ['train','validation','blind']],[172,42,12])
        prior = {name for v in ('06','07') for subset in json.loads(
            (root/f'v{v}-split.json').read_bytes()).values() for name in subset}
        train,valid,blind = [set(s[k]) for k in ('train','validation','blind')]
        self.assertFalse(prior & (train|valid|blind))
        self.assertFalse({x[:2] for x in train} & {x[:2] for x in valid|blind})
        self.assertFalse({x[:2] for x in valid} & {x[:2] for x in blind})
        families = lambda part:{x.split('_')[1].split('-')[0] for x in part}
        self.assertFalse(families(blind) & families(train|valid))
