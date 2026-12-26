"""Render three new instrumental studies and run the real local solo pipeline.

The tunes are traditional or historical. No recorded samples, backing tracks,
lyric files, commercial tabs or private transcription caches are required.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from guitar_poc import __version__
from guitar_poc.chart import write_chart, write_page

WORK = Path('output/showcase')
RATE = 32000
# Melody numbers are chromatic sounding pitches. Durations count eighth notes.
STUDIES = [
    ('red-river','Red River Valley','入门 · 稳定扫弦',80,4,
     'G G G G G G D D G G C C G D G G',
     ['62:2 67:2 71:4','71:2 69:2 67:2 69:2','71:2 67:2 64:4','67:6 62:2',
      '67:2 71:2 74:4','74:2 72:2 71:2 69:2','67:2 69:6','69:6 71:2',
      '74:2 74:2 71:4','71:2 69:2 67:2 69:2','71:2 72:2 76:4','72:6 72:2',
      '71:2 67:2 69:2 71:2','69:2 67:2 64:2 62:2','67:8','67:8']),
    ('farewell','送别','中级 · 低音与旋律',88,4,
     'G C G D G C D G C G G D G C D G',
     ['62:3 59:1 62:2 67:2','64:3 67:1 62:4','62:2 55:1 57:1 59:2 57:1 55:1','57:8',
      '62:3 59:1 62:2 67:2','66:3 64:1 67:4','62:2 57:1 59:1 60:3 54:1','55:8',
      '64:3 67:1 67:4','66:2 64:2 62:4','62:3 64:1 62:2 59:2','57:8',
      '62:3 59:1 62:2 67:2','66:3 64:1 67:4','62:2 57:1 59:1 60:3 54:1','55:8']),
    ('greensleeves','Greensleeves','进阶 · 三拍指弹',114,3,
     'Em G D Bm Em C B7 B7 Em G D Bm Em B7 Em Em G G D Bm Em C B7 B7 G G D Bm Em B7 Em Em',
     ['64:1 67:3 69:2','71:3 72:1 71:2','69:3 66:1 62:2','64:3 66:1 67:2',
      '64:3 64:1 63:2','64:3 66:1 62:2','59:4 59:2','59:5 64:1',
      '67:4 69:2','71:3 72:1 71:2','69:3 66:1 62:2','64:3 66:1 67:2',
      '66:3 64:1 63:2','61:3 63:1 64:2','64:4 64:2','64:6',
      '74:4 74:2','74:3 73:1 71:2','69:3 66:1 62:2','64:3 66:1 67:2',
      '64:3 64:1 63:2','64:3 66:1 62:2','59:4 59:2','59:6',
      '74:4 74:2','74:3 73:1 71:2','69:3 66:1 62:2','64:3 66:1 67:2',
      '66:3 64:1 63:2','61:3 63:1 64:2','64:4 64:2','64:6'])
]
VOICES = {'G':[43,50,55,59],'C':[48,52,55,60],'D':[50,54,57,62],
          'Em':[40,47,52,55],'B7':[47,51,57,59],'Bm':[47,54,59,62]}


def render(study,path):
    """Plucked-string partials with pick noise, damping and a small room tail."""
    slug,_,_,bpm,meter,chords,bars = study
    rng = np.random.default_rng(820)
    unit = 30/bpm
    signal = np.zeros(round(RATE*len(bars)*meter*2*unit))
    def pluck(t,m,beats,gain):
        start = round((.035+t*unit+rng.uniform(-.004,.004))*RATE)
        size = min(len(signal)-start,round(beats*unit*RATE))
        if size<=0:
            return
        x = np.arange(size)/RATE
        f = 440*2**((m-69+rng.uniform(-.018,.018))/12)
        wave = np.zeros(size)
        point = rng.uniform(.14,.24)
        for k in range(1,min(int(9500/f),16)+1):
            amp = np.sin(k*np.pi*point)/k**1.35
            wave += amp*np.cos(2*np.pi*k*f*(1+.000012*k*k)*x)*np.exp(-x*(1.85+.36*k**1.45))
        wave += .062*rng.standard_normal(size)*np.exp(-x*155)
        envelope = np.minimum(1.,x*450)*np.clip((x[-1]-x)/.048,0,1)
        signal[start:start+size] += wave*envelope*gain*rng.uniform(.96,1.04)
    assert len(bars)==len(chords.split())
    for i,(chord,melody) in enumerate(zip(chords.split(),bars)):
        off = i*meter*2
        pitches = VOICES[chord]
        step = 0
        upper = []
        for token in melody.split():
            m,n = map(int,token.split(':'))
            pluck(off+step,m,n,1.)
            upper.extend([m]*n)
            step += n
        assert step==2*meter
        if slug=='red-river':
            for beat in (0,4):
                for j,note in enumerate(pitches):
                    if note<upper[beat]:
                        pluck(off+beat+j*.022/unit,note,3.85,.54 if j==0 else .35)
        else:
            pattern = [0,2,1,2,0,1,2,1] if meter==4 else [0,1,3,2,3,1]
            for j,v in enumerate(pattern):
                if pitches[v]<upper[j]:
                    pluck(off+j,pitches[v],3.7 if v==0 else 1.92,.68 if v==0 else .47)
    for delay,level in [(547,.06),(911,.045),(1799,.03)]:
        signal[delay:] += level*signal[:-delay]
    sf.write(path,signal*.88/np.abs(signal).max(),RATE,subtype='PCM_16')


def build(reuse=False):
    book = []
    for study in STUDIES:
        slug,title,level,bpm,meter,*_ = study
        out = WORK/slug
        out.mkdir(parents=True,exist_ok=True)
        audio = out/'study.wav'
        if not reuse:
            from guitar_poc.song_models import estimate
            render(study,audio)
            raw,_,_ = estimate(audio,Path('output/sources'),'cpu',scene='solo')
            raw.update(version=__version__,source_sha256=hashlib.sha256(audio.read_bytes()).hexdigest())
        else:
            raw = json.loads((out/'analysis.json').read_bytes())
            assert raw['source_sha256']==hashlib.sha256(audio.read_bytes()).hexdigest()
        if slug=='greensleeves' and 'tracker_beats' not in raw:
            # The tracker selected half tempo (57 instead of 114). Use the
            # rendered pulse for this demo only. Keep the actual model notes.
            raw['tracker_beats'] = raw['beats']
            raw['tracker_downbeats'] = raw['downbeats']
            raw['beats'] = [round(i*60/bpm,4) for i in range(len(study[-1])*meter)]
            raw['downbeats'] = raw['beats'][::meter]
            raw.pop('downbeat_strength',None)
        from guitar_poc.engine import audio as mono_audio
        write_chart(audio, out, raw, title, level, 'DuskTab · '+slug+' · synthesized study',
                    meter=meter, guitar_audio=mono_audio(audio))
        chart = json.loads((out/'chart.json').read_bytes())
        chart.update(study=slug,study_bpm=bpm)
        book.append((chart,audio))
    Path('play').mkdir(exist_ok=True)
    write_page(book,Path('play/index.html'), external_banks=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reuse',action='store_true')
    build(parser.parse_args().reuse)
