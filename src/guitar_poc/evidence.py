"""Conservative combination of full-mix harmony with isolated instruments."""
from collections import Counter
from itertools import groupby

import numpy as np


def fuse(raw, times, posterior, initial, decode):
    """Rescore plausible weak beats only when independent sources support them."""
    votes = raw.get('guitar_chords', [])
    low = raw.get('bass', [])
    if not votes:
        return initial, {}, {}
    edges = np.asarray([a for a, _ in times]+[times[-1][1]])
    sources = [Counter() for _ in times]
    bass = [Counter() for _ in times]
    for time, idx, score, margin in votes:
        if score < .36 or margin < .30:
            continue
        i = int(np.searchsorted(edges, time+.025, side='right'))-1
        if 0 <= i < len(times):
            sources[i][idx] += 1
    for time, pc, margin, db in low:
        i = int(np.searchsorted(edges, time, side='right'))-1
        if 0 <= i < len(times) and margin > .20 and db > -45:
            bass[i][pc] += 1

    compared = sum(sum(c.values()) for c in sources)
    matches = sum(c[k] for c, k in zip(sources, initial))
    reliable = compared >= 6 and matches/compared >= .62
    revised = np.array(posterior, copy=True)
    evidence = {}
    for i, counts in enumerate(sources):
        if not counts or initial[i] == 24:
            continue
        top, hits = counts.most_common(1)[0]
        if hits*2 <= sum(counts.values()):
            continue
        root = top//2
        confirm = bass[i][root] >= 2 and bass[i][root]*2 > sum(bass[i].values())
        evidence[i] = (top, confirm)
        # No unconditional voting. A conflicting stem may be another guitar.
        if not reliable or posterior[i][top] < .08 or max(posterior[i]) > .74:
            continue
        if confirm or hits >= 2:
            revised[i, top] *= 2.4 if confirm else 1.65
    labels = decode(revised)
    # A sustained unvoiced interval cannot turn into a chord through smoothing.
    for i, (old, new) in enumerate(zip(initial, labels)):
        if old != new and (i not in evidence or evidence[i][0] != new or
                           revised[i,new] == posterior[i][new]):
            labels[i] = old
    return labels, evidence, dict(guitar_votes=compared, agreement=round(matches/max(1,compared),3),
                                  enabled=reliable, changed=sum(a!=b for a,b in zip(labels,initial)))


def annotate_bass(bars, raw, names):
    """Look for a sustained low guitar third, ignoring overtones and passing bass."""
    spectrum = np.asarray(raw.get('guitar_low', []))
    if not len(spectrum) or not raw.get('guitar_chords'):
        return
    bass = np.asarray(raw.get('bass', []))
    for bar in bars:
        offset = 0
        for chord, group in groupby(bar['beats'], lambda v:v['chord']):
            beats = list(group)
            offset += len(beats)
            if chord=='N' or len(beats)<2 or not any(b.get('guitar_vote')==chord for b in beats):
                continue
            index = names.index(chord)
            third = (index//2 + 4-index%2) % 12
            j = (third-40) % 12
            end = bar['beats'][offset]['time'] if offset < len(bar['beats']) else bar['end']
            if len(bass):
                a,z = np.searchsorted(bass[:,0], [beats[0]['time'],end])
                active = [int(pc) for _,pc,m,db in bass[a:z] if m > .2 and db > -45]
                if len(active) >= 3 and active.count(third)*2 <= len(active):
                    continue
            frames = spectrum[round(10*beats[0]['time'])+1:round(10*end)-1]
            if len(frames) < 4:
                continue
            # The third must actually be the lowest salient guitar note.
            lower = frames[:,:j].max(axis=1, initial=0)
            hit = (frames[:,j] >= 31) & (lower < 29) & (frames[:,j] > 1.4*lower)
            if hit.mean() >= .55 and hit[:len(hit)//2].any() and hit[len(hit)//2:].any():
                for beat in beats:
                    beat['bass_pc'] = third
                    beat['bass_support'] = round(float(hit.mean()),2)


def color_tone(notes, chord_index):
    """Infer a color only from repeated attacks over the same stable harmony."""
    root, minor = divmod(chord_index, 2)
    groups = {}
    for time, midi, onset, strength, length in notes:
        if onset < .46 or strength < .35 or length < .08:
            continue
        groups.setdefault((int(midi)-root)%12, []).append(time)
    counts = Counter({k:len(v) for k,v in groups.items()})
    third = counts[4-minor]
    if not counts[0] or not counts[7] or sum(counts.values()) < 6:
        return None
    candidates = []
    if third >= 2:
        candidates.append((10, '7'))
        if not minor:
            candidates.extend([(11, 'maj7'), (2, 'add9')])
    elif not minor and not third and not counts[3]:
        candidates.extend([(5, 'sus4'), (2, 'sus2')])
    for interval, suffix in candidates:
        times = groups.get(interval, [])
        minimum = 4 if interval in (2,5) else 3
        if (len(times) >= minimum and times[-1]-times[0] >= .33
                and counts[interval] >= .14*sum(counts.values())
                and counts[interval] >= max(counts[i] for i in range(12)
                                             if i not in (0,4-minor,7,interval))):
            return suffix
    return None


def annotate_notes(bars, raw, names):
    """Assign each detected guitar attack once. Retain the original GST grid."""
    notes = np.asarray(raw.get('guitar_notes', []))
    if not len(notes):
        return {}
    grid, assigned = [], []
    for b in bars:
        b['notes'] = {}
        div = b['subdivision']
        edges = [beat['time'] for beat in b['beats']]+[b['end']]
        for i, (a,z) in enumerate(zip(edges,edges[1:])):
            for sub in range(div):
                grid.append(a+sub*(z-a)/div)
                assigned.append((b,i*div+sub,(z-a)/div))
        offset = 0
        for label, group in groupby(b['beats'],lambda v:v['chord']):
            beats = list(group)
            offset += len(beats)
            if (label=='N' or len(beats)<2 or beats[0].get('bass_pc') is not None
                    or np.mean([v['support'] for v in beats]) < .52):
                continue
            start, end = np.searchsorted(notes[:,0], [beats[0]['time']-.04,edges[offset]-.06])
            color = color_tone(notes[start:end], names.index(label))
            if color:
                for beat in beats:
                    beat['color'] = color
    from .extensions import refine
    updates = refine(bars,notes,names)
    # Map by nearest global slot, including anticipations before a bar line.
    indices = np.searchsorted(grid, notes[:,0])
    for (t,midi,onset,strength,length), ix in zip(notes,indices):
        if onset < .42 or strength < .32 or length < .08:
            continue
        i = min((max(0,ix-1),min(ix,len(grid)-1)),key=lambda k:abs(grid[k]-t))
        b, slot, width = assigned[i]
        if abs(grid[i]-t) > min(.095, .44*width):
            continue
        salience = round(float(.55*onset+.45*strength),3)
        b['notes'].setdefault(slot,[]).append([int(midi),float(t),salience,float(length)])
    return dict(note_candidates=len(notes), note_slots=sum(len(b['notes']) for b in bars),
                extension_updates=updates,
                color_bars=sum(any('color' in v for v in b['beats']) for b in bars))
