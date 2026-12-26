"""Shared training / deployment log-frequency guitar features, 16 kHz mono."""
import numpy as np

LOW, HIGH, HOP = 38, 88, 320
PITCHES = np.arange(LOW, HIGH+1)
OPEN = np.array([40,45,50,55,59,64])


def features(audio):
    """Stack octave-banded constant-Q approximations and short transient views.

    Hann windows halve in duration per octave. Evaluate interpolated partials
    at each semitone, without rounding each harmonic to a tempered note.
    """
    from scipy.fft import rfft
    audio = np.asarray(audio,dtype=np.float32)
    if audio.ndim!=1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError('Expected finite mono audio')
    hz = 440 * 2.**((PITCHES-69)/12)
    bands = hz[:,None]*np.array([1,2,3,4,5,6,7,.5,1/3,1,2,3,4])
    widths = np.clip(2**np.rint(np.log2(16000*23/bands)),256,4096).astype(int)
    widths[:,9:] = 512
    n = (len(audio)+HOP-1)//HOP
    spec = np.empty((n,*bands.shape),np.float32)
    for size in np.unique(widths):
        select = widths==size
        freq = bands[select]
        bins = np.minimum(freq*(2*size/16000),size-1)
        ix = bins.astype(int)
        alpha = (bins-ix).astype(np.float32)
        w = np.hanning(size).astype(np.float32)
        w /= w.sum()
        frames = np.lib.stride_tricks.sliding_window_view(np.pad(audio,size//2),size)[::HOP][:n]
        for i in range(0,n,256):
            ft = np.abs(rfft(frames[i:i+256]*w,2*size))
            spec[i:i+256,select] = (ft[:,ix]*(1-alpha)+ft[:,ix+1]*alpha)*(freq<7950)
    # A robust track-level reference avoids a single pick click setting the gain.
    ref = max(1e-6,float(np.percentile(spec.max((1,2)),95)),.025*float(spec.max()))
    log = np.log1p(spec*(1000/ref))
    delta = log - np.concatenate((log[:1],log[:-1]))
    pitch = np.broadcast_to((PITCHES.astype('f')-63)/20,log.shape[:2])[...,None]
    return np.concatenate(((log-2)*.55,delta,pitch),axis=-1).astype(np.float32)
