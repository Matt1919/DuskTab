"""Paired v0.5 / v0.6 benchmark. Run from the project root, see evaluation/V06.md."""
import json
import sys
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path('output/bench06')
DATA = Path(sys.argv[1])
PLAN = json.loads(Path('evaluation/v06-split.json').read_bytes())
PLAN['gaps']=['305_Cc1wc','298_Cpswc','349_3k1wc']
PITCH = 'C C# D Eb E F F# G Ab A Bb B'.split()


def reference(name):
    if name in PLAN['gaps']:
        import pretty_midi
        import xml.etree.ElementTree as ET
        import soundfile as sf
        midi=pretty_midi.PrettyMIDI(str(ROOT/(name+'.mid')))
        notes=sorted([n.start,n.pitch] for part in midi.instruments for n in part.notes)
        bars=len(ET.parse(ROOT/(name+'.xml')).find('.//part').findall('measure'))
        points=json.loads((ROOT/(name+'.json')).read_bytes())
        # Fractional sync points within a bar carry an additional offset.
        down=[r[1] for r in points if len(r)==2 and r[0]<bars]
        assert len(down)==bars and np.all(np.diff(down)>0)
        duration=sf.info(ROOT/(name+'.wav')).duration
        edges=[min(down[0],max(0,notes[0][0]-.15)),*down[1:],duration]
        return dict(notes=notes,labels=[],edges=edges,down=down,start=1)
    if (ROOT/(name+'.ref')).exists():
        return json.loads((ROOT/(name+'.ref')).read_bytes())
    anns = json.loads((DATA/'annotations'/(name+'.jams')).read_bytes())['annotations']
    chords = [a for a in anns if a['namespace'] == 'chord']
    assert 'manual' in chords[-1]['annotation_metadata']['data_source']
    labels = lambda a:[[v['time'],v['time']+v['duration'],v['value']] for v in a['data']]
    beats = next(a['data'] for a in anns if a['namespace']=='beat_position')
    edges = [v['time'] for v in beats if v['value']['position']==1]
    edges.append(beats[-1]['time']+np.median(np.diff([v['time'] for v in beats])))
    notes = [[v['time'],round(v['value'])] for a in anns if a['namespace']=='note_midi' for v in a['data']]
    return dict(edges=edges, labels=labels(chords[-1]), sheet=labels(chords[0]), notes=sorted(notes), start=1)


def reduce_chord(label):
    root, _, qual = label.split('/')[0].partition(':')
    if root=='N' or root=='X':
        return root
    pc=('C D EF G A B'.index(root[0])+root.count('#')-root.count('b'))%12
    qual=qual.split('(')[0]
    if qual.startswith(('maj','7','9','11','13')):
        return PITCH[pc]
    if qual.startswith('min'):
        return PITCH[pc]+'m'
    return PITCH[pc]+'?'

def groups(notes):
    out = []
    for t, _ in sorted(notes):
        if not out or t-out[-1][0] > .055:
            out.append((t,0))
    return out

def matched(reference, predicted, tolerance):
    """One-to-one maximum count for each pitch under a fixed tolerance."""
    from collections import defaultdict
    r, p = defaultdict(list), defaultdict(list)
    for t,m in sorted(reference):
        r[m].append(t)
    for t,m in sorted(predicted):
        p[m].append(t)
    for m in sorted(set(r)|set(p)):
        a,b=r[m],p[m]
        i=j=0
        while i<len(a) or j<len(b):
            if j==len(b) or (i<len(a) and a[i]<b[j]-tolerance):
                yield a[i],'miss',m
                i+=1
            elif i==len(a) or b[j]<a[i]-tolerance:
                yield b[j],'extra',m
                j+=1
            else:
                yield a[i],'hit',m
                i+=1
                j+=1

def f1(total,kind):
    h = total[kind+'hit']
    d = 2*h+total[kind+'extra']+total[kind+'miss']
    return round(100*2*h/d,1) if d else None

def ratios(counts):
    c=Counter(counts)
    rate=lambda k:round(100*c[k]/c['time'],1) if c['time'] else None
    return dict(chord=rate('same'),root=rate('root'),
                sheet=rate('sheet'),rhythm=f1(c,'r'),pitch=f1(c,'n'),raw=f1(c,'a'),
                misses=c['nmiss'],extras=c['nextra'],hits=c['nhit'])

