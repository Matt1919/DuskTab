"""Download the three attributed, CC BY 4.0 example inputs into a new folder."""
from pathlib import Path
import argparse
import hashlib
import html
import json
import re
from urllib.request import urlopen

# Josh Woodward · https://creativecommons.org/licenses/by/4.0/
SONGS = [
    ('Ode to February', 'josh-woodward-ode-to-february',
     '8b8f1b9cfce464974c11c48be206448f0ec2d86b696ae93e9e736b798ee1e101'),
    ('Little Miss Lovely Eyes', 'josh-woodward-little-miss-lovely-eyes',
     '0d9f56c2321ea244656df4e4b92f335deb58da0c2d96d88dad91d7f9d9b06edd'),
    ('Perfect Recipe', 'josh-woodward-perfect-recipe',
     '1f1a22e3d70886816101acd5788d3297bd48e15d56d49e27ab17405f55bd225f')
]


def inputs(title, slug, expected, folder):
    with urlopen('https://archive.org/metadata/'+slug, timeout=45) as response:
        meta = json.load(response)['metadata']
    if meta['creator'] != 'Josh Woodward' or meta['licenseurl'] != 'https://creativecommons.org/licenses/by/4.0/':
        raise ValueError('Review attribution before downloading')
    name = title.title().replace(' ', '')
    url = f'https://archive.org/download/{slug}/JoshWoodward-{name}.mp3'
    with urlopen(url, timeout=120) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Recording changed at '+url)
    text = html.unescape(re.sub('<[^<>]+>', '', meta['description']))
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    if lines[0] != 'Lyrics':
        raise ValueError('Review changed metadata for '+slug)
    # Never feed author-supplied chord labels to the estimator.
    end = lines.index('Tablature & Chords') if 'Tablature & Chords' in lines else len(lines)
    (folder/(name+'.mp3')).write_bytes(data)
    (folder/(name+'.txt')).write_text('\n'.join(lines[1:end]), encoding='utf8')
    return name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    folder.mkdir(parents=True, exist_ok=False)
    for title, slug, sha in SONGS:
        name = inputs(title, slug, sha, folder)
        credit = (f'Josh Woodward · CC BY 4.0 · https://archive.org/details/{slug} · '
                  'https://creativecommons.org/licenses/by/4.0/ · 自动编配及歌词对齐')
        (folder/(name+'.credit.txt')).write_text(credit, encoding='utf8')
        print(f'guitar-poc chart "{folder/name}.mp3" --lyrics "{folder/name}.txt" '
              f'--title "{title}" --artist "Josh Woodward" '
              f'--credit "{credit}" --out "output/songbook-v08/{name}"')


if __name__ == '__main__':
    main()
