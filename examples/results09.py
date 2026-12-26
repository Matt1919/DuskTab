"""Build the aggregate report and a reference-coverage sensitivity analysis."""
from arms09 import *
from review09 import DEST, TITLES
import csv,itertools

def coverage(parts,arm):
    c=Counter()
    for r in totals(arm,parts):
        n=r['name']
        ref=reference(n)['notes']
        start,end=ref[0][0]-.1,ref[-1][0]+.1
        plan=read(OUT/(n+'.'+r['scene']+'.'+arm+'.plan'))['notes']
        limited=[(t,m) for t,m in plan if start<=t<=end]
        c.update(k for _,k,_ in old.base.matched(ref,limited,.05))
        c['outside']+=len(plan)-len(limited)
    assert c['hit']==pool(totals(arm,parts))['hits']
    c['f1']=200*c['hit']/(2*c['hit']+c['extra']+c['miss'])
    return dict(c)


def summarize():
    results={}
    for label,parts in [('old',MAIN),('ext',['external','fresh']),('new',['unseen']),('blind',['blind']),('gaps',['gaps']),('cn',['cn'])]:
        entry=results[label]={}
        for arm in 'ABCD':
            tracks=totals(arm,parts)
            c=pool(tracks)
            c['covered']=coverage(parts,arm)
            c['macro']=float(np.mean([t['result']['summary']['pitch'] for t in tracks]))
            entry[arm]=c
        if label in ('new','ext'):
            def counts(k):
                return np.array([[t['result']['summary'][f] for f in ('hits','extras','misses')] for t in totals(k,parts)])
            def scores(sample):
                h,p,n=sample.T
                return 200*h/(2*h+p+n)
            a,b=counts('C'),counts('D')
            sel=np.random.default_rng(907).integers(0,len(a),size=(10000,len(a)))
            delta=scores(a[sel].sum(axis=1))-scores(b[sel].sum(axis=1))
            entry['pairedBootstrap']=np.percentile(delta,[2.5,97.5]).round(3).tolist()
            entry['CminusD']=(scores(a)-scores(b)).round(3).tolist()
    results['moon']={arm:aggregate(arm)['moon'] for arm in 'ABCD'}
    results['training']={}
    for k in 'CD':
        d=Path('output/train09')/k
        log=read(d/'log.json')
        results['training'][k]={f:log[f] for f in ['seed','steps','parameters','channels','best_epoch','train_notes']}
        results['training'][k]['validation']=max(read(d/'validation.json'),key=lambda v:v['f1'])
        results['training'][k]['sha256']=digest(d/'model.onnx')
    return results


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

if __name__=='__main__':
    data=summarize()
    for group in ('old','ext','new','blind','moon','cn'):
        print(group,[(a,round(data[group][a]['f1'],3),round(data[group][a].get('covered',{}).get('f1',0),3),
               data[group][a].get('covered',{}).get('outside')) for a in 'ABCD'],data[group].get('pairedBootstrap'),data[group].get('CminusD'))
    (DEST/'metrics.json').write_text(json.dumps(data,indent=2))
    Path('evaluation/v09-results.json').write_text(json.dumps(data,indent=2)+'\n')
    Path('evaluation/v09-tracks.csv').write_bytes((DEST/'tracks.csv').read_bytes())
