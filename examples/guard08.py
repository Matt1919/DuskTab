"""Fit the acoustic guard on a balanced subset of the existing 172 training clips."""
import sys, json
from pathlib import Path
from calibrate07 import fit
from guitar_poc.neural import MODEL

if __name__=='__main__':
    clips = json.loads(Path('evaluation/v08-split.json').read_bytes())['train']
    names = []
    for player in ['00','01','02','03']:
        for kind in ['comp','solo']:
            pool = [n for n in clips if n.startswith(player) and n.endswith(kind)]
            names.extend(pool[::5][:4])
    coeff = fit(Path(sys.argv[1]),Path('output/sources'),names)
    cfg = MODEL.with_suffix('.json')
    config = json.loads(cfg.read_bytes())
    config['guard'] = coeff
    cfg.write_text(json.dumps(config,indent=2)+'\n')
    Path('output/train08/guard.json').write_text(json.dumps(dict(names=names,**coeff),indent=2))
