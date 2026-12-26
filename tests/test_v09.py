import csv
import json
from pathlib import Path
import unittest

from guitar_poc.neural import available, variant_path
from guitar_poc.refine import clean, revise_grid


def clip(first, **flags):
    notes = first + [[3+i, 59, .9, .6, .3] for i in range(8)]
    return dict(guitar_notes=notes, attack_review=flags,
                recovered=[row[:2] for row in notes],
                string_probs=[row[:2]+[[1, 0, 0, 0, 0, 0]] for row in notes])


class AcousticTests(unittest.TestCase):
    def test_weak_repeat_rejoins_sustain_without_mutating_input(self):
        raw = clip([[0, 60, .9, .8, .23], [.25, 60, .64, .6, .2],
                    [.48, 60, .86, .6, .2]])
        result = clean(raw)
        self.assertEqual(raw['guitar_notes'][0][4], .23)
        self.assertEqual(result['guitar_notes'][0][4], .45)
        self.assertEqual(result['attack_review']['weak_repeat'], 1)
        for key in ('recovered', 'string_probs', 'guitar_notes'):
            self.assertEqual([row[0] for row in result[key][:2]], [0, .48])
            self.assertEqual(len(result[key]), 10)

    def test_weak_partial_and_real_octave(self):
        result = clean(clip([[0, 40, .92, .8, .2], [.02, 52, .6, .5, .2],
                             [.21, 40, .6, .6, .2], [1, 40, .95, .8, .2],
                             [1.02, 52, .84, .5, .2]]))
        self.assertEqual(result['attack_review']['weak_partial'], 1)
        self.assertEqual([n[1] for n in result['guitar_notes'][:4]], [40, 40, 40, 52])

    def test_bypass_dense_or_single_voice(self):
        for flag in ('single', 'dense'):
            raw = clip([[0, 60, .95, .7, .2], [.21, 60, .62, .6, .2]], **{flag: True})
            self.assertIs(clean(raw), raw)

    def test_half_time_grid_repair_and_stable_grid(self):
        raw = dict(beats=list(range(48)), downbeats=list(range(0, 48, 2)),
                   guitar_notes=[], duration=48)
        bars = [list(range(i, i+5)) for i in range(0, 48, 4)]
        fixed, meter = revise_grid(raw, bars, 4)
        self.assertEqual((meter, len(fixed)), (4, 24))
        self.assertEqual(fixed[0], [0, .5, 1, 1.5, 2])
        self.assertEqual(fixed[-1][-1], 48)
        self.assertEqual(revise_grid(raw, fixed, 4), (fixed, 4))
        self.assertEqual(revise_grid(dict(raw, downbeats=[]), bars, 3), (bars, 3))

    def test_variants_use_only_known_checkpoints(self):
        self.assertEqual(variant_path('A'), variant_path('B'))
        self.assertEqual(available()[:2], ['A', 'B'])
        self.assertEqual(variant_path('C'), Path('output/train09/C/model.onnx'))
        with self.assertRaises(ValueError):
            variant_path('../other')


class ProtocolTests(unittest.TestCase):
    def test_split_and_pooled_results_match_published_counts(self):
        root = Path(__file__).resolve().parents[1] / 'evaluation'
        spec = json.loads((root / 'v09-design.json').read_bytes())
        results = json.loads((root / 'v09-results.json').read_bytes())
        with (root / 'v09-tracks.csv').open(encoding='utf-8-sig', newline='') as f:
            tracks = list(csv.reader(f))[1:]
        ids = set(spec['holdout'])
        self.assertEqual((len(set(spec['training'])), len(ids)), (20, 5))
        self.assertFalse(ids.intersection(spec['training']))
        new = [row for row in tracks if row[2] in ids]
        self.assertEqual({row[2] for row in new}, ids)
        self.assertEqual(len(new), 5)
        for i, arm in enumerate('ABCD'):
            tp, fp, fn = [sum(int(r[5 + i*10 + j]) for r in new) for j in range(3)]
            self.assertAlmostEqual(200*tp/(2*tp + fp + fn), results['new'][arm]['f1'])
