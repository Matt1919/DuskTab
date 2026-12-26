"""Conservative ornament candidates from audio only. No score labels or title."""
from bisect import bisect_left
from math import gcd

import numpy as np
from scipy import fft, ndimage, signal

RATE, HOP, SIZE = 8000, 40, 2048


def _key(t, m):
    return f'{round(t*10000)}-{int(m)}'


class Spectrum:
    def __init__(self, x):
        self.x = x
        self.frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, 256), 512)[::HOP]
        self.window = np.hanning(512).astype('f')
        self.hf = signal.sosfilt(signal.butter(3, 2050, fs=RATE, btype='high', output='sos'), x)
        self.floor = np.mean(x*x)*1e-4 + 1e-12

    def patch(self, center, left, right):
        a = max(0, round((center-left)*200))
        z = min(len(self.frames), round((center+right)*200))
        return abs(fft.rfft(self.frames[a:z]*self.window, SIZE, axis=1)), np.arange(a,z)*.005-center

    def db(self, x, start, end):
        a=max(0,round(start*RATE))
        b=min(len(x),round(end*RATE))
        return 10*np.log10(max(self.floor, float(np.mean(x[a:b]**2)) if b>a else 0))


def pitch(spec, lo, hi):
    """Interpolated peak plus a relative level for each frame."""
    scale=SIZE/RATE
    i=max(2,int(np.floor(lo*scale)))
    j=min(SIZE//2-2,int(np.ceil(hi*scale)))
    k=spec[:,i:j+1].argmax(axis=1)+i
    a,b,c=np.log(1e-9+spec[np.arange(len(k))[:,None],k[:,None]+np.arange(-1,2)]).T
    shift=np.clip(.5*(a-c)/np.minimum(-1e-6,a-2*b+c),-.5,.5)
    return (k+shift)/scale, np.exp(b)


def _vibrato(an, t, f, duration):
    # Ignore the noisy beginning, and keep a margin before the release.
    if duration < .59 or f < 155:
        return
    spec,dt=an.patch(t,0,min(duration-.07,2.4))
    spec=spec[dt>=.09]
    if len(spec)<83: return
    paths=[]
    for h in (1,2):
        freq,amp=pitch(spec,f*h*.961,f*h*1.04)
        if np.median(amp)<.074*np.median(spec.max(axis=1)): return
        paths.append(1200*np.log2(freq/(f*h)))
    if any(np.percentile(abs(p),90)>48 for p in paths): return
    x,y=[signal.detrend(ndimage.median_filter(p,5)) for p in paths]
    if min(x.std(),y.std())<3.2 or np.corrcoef(x,y)[0,1]<.66: return
    motion=(x+y)/2
    seconds=np.arange(len(x))*.005
    freq=fft.rfftfreq(1024,.005)
    peaks=abs(fft.rfft(motion*np.hanning(len(x)),1024))
    hz=freq[np.argmax(peaks)]
    if not (3.8<=hz<=8.6 and hz*seconds[-1]>=2.25): return
    w=2*np.pi*hz*seconds
    a,b=np.linalg.lstsq(np.stack((np.sin(w),np.cos(w)),1),motion,rcond=None)[0]
    depth=float(np.hypot(a,b))
    if not 5<=depth<=42 or np.std(motion-a*np.sin(w)-b*np.cos(w))>motion.std()*.67: return
    return dict(kind='vibrato',hz=round(float(hz),2),cents=round(min(depth*.74,21),1),
                phase=round(float(np.arctan2(b,a)),3),span=round(float(seconds[-1]),3))


def _motion(an,t,p,q):
    """Look for a directed pitch change at two partials, or an abrupt quiet slur."""
    low,high=sorted([p,q])
    if low<103 or high>890: return
    spec,dt=an.patch(t,.135,.095)
    pre=(dt<-.065)
    post=(dt>=.04)
    if pre.sum()<7 or post.sum()<6:return
    # Reject a new strong pick and a silence separating two independent attacks.
    old=an.db(an.x,t-.092,t-.032)
    attack=an.db(an.x,t,t+.035)
    late=an.db(an.x,t-.035,t)
    noise=an.db(an.hf,t-.005,t+.024)
    noise_prior=an.db(an.hf,t-.085,t-.027)
    if late<old-5 or attack>late+5.3 or attack<old-9 or noise>attack-9: return
    trajectories=[]
    for h in (1,2):
        freq,amp=pitch(spec,low*h*.958,high*h*1.043)
        relative=amp/(spec.max(axis=1)+1e-8)
        if min(np.median(relative[pre]),np.median(relative[post]))<.082: continue
        cents=1200*np.log2(freq/(p*h))
        distance=1200*np.log2(q/p)
        if abs(np.median(cents[pre]))>39 or abs(np.median(cents[post])-distance)>39: continue
        trajectories.append(ndimage.median_filter(cents/distance,3))
    if not trajectories: return
    if len(trajectories)==2 and abs(distance)>150:
        a,b=trajectories
        pos=.5*(a+b)
        mid=(pos>.16)&(pos<.84)&(np.abs(a-b)<.17)&(dt>-.10)&(dt<.031)
        start=np.flatnonzero(mid)
        if len(start)>=4 and np.max(np.diff(start))<=2 and np.ptp(pos[mid])>.28:
            if (np.corrcoef(dt[mid],pos[mid])[0,1]>.87 and noise-noise_prior<10
                    and np.median(dt[mid])<.005 and np.max(np.diff(pos[mid]))<.48):
                span=np.clip((np.ptp(dt[mid])+.012)*1.35,.037,.115)
                return dict(kind='slide',span=round(float(span),3))
    # Quiet step, no intervening glide. Exact hand technique remains uncertain.
    if noise-noise_prior>5 or noise>attack-15 or attack-late>2.6 or abs(distance)>410:return
    path=trajectories[-1]
    if np.count_nonzero((path>.23)&(path<.77))>5: return
    if np.mean(abs(path[pre])<.26)<.7 or np.mean(abs(path[post]-1)<.26)<.7: return
    return dict(kind='hammer' if q>p else 'pull')


def analyze_ornaments(audio, rate, notes):
    """Compact time-pitch map. String and fret constraints are applied after arranging."""
    if not notes:return {}
    x=np.asarray(audio,dtype='f')
    if x.ndim!=1 or rate<=0 or not np.isfinite(x).all():raise ValueError('Finite mono audio required')
    if not len(x) or np.max(abs(x))<1e-6:return {}
    g=gcd(rate,RATE)
    if rate!=RATE:x=signal.resample_poly(x,RATE//g,rate//g)
    x=x/np.max(abs(x))
    an=Spectrum(x)
    notes=sorted((float(t),int(m),float(d)) for t,m,d in notes if 0<=t<len(x)/RATE and d>0)
    times=[n[0] for n in notes]
    hz=lambda m:440*2**((m-69)/12)
    result={}
    for j,(t,m,d) in enumerate(notes):
        key=_key(t,m)
        # A player may only start vibrato during the held part of a long note.
        for offset in (0,.23,.46,.69,.92):
            if d-offset<.59: break
            vib=_vibrato(an,t+offset,hz(m),min(.85,d-offset))
            if vib:
                result[key]=dict(vib,delay=round(.09+offset,2))
                break
        if t<.14 or d<.105 or j==0:continue
        # Simultaneous new plucks make a single string ambiguous.
        if t-times[j-1]<.065 or (j+1<len(notes) and times[j+1]-t<.055):continue
        for a,p,dur in reversed(notes[bisect_left(times,t-.96):j]):
            if not (1<=abs(p-m)<=5 and .115<t-a and -.035<=a+dur-t<=.065):continue
            move=_motion(an,t,hz(p),hz(m))
            if move:
                result[_key(a,p)+'/'+key]=move
    return result
