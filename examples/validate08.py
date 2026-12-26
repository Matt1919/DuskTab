"""Select a single decoder operating point on player 04. Never open test labels."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from guitar_poc.neural import infer,candidates,select,MODEL,STEP,LOW
from data08 import OUT
from collections import Counter
from benchmark06 import matched


def basic_cache(data,name):
    cache = OUT/(name+'.basic')
    if not cache.exists():
        import soundfile as sf
        import soxr
        from guitar_poc.pitch import guitar_notes
        x,s = sf.read(data/'guitarset'/(name+'_mic.wav'),dtype='float32')
        cache.write_text(json.dumps(guitar_notes(soxr.resample(x,s,16000),Path('output/sources'))))
    return json.loads(cache.read_bytes())


def validate(data):
    cases = []
    for name in json.loads(Path('evaluation/v08-split.json').read_bytes())['validation']:
        with np.load(OUT/(name+'.npz')) as z:
            pred = infer(z['x'])
            basics = basic_cache(data,name)
            rows = candidates(pred,basics,40)
            cases.append((rows,z['notes'][:,:2].tolist()))
    trials = []
    for weight in [0,.2,.4,.6,.8,1.,1.4]:
        for threshold in np.arange(.25,.86,.05)*(1+weight*.62):
            c = Counter()
            for rows,ref in cases:
                keep,score = select(rows,weight,threshold)
                notes = [(STEP*int(rows[0][i]),LOW+int(rows[1][i])) for i in keep]
                c.update(k for _,k,_ in matched(ref,notes,.05))
            f1 = 2*c['hit']/(2*c['hit']+c['miss']+c['extra'])
            trials.append(dict(weight=weight,threshold=round(float(threshold),6),f1=round(f1,6),**c))
        print(max(trials[-13:],key=lambda t:t['f1']),flush=True)
    best = max(trials,key=lambda t:(t['f1'],t['hit']))
    (OUT/'validation.json').write_text(json.dumps(trials,indent=2))
    settings = dict(sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),weight=best['weight'],threshold=best['threshold'])
    MODEL.with_suffix('.json').write_text(json.dumps(settings,indent=2)+'\n')
    print('Selected',settings)


if __name__=='__main__':
    validate(Path(sys.argv[1]))
