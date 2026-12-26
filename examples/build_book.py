"""Combine the three local song sheets with their original audio for offline use."""
import argparse
import hashlib
import json
from pathlib import Path

from guitar_poc.chart import write_page


def build(sources, charts, target, baseline=None):
    entries = []
    for name in ('OdeToFebruary', 'LittleMissLovelyEyes', 'PerfectRecipe'):
        song = json.loads((charts/name/'chart.json').read_bytes())
        if baseline:
            old = json.loads((baseline/name/'chart.json').read_bytes())
            def grid(chart):
                return [(bar['start'], bar['end'], [b['time'] for b in bar['beats']])
                        for bar in chart['bars']]
            if (old['source_sha256'] != song['source_sha256'] or old['version'] != {'0.8.0':'0.7.0','0.7.0':'0.6.0'}.get(song['version'])
                    or grid(old) != grid(song)):
                raise ValueError('A/B requires the same recording and bar grid for '+name)
            song['baseline'] = old
        recording = sources/(name+'.mp3')
        with recording.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != song['source_sha256']:
                raise ValueError('Audio and chart do not match for '+name)
        entries.append((song, recording))
    write_page(entries, target)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', type=Path)
    parser.add_argument('charts', type=Path)
    parser.add_argument('--baseline', type=Path, help='Optional saved previous-version chart directory')
    args = parser.parse_args()
    out = args.charts/'index.html'
    if out.exists():
        parser.error(f'{out} already exists')
    build(args.sources, args.charts, out, args.baseline)
    print(out)
