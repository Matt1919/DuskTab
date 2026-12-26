"""Cross-check playback, paired deltas, splits and the unseen player's strings."""
import csv, json
from collections import Counter,defaultdict
from benchmark08 import base, VERSIONS, OUT, PREV, OLD, PLAN, read, summary, MOON, BLIND, cases, reference
from review08 import DEST


def string_hits(name,v):
    # Same greedy one-to-one pitch / onset matching as the main evaluator.
    # String 0 in GuitarSet is the low E, numbered 6 in the player.
    anns = read(base.DATA/'annotations'/(name+'.jams'))['annotations']
    gold,pred = defaultdict(list),defaultdict(list)
    for a in anns:
        if a['namespace']=='note_midi':
            for n in a['data']:
                gold[round(n['value'])].append((n['time'],6-int(a['annotation_metadata']['data_source'])))
    plan = read(OUT/(name+'.solo.'+v+'.plan'))
    for t,_,_,pitches,strings,_,delays,_ in plan['audio']:
        assert len(set(strings))==len(strings)
        for p,s,d in zip(pitches,strings,delays):
            pred[p].append((t+d,s))
    c = Counter()
    for p,items in gold.items():
        j = 0
        actual = sorted(pred[p])
        for t,s in sorted(items):
            while j<len(actual) and actual[j][0]<t-.05:
                j+=1
            if j<len(actual) and actual[j][0]<=t+.05:
                c['note']+=1
                c['string']+=int(s==actual[j][1])
                j+=1
    return c


def main():
    totals = {}
    records = {k:read(OUT/(k+'.results.json')) for k in PLAN}
    with (DEST/'bars.csv').open(encoding='utf-8-sig') as f:
        bars = list(csv.DictReader(f))
    assert len(bars)==1165
    for row in bars:
        count = lambda k:len(row[k].split(' / ')) if row[k] else 0
        assert int(row['v07_漏音'])+count('新增漏音')-count('找回音')==int(row['v08_漏音'])
        assert int(row['v07_多音'])+count('新增多音')-count('去掉的多音')==int(row['v08_多音'])
    for k,items in records.items():
        assert len(items)==len(list(cases(k)))
        for r in items:
            name,scene = r['name'],r['scene']
            if k in OLD:
                f = f'{name}.{scene}.v07.plan'
                assert (OUT/f).read_bytes()==(PREV/f).read_bytes()
            ref = reference(name)
            for v in VERSIONS:
                result = r['versions'][v]
                plan = read(OUT/f'{name}.{scene}.{v}.plan')
                c = result['summary']
                assert len(ref['notes'])==c['hits']+c['misses']
                assert len(plan['notes'])==c['hits']+c['extras']
                assert len(result['bars'])==len(ref['edges'])-1
                if k=='blind':
                    assert string_hits(name,v)['note']==c['hits']
    groups = dict(previous=list(OLD),chinese=['cn'],held_out_player=['blind'],
                  external_first=['external'],external_last=['fresh'],external_all=['external','fresh'],
                  new=['blind','external','fresh'],all=list(PLAN))
    for key,parts in groups.items():
        subset = [r for split in parts for r in records[split] if r['split']!='standard']
        totals[key] = dict(recordings=len(subset))
        for v in VERSIONS:
            data = [r['versions'][v] for r in subset]
            rows = [b for result in data for b in result['bars']]
            boundaries = sum((Counter(result['barlines']) for result in data),Counter())
            totals[key][v] = summary(rows,boundaries)
            totals[key]['bars'] = len(rows)
        gains = [r['versions']['v08']['summary']['pitch']-r['versions']['v07']['summary']['pitch'] for r in subset]
        totals[key].update(better=sum(x>0 for x in gains),tie=gains.count(0),worse=sum(x<0 for x in gains))
    totals['strings'] = {v:sum((string_hits(n,v) for n in BLIND),Counter()) for v in VERSIONS}
    print(totals['strings'])
    (DEST/'audit.json').write_text(json.dumps(totals,indent=2))
    moon = [r for r in bars if r['模式']=='drop_d' and r['曲名'].startswith('月亮代表我的心')]
    assert len(moon)==58
    with (DEST/'moon.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=moon[0].keys())
        writer.writeheader()
        writer.writerows(moon)
    print('Verified',len(bars),'paired bars,',totals['all']['recordings'],'unique recordings')


if __name__=='__main__':
    main()
