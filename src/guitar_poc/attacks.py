"""Rescore a guitar attack from its waveform and neighbouring pitch proposals."""
import numpy as np

# GuitarSet calibration split only. See examples/calibrate07.py.
BIAS = -6.127898
WEIGHTS = (5.197659, 4.941438, 0.301003, 0.180204, 0.648518, -0.503664, 0.563613,
           -8.099207, -5.257297, 0.497594, -0.075892, 0.142772, -1.548085, 1.090492,
           2.019964, -1.218702, -0.175735, 0.169348, -0.877299, 0.252975, 0.793667)


def evidence(notes, guitar):
    """A row of dimensionless features per Basic Pitch proposal, at 16 kHz."""
    x = np.pad(np.asarray(guitar), (1800, 3400))
    window = np.hanning(1536)
    rows = []
    times = np.array([r[0] for r in notes])
    last = {}
    for t, pitch, onset, level, duration in notes:
        start = round(16000*t)+1800
        hz = 440*2**((pitch-69)/12)
        bins = np.rint(hz*np.arange(1,7)[:,None]*[.988,1,1.012]*4096/16000).astype(int).clip(0,2048)
        # A candidate below the actual pitch will often have peaks only at
        # even multiples. An upper partial may share its onset with a bass.
        def spectrum(offset):
            s = abs(np.fft.rfft(x[start+offset:start+offset+len(window)]*window,4096))
            return s[bins].max(axis=1), s.max()+1e-8
        pre, _ = spectrum(-1640)
        post, peak = spectrum(0)
        tail, tail_peak = spectrum(1056)
        rise = np.maximum(0,post-pre)
        power = post.sum()+1e-8
        near = np.searchsorted(times,[t-.042,t+.042])
        rivals = [(pitch-m,.55*o+.45*v) for _,m,o,v,_ in notes[slice(*near)] if m!=pitch]
        confidence = .55*onset+.45*level
        def rival(intervals):
            return max((s for diff,s in rivals if diff in intervals),default=0.)
        high = rival((12,19,24,28,31))
        low = rival((-12,-19,-24,-28,-31))
        gap = t-last.get(pitch,-2.)
        last[pitch] = t
        rows.append([onset,level,min(duration,.5),float(gap<.55),float(gap<.23),
                     high,low,max(0,high-confidence),max(0,low-confidence),
                     max([s for _,s in rivals]+[0]), min(6,len(rivals)),
                     post[0]/peak, tail[0]/tail_peak,post[::2].sum()/power,
                     rise.sum()/power, rise[0]/peak, rise[::2].sum()/peak,
                     np.log(.002+rise[0]/peak), np.log(.002+post[0]/peak),
                     np.log(.002+rise.sum()/peak),np.log(.002+tail[0]/tail_peak)])
    return np.array(rows)


def verify(notes, guitar, scene, calibration=None):
    """Preserve timestamps. Recover quiet attacks separately from pruning echoes."""
    from .performance import check_repeats, select_attacks
    kept = check_repeats(notes, guitar)
    if scene not in ('solo','drop_d') or not notes:
        return kept, {}
    features = evidence(notes, guitar)
    weights,bias = (calibration['weights'],calibration['bias']) if calibration else (WEIGHTS,BIAS)
    scores = 1/(1+np.exp(-(features@weights+bias)))
    prior = {(n[0],n[1]):n for n in kept}
    groups = select_attacks({'guitar_notes':kept},scene)
    # Repeated full grips often double the bass at a real upper octave.
    strumming = len(groups)>=8 and sum(len(g)>=3 for g in groups)>.42*len(groups)
    accepted, active, rescued = [], {}, []
    audit = dict(echo=0,partial=0,weak=0)
    for row, f, score in zip(notes,features,scores):
        t, m, onset, level, length = row
        key = (t,m)
        current = prior.get(key,row)
        original = key in prior and round(.55*onset+.45*level,3)>=.48 and current[4]>=.07
        upper, lower = f[7:9]
        fund, tail, odd, growth, flux = f[11:16]
        # Explicit low tuning unlocks D2. Its fundamental is often weak on
        # small mics, so allow long, supported open-string proposals through.
        bass = scene=='drop_d' and m==38 and length>=.12 and onset>=.35 and score>=.08
        if calibration and m<45 and length>=.12 and onset>=.35:
            # Below training range, a sustained low fundamental is more
            # informative than an onset model trained on standard tuning.
            bass |= bool((m<40 and length>=.30 and level>=.32)
                         or (score>=.48 and level>=.35 and onset>=.52))
        fresh = score>.60 and flux>.22 and onset>=.42 and length>=.07
        if not original:
            if not (bass or fresh):
                # Continue providing the sub-threshold evidence for harmonic analysis.
                if key in prior:
                    accepted.append(current)
                continue
            rescued.append([t,m])
        # Protect clear, independent attacks, particularly true octave pairs.
        protected = (m<=40 or level>=.63 or
                     (fund>.48 and odd>.52 and upper<.11) or
                     (tail>.32 and odd>.26 and growth>.31 and length>.19 and upper<.12))
        prev = active.get(m)
        echo = (prev is not None and t-prev[0]-prev[4]<.09
                and growth<.22 and onset<.65)
        partial = max(upper,lower)>.15
        reject = not protected and (partial or score<.35)
        if strumming:
            reject = not protected and score<.13 and (partial or growth<.28)
        if original and (echo or reject) and not (calibration and bass and not echo):
            audit['echo' if echo else 'partial' if partial else 'weak']+=1
            if echo and t-prev[0]-prev[4]<.08:
                prev[4] = round(max(prev[4],t+current[4]-prev[0]),4)
            continue
        active[m] = list(current)
        accepted.append(active[m])
    return accepted, dict(attack_review=dict(audit,dense=strumming), recovered=rescued)
