"""Paired transcription and rendering with an immutable 0.7 reference."""
import hashlib, json, sys, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from benchmark07 import base, read, summary, compare, MOON, PLAN as OLD, OUT as PREV, inputs
from inputs08 import OUT, FROZEN, BLIND, DROP
from gaps08 import ROOT, EXTERNAL, FRESH
from guitar_poc.neural import transcribe
from guitar_poc.score import build_score,recommend_capo

PLAN = {**OLD,'blind':BLIND,'external':[n for n in EXTERNAL if n not in FRESH],'fresh':FRESH}
VERSIONS = ('v07','v08')


def source(name):
    if name in EXTERNAL:
        return ROOT/(name+'.wav')
    if name in OLD['gaps']+OLD['cn']:
        return base.ROOT/(name+'.wav')
    return base.DATA/'guitarset'/(name+'_mic.wav')


def reference(name):
    if name not in EXTERNAL:
        return base.reference(name)
    import pretty_midi
    midi = pretty_midi.PrettyMIDI(str(ROOT/(name+'.mid')))
    notes = sorted([n.start,n.pitch] for part in midi.instruments for n in part.notes)
    # Sync points enumerate played measures, including written repeats. A
    # terminal point after the last attack only closes the last measure.
    points = [v for v in read(ROOT/(name+'.json')) if len(v)==2]
    assert [v[0] for v in points]==list(range(len(points)))
    down = [t for _,t in points if t<=notes[-1][0]+.2]
    assert np.all(np.diff(down)>0) and len(down) in (len(points),len(points)-1)
    duration = sf.info(source(name)).duration
    edges = [min(down[0],max(0,notes[0][0]-.15)),*down[1:],duration]
    return dict(notes=notes,labels=[],edges=edges,down=down,start=1)


def observations(name,scene):
    if name in EXTERNAL+BLIND:
        path = OUT/'direct'/(name+'.json')
        raw = read(path)
        signal,rate = sf.read(path.with_suffix('.wav'),dtype='float32')
        assert rate==16000 and scene==raw['scene']
    else:
        raw,signal,path = inputs(name,scene)
    assert raw['source_sha256']==hashlib.sha256(source(name).read_bytes()).hexdigest(),name
    return raw,signal,path


def baseline(name,scene):
    target = OUT/f'{name}.{scene}.v07.plan'
    if name not in EXTERNAL+BLIND:
        target.write_bytes((PREV/target.name).read_bytes())
        return
    raw,_,path = observations(name,scene)
    run = """from pathlib import Path
import json,sys,soundfile as sf
sys.path.insert(0,sys.argv[1])
from guitar_poc import __version__,attacks
from guitar_poc.score import build_score,recommend_capo
assert __version__=='0.7.0' and Path(sys.argv[1]).resolve() in Path(attacks.__file__).parents
raw=json.load(sys.stdin)
x,rate=sf.read(sys.argv[2],dtype='float32')
notes,other=attacks.verify(raw['guitar_notes'],x,raw['scene'])
s=build_score(dict(raw,guitar_notes=notes,**other))
s['auto_capo']=recommend_capo(s['bars'])
print(json.dumps(s))"""
    chart = subprocess.check_output([sys.executable,'-c',run,str(FROZEN),str(path.with_suffix('.wav'))],
                                     input=json.dumps(raw).encode())
    target.write_bytes(subprocess.check_output(['node','examples/plan07.cjs',str(FROZEN/'guitar_poc/arranger.js')],input=chart))


def predict(name,version,scene):
    raw,x,_ = observations(name,scene)
    target = OUT/f'{name}.{scene}.{version}.plan'
    if version=='v07':
        if not target.exists():
            baseline(name,scene)
        return read(target),raw
    notes,extra = transcribe(raw['guitar_notes'],x,scene)
    updated = dict(raw,guitar_notes=notes,**extra,version='0.8.0')
    (OUT/f'{name}.{scene}.analysis').write_text(json.dumps(updated))
    score = build_score(updated)
    score['auto_capo'] = recommend_capo(score['bars'])
    plan = subprocess.check_output(['node','examples/plan07.cjs','src/guitar_poc/arranger.js'],
                                   input=json.dumps(score).encode())
    target.write_bytes(plan)
    return json.loads(plan),raw


def cases(split):
    for name in PLAN[split]:
        yield name,split,'drop_d' if name in DROP else 'solo'
        if name==MOON:
            yield name,'standard','solo'


if __name__=='__main__':
    for split in (s for s in sys.argv[2:] if s!='--baseline'):
        records = []
        for name,group,scene in cases(split):
            if '--baseline' in sys.argv:
                baseline(name,scene)
                print(name,scene,flush=True)
            else:
                record = compare(name,group,scene,versions=VERSIONS,reference=reference,predictor=predict)
                if split in OLD:
                    saved = next(r for r in read(PREV/(split+'.results.json')) if r['name']==name and r['scene']==scene)
                    assert record['versions']['v07']['summary']==saved['versions']['v07']['summary']
                records.append(record)
        if records:
            (OUT/(split+'.results.json')).write_text(json.dumps(records),encoding='utf8')
