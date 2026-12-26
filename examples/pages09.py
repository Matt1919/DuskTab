"""Build local playable tabs. Keep mixed-song demos on their original stem pipeline."""
import csv, json, hashlib, subprocess, sys
from pathlib import Path
from guitar_poc.chart import write_chart, write_page
from guitar_poc import __version__
from build_book import build
from arms09 import source, MOON, OUT, read, processed, old, SPEC, mode
from review09 import TITLES
FROZEN=OUT/'frozen/src'


def demos():
    sources, target = Path('output/sources'),Path('output/songbook-v09')
    rows = []
    for f in sorted(Path('output/songbook-v08').glob('*/chart.json')):
        name = f.parent.name
        old,raw = read(f),read(f.with_name('analysis.json'))
        folder = target/name
        folder.mkdir(parents=True,exist_ok=True)
        recording = sources/(name+'.mp3')
        assert hashlib.sha256(recording.read_bytes()).hexdigest()==old['source_sha256']==raw['source_sha256']
        assert old['scene']=='mix' and raw.get('scene','mix')=='mix'
        raw.update(version=__version__)
        write_chart(recording,folder,raw,old['title'],old['artist'],old['credit'])
        new = read(folder/'chart.json')
        assert old['bars']==new['bars'] and old['performance']==new['performance']
        def render(chart,src):
            return json.loads(subprocess.check_output(['node','examples/plan07.cjs',str(src/'guitar_poc/arranger.js')],
                                                      input=json.dumps(chart).encode()))
        a,b = render(old,FROZEN),render(new,Path('src'))
        assert a['audio']==b['audio'] and a['full']==b['full']
        for bar in new['bars']:
            def count(plan):
                return sum(len(e[3]) for e in plan['audio'] if bar['start']<=e[0]<bar['end'])
            rows.append([old['title'],bar['number'],bar['start'],bar['end'],count(a),count(b),
                         ' '.join(v['chord'] for v in bar['beats'])])
    build(sources,target,target/'index.html')
    with (target/'mixes.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w = csv.writer(f)
        w.writerow(['曲目','小节','开始秒','结束秒','v08音符','v09音符','两版和弦'])
        w.writerows(rows)
    print('Unchanged mix bars',len(rows))


def tabs():
    entries = []
    for name in [MOON,*old.EXTERNAL,*SPEC["holdout"]]:
        scene = mode(name) if name in SPEC['holdout'] else ('drop_d' if name in old.DROP else 'solo')
        raw = processed(name,scene,'B')
        folder = Path('output/moon-v09') if name==MOON else Path('output/solos-v09')/name
        folder.mkdir(exist_ok=True,parents=True)
        title,artist = TITLES[name].split(' · ')
        source_file = source(name)
        credit = f'{artist} · GAPS {name} · https://huggingface.co/datasets/xavriley/GAPS · local transcription study'
        write_chart(source_file,folder,raw,title,artist,credit)
        chart = read(folder/'chart.json')
        plan = json.loads(subprocess.check_output(['node','examples/plan07.cjs','src/guitar_poc/arranger.js'],
                                                  input=json.dumps(chart).encode()))
        assert plan['audio']==read(OUT/f'{name}.{scene}.v09.plan')['audio']
        if name!=MOON:
            entries.append((chart,source_file))
    write_page(entries,Path('output/solos-v09/index.html'))


if __name__=='__main__':
    if 'demo' in sys.argv:
        demos()
    if 'tabs' in sys.argv:
        tabs()
