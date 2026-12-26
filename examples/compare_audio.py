"""Audio agreement proxy, independent of neural note logits. Run at repo root."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf


def assess(name, samples, additions):
    signal, sr = sf.read(Path('output/sources')/(name+'.guitar.wav'), dtype='float32')
    assert sr == 16000 and signal.ndim == 1
    raw = json.loads(Path('output/songbook-v05', name, 'analysis.json').read_bytes())
    frames = np.pad(signal, (0, -len(signal) % 800)).reshape(-1, 800)
    levels = 10 * np.log10(np.mean(frames ** 2, axis=1) + 1e-10)
    assert np.corrcoef(raw['guitar_db'], levels)[0, 1] > .999, 'misaligned guitar stem'
    win = np.hanning(round(.16*sr))
    freq = np.fft.rfftfreq(8192, 1/sr)

    def peaks(t):
        start = round(t*sr)
        x = signal[start:start+len(win)]
        if len(x) != len(win) or np.mean(x*x) < 1e-6:
            return np.array([])
        spectrum = abs(np.fft.rfft(x * win, n=8192))
        top = spectrum[(freq >= 78) & (freq <= 1050)].max()
        active = (spectrum >= .20*top) & (freq >= 78) & (freq <= 1400)
        local = (spectrum >= np.roll(spectrum, 1)) & (spectrum > np.roll(spectrum, -1))
        return 69 + 12*np.log2(freq[active & local]/440)

    def hit(notes, midi):
        return int(np.any(abs(notes-midi) <= .5))

    scores = np.zeros(2, dtype=int)
    for t, previous, current in samples:
        notes = peaks(t)
        scores += [hit(notes, previous), hit(notes, current)]
    return {'slots':len(samples), 'supported':scores.tolist(),
            'percent':(100*scores/len(samples)).round(1).tolist(),
            'addedSupported':sum(hit(peaks(t), midi) for t, midi in additions)}


if __name__ == '__main__':
    rows = json.loads(subprocess.check_output(['node','examples/compare_v05.cjs', *sys.argv[1:]]))
    for row in rows:
        row['spectrum'] = assess(row['name'], row.pop('samples'), row.pop('additions'))
        print(json.dumps(row))
    out = Path('output/qa-v05')
    out.mkdir(exist_ok=True, parents=True)
    (out/'compare.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
