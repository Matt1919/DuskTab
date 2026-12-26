"""Recover bar boundaries when the downbeat tracker follows subdivisions."""
import numpy as np


def _period(d, target):
    # Look at several neighbours, so a spurious half-bar cannot outvote
    # repeated full-bar gaps. Use approximate beat tempo as a soft prior.
    gaps = np.concatenate([d[j:]-d[:-j] for j in range(1,min(len(d),7))])
    gaps = gaps[(gaps>.67*target)&(gaps<1.45*target)]
    if len(gaps)<3:
        return target
    grid = np.linspace(.68*target,1.44*target,90)
    density = np.exp(-.5*((gaps[:,None]/grid-1)/.056)**2).sum(0)
    weight = np.exp(-.5*((grid/target-1)/.29)**2)
    return float(grid[(density*weight).argmax()])


def _sequence(d, period, bass):
    """Shortest path with asymmetric cost for slowly stretched endings."""
    cost = 4*(d-d[0])/period
    parent = {}
    for i,t in enumerate(d):
        for j in range(i-1,-1,-1):
            ratio = (t-d[j])/period
            if ratio>7:
                break
            if ratio<.65:
                continue
            for n in {1,max(1,round(ratio))}:
                rel = ratio/n
                delta = (rel-1)/(.37 if rel>=1 else .17)
                penalty = 2*abs(delta)-1 if abs(delta)>1 else delta**2
                value = cost[j]+penalty+2.35*(n-1)+.12*(i-j-1)+.45-bass[i]
                if value<cost[i]:
                    cost[i] = value
                    parent[i] = (j,n)
    i = int(np.argmin(cost+3.4*(d[-1]-d)/period))
    starts = [d[i]]
    while i in parent:
        j,n = parent[i]
        starts.extend(np.linspace(d[i],d[j],n+1)[1:])
        i=j
    return np.array(starts[::-1])


def adapt(b, d, duration, step, meter, folded, raw):
    """Return an alternative grid only when enough downbeats support it."""
    if len(d)<7:
        return None
    gaps = np.diff(d)
    # Stable pulses with consistent downbeat phase need no replacement.
    nominal = step*meter
    regular = np.mean(abs(gaps/nominal-1)<.13)>.8 and d[0]-b[0]<step
    if not folded and regular and duration-d[-1]>.25*step:
        return None
    # For a tightly trimmed, regular performance, both the beginning and
    # end of the audio can disambiguate tracks locked onto beat three.
    if not folded and b[0]<.12*step and duration-b[-1]<1.15*step:
        count = round(duration/nominal)
        if count>=4:
            pulse = duration/(count*meter)
            distance = abs(b/pulse-np.rint(b/pulse))
            if abs(pulse/step-1)<.05 and np.mean(distance<.12)>.68:
                edges = np.linspace(0,duration,count*meter+1)
                return [edges[i:i+meter+1].round(4).tolist() for i in range(0,len(edges)-1,meter)]
    if regular and not folded:
        return None
    period = _period(d,nominal)
    if folded:
        # The dense pulse is ambiguous. Prefer a strong cluster of actual
        # neighbouring downbeats over the harmonic at twice the period.
        candidate = np.median(gaps)
        close = gaps[abs(gaps/candidate-1)<.13] if candidate>0 else []
        if len(close)>=.3*len(gaps) and candidate>.55:
            period = float(np.median(close))
    elif np.mean(gaps<.75*period)>.35 and len(d)>24:
        period *= 1.10
    bass = np.zeros(len(d))
    for t,m,o,l,held in raw.get('meter_bass',raw.get('guitar_notes',[])):
        if m<=50 and min(o,l)>.35 and held>.10:
            i = np.searchsorted(d,t-.15)
            while i<len(d) and d[i]<=t+.15:
                bass[i] = max(bass[i], .55*o*(1-.45*abs(d[i]-t)/.15))
                i+=1
    weights = dict(zip(raw['downbeats'],raw.get('downbeat_strength',[])))
    if weights and len(d)>24:
        bass += .46*np.tanh(np.array([weights.get(t,0)-2 for t in d]))
    starts = _sequence(d,period,bass)
    if len(starts)<4:
        return None
    if starts[0]-b[0]>.55*period:
        count = max(1,round((starts[0]-b[0])/period))
        starts = np.r_[np.linspace(b[0],starts[0],count,endpoint=False),starts]
    # Cover runs where only beat, not downbeat, detections survive.
    while b[-1]-starts[-1]>1.22*period:
        starts = np.append(starts,starts[-1]+period)
    if len(starts)>1 and duration-starts[-1]<.12*period:
        starts = starts[:-1]
    end = min(duration,max(b[-1]+step,starts[-1]+period))
    out = []
    for a,z in zip(starts,[*starts[1:],end]):
        times = np.linspace(a,z,meter+1)
        for i in range(1,meter):
            match = b[np.argmin(abs(b-times[i]))]
            if abs(match-times[i])<.18*(z-a)/meter:
                times[i]=match
        out.append(times.round(4).tolist())
    return out
