"""Local inference. Keep mix, guitar and bass evidence separate for review."""
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen
import numpy as np
import torch
import soxr

from .engine import CACHE, audio
from .separator import load, read

MODELS = {
    "final0.ckpt": (
        "https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt",
        "8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331"),
    "btc_model.pt": (
        "https://raw.githubusercontent.com/jayg996/BTC-ISMIR19/"
        "2682317be668032e6e4b269ded36adaa2ad57df0/test/btc_model.pt",
        "71c2c5db17e8c43b8a9a9da5db36ef2d667158c07a214eba16344c154c00bf54"),
    "gst.ckpt": (
        "https://media.githubusercontent.com/media/Klangio/guitar-strumming-transcription/"
        "main/checkpoints/wc/step=19000-f1=0.8225.ckpt",
        "80297850d7d2150093d5ae2bcb090466566ad24fa835a5c1e67f16ca38a3ea44"),
    "asr.pth": (
        "https://download.pytorch.org/torchaudio/models/wav2vec2_fairseq_base_ls960_asr_ls960.pth",
        "488fd4f16de84438ffc945334278c1b9fb9b7159a806c1080b16111a958c945d"),
}


def weights(name, folder=None):
    url, expected = MODELS[name]
    root = Path(folder) if folder else CACHE / 'chart'
    target = root / name

    def verify(path):
        with path.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
                raise ValueError(f'Wrong SHA256 for {name}. Check the checkpoint at {path}.')

    if target.exists():
        verify(target)
        return target
    if os.environ.get('HF_HUB_OFFLINE') == '1':
        raise FileNotFoundError(target)
    root.mkdir(parents=True, exist_ok=True)
    print(f'Downloading {name}', flush=True)
    part = None
    try:
        with urlopen(url, timeout=90) as src, tempfile.NamedTemporaryFile(dir=root, delete=False) as tmp:
            part = Path(tmp.name)
            while buf := src.read(1024 * 1024):
                tmp.write(buf)
        verify(part)
        part.replace(target)
    finally:
        if part:
            part.unlink(missing_ok=True)
    return target


def separate(path, device, vocals):
    sources = ['guitar', 'bass'] + (['vocals'] if vocals else [])
    split, sr, channels = load('demucs', device=device, sources=sources)
    x = read(path, sr)
    if x.size(0) != channels:
        x = x.mean(0, keepdim=True).repeat(channels, 1)
    stems = split(x, None)
    return {s: soxr.resample(v.mean(0).cpu().numpy(), sr, 16000) for s, v in stems.items()}


def harmony(mix, model_path, device):
    """Average overlapping 108-frame BTC contexts without cumulative time drift."""
    import librosa
    from .vendor.btc_model import BTC_model
    config = dict(feature_size=144, hidden_size=128, timestep=108, num_layers=8,
                  num_heads=4, total_key_depth=128, total_value_depth=128, filter_size=128,
                  input_dropout=.2, layer_dropout=.2, relu_dropout=.2, attention_dropout=.2,
                  num_chords=25, probs_out=True)
    model = BTC_model(config)
    with torch.serialization.safe_globals([np.core.multiarray.scalar, np.dtype,
                                           type(np.dtype('f4')), type(np.dtype('f8'))]):
        ck = torch.load(model_path, map_location='cpu', weights_only=True)
    model.load_state_dict(ck['model'])
    model.to(device).eval()
    cqt = librosa.cqt(mix, sr=22050, hop_length=2048, n_bins=144, bins_per_octave=24)
    feats = (np.log(np.abs(cqt.T) + 1e-6) - ck['mean']) / ck['std']
    # Pad both sides. Assign more weight to frames away from a window boundary.
    x = np.pad(feats, ((54, 108), (0, 0)))
    scores = np.zeros((len(x), 25))
    taper = np.hanning(108)[:, None]
    starts = range(0, len(x) - 107, 54)
    for i in range(0, len(starts), 16):
        chunk = starts[i:i+16]
        frames = np.stack([x[k:k+108] for k in chunk])
        state, _ = model.self_attn_layers(torch.as_tensor(frames, dtype=torch.float32, device=device))
        p = model.output_layer(state).softmax(-1).cpu().numpy()
        for k, pred in zip(chunk, p):
            scores[k:k+108] += pred * taper
    scores = scores[54:54+len(feats)]
    return scores / scores.sum(axis=1, keepdims=True)


def strokes(guitar, model_path, device):
    """Keep the highest-scoring action at each peak. Discard silent leakage."""
    from scipy.signal import find_peaks
    from .vendor.strumming import RegressionWithChordsCRNN
    net = RegressionWithChordsCRNN(100)
    state = torch.load(model_path, weights_only=True, map_location='cpu')['state_dict']
    net.load_state_dict({k.removeprefix('model.'): v for k, v in state.items()})
    net.to(device).eval()
    # Center 8 seconds of each 10-second window to avoid edge effects.
    sr = 16000
    x = np.pad(guitar, (sr, 10*sr))
    result, harmony_frames = [], []
    for i in range(0, len(guitar), 8*sr):
        frame = torch.from_numpy(x[None, i:i+10*sr]).to(device)
        pred = net(frame)
        result.append(pred['reg_strums_output'][0, 100:900].cpu().numpy())
        harmony_frames.append(pred['chords_output'][0, 100:900].cpu().numpy())
    output = np.concatenate(result)[:int(np.ceil(len(guitar)/160))]
    peaks, _ = find_peaks(output.max(1), height=.30, distance=7)
    events, chords = [], []
    harmony = np.concatenate(harmony_frames)
    for t in peaks:
        section = guitar[max(0,t*160-320):t*160+1120]
        if np.mean(section**2) < 1e-7:
            continue
        action = int(output[t].argmax())
        events.append([int(t)/100, 'DUX'[action], round(float(output[t, action]), 3)])
        # GST stores 12 majors then 12 minors. BTC alternates major/minor.
        best, runner = np.argsort(harmony[t])[-2:][::-1]
        idx = 2*int(best % 12) + int(best // 12)
        if action != 2:
            chords.append([int(t)/100, idx, round(float(harmony[t,best]), 4),
                           round(float(harmony[t,best]-harmony[t,runner]), 4)])
    return events, chords


def guitar_low(track):
    """Relative guitar partials from E2 to A3, indexed by MIDI number minus 40."""
    x = soxr.resample(track, 16000, 4000)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, 800), 1600)[::400]
    hz = 440 * 2. ** ((np.arange(40, 58)-69)/12)
    bins = np.rint(hz[:, None]*np.linspace(.981, 1.019, 9)*8192/4000).astype(int)
    rows = []
    for offset in range(0, len(frames), 128):
        spec = abs(np.fft.rfft(frames[offset:offset+128]*np.hanning(1600), 8192))
        peaks = spec[:, bins].max(axis=2)
        norm = np.maximum(peaks.max(axis=1, keepdims=True), .15)
        rows.extend(np.rint(100*peaks/norm).astype(int).tolist())
    return rows


