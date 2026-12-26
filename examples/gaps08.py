"""Fetch public GAPS release files for the fixed external test, never for fitting."""
from concurrent.futures import ThreadPoolExecutor
import json, hashlib
from pathlib import Path
import subprocess

FRESH = ['039_Mc1wc','131_bD1wc','227_x41wc']
EXTERNAL = ['088_Yf1wc','165_jM1wc','212_y41wc','361_141wc','365_4y1wc',*FRESH]
ROOT = Path('output/bench08/external')
BASE = 'https://huggingface.co/datasets/xavriley/GAPS/resolve/main/'


def download(row):
    path = ROOT/Path(row['path']).name
    if not path.is_file():
        subprocess.run(['curl.exe','-fsSL','--retry','2','--max-time','95',BASE+row['path'],'-o',str(path)],check=True)
    raw = path.read_bytes()
    assert len(raw)==row['size']
    if 'lfs' in row:
        assert hashlib.sha256(raw).hexdigest()==row['lfs']['oid']
    else:
        assert hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==row['oid']
    print(path.name,len(raw),flush=True)


if __name__=='__main__':
    ROOT.mkdir(exist_ok=True,parents=True)
    rows = []
    for k in ['syncpoints','midi','musicxml','audio']:
        entries = json.loads(Path('output/bench06',k+'.json').read_bytes())
        rows.extend(r for r in entries if Path(r['path']).stem in EXTERNAL)
    assert len(rows)==4*len(EXTERNAL)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(download,rows))
