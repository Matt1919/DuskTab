"""Fit the optional second-stage attack verifier using only the calibration split."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
import soundfile as sf
import soxr
from guitar_poc.attacks import evidence
from guitar_poc.pitch import guitar_notes


def fit(data, models, names=None):
    x, y = [], []
    for name in names or json.loads(Path('evaluation/v07-split.json').read_bytes())['calibration']:
        audio, rate = sf.read(data/'guitarset'/(name+'_mic.wav'),dtype='float32')
        track = soxr.resample(audio,rate,16000)
        notes = guitar_notes(track,models)
        annotations = json.loads((data/'annotations'/(name+'.jams')).read_bytes())['annotations']
        truth = [(v['time'],round(v['value'])) for a in annotations if a['namespace']=='note_midi'
                 for v in a['data']]
        # Match closest proposal first; a second proposal can't inherit its label.
        target = np.zeros(len(notes))
        for t,p in sorted(truth):
            match = min([(abs(t-r[0]),i) for i,r in enumerate(notes)
                         if p==r[1] and abs(t-r[0])<=.05 and not target[i]], default=None)
            if match:
                target[match[1]] = 1
        x.extend(evidence(notes,track))
        y.extend(target)
    x, y = np.array(x), np.array(y)
    mean, scale = x.mean(0), x.std(0).clip(.01)
    a = np.column_stack([np.ones(len(y)), (x-mean)/scale])
    def loss(w):
        score = a@w
        penalty = 3*w
        penalty[0] = 0
        return ((np.logaddexp(0,score)-score*y).sum()+.5*w@penalty, a.T@(expit(score)-y)+penalty)
    result = minimize(loss,np.zeros(a.shape[1]),jac=True,method='L-BFGS-B')
    assert result.success
    weights = result.x[1:]/scale
    print(len(x), int(y.sum()), 'positive proposals')
    print('BIAS =',round(float(result.x[0]-mean@weights),6))
    print('WEIGHTS =',weights.round(6).tolist())
    return dict(weights=weights.round(6).tolist(),bias=round(float(result.x[0]-mean@weights),6))


if __name__=='__main__':
    fit(Path(sys.argv[1]),Path(sys.argv[2]))
