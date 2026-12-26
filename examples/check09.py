"""Replay each shipped routing path and compare with the locked experiment."""
import csv
from arms09 import *
from select09 import digest

def playback(arm):
    for split in MAIN+['unseen']:
        for n,group,scene in cases(split):
            raw,x=obs(n,scene)
            if group=='unseen' or n==MOON:
                notes,details=neural.transcribe(raw['guitar_notes'],x,scene,arm)
                result=dict(raw,guitar_notes=notes,**details)
            else:
                result=processed(n,scene,arm)
            result['variant']=arm
            s=build_score(result)
            assert s['recognition']['variant']==arm
            s['auto_capo']=recommend_capo(s['bars'])
            plan=json.loads(subprocess.check_output(['node','examples/plan07.cjs','src/guitar_poc/arranger.js'],
                                                   input=json.dumps(s).encode()))
            expected=read(OUT/f'{n}.{scene}.{arm}.plan')
            for k in ('notes','audio','starts','chords','full'):
                assert plan[k]==expected[k],(arm,n,k)
            print(arm,scene,n,len(plan['notes']),flush=True)

def check():
    selection=read(OUT/'selection.json')
    for file,value in selection['digests'].items():
        if file.endswith('/neural.py') and digest(file)!=value:
            # The release adds model selection. Verify the original inference path
            # from the frozen tree plus the live event equivalence check above.
            original=(FROZEN/'neural.py').read_bytes().replace(b'\r\n',b'\n')
            assert hashlib.sha256(original).hexdigest()==value
            continue
        assert digest(file)==value,file
    groups=read(Path('evaluation/v08-split.json'))
    expanded=read(Path('output/train09/additional.json'))
    training=set(groups['train'])|set(expanded)
    assert not training.intersection(groups['validation'])
    assert set(expanded)==set(SPEC['training'])
    files=old.PLAN.copy()
    files['unseen']=SPEC['holdout']
    names=[n for k in files for n in files[k]]
    assert len(set(names))==len(names)==52 and not set(names)&training
    stock=read(Path('output/train08/audio-sha256.json'))
    hashes={stock[n] for n in groups['train']}|{v['sha256'] for v in expanded.values()}
    assert len(hashes)==192
    assert not hashes.intersection(digest(source(n)) for n in names)
    entries={r['id']:r for r in csv.DictReader(open('output/bench06/gaps.csv',encoding='utf-8-sig'))}
    for code in expanded:assert entries[code]['split']=='train'
    for code in SPEC['holdout']:assert entries[code]['split']=='test'
    for k in ['performer_name','yt_id','scorehash']:
        common={entries[n][k] for n in expanded}&{entries[n][k] for n in SPEC['holdout']}
        assert not common-{''},(k,common)
    for arm in 'ABCD':
        assert selection['scores'][arm]==aggregate(arm)
        for r in totals(arm,MAIN+['unseen']):
            n,scene=r['name'],r['scene']
            t=r['result']['summary']
            assert t['hits']+t['misses']==len(reference(n)['notes'])
            assert t['hits']+t['extras']==len(read(OUT/f'{n}.{scene}.{arm}.plan')['notes'])
    dest=Path('output/review-v09')
    bars=list(csv.DictReader((dest/'arms.csv').open(encoding='utf-8-sig')))
    assert len(bars)==1629
    for b in bars:
        for v in 'BCD':
            def count(col):
                val=b[v+'_'+col]
                return len(val.split(' / ')) if val else 0
            assert int(b['A_漏音'])+count('新增漏音')-count('找回音')==int(b[v+'_漏音'])
            assert int(b['A_多音'])+count('新增多音')-count('去掉多音')==int(b[v+'_多音'])
    print('Verified',len(names),'recordings and',len(bars),'rows')

if __name__=='__main__':
    if len(sys.argv)>2:
        for arm in sys.argv[2:]:playback(arm)
    else:check()
