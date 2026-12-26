"""Fetch only disjoint training/held-out recordings and annotations into output/."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib, json, subprocess, sys
from urllib.parse import quote

SPEC = json.loads(Path('evaluation/v09-design.json').read_bytes())
ROOT = Path('output/bench09/gaps')
BASE = 'https://huggingface.co/datasets/xavriley/GAPS/resolve/main/'
def download(row):
    dest=ROOT/Path(row['path']).name
    assert dest.stem in SPEC['training']+SPEC['holdout']+SPEC['fallback']
    if not dest.exists():
        temp=dest.with_suffix(dest.suffix+'.partial')
        subprocess.run(['curl.exe','-fsSL','--retry','2','--max-time','130','-o',str(temp),BASE+quote(row['path'])],check=True)
    else:
        temp=dest
    raw=temp.read_bytes()
    assert len(raw)==row['size']
    if 'lfs' in row:
        assert hashlib.sha256(raw).hexdigest()==row['lfs']['oid']
    else:
        assert hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==row['oid']
    if temp!=dest: temp.replace(dest)
    print(dest.name,'verified',flush=True)

if __name__=='__main__':
    ROOT.mkdir(parents=True,exist_ok=True)
    names=[name for key in sys.argv[1:] for name in SPEC[key]]
    rows=[]
    for key in ('midi','syncpoints','musicxml','audio'):
        entries=json.loads(Path('output/bench06',key+'.json').read_bytes())
        rows.extend(v for v in entries if Path(v['path']).stem in names and (key!='musicxml' or Path(v['path']).stem not in SPEC['training']))
    with ThreadPoolExecutor(4) as pool:
        for result in [pool.submit(download,r) for r in rows]:
            try: result.result()
            except Exception as e: print('unavailable',e,flush=True)
    for name in names:
        print(name,sorted(x.suffix for x in ROOT.glob(name+'.*')))
