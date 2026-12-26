"""Shared frozen front-end on the five test recordings. Read tuning only."""
import sys,hashlib,json
from pathlib import Path
from xml.etree import ElementTree as ET
import soundfile as sf
from gaps09 import SPEC, ROOT

OUT=ROOT.parent/'direct'
def mode(name):
    strings=ET.parse(ROOT/(name+'.xml')).findall('.//staff-tuning')
    low=next(s for s in strings if s.get('line')=='1')
    assert low.findtext('tuning-octave')=='2' and low.findtext('tuning-step') in ('D','E')
    return 'drop_d' if low.findtext('tuning-step')=='D' else 'solo'

if __name__=='__main__':
    sys.path.insert(0,str(ROOT.parent/'frozen/src'))
    from guitar_poc import neural,__version__
    from guitar_poc.song_models import estimate
    assert __version__=='0.8.0'
    neural.transcribe=lambda notes,audio,scene:(notes,{})
    OUT.mkdir(exist_ok=True)
    for name in SPEC['holdout']:
        source=ROOT/(name+'.wav')
        target=OUT/(name+'.json')
        if target.exists(): continue
        raw,stems,_=estimate(source,Path('output/sources'),'cpu',scene=mode(name))
        raw.update(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        sf.write(target.with_suffix('.wav'),stems['guitar'],16000,subtype='FLOAT')
        target.write_text(json.dumps(raw),encoding='utf8')
        print(name,mode(name),flush=True)
