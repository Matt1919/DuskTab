"""Project audio observations onto an editable accompaniment grid."""
import numpy as np
from .evidence import annotate_bass, annotate_notes, fuse

ROOTS = 'C Db D Eb E F F# G Ab A Bb B'.split()
LABELS = [root + suffix for root in ROOTS for suffix in ('', 'm')] + ['N']
LABELS[3], LABELS[17] = 'C#m', 'G#m'
SHAPES = ('x32010 x35543 x46664 x46654 xx0232 xx0231 x65343 x68876 '
          '022100 022000 133211 133111 244322 244222 320003 355333 '
          '466544 466444 x02220 x02210 x13331 x13321 x24442 x24432').split()


def shape(chord, capo):
    return 'N' if chord == 'N' else LABELS[(LABELS.index(chord)-2*capo) % 24]


def recommend_capo(bars):
    """Keep one capo for the song. Prefer open strings and short position shifts."""
    def cost(capo):
        total, prev = 0., None
        for bar in bars:
            for beat in bar['beats']:
                if beat['chord'] == 'N':
                    prev = None
                    continue
                name = shape(beat['chord'], capo)
                frets = SHAPES[LABELS.index(name)]
                position = min(int(x) for x in frets if x not in 'x0')
                total += (2.5 if '0' not in frets else 0) + .1 * (position-1)
                total += .12 * sum(f not in 'x0' for f in frets)
                if prev and prev[0] != frets:
                    total += .35 * abs(prev[1] - position)
                    total += .06 * sum(a != b for a, b in zip(prev[0], frets))
                prev = frets, position
        return total + .025 * capo * sum(len(b['beats']) for b in bars)
    return min(range(8), key=cost)


def grid(raw, meter=None):
    """Follow the downbeats, handling duplicate/dropped pulses and short pickups."""
    duration = raw['duration']
    b = np.unique([t for t in raw['beats'] if 0 <= t < duration])
    d = np.unique([t for t in raw['downbeats'] if 0 <= t < duration])
    if len(b) < 4:
        raise ValueError("Too few beats for a reliable chart")
    step = np.median(np.diff(b))
    direct = raw.get('scene') in ('solo','drop_d','electric')
    folded = .07 <= step <= .18 and direct
    if folded:
        # The tracker may follow subdivisions in a fast solo passage.
        # Thin the pulse, never the independent plucked-note timestamps.
        b = b[::2 if step>.09 else 3]
        step = np.median(np.diff(b))
    if len(b)<4 or not .18 < step < 2:
        raise ValueError('No stable pulse found')
    if meter is None:
        votes = np.rint(np.diff(d) / step)
        meter = 3 if (votes == 3).sum() > max(1, (votes == 4).sum()) else 4
        if folded and len(d)>=7:
            # Count repeated close intervals rather than their double period.
            fast = np.diff(d)/(2*np.median(np.diff(raw['beats'])))
            if (abs(fast-3)<.55).sum()>max(3,(abs(fast-4)<.55).sum()):
                meter=3
    if direct:
        from .meter import adapt
        adapted = adapt(b,d,duration,step,meter,folded,raw)
        if adapted:
            return adapted,meter
    period = step * meter
    # Find the best path over candidate downbeats. Half-bar insertions are
    # expensive, but allowed when supported by the subsequent phrase.
    d = d[(d >= b[0]-.15*step) & (d <= b[-1]+.15*step)]
    if len(d) < 2:
        d = np.arange(b[0], b[-1]+.1*step, period)
    cost = (d - b[0]).clip(0) / step
    back = {}
    for i, t in enumerate(d):
        for k in range(i-1, -1, -1):
            gap = (t - d[k]) / step
            if gap > 8*meter:
                break
            for count in {max(1, round(gap/meter))*meter, 2}:
                err = abs(gap - count)
                if err > .26*count:
                    continue
                candidate = (cost[k] + 4*(err/np.sqrt(count))**2 + .45*(i-k-1)
                             + .8*max(0, count/meter-1) + (1.3 if count == 2 else 0))
                if candidate < cost[i]:
                    cost[i], back[i] = candidate, (k, count)
    last = int(np.argmin(cost + (b[-1]-d).clip(0)/step))
    segments = []
    i = last
    while i in back:
        k, count = back[i]
        segments.append((d[k], d[i], count))
        i = k
    segments.reverse()
    lead = round((d[i]-b[0])/step)
    if lead > 0:
        segments.insert(0, (b[0], d[i], lead))
    tail = max(1, round((b[-1]-d[last])/step)+1)
    stop = min(duration, d[last]+tail*step)
    segments.append((d[last], stop, tail))
    if direct and len(segments)>1 and stop-d[last]<.25*step:
        segments.pop()
        a,_,count = segments[-1]
        segments[-1] = (a,stop,count)
    bars = []
    for start, end, count in segments:
        times = np.linspace(start, end, count+1)
        # Snap in-bar beats only when near the interpolated pulse.
        for j in range(1, count):
            match = b[np.argmin(abs(b-times[j]))]
            if abs(match-times[j]) < .16*step:
                times[j] = match
        for j in range(0, count, meter):
            bars.append(times[j:j+meter+1].round(4).tolist())
    return bars, meter


