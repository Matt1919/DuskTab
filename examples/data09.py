"""Extra onset/sustain examples. No inferred string labels, no evaluation tracks."""
import hashlib,json
from pathlib import Path
import numpy as np
import pretty_midi
import soundfile as sf
import soxr
from guitar_poc.spectrum import features, LOW, HIGH
from gaps09 import ROOT,SPEC
OUT=Path('output/train09')

def prepare(name):
    wav=ROOT/(name+'.wav')
    mid=ROOT/(name+'.mid')
    m=pretty_midi.PrettyMIDI(str(mid))
    notes=sorted((n.start,n.pitch,0,n.end-n.start) for inst in m.instruments for n in inst.notes)
    audio,sr=sf.read(wav,dtype='float32',always_2d=True)
    x=features(soxr.resample(audio.mean(axis=1),sr,16000))
    assert len(notes)>100 and 0<=notes[0][0]<notes[-1][0]<len(x)*.02
    y=np.zeros((*x.shape[:2],3),'f')
    a,b=max(0,round(notes[0][0]*50)-8),round(notes[-1][0]*50)+12
    for t,m,_,d in notes:
        if not LOW<=m<=HIGH:continue
        k=m-LOW
        i=round(t*50)
        y[i:max(i+2,round((t+d)*50)),k,1]=1
        for j,v in ((i-1,.58),(i,1.),(i+1,.58)):
            if 0<=j<len(y):y[j,k,0]=max(y[j,k,0],v)
    assert np.isfinite(x).all()
    np.savez(OUT/(name+'.npz'),x=x[a:b].astype('f2'),y=y[a:b].astype('f2'),notes=notes)
    return dict(notes=len(notes),frames=len(x[a:b]),first=a,sha256=hashlib.sha256(wav.read_bytes()).hexdigest(),
                midi_sha256=hashlib.sha256(mid.read_bytes()).hexdigest())

if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    records={}
    for name in SPEC['training']:
        records[name]=prepare(name)
        print(name,records[name]['notes'],flush=True)
    assert len(set(r['sha256'] for r in records.values()))==len(records)
    assert not set(records).intersection(SPEC['holdout'])
    (OUT/'additional.json').write_text(json.dumps(records,indent=2))