def evaluate(ref,pred,raw):
    edges=ref['edges']
    rows=[Counter() for _ in edges[:-1]]
    info=[dict(ref=[],pred=[],miss=[],extra=[]) for _ in rows]
    for i,(lo,hi) in enumerate(zip(edges,edges[1:])):
        rows[i]['time']=hi-lo if ref['labels'] else 0
        if not ref['labels']:
            for x,y,label in pred['chords']:
                if min(y,hi)>max(x,lo) and (not info[i]['pred'] or info[i]['pred'][-1]!=label):
                    info[i]['pred'].append(label)
        for key,labels in [('same',ref['labels']),('sheet',ref.get('sheet',ref['labels']))]:
            for a,b,original in labels:
                t=reduce_chord(original)
                if min(b,hi)<=max(a,lo):
                    continue
                if key=='same':
                    info[i]['ref'].append(original)
                for x,y,label in pred['chords']:
                    common=min(b,hi,y)-max(a,lo,x)
                    if common<=0:
                        continue
                    rows[i][key]+=common*(t==label)
                    if key=='same':
                        rows[i]['root']+=common*(t.rstrip('m?')==label.rstrip('m?'))
                        if not info[i]['pred'] or info[i]['pred'][-1]!=label:
                            info[i]['pred'].append(label)
    for tag,a,b,tol in [('r',groups(ref['notes']),groups(pred['attacks']),.07),
                        ('n',ref['notes'],pred['notes'],.05),('a',ref['notes'],[v[:2] for v in raw['guitar_notes']],.05)]:
        for at,kind,midi in matched(a,b,tol):
            i=min(len(rows)-1,max(0,int(np.searchsorted(edges,at,side='right'))-1))
            rows[i][tag+kind]+=1
            if tag=='n' and kind!='hit':
                info[i][kind].append(str(round(at-edges[i],2))+'s '+PITCH[midi%12]+str(midi//12-1))
    return [dict(bar=i+ref['start'],begin=round(edges[i],3),end=round(edges[i+1],3),
                 **info[i],counts=c,**ratios(c)) for i,c in enumerate(rows)]

def predict(name,variant):
    new=variant in ('v06','drop_d')
    band=name.endswith('double_guitar')
    path=ROOT/('demucs' if variant=='v05' or band else 'direct')/(name+'.json')
    raw=json.loads(path.read_bytes())
    # Load the original scorer in its own interpreter, keeping it isolated from the new package.
    src=Path('src') if new else ROOT/'v05'
    dest=ROOT/(name+'.'+variant+'.plan')
    build = """import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from guitar_poc.score import build_score,recommend_capo
raw=json.loads(Path(sys.argv[2]).read_bytes())
if sys.argv[3] in ('v06','drop_d'):
    import soundfile as sf
    from guitar_poc.performance import check_repeats
    audio,sr=sf.read(Path(sys.argv[2]).with_suffix('.wav'),dtype='float32')
    assert sr==16000
    if sys.argv[3]=='drop_d':
        from guitar_poc.pitch import guitar_notes
        raw['guitar_notes']=guitar_notes(audio,Path('output/sources'),lowest=38)
    raw['guitar_notes']=check_repeats(raw['guitar_notes'],audio)
    raw['scene']=sys.argv[4]
try:
    s=build_score(raw)
except ValueError as err:
    if str(err) not in ('No stable pulse found','Too few beats for a reliable chart'):
        raise
    print(json.dumps(dict(failure=str(err))))
    sys.exit(0)
s['auto_capo']=recommend_capo(s['bars'])
print(json.dumps(s))"""
    scene='band' if band else ('drop_d' if variant=='drop_d' else 'solo')
    chart=subprocess.check_output([sys.executable,'-c',build,str(src),str(path),variant,scene])
    if 'failure' in json.loads(chart):
        empty=dict(chords=[],attacks=[],notes=[],starts=[],audio=[],failure=json.loads(chart)['failure'])
        dest.write_text(json.dumps(empty),encoding='utf8')
        return empty,raw
    js="""const {arrange}=require(require('path').resolve(process.argv[1]));
    const s=JSON.parse(require('fs').readFileSync(0,'utf8'));
    const p=arrange(s,'recorded',100,s.auto_capo,'free',1,true);
    const plain='C C# D Eb E F F# G Ab A Bb B'.split(' ');
    const chord=x=>{const i=Object.keys(s.shapes).indexOf(x);return i<0?'N':plain[i>>1]+(i%2?'m':'')};
    const chords=p.bars.flatMap(b=>b.beats.map((e,i)=>[e.time,b.beats[i+1]?.time??b.end,chord(e.chord)]));
    const attacks=p.events.map(e=>[e.time,0]);
    const notes=p.events.flatMap(e=>e.stroke==='X'?[]:e.pitches.map((m,k)=>[e.time+(e.delays?.[k]??k*(e.stroke==='U'?.007:.0095)),m]));
    const starts=p.bars.map(b=>b.start);
    const audio=p.events.map(e=>[e.time,e.until,e.stroke,e.pitches,e.strings,e.velocity,e.delays,e.durations]);
    process.stdout.write(JSON.stringify({chords,notes,attacks,starts,audio}));"""
    result=subprocess.check_output(['node','-e',js,str(src/'guitar_poc'/'arranger.js')],input=chart)
    dest.write_bytes(result)
    return json.loads(result),raw

def main():
    final=[]
    for split in sys.argv[2:]:
        group=[]
        for name in PLAN[split] if split!='cn' else ['Jasmine','Sunny','RedBean']:
            ref=reference(name)
            d=dict(name=name,split=split,versions={})
            for variant in ['v05','direct','v06']+(['drop_d'] if name=='305_Cc1wc' else []):
                pred,raw=predict(name,variant)
                rows=evaluate(ref,pred,raw)
                counts=sum((r['counts'] for r in rows),Counter())
                down=Counter(k for t,k,_ in matched([(t,0) for t in ref.get('down',ref['edges'][:-1])],
                             [(t,0) for t in pred['starts']],.07))
                d['versions'][variant]=dict(bars=rows,summary=ratios(counts),barlines=down)
                if 'failure' in pred:
                    entry=d['versions'][variant]
                    entry['failure']=pred['failure']
                    for r in [entry['summary'],*rows]:
                        for key in ('chord','pitch','rhythm','hits','misses','extras'):
                            r[key]=None
                    entry['summary']['bar']=None
            group.append(d)
            print(name,[(v,*(r['summary'][k] for k in ('chord','rhythm','pitch','raw'))) for v,r in d['versions'].items()],flush=True)
        for v in ('v05','direct','v06'):
            counts=sum((r['counts'] for d in group if not any('failure' in u for u in d['versions'].values())
                        for r in d['versions'][v]['bars']),Counter())
            print(split,v,ratios(counts),flush=True)
        final+=group
    (ROOT/('-'.join(sys.argv[2:])+'.results.json')).write_text(json.dumps(final,ensure_ascii=False),encoding='utf8')

if __name__=='__main__':
    main()
