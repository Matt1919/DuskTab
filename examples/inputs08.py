"""Run the frozen front-end once on recordings without cached front-end outputs."""
import sys, json, hashlib
from pathlib import Path
import soundfile as sf
from gaps08 import ROOT, EXTERNAL

OUT = Path('output/bench08')
FROZEN = OUT/'baseline/guitar-transcription-poc/src'
BLIND = json.loads(Path('evaluation/v08-split.json').read_bytes())['blind']
DROP = ('361_141wc','305_Cc1wc','039_Mc1wc')


def main(data):
    sys.path.insert(0,str(FROZEN))
    from guitar_poc import attacks, __version__
    from guitar_poc.song_models import estimate
    assert __version__=='0.7.0' and FROZEN.resolve() in Path(attacks.__file__).parents
    attacks.verify = lambda rows, audio, scene: (rows,{})
    dest = OUT/'direct'
    dest.mkdir(exist_ok=True)
    for name in BLIND+EXTERNAL:
        source = ROOT/(name+'.wav') if name in EXTERNAL else data/'guitarset'/(name+'_mic.wav')
        target = dest/(name+'.json')
        scene = 'drop_d' if name in DROP else 'solo'
        if target.exists() and json.loads(target.read_bytes())['scene']==scene:
            assert json.loads(target.read_bytes())['source_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
            continue
        raw,stems,_ = estimate(source,Path('output/sources'),'cpu',scene=scene)
        raw.update(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        sf.write(target.with_suffix('.wav'),stems['guitar'],16000,subtype='FLOAT')
        target.write_text(json.dumps(raw),encoding='utf8')
        print(name,len(raw['guitar_notes']),flush=True)


if __name__=='__main__':
    main(Path(sys.argv[1]))
