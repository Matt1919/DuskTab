"""Local acoustic decisions after the v0.8 network. No reference input."""
from bisect import bisect_left, bisect_right
import numpy as np
from .meter import _sequence


def clean(raw):
    """Keep firm re-attacks and deliberate octaves, including rolled grips."""
    notes=raw['guitar_notes']
    times=[n[0] for n in notes]
    stats=dict(raw['attack_review'])
    if (len(notes)<8 or stats.get('dense') or stats.get('single')):
        return raw
    out=[]
    last={}
    removed=set()
    echoes=partials=0
    for row in notes:
        t,m,confidence,level,held=row
        # Measure local texture independently of the whole-song classification.
        nearby=notes[bisect_left(times,t-.035):bisect_right(times,t+.035)]
        population=bisect_right(times,t+.65)-bisect_left(times,t-.65)
        prior=last.get(m)
        weak=confidence<.73 and m>=45
        if weak and population<14 and len(nearby)<4:
            repeated=prior and t-prior[0]<.55 and prior[2]>confidence+.055
            # Suppress a weaker coincident overtone only under a strong bass.
            upper=confidence<.675 and any(m-n[1] in (12,19,24) and n[2]>confidence+.19
                                              and n[2]>.81 for n in nearby)
            if repeated or upper:
                removed.add((t,m))
                if repeated:
                    echoes+=1
                    if abs(prior[0]+prior[4]-t)<.08:
                        prior[4]=round(t+held-prior[0],4)
                else:
                    partials+=1
                continue
        last[m]=list(row)
        out.append(last[m])
    stats.update(before_refine=len(notes),accepted=len(out),weak_repeat=echoes,weak_partial=partials)
    def retained(key):
        return [n for n in raw.get(key,[]) if (n[0],n[1]) not in removed]
    return dict(raw,guitar_notes=out,string_probs=retained('string_probs'),
                recovered=retained('recovered'),attack_review=stats)


def revise_grid(raw,bars,meter):
    """Test metrical level when downbeats and the decoded bar clock disagree."""
    d=np.unique(raw['downbeats'])
    b=np.unique(raw['beats'])
    if len(d)<12 or len(b)<24 or len(bars)<12:
        return bars,meter
    gaps=np.diff(d)
    step=float(np.median(np.diff(b)))
    pulse=float(np.median(gaps))
    old=float(np.median([z[-1]-z[0] for z in bars]))
    regular=np.mean(np.abs(gaps/pulse-1)<.20)
    if step<=.18 or old<=0 or not .45<pulse<6:
        return bars,meter
    # A stable pair of tactus beats can be the bar, even if the beat tracker
    # counted every second beat. Insert the missing beats inside each bar.
    if regular>.72 and 1.75<old/pulse<2.25 and 1.65<pulse/step<2.45:
        period=pulse
        beats=4
    # Triplet arpeggios sometimes cause the tracker to pulse at the note
    # rate. Compare the downbeat intervals with the shorter decoded grid.
    elif (old<1.65 and 1.6<pulse/old<2.4 and regular>.4 and
          np.quantile(np.diff(b),.85)>1.6*step):
        period=pulse*2
        beats=4
    else:
        return bars,meter
    bass=np.array([t for t,m,s,_,_ in raw['guitar_notes'] if m<=50 and s>.69])
    anchors=np.zeros(len(d))
    if len(bass):
        for i,t in enumerate(d):
            anchors[i]=max(0.,1.-np.min(np.abs(bass-t))/.16)
    starts=_sequence(d,period,anchors)
    if len(starts)<6 or starts[0]-b[0]>period or b[-1]-starts[-1]>2*period:
        return bars,meter
    end=min(raw['duration'],max(b[-1]+step,starts[-1]+period))
    if end-starts[-1]<.2*period:
        starts=starts[:-1]
    grid=[]
    for lo,hi in zip(starts,[*starts[1:],end]):
        times=np.linspace(lo,hi,beats+1)
        for j in range(1,beats):
            near=b[np.argmin(abs(b-times[j]))]
            if abs(near-times[j])<.16*(hi-lo)/beats:
                times[j]=near
        grid.append(times.round(4).tolist())
    return grid,beats
