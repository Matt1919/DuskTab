"""Recognise chord quality over a local, stable root. No song lookup."""
from collections import Counter
from itertools import groupby
import numpy as np


def _quality(notes, index):
    root, minor = divmod(index,2)
    events = {}
    for t,m,onset,strength,length in notes:
        if onset<.44 or strength<.31 or length<.07:
            continue
        pc = (int(m)-root)%12
        # A doubled pitch class in one strum is one observation.
        weight = (.55*onset+.45*strength)*min(1.,.65+length)
        strikes = events.setdefault(pc,[])
        if strikes and t-strikes[-1][0]<.075:
            strikes[-1]=(strikes[-1][0],max(strikes[-1][1],weight))
        else:
            strikes.append((t,weight))
    weight = Counter({i:sum(v for _,v in rows) for i,rows in events.items()})
    count = Counter({i:len(rows) for i,rows in events.items()})
    if not count[0] or sum(count.values())<4:
        return None
    third=4-minor
    core=weight[0]+weight[third]+weight[7]
    def supported(pc):
        return (count[pc]>=2 and events[pc][-1][0]-events[pc][0][0]>=.14
                and weight[pc]>=.105*sum(weight.values()))
    if not count[third]:
        if not minor and not count[3] and count[7]:
            for pc,quality in [(5,'sus4'),(2,'sus2')]:
                if supported(pc) and (core+weight[pc])>.88*sum(weight.values()):
                    return quality
        return None
    if weight[third] < weight[7-third] or count[0]+count[third]<3:
        return None
    # The 3rd and 7th define the shell even if the fifth is omitted.
    for pc,quality in [(10,'7'),(11,'maj7'),(9,'6'),(2,'add9')]:
        if minor and pc in (11,2):
            continue
        ninth = pc==10 and supported(2)
        explained = core+weight[pc]+(weight[2] if ninth else 0)
        if (supported(pc) and explained>=.78*sum(weight.values()) and
                weight[pc]>=max(weight[k] for k in range(12) if k not in (0,third,7,pc,2 if ninth else pc))):
            if pc in (9,2) and (not count[7] or count[pc]<3):
                continue
            return '9' if ninth else quality
    return None


def refine(bars, notes, names):
    """Pool corroborating tones inside each chord region, without crossing a change."""
    changes = 0
    for bar in bars:
        offset = 0
        for label,seq in groupby(bar['beats'],lambda b:b['chord']):
            beats=list(seq)
            offset += len(beats)
            if len(beats)<2 or any('bass_pc' in b for b in beats):
                continue
            end=bar['beats'][offset]['time'] if offset<len(bar['beats']) else bar['end']
            a,z=np.searchsorted(notes[:,0],[beats[0]['time']-.055,end-.06])
            region=notes[a:z]
            if len(region)<4:
                continue
            if label=='N':
                # Avoid inventing harmony over a monophonic line.
                if len(region)<8 or sum(np.diff(region[:,0])<.055)<3:
                    continue
                root=int(min(region[:,1]))%12
                options=[]
                for idx in (root*2,root*2+1):
                    color=_quality(region,idx)
                    if color in ('7','maj7','9'):
                        options.append((idx,color))
                if len(options)!=1:
                    continue
                idx, color=options[0]
                for beat in beats:
                    beat.update(chord=names[idx],prior_chord='N',support=0.)
            else:
                color=_quality(region,names.index(label))
            if color:
                for beat in beats:
                    if beat.get('color')!=color:
                        changes+=1
                    beat['color']=color
    return changes
