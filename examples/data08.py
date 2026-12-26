"""Create disjoint splits before reading labels. Never extract blind-test labels here."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf
import soxr
from guitar_poc.spectrum import features, HOP, PITCHES, LOW, HIGH

OUT = Path('output/train08')
SPEC = json.loads(Path('evaluation/v08-design.json').read_bytes())


def split(data):
    prior = {v for version in ['06','07'] for values in
             json.loads(Path(f'evaluation/v{version}-split.json').read_bytes()).values() for v in values}
    sets = dict(train=[],validation=[],blind=[])
    for f in sorted((data/'guitarset').glob('*_mic.wav')):
        name = f.stem[:-4]
        player, tune, part = name.split('_')
        if name in prior:
            continue
        if tune.split('-')[0] in SPEC['held_out_families']:
            if player==SPEC['test_player']:
                sets['blind'].append(name)
        elif player in SPEC['train_players']:
            sets['train'].append(name)
        elif player==SPEC['validation_player']:
            sets['validation'].append(name)
    assert len(sets['blind'])==12
    return sets


def prepare(data, name):
    target = OUT/(name+'.npz')
    wav = data/'guitarset'/(name+'_mic.wav')
    jams = data/'annotations'/(name+'.jams')
    digest = hashlib.sha256(wav.read_bytes()).hexdigest()
    signature = hashlib.sha256(jams.read_bytes()+Path('src/guitar_poc/spectrum.py').read_bytes()+digest.encode()).hexdigest()
    if target.exists():
        with np.load(target) as cache:
            if str(cache['signature'])==signature:
                return digest
    audio,rate = sf.read(wav,dtype='float32')
    x = features(soxr.resample(audio,rate,16000))
    y = np.zeros((*x.shape[:2],3),dtype=np.float32)
    notes = []
    for a in json.loads(jams.read_bytes())['annotations']:
        if a['namespace']!='note_midi':
            continue
        s = int(a['annotation_metadata']['data_source'])
        for note in a['data']:
            t,p,d = note['time'],round(note['value']),note['duration']
            notes.append([t,p,s,d])
            if not LOW<=p<=HIGH:
                continue
            k = p-LOW
            i = round(t*16000/HOP)
            j = max(i+2,round((t+d)*16000/HOP))
            y[i:j,k,1] = 1
            y[i:j,k,2] = s+1
            for z,val in ((i-1,.58),(i,1.),(i+1,.58)):
                if 0<=z<len(y):
                    y[z,k,0] = max(y[z,k,0],val)
    np.savez(target,x=x.astype('f2'),y=y.astype('f2'),notes=np.array(sorted(notes)),signature=signature)
    return digest


if __name__=='__main__':
    data = Path(sys.argv[1])
    sets = split(data)
    OUT.mkdir(exist_ok=True,parents=True)
    Path('evaluation/v08-split.json').write_text(json.dumps(sets,indent=2)+'\n')
    print({k:len(v) for k,v in sets.items()})
    hashes = {}
    for key in ['train','validation']:
        for i,name in enumerate(sets[key]):
            hashes[name] = prepare(data,name)
            if i%20==0:
                print(key,i,name)
    for name in sets['blind']:
        hashes[name] = hashlib.sha256((data/'guitarset'/(name+'_mic.wav')).read_bytes()).hexdigest()
    assert len(hashes)==len(set(hashes.values()))
    (OUT/'audio-sha256.json').write_text(json.dumps(hashes,indent=2))
