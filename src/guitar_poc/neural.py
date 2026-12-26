"""Small acoustic-guitar ONNX decoder. No recording names or reference labels."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path

import numpy as np
from .spectrum import features, LOW, HOP, PITCHES

STEP = HOP/16000
MODEL = Path(__file__).with_name('guitar08.onnx')


@lru_cache(maxsize=1)
def session(model=None):
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    return ort.InferenceSession((model or MODEL).read_bytes(),sess_options=options,providers=['CPUExecutionProvider'])


def infer(x, block=1024, *, model=None):
    """Pad each internal boundary past the 17-frame receptive radius."""
    from scipy.special import expit
    outputs = []
    for i in range(0,len(x),block):
        begin = max(0,i-20)
        end = min(i+block+20,len(x))
        spec = np.ascontiguousarray(x[begin:end].transpose(2,0,1)[None],dtype='f')
        y = session(model).run(['pred'],{'spec':spec})[0][0].transpose(1,2,0)
        outputs.append(y[i-begin:i-begin+block])
    logits = np.concatenate(outputs,axis=0)
    logits[:,:,:2] = expit(logits[:,:,:2])
    return logits


def candidates(pred, basic, lowest):
    """Union of independent neural peaks and time-local Basic Pitch evidence."""
    from scipy.ndimage import maximum_filter1d
    onset, held = pred[:,:,0],pred[:,:,1]
    maximum = maximum_filter1d(onset,7,axis=0,mode='constant')
    peaks = (onset==maximum)&(onset>.04)
    support = np.zeros_like(onset)
    for t,m,o,s,d in basic:
        k = m-LOW
        if not 0<=k<len(PITCHES):
            continue
        i = min(len(onset)-1,max(0,round(t/STEP)))
        a,b = max(0,i-2),min(len(onset),i+3)
        at = np.flatnonzero(peaks[a:b,k])+a
        if len(at):
            i = at[np.argmax(onset[at,k])]
        support[i,k] = max(support[i,k],.55*o+.45*s)
    i,k = np.where((peaks|(support>0))&(PITCHES>=lowest))
    post = np.stack([held[np.minimum(i+d,len(onset)-1),k] for d in (1,2,3,4)])
    quality = onset[i,k]*.87+post.mean(axis=0)*.13
    return i,k,quality,support[i,k]


def select(rows,weight,threshold):
    i,k,net,basic = rows
    scores = net+weight*basic
    keep = np.flatnonzero(scores>=threshold)
    # At most one note of the same pitch within 60 ms. Distinct rapid
    # re-articulations remain possible even if the string never went silent.
    taken = set()
    chosen = []
    for a in keep[np.argsort(-scores[keep],kind='stable')]:
        frame,p = int(i[a]),int(k[a])
        if (frame,p) in taken:
            continue
        taken.update((t,p) for t in range(frame-3,frame+4))
        chosen.append(a)
    return sorted(chosen),scores


def decode(pred,basic,scene,weight,threshold):
    from scipy.special import softmax
    rows = candidates(pred,basic,38 if scene=='drop_d' else 40)
    keep,scores = select(rows,weight,threshold)
    i,k,net,bp = rows
    notes,strings,recovered = [],[],[]
    last = {}
    for a in keep:
        start,b = int(i[a]),int(k[a])
        t,m = round(start*STEP,4),b+LOW
        if m in last:
            prev = last[m]
            prev[4] = round(min(prev[4],t-prev[0]),4)
        trace = pred[start:start+100,b,1]
        quiet = trace<.37
        tail = np.flatnonzero(quiet[3:-1]&quiet[4:])
        end = int(tail[0]+3) if len(tail) else len(trace)
        duration = round(max(.08,STEP*end),4)
        confidence = round(min(.995,.5+.5*(float(scores[a])-threshold)/(1+weight-threshold)),3)
        note = [t,m,confidence,confidence,duration]
        last[m] = note
        notes.append(note)
        # Low string first. A conditional prior, never a command to play an impossible fret.
        logits = pred[start:start+min(end,6),b,2:].mean(0)
        strings.append([t,m,*np.round(softmax(logits).astype(float),4)])
        if not bp[a]:
            recovered.append([t,m])
    audit = dict(model='guitar08',proposals=len(basic),accepted=len(notes),independent=len(recovered))
    return notes,dict(attack_review=audit,recovered=recovered,string_probs=strings)


def reconcile(pred,basic,guitar,scene,config):
    """Combine temporal and physical evidence, preserving unsupported tunings.

    The neural training set bottoms out at E2. Require no neural confirmation
    in the low register where an open-string prior can erase a detuned bass.
    In fingerstyle, ringing partials can trigger the network across strings.
    In dense grips the inverse is common, with genuine octave doublings.
    """
    from scipy.special import softmax
    from .attacks import verify
    from .performance import select_attacks
    initial,meta = decode(pred,basic,scene,config['weight'],config['threshold'])
    guarded,info = verify(basic,guitar,scene,config['guard'])
    stable = select_attacks(dict(guitar_notes=guarded,**info),scene)
    estimate = select_attacks(dict(guitar_notes=initial),scene)
    # Distinguish strummed chords from several simultaneous picked strings.
    spread = sum(g[-1][0]-g[0][0]>.016 for g in stable)/max(1,len(stable))
    dense = spread>.08 and sum(len(g)>=3 for g in estimate)>.26*max(8,len(estimate))
    single = sum(len(g)==1 for g in estimate)>.85*max(8,len(estimate))
    by_pitch = {}
    for n in initial:
        by_pitch.setdefault(n[1],[]).append(n)
    used,notes,hints,recovered = set(),[],[],[]

    def append(n):
        t,m = n[:2]
        j = min(len(pred)-1,round(t/STEP))
        logits = pred[j:j+5,m-LOW,2:].mean(0)
        hints.append([t,m,*np.round(softmax(logits).astype(float),4)])
        notes.append(n)

    for group in stable:
        for t,m,conf,d in group:
            near = min(by_pitch.get(m,[]),key=lambda n:abs(n[0]-t),default=None)
            if near and abs(near[0]-t)<=.055:
                if (near[0],m) not in used:
                    used.add((near[0],m))
                    append([t,m,max(conf,near[2]),max(conf,near[2]),d])
                continue
            j = round(t/STEP)
            peak = pred[max(0,j-2):j+3,m-LOW,0].max(initial=0)
            bass = m<45
            if bass or (not (dense or single) and
                        (peak>=.62 or (d>=.24 and conf>=.54) or conf>=.78)):
                append([t,m,conf,conf,d])
    guarded_keys = {(round(t/STEP)+offset,m) for t,m,*_ in notes for offset in range(-3,4)}
    for n in initial:
        t,m,conf,_,d = n
        if (t,m) in used or (round(t/STEP),m) in guarded_keys:
            continue
        if dense or single or conf>=.86 or (conf>=.75 and d>=.18):
            append(n)
            recovered.append([t,m])
    notes.sort()
    # End any earlier sustain on the same pitch at the next real pluck.
    last = {}
    for n in notes:
        t,m = n[:2]
        if m in last:
            old = last[m]
            old[4] = min(old[4],round(t-old[0],4))
        last[m] = n
    audit = meta['attack_review']
    audit.update(neural=len(initial),accepted=len(notes),agreement=len(used),
                 dense=dense,single=single)
    return notes,dict(attack_review=audit,recovered=recovered,string_probs=hints,
                      meter_bass=[n for n in guarded if n[1]<=50])


def variant_path(key):
    if key in ('A','B'):
        return MODEL
    if key not in ('C','D'):
        raise ValueError('Unknown model variant')
    return Path('output/train09')/key/'model.onnx'


def available():
    return ['A','B']+[k for k in ('C','D') if variant_path(k).is_file()
                      and variant_path(k).with_suffix('.json').is_file()]


def transcribe(basic,guitar,scene,variant='B'):
    if scene not in ('solo','drop_d'):
        from .attacks import verify
        return verify(basic,guitar,scene)
    model=variant_path(variant)
    config = json.loads(model.with_suffix('.json').read_bytes())
    if hashlib.sha256(model.read_bytes()).hexdigest()!=config['sha256']:
        raise ValueError('Unexpected DuskTab guitar network')
    pred = infer(features(guitar),model=model)
    if 'guard' in config:
        return reconcile(pred,basic,guitar,scene,config)
    return decode(pred,basic,scene,config['weight'],config['threshold'])
