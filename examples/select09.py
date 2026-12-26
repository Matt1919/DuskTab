"""Lock one release before exposing the additional five scores."""
from arms09 import OUT, SPEC, aggregate, read, Path, hashlib, json

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    outfile=OUT/'selection.json'
    assert not outfile.exists() and not list(OUT.glob('unseen.*.json'))
    scores={arm:aggregate(arm) for arm in 'ABCD'}
    a=scores['A']
    def eligible(s):
        return (s['external']['recall']>=a['external']['recall']-.5 and
                s['blind']['f1']>=a['blind']['f1']-1 and
                s['moon']['misses']<=a['moon']['misses']+2)
    options=[k for k,s in scores.items() if eligible(s)]
    pick=max(options,key=lambda k:(scores[k]['external']['f1'],scores[k]['external']['bar']))
    assets=['src/guitar_poc/refine.py','src/guitar_poc/neural.py','src/guitar_poc/guitar08.onnx',
        'src/guitar_poc/arranger.js','evaluation/v09-design.json','examples/arms09.py',
        'examples/select09.py','examples/train09.py','examples/validate09.py']
    for arm in ('C','D'):
        assets.extend(f'output/train09/{arm}/model.{suffix}' for suffix in ['onnx','json'])
    result=dict(baseline=SPEC['baseline'],selected=pick,eligible=options,scores=scores,
                digests={file:digest(file) for file in assets})
    outfile.write_text(json.dumps(result,indent=2))
    print(pick,'eligible',options)

if __name__=='__main__':
    main()
