"""Guitar-scene evidence. No library lookup or reference-score input."""
from collections import Counter
import numpy as np

SCENES = ('mix','solo','folk','electric','band','drop_d')
DIRECT = ('solo','electric','drop_d')


def check_repeats(notes, guitar):
    """Weaker onset on a ringing pitch needs fresh spectral energy at 16 kHz."""
    x = np.pad(np.asarray(guitar), (1600,2000))
    window = np.hanning(1280)
    last, kept = {}, []
    for row in notes:
        t, pitch, onset, level, duration = row
        old = last.get(pitch)
        last[pitch] = row
        if old and t-old[0] < .55 and onset < .72:
            k = round(t*16000)+1600
            hz = 440*2**((pitch-69)/12)
            bins = np.rint(hz*np.arange(1,5)*4096/16000).astype(int)
            def tones(offset):
                spec = abs(np.fft.rfft(x[k+offset:k+offset+1280]*window,4096))
                return spec[bins]
            before, after = tones(-1440),tones(160)
            growth = np.maximum(0,after-before).sum()/(after.sum()+1e-8)
            if growth < .22 or (growth < .38 and onset < .55):
                if kept:
                    # Allow the previous event to continue through this rejected retrigger.
                    for prior in reversed(kept):
                        if prior[0]<t-.7:
                            break
                        if prior[1]==pitch and t-prior[0]-prior[4]<.08:
                            prior[4]=round(max(prior[4],t+duration-prior[0]),4)
                            break
                continue
        kept.append(list(row))
    return kept


def select_attacks(raw, scene):
    """Keep performed time (not rounded to the beat) and simultaneous pitches."""
    # Min blend, minimum held time, grouping width, polyphony budget.
    limit, sustain, width, voices = {
        'solo': (.48, .07, .052, 6),
        'drop_d': (.48, .07, .052, 6),
        'electric': (.53, .07, .043, 4),
        'folk': (.56, .09, .055, 5),
        'band': (.58, .08, .064, 4),
        'mix': (.55, .08, .052, 6)
    }[scene]
    groups = []
    recovered = {tuple(r) for r in raw.get('recovered', [])}
    for t, midi, onset, level, held in raw.get('guitar_notes', []):
        confidence = round(.55*onset+.45*level, 3)
        if (t,midi) in recovered:
            confidence = max(limit,confidence)
        if confidence < limit or held < sustain or not (38 if scene=='drop_d' else 40) <= midi <= 88:
            continue
        if not groups or t-groups[-1][0][0] > width:
            groups.append([])
        groups[-1].append([t,int(midi),confidence,held])
    result = []
    for group in groups:
        by_pitch = {n[1]:n for n in sorted(group,key=lambda n:n[2])}
        if scene in ('electric','band'):
            # Reject weak octave / twelfth overtones only under a much stronger
            # simultaneous fundamental. Preserve intentional octave doubling.
            by_pitch = {m:n for m,n in by_pitch.items() if not any(
                m-i in by_pitch and by_pitch[m-i][2] > n[2]+.24 for i in (12,19,24))}
        pitches = sorted(by_pitch)
        if not pitches:
            continue
        if len(pitches)>voices:
            # One instrument: keep the outer voices and best supported interior.
            inside = sorted(pitches[1:-1],key=lambda p:-by_pitch[p][2])
            pitches = [pitches[0],*inside[:voices-2],pitches[-1]]
        result.append(sorted((by_pitch[m] for m in pitches),key=lambda n:n[0]))
    return result


def review_harmony(bars, groups, labels, scene):
    """Recover otherwise empty or weak estimates from stable triads only."""
    if scene not in DIRECT or not groups:
        return 0
    notes = np.array([n for g in groups for n in g])
    changed = 0
    for bar in bars:
        beats = bar['beats']
        bounds = [v['time'] for v in beats]+[bar['end']]
        for j in range(0,len(beats),2):
            pair = beats[j:j+2]
            a,z = np.searchsorted(notes[:,0],[bounds[j]-.055,bounds[j+len(pair)]-.055])
            segment = notes[a:z]
            if len(segment)<4 or segment[-1,0]-segment[0,0]<.12:
                continue
            weights = Counter()
            for t,m,s,d in segment:
                weights[int(m)%12] += s*min(1.,.55+d)
            low = int(min(segment[:,1]))%12
            options = []
            for k,label in enumerate(labels[:-1]):
                root,minor = divmod(k,2)
                components = [weights[(root+i)%12] for i in (0,4-minor,7)]
                if min(components)<.30:
                    continue
                options.append((sum(components)/sum(weights.values())+.09*(root==low),label))
            options.sort(reverse=True)
            if not options or options[0][0]<.84 or (len(options)>1 and options[0][0]-options[1][0]<.08):
                continue
            for b in pair:
                if (b['chord']=='N' or b['support']<.32) and b['chord']!=options[0][1]:
                    b['prior_chord']=b['chord']
                    b['chord']=options[0][1]
                    b['note_vote']=round(min(1.,options[0][0]),3)
                    b['support']=0.
                    changed+=1
    return changed
