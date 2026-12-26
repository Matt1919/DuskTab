"""Render identical inputs through four alternatives, with a separate holdout gate."""
import hashlib,json,sys,subprocess
from pathlib import Path
from collections import Counter
import numpy as np
import soundfile as sf
from gaps09 import ROOT, SPEC
from front09 import mode
import benchmark08 as old
from benchmark07 import score_plan, summary, compare, read, MOON
from guitar_poc import neural
from guitar_poc.score import build_score,recommend_capo

OUT=ROOT.parent
FROZEN=OUT/'frozen/src/guitar_poc'
ALL={**old.PLAN,'unseen':SPEC['holdout']}
MAIN=['external','fresh','gaps','blind','cn','dev','test','new']
VERSIONS=('v08','v09')
def source(n):
    return ROOT/(n+'.wav') if n in SPEC['holdout'] else old.source(n)

def reference(n):
    if n not in SPEC['holdout']: return old.reference(n)
    import pretty_midi
    midi=pretty_midi.PrettyMIDI(str(ROOT/(n+'.mid')))
    notes=sorted([v.start,v.pitch] for i in midi.instruments for v in i.notes)
    pts=[v for v in read(ROOT/(n+'.json')) if len(v)==2]
    assert [p[0] for p in pts]==list(range(len(pts)))
    down=[t for _,t in pts if t<=notes[-1][0]+.2]
    assert np.all(np.diff(down)>0) and len(pts)-len(down)<=1
    edges=[min(down[0],max(0,notes[0][0]-.15)),*down[1:],sf.info(source(n)).duration]
    return dict(notes=notes,labels=[],edges=edges,down=down,start=1)

def cases(split):
    if split=='unseen':
        assert (OUT/'selection.json').is_file()
        for n in SPEC['holdout']:yield n,split,mode(n)
    else:yield from old.cases(split)

def obs(n,scene):
    if n not in SPEC['holdout']:return old.observations(n,scene)[:2]
    p=OUT/'direct'/(n+'.json')
    raw=read(p)
    x,sr=sf.read(p.with_suffix('.wav'),dtype='float32')
    assert sr==16000 and raw['scene']==scene
    assert raw['source_sha256']==hashlib.sha256(source(n).read_bytes()).hexdigest()
    return raw,x

def configure(arm):
    model=FROZEN/'guitar08.onnx' if arm in ('A','B') else Path('output/train09')/arm/'model.onnx'
    neural.MODEL=model
    neural.session.cache_clear()

def processed(n,scene,arm):
    if arm in 'AB' and n not in SPEC['holdout']:
        return read(old.OUT/f'{n}.{scene}.analysis')
    if arm=='B':arm='A'
    return read(OUT/f'{n}.{scene}.{arm}.analysis')

def render(raw,arm):
    chart=build_score(raw,refine=(arm=='B'))
    chart['auto_capo']=recommend_capo(chart['bars'])
    return json.loads(subprocess.check_output(['node','examples/plan07.cjs',str(FROZEN/'arranger.js')],
        input=json.dumps(chart).encode()))

def run(arm,splits):
    configure(arm)
    for split in splits:
        rows=[]
        for n,group,scene in cases(split):
            raw,x=obs(n,scene)
            if arm=='A' and split!='unseen':
                plan=read(old.OUT/f'{n}.{scene}.v08.plan')
            else:
                if arm!='B':
                    notes,extra=neural.transcribe(raw['guitar_notes'],x,scene)
                    result=dict(raw,guitar_notes=notes,**extra,version='0.8.0')
                    (OUT/f'{n}.{scene}.{arm}.analysis').write_text(json.dumps(result))
                plan=render(processed(n,scene,arm),arm)
            (OUT/f'{n}.{scene}.{arm}.plan').write_text(json.dumps(plan))
            val=score_plan(reference(n),plan,raw)
            if arm=='A' and split!='unseen':
                before=next(v for v in read(old.OUT/(split+'.results.json')) if v['name']==n and v['scene']==scene)
                assert val['summary']==before['versions']['v08']['summary']
            rows.append(dict(name=n,split=group,scene=scene,result=val))
            print(arm,group,n,*[val['summary'][k] for k in ['pitch','extras','misses','bar']],flush=True)
        (OUT/f'{split}.{arm}.json').write_text(json.dumps(rows),encoding='utf8')

def pool(records):
    bars=[b for r in records for b in r['result']['bars']]
    lines=sum((Counter(r['result']['barlines']) for r in records),Counter())
    s=summary(bars,lines)
    return dict(s,tracks=len(records),bars=len(bars),recall=100*s['hits']/(s['hits']+s['misses']),
                precision_note=100*s['hits']/(s['hits']+s['extras']),
                f1=200*s['hits']/(2*s['hits']+s['extras']+s['misses']))

def totals(arm,splits=MAIN):
    return [r for split in splits for r in read(OUT/f'{split}.{arm}.json') if r['split']!='standard']

def aggregate(arm,splits=MAIN):
    records=totals(arm,splits)
    return {key:pool([r for r in records if r['split'] in keys or r['name'] in keys])
        for key,keys in dict(all=splits,external=['external','fresh'],moon=[MOON],blind=['blind'],earlier=list(old.OLD)).items()
        if any(r['split'] in keys or r['name'] in keys for r in records)}

if __name__=='__main__':
    run(sys.argv[2],sys.argv[3:] or MAIN)