def smooth(probs, positions):
    """Penalize spurious one-beat changes, less so on a downbeat."""
    score = np.log(np.maximum(probs, 1e-6))
    back = []
    for i in range(1, len(score)):
        penalty = (0.40, 1.65, .85, 1.65)[positions[i]]
        prev = score[i-1, :, None] + np.eye(len(LABELS))*penalty
        score[i] += prev.max(0)
        back.append(prev.argmax(0))
    path = [int(score[-1].argmax())]
    for indices in reversed(back):
        path.append(int(indices[path[-1]]))
    return path[::-1]


def build_score(raw, meter=None, *, refine=None):
    from .performance import select_attacks, review_harmony
    scene = raw.get('scene', 'mix')
    if refine is None:
        refine = raw.get('variant','B')=='B'
    refine = refine and raw.get('attack_review', {}).get('model')=='guitar08' and scene in ('solo','drop_d')
    if refine:
        from .refine import clean, revise_grid
        raw = clean(raw)
    groups = select_attacks(raw, scene)
    bars, chosen = grid(raw, meter)
    if refine and meter is None:
        bars, chosen = revise_grid(raw, bars, chosen)
    meter = chosen
    q = np.asarray(raw['probabilities'])
    t = np.arange(len(q))*raw['chord_step']
    local, pos = [], []
    for times in bars:
        for j, (a, z) in enumerate(zip(times, times[1:])):
            # A late anticipatory chord should not swallow the whole preceding beat.
            center = a+.36*(z-a)
            mask = (t >= a) & (t < z)
            if mask.any():
                w = np.exp(-6*((t[mask]-center)/(z-a))**2)
                local.append(np.average(q[mask], axis=0, weights=w))
            else:
                local.append(q[np.argmin(abs(t-center))])
            pos.append(j)
    initial = smooth(np.array(local), pos)
    spans = [(a,z) for row in bars for a,z in zip(row,row[1:])]
    labels, votes, audit = fuse(raw, spans, local, initial, lambda q: smooth(q, pos))
    result, index = [], 0
    events = raw['strokes']
    ts = np.array([x[0] for x in events])
    # Older analyses do not contain a level envelope. Neutral dynamics in
    # that case leave the observed strum density to drive the mixed style.
    db = np.array(raw.get('guitar_db', []))
    step = raw.get('level_step', .05)
    if len(db):
        lo, hi = np.percentile(db, [10, 95])
        db = np.clip((db - lo) / max(hi-lo, 1.), 0, 1)

    def energy(start, end):
        levels = db[int(start/step):max(int(start/step)+1, int(end/step))]
        return round(float(levels.mean()), 3) if len(levels) else .5

    for times in bars:
        n = len(times)-1
        beats = []
        for j in range(n):
            k = labels[index]
            beats.append(dict(time=times[j], chord=LABELS[k],
                              support=round(float(local[index][k]), 3)))
            if index in votes:
                vote, confirm = votes[index]
                beats[-1].update(guitar_vote=LABELS[vote], bass_confirms=confirm)
            if k != initial[index]:
                beats[-1]['mix_chord'] = LABELS[initial[index]]
            index += 1
        local_times = ts[(ts >= times[0]) & (ts < times[-1])]
        phase = 4*np.interp(local_times, times, np.arange(n+1))
        # Only introduce sixteenths when there is repeated evidence for them.
        odd = (np.rint(phase) % 2 == 1) & (abs(phase - np.rint(phase)) < .32)
        div = 4 if odd.sum() >= 2 and len(phase) >= 2*n and times[-1]-times[0] > .4*n else 2
        slots = np.interp(np.arange(div*n)/div, np.arange(n+1), times)
        actions, attacks = [], {}
        for j, when in enumerate(slots):
            tol = min(.105, .45*(times[j//div+1]-times[j//div])/div)
            a, z = np.searchsorted(ts, [when-tol, when+tol])
            hit = max(events[a:z], key=lambda e: e[2], default=None)
            actions.append(hit[1] if hit and beats[j//div]['chord'] != 'N' else '-')
            if actions[-1] != '-':
                attacks[j] = dict(time=hit[0], level=energy(hit[0], hit[0]+.1))
        # Preserve raw evidence; offer a clearly marked downstroke pattern
        # if sparse detections cannot support a steady accompaniment.
        suggested = len(actions)-actions.count('-') < min(n, 2) and any(b['chord'] != 'N' for b in beats)
        played = list(actions)
        for j, beat in enumerate(beats):
            if beat['chord'] == 'N':
                continue
            if suggested:
                played[div*j:div*(j+1)] = ['D'] + ['-']*(div-1)
            elif played[div*j] == '-' and (j == 0 or beat['chord'] != beats[j-1]['chord']):
                played[div*j] = 'D'
        result.append(dict(number=len(result)+1, start=times[0], end=times[-1], beats=beats,
                           subdivision=div, observed=''.join(actions), pattern=''.join(played),
                           attacks=attacks, energy=energy(times[0], times[-1]),
                           uncertain=any(b['support'] < .46 for b in beats),
                           suggested=suggested))
    bpm = 60*sum(len(b['beats']) for b in result)/(result[-1]['end']-result[0]['start'])
    audit['triad_reviews'] = review_harmony(result, groups, LABELS, scene)
    if 'attack_review' in raw:
        audit.update(attack_review=raw['attack_review'],recovered=len(raw['recovered']))
        audit['variant']=raw.get('variant','B' if refine else 'A')
    if len(raw['beats'])>1 and np.median(np.diff(raw['beats']))<=.18:
        audit['folded_pulse']=True
    if audit.get('enabled'):
        annotate_bass(result, raw, LABELS)
    note_source=raw
    if scene in ('folk','electric','band'):
        retained={(t,m) for group in groups for t,m,_,_ in group}
        note_source={**raw,'guitar_notes':[n for n in raw.get('guitar_notes',[]) if (n[0],n[1]) in retained]}
    audit.update(annotate_notes(result, note_source, LABELS))
    # Keep four-field pitch evidence compatible with the harmony pipeline.
    # Add the learned six-string prior only when exporting to the tab solver.
    if raw.get('string_probs'):
        prior = {(t,m):p for t,m,*p in raw['string_probs']}
        groups = [[[*n,prior.get((n[0],n[1]),[])] for n in g] for g in groups]
    return dict(duration=round(raw['duration'], 4), bpm=round(bpm, 1), recognition=audit,
                scene=scene, performance=groups, stem=raw.get('stem','unknown'),
                meter=meter, bars=result, shapes=dict(zip(LABELS, SHAPES)))
