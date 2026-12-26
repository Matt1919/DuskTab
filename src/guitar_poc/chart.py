"""Build a portable, offline accompaniment sheet from a complete recording."""
import base64
import hashlib
import io
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from . import __version__
from .lyrics import parse_lrc
from .score import build_score, recommend_capo, shape


def register(sub):
    from .performance import SCENES
    parser = sub.add_parser('chart', help='Generate an offline song sheet with synced audio')
    parser.add_argument('input', type=Path, help='MP3, WAV or FLAC')
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--title')
    parser.add_argument('--artist', default='')
    parser.add_argument('--scene', choices=SCENES, help='Input type. Solo and electric use direct audio.')
    parser.add_argument('--credit', default='', help='Attribution and license for this recording')
    parser.add_argument('--lyrics', type=Path, help='Timed .lrc (any language) or English .txt in sung order')
    parser.add_argument('--capo', type=int, choices=range(13),
                        help='Set the initial capo, otherwise choose automatically')
    parser.add_argument('--meter', type=int, choices=[3, 4], help='Override the estimated main meter')
    parser.add_argument('--guitar', type=Path, help='Aligned stem, e.g. guitar-full-precision.wav from analyze')
    parser.add_argument('--models', type=Path, help='Directory for verified chart checkpoints')
    parser.add_argument('--device', choices=['auto', 'cuda', 'cpu'], default='auto')
    parser.add_argument('--reuse', type=Path, help='Rebuild from a previous analysis.json for this recording')


def audio_uri(path):
    if sf.info(path).format == 'MP3':
        data = path.read_bytes()
    else:
        y, sr = sf.read(path, dtype='float32', always_2d=True)
        buf = io.BytesIO()
        if sr not in (32000, 44100, 48000):
            from scipy.signal import resample_poly
            import math
            g = math.gcd(sr, 44100)
            y = resample_poly(y, 44100//g, sr//g, axis=0)
            sr = 44100
        sf.write(buf, y.mean(1), sr, format='MP3')
        data = buf.getvalue()
    return 'data:audio/mpeg;base64,'+base64.b64encode(data).decode('ascii')


def write_page(entries, target):
    """Pack one or more (chart, recording path) pairs into one offline file."""
    songs = [dict(chart, recording=audio_uri(path)) for chart, path in entries]
    if not songs:
        raise ValueError('Expected at least one song')
    payload = json.dumps(songs, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    folder = Path(__file__).parent
    page = (folder/'chart.html').read_text(encoding='utf8')
    page = page.replace('__PROFILE__', (folder/'profile.html').read_text(encoding='utf8'))
    for name in ('arranger', 'guitar', 'player', 'locale'):
        page = page.replace('__' + name.upper() + '__', (folder/(name+'.js')).read_text(encoding='utf8'))
    target.write_text(page.replace('__SCORE__', payload.replace('<', r'\u003c')), encoding='utf8')


def write_chart(path, out, raw, title, artist='', credit='', capo=None, meter=None):
    chart = build_score(raw, meter)
    preferred = recommend_capo(chart['bars'])
    chart.update(auto_capo=preferred, use_auto=capo is None)
    if capo is None:
        capo = preferred
    chart.update(version=__version__, title=title, artist=artist, credit=credit,
                 capo=capo, lyrics=raw.get('lyrics', []), lyric_source=raw.get('lyric_source', 'none'),
                 source_sha256=raw['source_sha256'])
    for bar in chart['bars']:
        for beat in bar['beats']:
            beat['shape'] = shape(beat['chord'], capo)
    payload = json.dumps(chart, ensure_ascii=False, allow_nan=False)
    (out/'chart.json').write_text(payload, encoding='utf8')
    (out/'analysis.json').write_text(json.dumps(raw, ensure_ascii=False, allow_nan=False), encoding='utf8')
    write_page([(chart, path)], out/'index.html')
    print(f"{title} | {chart['bpm']} BPM | {len(chart['bars'])} bars | "
          f"{len(chart['lyrics'])} lyric lines | {out/'index.html'}", flush=True)


def generate(args):
    from .cli import prepare_output
    from .lyrics import align_en, emissions
    path = args.input
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    lyric_path = args.lyrics
    english = lyric_path and lyric_path.suffix.lower() == '.txt'
    if lyric_path and lyric_path.suffix.lower() not in ('.txt', '.lrc'):
        raise ValueError('Expected .lrc or .txt lyrics')
    if args.reuse and (args.guitar or english):
        raise ValueError('New stem or untimed lyrics require fresh inference. For reuse, supply timed LRC.')
    out = prepare_output(args.out)
    if args.reuse:
        raw = json.loads(args.reuse.read_text(encoding='utf8'))
        if getattr(args,'scene',None) and args.scene != raw.get('scene','mix'):
            raise ValueError('Change of input type requires fresh inference')
        if raw.get('source_sha256') != digest:
            raise ValueError('Cached analysis belongs to another recording')
    else:
        from .song_models import estimate, weights
        raw, stems, device = estimate(path, args.models, args.device, args.guitar, bool(english),
                                      getattr(args,'scene',None) or 'mix')
        raw.update(source_sha256=digest, version=__version__)
    if lyric_path:
        text = lyric_path.read_text(encoding='utf-8-sig')
        if english:
            print('Lyric alignment', flush=True)
            scores, alphabet = emissions(stems['vocals'], weights('asr.pth', args.models), device)
            raw['lyrics'] = align_en(text, scores, alphabet)
            raw['lyric_source'] = 'aligned-en'
        else:
            raw['lyrics'] = parse_lrc(text, raw['duration'])
            raw['lyric_source'] = 'lrc'
    print('Writing chart', flush=True)
    write_chart(path, out, raw, args.title or path.stem, args.artist,
                args.credit, args.capo, args.meter)
