"""Compare the same pre-filter audio proposals through frozen 0.6 and current plans."""
import json
import re
import subprocess
import sys
from pathlib import Path
from collections import Counter
import numpy as np
import soundfile as sf
import benchmark06 as base
from guitar_poc.score import build_score, recommend_capo
from guitar_poc.attacks import verify

OUT = Path('output/bench07')
ROOT = base.ROOT
NEW = json.loads(Path('evaluation/v07-split.json').read_bytes())['new']
CN = ['Jasmine','Sunny','RedBean']
MOON = '305_Cc1wc'
VERSIONS = ('v06','v07')
PLAN = {'gaps':base.PLAN['gaps'],'cn':CN,'dev':base.PLAN['dev'],'test':base.PLAN['test'],'new':NEW}


def read(path):
    return json.loads(path.read_bytes())


def inputs(name, scene):
    path = (OUT if name in NEW else ROOT)/('demucs' if scene=='band' else 'direct')/(name+'.json')
    raw = read(path)
    audio,rate = sf.read(path.with_suffix('.wav'),dtype='float32')
    assert rate==16000
    if scene=='drop_d':
        cache=OUT/'drop.json'
        if not cache.exists():
            from guitar_poc.pitch import guitar_notes
            cache.write_text(json.dumps(guitar_notes(audio,Path('output/sources'),38)))
        raw['guitar_notes']=read(cache)
    if scene!='band':
        raw['downbeat_strength']=read(OUT/(name+'.strength'))
    raw['scene']=scene
    return raw, audio, path


def predict(name, version, scene):
    raw,audio,path = inputs(name,scene)
    dest = OUT/(name+'.'+scene+'.'+version+'.plan')
    if version=='v06':
        if dest.exists():
            return read(dest),raw
        src=OUT/'baseline'
        build = """import sys,json,soundfile as sf
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from guitar_poc import __version__
assert __version__=='0.6.0'
from guitar_poc.performance import check_repeats
from guitar_poc.score import build_score,recommend_capo
raw=json.load(sys.stdin)
audio,rate=sf.read(sys.argv[2],dtype='float32')
raw['guitar_notes']=check_repeats(raw['guitar_notes'],audio)
s=build_score(raw)
s['auto_capo']=recommend_capo(s['bars'])
print(json.dumps(s))"""
        chart = subprocess.check_output([sys.executable,'-c',build,str(src),str(path.with_suffix('.wav'))],
                                        input=json.dumps(raw).encode())
    else:
        src=Path('src')
        notes,extra = verify(raw['guitar_notes'],audio,scene)
        score=build_score(dict(raw,guitar_notes=notes,**extra))
        score['auto_capo']=recommend_capo(score['bars'])
        chart=json.dumps(score).encode()
    result=subprocess.check_output(['node','examples/plan07.cjs',str(src/'guitar_poc'/'arranger.js')],input=chart)
    plan=json.loads(result)
    if version=='v06' and name not in NEW:
        saved=read(ROOT/(name+('.drop_d' if scene=='drop_d' else '.v06')+'.plan'))
        for key in ('notes','attacks','starts','chords','audio'):
            assert plan[key]==saved[key], (key,name)
    dest.write_bytes(result)
    return plan,raw


def symbol(label):
    """Ignore inversion and omitted voices. Do not count an alteration as its parent."""
    root,_,quality=label.split('/')[0].partition(':')
    if root in ('N','X'):
        return root,False
    pc=('C D EF G A B'.index(root[0])+root.count('#')-root.count('b'))%12
    quality=re.sub(r',\*\d+(?=[,)])','',quality)
    quality=re.sub(r'\(\*\d+\)','',quality)
    suffix={'maj':'','min':'m','maj7':'maj7','7':'7','min7':'m7','9':'9','min9':'m9',
            'maj6':'6','min6':'m6','sus4':'sus4','sus2':'sus2','maj(2)':'add9','maj(9)':'add9'}
    return base.PITCH[pc]+suffix.get(quality,'?'),quality not in ('maj','min','(1,5)','5','')