def bass_notes(track):
    """100 ms hop, 320 ms windows. Keep the margin over the next pitch class."""
    x = soxr.resample(track, 16000, 4000)
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(x, 640), 1280)[::400]
    midi = np.arange(28, 60)
    freq = 440 * 2. ** ((midi-69)/12)
    bins = np.rint(freq[:, None]*[1, 2, 3, 4]*8192/4000).astype(int)
    notes = []
    for block in range(0, len(windows), 128):
        frames = windows[block:block+128]
        spec = abs(np.fft.rfft(frames*np.hanning(1280), 8192))
        peaks = spec[:, bins]
        score = (peaks @ [1., .48, .26, .12]) * (peaks[:,:,0]+1e-6)**.25
        for i, row in enumerate(score):
            idx = np.argmax(row)
            second = np.max(row[(midi-midi[idx]) % 12 != 0])
            db = 10*np.log10(np.mean(frames[i]**2)+1e-12)
            notes.append([round((block+i)/10, 1), int(midi[idx]%12),
                          round(float(1-second/(row[idx]+1e-10)), 3), round(float(db), 1)])
    return notes


def pulse(tracker, mix):
    """Keep the strength at each downbeat before the peak list loses it."""
    beat_logits, bar_logits = tracker.spect2frames(tracker.signal2spect(mix,22050))
    beats, down = tracker.frames2beats(beat_logits,bar_logits)
    strength = bar_logits.detach().cpu().numpy()
    weights = [round(float(np.max(strength[max(0,k-2):k+3],initial=0)),4)
               for k in np.rint(down*50).astype(int)]
    return beats, down, weights


@torch.inference_mode()
def estimate(path, folder=None, device='auto', guitar=None, vocals=False, scene='mix',variant='B'):
    from .performance import DIRECT, SCENES
    if scene not in SCENES:
        raise ValueError('Unknown guitar scene')
    from beat_this.inference import Audio2Beats
    torch.set_num_threads(min(6, torch.get_num_threads()))
    if device == 'auto':
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
    mix = audio(path, 22050)
    if len(mix) < 4*22050 or not np.isfinite(mix).all() or np.max(np.abs(mix)) < 1e-5:
        raise ValueError('Expected finite, non-silent music of at least 4 seconds')
    print('Beat This! + BTC ·', path, device, flush=True)
    beat, down, strengths = pulse(Audio2Beats(str(weights('final0.ckpt', folder)), device),mix)
    chords = harmony(mix, weights('btc_model.pt', folder), device)
    direct = scene in DIRECT and guitar is None
    if direct:
        guitar = path
    print('Direct guitar + GST' if direct else 'Guitar stem + GST', flush=True)
    stems = separate(path, device, vocals) if guitar is None or vocals else {}
    if guitar is not None:
        stems['guitar'] = audio(guitar)
    if direct:
        stems.pop('bass', None)
    g = stems['guitar']
    if abs(len(g)/16000 - len(mix)/22050) > .1 or not np.isfinite(g).all():
        raise ValueError('Guitar stem must be finite and aligned with the entire mix')
    events, chord_votes = strokes(g, weights('gst.ckpt', folder), device)
    print('Guitar notes + Basic Pitch', flush=True)
    from .pitch import guitar_notes
    notes = guitar_notes(g, folder, lowest=38 if scene=='drop_d' else 40)
    from .neural import transcribe
    notes, verification = transcribe(notes, g, scene,variant)
    bass = bass_notes(stems['bass']) if 'bass' in stems else []
    # Track guitar dynamics independently from the strum classifier's confidence.
    frames = np.pad(g, (0, -len(g) % 800)).reshape(-1, 800)
    levels = 10 * np.log10(np.mean(frames ** 2, axis=1) + 1e-10)
    result = dict(duration=len(mix)/22050, beats=np.round(beat, 4).tolist(),
                  guitar_chords=chord_votes, bass=bass, guitar_low=guitar_low(g), guitar_notes=notes,
                  guitar_db=levels.astype(float).round(2).tolist(), level_step=.05,
                  downbeats=np.round(down, 4).tolist(), downbeat_strength=strengths, chord_step=2048/22050,
                  probabilities=chords.round(5).tolist(), strokes=events,
                  scene=scene, stem='direct' if direct else 'provided' if guitar else 'htdemucs_6s')
    result.update(verification)
    if scene in ('solo','drop_d'):
        result['variant']=variant
    return result, stems, device
