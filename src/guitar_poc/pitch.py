"""Basic Pitch note evidence from the isolated guitar. No network access."""
import hashlib
from pathlib import Path

import numpy as np


def model_path(models):
    path = Path(models)/'nmp.onnx' if models else None
    if not path or not path.is_file():
        from importlib.util import find_spec
        spec = find_spec('basic_pitch')
        if not spec:
            raise FileNotFoundError('Install basic-pitch 0.4.0 or supply nmp.onnx in --models')
        path = Path(spec.origin).parent/'saved_models/icassp_2022/nmp.onnx'
    if hashlib.sha256(path.read_bytes()).hexdigest() != '2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec':
        raise ValueError('Expected the Basic Pitch 0.4.0 ICASSP 2022 ONNX model')
    return path


def guitar_notes(guitar, models, lowest=40):
    """Emit [time, MIDI pitch, onset strength, note strength, held seconds]."""
    import onnxruntime as ort
    import soxr
    from scipy.signal import find_peaks
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(model_path(models)), sess_options=opts,
                                   providers=['CPUExecutionProvider'])
    sr, hop, margin, keep = 22050, 256, 22, 128
    x = soxr.resample(guitar.astype(np.float32), 16000, sr)
    n = len(x)
    x = np.pad(x, (margin*hop, 43844))
    # Advance by exactly 128 * 256 samples so frame and audio clocks agree,
    # even near the end of long songs. Discard boundary context on each side.
    parts = []
    for start in range(0, n, keep*hop):
        frame = x[start:start+43844]
        pred = session.run(['StatefulPartitionedCall:1','StatefulPartitionedCall:2'],
                           {session.get_inputs()[0].name:frame[None,:,None]})
        parts.append(np.stack(pred)[:,0,margin:margin+keep])
    notes, onsets = np.concatenate(parts, axis=1)[:, :int(np.ceil(n/hop))]
    out = []
    for midi in range(lowest, 89):
        p = notes[:,midi-21]
        o = onsets[:,midi-21]
        peaks, _ = find_peaks(o, height=.30, distance=7)
        for i, t in enumerate(peaks):
            sustained = float(p[t:t+9].mean())
            if sustained < .21:
                continue
            limit = min(len(p), t+180, peaks[i+1] if i+1<len(peaks) else len(p))
            tail = p[t:limit] < .20
            gaps = np.flatnonzero(tail[:-2] & tail[1:-1] & tail[2:])
            end = t+gaps[0] if len(gaps) else limit
            if end-t >= 6:
                out.append([round(float(t*hop/sr),4),midi,round(float(o[t]),3),
                            round(sustained,3),round(float((end-t)*hop/sr),4)])
    return sorted(out)
