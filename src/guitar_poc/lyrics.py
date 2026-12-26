"""LRC import and optional forced alignment of user-supplied English lyrics."""
import re
import numpy as np


def parse_lrc(text, duration):
    rows = []
    pattern = r'\[(\d+):(\d{1,2}(?:[.:]\d+)?)\]'
    for line in text.splitlines():
        words = re.sub(pattern, '', line).strip()
        for m, s in re.findall(pattern, line):
            time = int(m)*60 + float(s.replace(':', '.'))
            if words and 0 <= time < duration:
                rows.append(dict(time=round(time, 3), text=words))
    if not rows:
        raise ValueError("No timed [mm:ss.xx] lines in the audio range")
    return sorted(rows, key=lambda row: row['time'])


def ctc_path(logp, tokens):
    """Viterbi forced alignment. Labels interleave with blank states."""
    seq = np.zeros(2*len(tokens)+1, dtype=int)
    seq[1::2] = tokens
    if len(tokens) > len(logp) or not len(tokens):
        raise ValueError('Lyrics are empty or too long for this recording')
    skip = np.zeros(len(seq), dtype=bool)
    skip[2:] = (seq[2:] != 0) & (seq[2:] != seq[:-2])
    scores = np.full(len(seq), -np.inf, np.float32)
    scores[0] = 0
    moves = np.zeros((len(logp), len(seq)), np.int8)
    for i, frame in enumerate(logp):
        prev = np.empty_like(scores)
        prev[0], prev[1:] = -np.inf, scores[:-1]
        two = np.where(skip, np.roll(scores, 2), -np.inf)
        best = np.maximum(scores, prev)
        moves[i] = np.where(two > best, 2, prev > scores)
        scores = np.maximum(best, two) + frame[seq]
    state = len(seq)-2 + int(scores[-1] > scores[-2])
    if not np.isfinite(scores[state]):
        raise ValueError('No feasible lyric alignment')
    frames = np.zeros(len(tokens), dtype=int)
    for i in reversed(range(len(logp))):
        if state % 2:
            frames[state//2] = i
        state -= int(moves[i, state])
    return frames


def emissions(vocal, checkpoint, device):
    import torch
    import torchaudio
    bundle = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
    net = torchaudio.models.wav2vec2_model(**bundle._params)
    state = torch.load(checkpoint, map_location='cpu', weights_only=True)
    # The Fairseq output includes padding and sentence boundary symbols.
    for key in ('aux.weight', 'aux.bias'):
        state[key] = state[key][[0, *range(4, 32)]]
    net.load_state_dict(state)
    net.eval().to(device)
    pad = 16000
    x = np.pad(vocal, (pad, pad+320))
    parts = []
    with torch.inference_mode():
        for i in range(0, len(vocal), 20*pad):
            chunk = torch.from_numpy(x[None, i:i+22*pad+320]).to(device)
            out, _ = net(chunk)
            parts.append(out[0, 50:1050].log_softmax(-1).cpu().numpy())
    return np.concatenate(parts)[:len(vocal)//320], bundle.get_labels()


def align_en(text, scores, alphabet):
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    tokens, offsets = [], []
    for line in lines:
        words = re.findall("[A-Z]+(?:'[A-Z]+)*", line.upper().replace('’', "'"))
        if not words:
            raise ValueError('English text expected. For other languages, supply timed LRC.')
        if tokens:
            tokens.append(alphabet.index('|'))
        offsets.append(len(tokens))
        tokens.extend(alphabet.index(c) for c in '|'.join(words))
    frames = ctc_path(scores, tokens)
    return [dict(time=round(int(frames[i])*.02, 3), text=line)
            for i, line in zip(offsets, lines)]