def tag(bar, value):
    return str(round(value[0]-bar['begin'],3))+'s '+base.PITCH[value[1]%12]+str(value[1]//12-1)


def score_plan(ref,plan,raw):
    rows=base.evaluate(ref,plan,raw)
    edges=ref['edges']
    down=ref.get('down',edges[:-1])
    assert len(down)==len(rows)
    boundary=Counter(k for t,k,_ in base.matched([(t,0) for t in down],[(t,0) for t in plan['starts']],.07))
    for i,row in enumerate(rows):
        lo,hi=edges[i:i+2]
        row['line']=round(down[i],4)
        row['offset']=round(min(plan['starts'],key=lambda t:abs(t-down[i]))-down[i],4)
        row['pred']=[]
        c=row['counts']
        for a,b,text in ref['labels']:
            if symbol(text)[1]:
                c['extension']+=max(0,min(hi,b)-max(lo,a))
        for x,y,label in plan['full']:
            if min(y,hi)<=max(x,lo):
                continue
            if not row['pred'] or row['pred'][-1]!=label:
                row['pred'].append(label)
            for a,b,text in ref['labels']:
                overlap=min(hi,y,b)-max(lo,x,a)
                if overlap<=0:
                    continue
                expected,extended=symbol(text)
                c['quality_hit']+=overlap*(label==expected)
                if extended:
                    c['ext_hit']+=overlap*(label==expected)
                if not re.fullmatch(r'[A-G][b#]?m?|N',label):
                    c['called']+=overlap
    # Reference re-attacks and predicted duplicates have different denominators.
    extra=Counter((t,m) for t,k,m in base.matched(ref['notes'],plan['notes'],.05) if k=='extra')
    hits=Counter((t,m) for t,k,m in base.matched(ref['notes'],plan['notes'],.05) if k=='hit')
    for events,match,metric in [(ref['notes'],hits,'repeat_hit'),(plan['notes'],extra,'repeat_extra')]:
        last={}
        for t,m in sorted(events):
            i=min(len(rows)-1,max(0,int(np.searchsorted(edges,t,side='right'))-1))
            if t-last.get(m,-1)<.55:
                if metric=='repeat_hit':
                    rows[i]['counts']['repeat_ref']+=1
                if match[t,m]>0:
                    rows[i]['counts'][metric]+=1
            match[t,m]-=1
            last[m]=t
    return dict(bars=rows,barlines=boundary,summary=summary(rows,boundary),audit=plan['audit'])


def summary(rows,boundary):
    c=sum((Counter(r['counts']) for r in rows),Counter())
    def ratio(x,y):
        return round(100*c[x]/c[y],1) if c[y] else None
    return dict(**base.ratios(c),bar=base.f1(boundary,''),quality=ratio('quality_hit','time'),
                repeat_ref=c['repeat_ref'],repeat_hit=c['repeat_hit'],repeat_extra=c['repeat_extra'],
                extension=ratio('ext_hit','extension'),precision=ratio('ext_hit','called'),
                ext_s=round(c['extension'],3),called_s=round(c['called'],3),correct_s=round(c['ext_hit'],3))


def compare(name,split,scene,*,versions=VERSIONS,reference=base.reference,predictor=predict):
    ref=reference(name)
    result=dict(name=name,split=split,scene=scene,versions={})
    differences={}
    for key in versions:
        p,raw=predictor(name,key,scene)
        result['versions'][key]=score_plan(ref,p,raw)
        differences[key]={kind:Counter((round(t,6),m) for t,k,m in base.matched(ref['notes'],p['notes'],.05)
                                       if k==kind) for kind in ('miss','extra')}
    rows=result['versions'][versions[-1]]['bars']
    for metric,kind,forward in [('lost','miss',True),('restored','miss',False),
                                 ('removed','extra',False),('added','extra',True)]:
        a,b=[differences[v][kind] for v in versions]
        for r in rows:
            r[metric]=[]
        values=(b-a if forward else a-b)
        for t,m in sorted(values.elements()):
            i=min(len(rows)-1,max(0,int(np.searchsorted(ref['edges'],t,side='right'))-1))
            rows[i][metric].append(tag(rows[i],(t,m)))
        result[metric]=values.total()
    print(name,scene,[(v['summary']['pitch'],v['summary']['misses'],v['summary']['extras'],
                       v['summary']['bar'],v['summary']['quality'],v['summary']['extension'])
                      for v in result['versions'].values()],result['lost'],result['restored'],flush=True)
    return result


def band():
    output=[]
    for name in ['17_double_guitar','18_double_guitar']:
        rows=read(base.DATA.parent/'cases'/name/'notes.json')
        entry={'name':name}
        truth=[[t,int(round(m))] for t,z,m in rows]
        for v in VERSIONS:
            plan,_=predict(name,v,'band')
            def f(a,b,tol):
                return base.f1(Counter(k for _,k,_ in base.matched(a,b,tol)),'')
            entry[v]=dict(pitch=f(truth,plan['notes'],.05),rhythm=f(base.groups(truth),base.groups(plan['attacks']),.07))
        print(entry)
        output.append(entry)
    (OUT/'band.json').write_text(json.dumps(output))


if __name__=='__main__':
    for split in sys.argv[2:]:
        if split=='band':
            band()
            continue
        tracks=[]
        for name in PLAN[split]:
            tracks.append(compare(name,split,'drop_d' if name==MOON else 'solo'))
            if name==MOON:
                tracks.append(compare(name,'standard','solo'))
        (OUT/(split+'.results.json')).write_text(json.dumps(tracks),encoding='utf8')
