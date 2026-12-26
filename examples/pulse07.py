import json,sys,hashlib
from pathlib import Path
import torch
import numpy as np
from beat_this.inference import Audio2Beats
from guitar_poc.song_models import pulse, audio, weights
import benchmark06 as base
p=base.ROOT
z=Path('output/bench07')
extra=json.loads(Path("evaluation/v07-split.json").read_bytes())["new"]
with torch.inference_mode():
    torch.set_num_threads(6)
    tracker=Audio2Beats(str(weights('final0.ckpt',Path('output/sources'))),'cuda')
    for name in base.PLAN['gaps']+base.PLAN['dev']+base.PLAN['test']+['Jasmine','Sunny','RedBean']+extra:
        f=p/(name+'.wav')
        if not f.exists():
            f=base.DATA/'guitarset'/(name+'_mic.wav')
        r=json.loads(((z if name in extra else p)/'direct'/(name+'.json')).read_bytes())
        assert r['source_sha256']==hashlib.sha256(f.read_bytes()).hexdigest()
        beats,down,w=pulse(tracker,audio(f,22050))
        assert np.array_equal(down,np.array(r['downbeats'])) and np.array_equal(beats,np.array(r['beats'])),name
        (z/(name+'.strength')).write_text(json.dumps(w))
        print(name,len(w),flush=True)
