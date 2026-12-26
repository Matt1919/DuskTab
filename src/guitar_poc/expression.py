"""Estimate pluck level and damping from an aligned single-channel signal.

The input can contain simultaneous pitches. No score, track identity, target
string, or reference offsets are needed; the arranger enforces string reuse.
"""
from collections import defaultdict
import numpy as np
from scipy import fft, ndimage, signal

RATE = 16000
HOP = 160
FFT = 4096


def _tracks(audio, pitches):
    """10 ms tracks of pitch-specific partial amplitudes and total level."""
    frame = 1600
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(audio, (frame//2, frame//2)), frame)[::HOP]
    freq = 440 * 2 ** ((np.asarray(pitches)[:, None] - 69) / 12)
    bins = np.rint(freq * np.arange(1, 5) * FFT / RATE).astype(int)
    taps = np.clip(bins[:, :, None] + np.arange(-1, 2), 0, FFT//2)
    window = np.hanning(frame).astype('f')
    harm = np.empty((len(frames), len(pitches), 4), dtype='f')
    level = np.empty(len(frames), dtype='f')
    for i in range(0, len(frames), 384):
        block = frames[i:i+384]
        spec = abs(fft.rfft(block*window, FFT, axis=1))
        harm[i:i+len(block)] = np.max(spec[:, taps], axis=-1)
        level[i:i+len(block)] = np.sqrt((block[:, 480:1120]**2).mean(axis=1))
    harm[:, bins>=FFT//2] = 0
    return harm, level


def _shape(trace, old):
    """Distinguish a fast shared drop from a slowly ringing pitch."""
    n = len(trace)
    if n < 14:
        return old, 'natural'
    # A single partial can be shared with a lower note. Limit its influence
    # and look for agreement with the partials present at attack.
    peaks = np.maximum(trace[:10].max(axis=0), 1e-6)
    weights = peaks**.72 * np.array([1.5, 1., .85, .7])
    weights[peaks < peaks.max()*.065] = 0
    weights /= weights.sum()
    relative = np.minimum(trace/peaks, 1.18)
    envelope = 20*np.log10(np.maximum(1.e-5, relative@weights))
    db = ndimage.median_filter(envelope, size=5, mode='nearest')
    # Compare 50 ms before and after the candidate stop. A gradual decay
    # alone must not produce a hard mute. Require the loss to persist.
    idx = np.arange(7, n-6)
    early = db[idx-4]
    late = db[idx+4]
    stays = ndimage.maximum_filter1d(db, size=5, mode='nearest')[idx+4]
    drops = (early-late > 10) & (late < -15) & (stays < -11) & (early > -19)
    stops = idx[drops]
    if stops.size and stops[0] <= old*100+10:
        k = int(stops[0])
        # End at the steep slope, not at the bottom of the silence.
        lo = max(4, k-4)
        center = lo + int(np.argmin(np.diff(db[lo:k+6]))) + 1
        return max(.065, center*.01), 'damped'
    # A sustained low level is a less precise cue than a clear stop.
    below = np.flatnonzero((ndimage.maximum_filter1d(db, 9, mode='nearest') < -19)
                           & (np.arange(n)>10))
    if len(below) and below[0]*.01 < old-.09:
        return max(.09, .33*old+.67*(below[0]*.01)), 'decay'
    at = max(7, int(round(old*100)))
    consistent = np.mean(relative[at:at+8],axis=0) if at+9<n else np.zeros(4)
    partials = (consistent>.27) & (weights>.09)
    if (at+9 < n and np.median(db[at-2:at+8]) > -10.5 and
            (partials.sum()>=2 or (weights[0]>.72 and consistent[0]>.47))):
        # Avoid borrowing energy from a later attack in a crowded passage.
        stop = ndimage.uniform_filter1d(db,5,mode='nearest') < -15
        rise = np.r_[np.zeros(6,dtype=bool),db[6:]-db[:-6]>9]
        limits = np.flatnonzero((stop | rise) & (np.arange(n)>at))
        last = min(n-1, limits[0] if len(limits) else n-1)
        extra = min(.42, old*.72, (last-at)*.01)
        if extra>=.09:
            return old+.55*extra, 'ring'
    return old, 'natural'


def phrase_levels(audio, rate):
    """Return a 10 ms timeline of relative levels, no waveform or pitch data."""
    x = np.asarray(audio, dtype='f')
    if not len(x):
        return []
    # Average power in 10 ms blocks. Include the final partial block.
    edges = np.arange(0, len(x), rate / 100).astype(int)
    power = np.add.reduceat(x*x, edges) / np.diff(np.r_[edges, len(x)])
    peak = max(1e-10, float(power.max()))
    return np.round(10*np.log10(np.maximum(power/peak, 1e-7)), 1).tolist()


def analyze(audio, rate, notes):
    """Return JSON-safe controls keyed by 0.1 ms onset and sounding MIDI pitch."""
    if not len(notes):
        return {}
    x = np.asarray(audio,dtype='f')
    if x.ndim!=1 or not np.isfinite(x).all() or rate<=0:
        raise ValueError('Need finite mono audio and positive sample rate')
    if not len(x) or np.max(np.abs(x))<1e-6:
        return {}
    if rate!=RATE:
        from math import gcd
        step = gcd(rate, RATE)
        x = signal.resample_poly(x, RATE//step, rate//step)
    x = x/np.max(abs(x))
    groups = defaultdict(list)
    for t,m,d in notes:
        if 0<=t<len(x)/RATE and d>0:
            groups[int(m)].append((float(t),float(d)))
    if not groups:
        return {}
    harm, levels = _tracks(x, sorted(groups))
    floor = max(float(np.quantile(levels,.75))*.006,1e-7)
    events=[]
    for j,m in enumerate(sorted(groups)):
        items = sorted(groups[m])
        for ii,(t,d) in enumerate(items):
            next_t = items[ii+1][0] if ii+1<len(items) else len(x)/RATE
            end = min(t+d+.9, next_t, len(x)/RATE)
            start = min(len(levels)-1, round(t*100))
            limit = max(start+1,round(end*100))
            trace = harm[start:limit,j]
            peak = trace[:10].max(axis=0)
            before = harm[max(0,start-6),j] if start>1 else 0
            # Use energy gained at this pitch and the surrounding recording
            # level, not the transcription confidence, to scale the attack.
            fresh = np.maximum(peak-.76*before,peak*.24)
            energy = np.sqrt(np.sum(fresh**2 * [1., .74, .52, .38]))
            level = max(float(levels[start:start+9].max()),floor)
            db = 20*np.log10(max(1.e-6,energy)**.68 * level**.32)
            hold,kind = _shape(trace,d)
            hold = max(.001,min(hold,next_t-t))
            events.append((t,m,hold,kind,db))
    dbs = [e[-1] for e in events]
    median = float(np.median(dbs))
    controls={}
    for t,m,hold,kind,db in events:
        # Moderate dynamic range. A weak fundamental or a recording artifact
        # should not erase an otherwise playable note.
        velocity = np.clip(.77*10**((db-median)*.53/20), .24, 1.20)
        controls[f'{round(t*10000)}-{m}'] = [round(hold,4),round(float(velocity),4),kind]
    return controls
