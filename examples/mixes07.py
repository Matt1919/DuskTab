"""Compare playback changes in the three full mixes. No score labels exist."""
import csv
import json
from pathlib import Path
import subprocess

out=Path('output/review-v07')
out.mkdir(exist_ok=True,parents=True)
runner = """
const {arrange}=require(require('path').resolve(process.argv[1]));
const s=JSON.parse(require('fs').readFileSync(0,'utf8'));
const clean=arrange(s,'recorded',100,s.auto_capo,'free',1,true);
const strum=arrange(s,'strum',100,s.auto_capo,'free',1,true);
const beats=b=>b.beats.map(k=>k.chord+(k.color||'')).filter((x,i,a)=>!i||a[i-1]!==x);
const strokes=b=>strum.events.filter(e=>e.bar===b.number).map(e=>[e.time,e.pitches]);
const notes=b=>b.tab.flatMap(e=>e.pitches.map((m,k)=>[e.time+e.delays[k],m]));
process.stdout.write(JSON.stringify(clean.bars.map((b,i)=>({
 start:b.start,end:b.end,chords:beats(b),notes:notes(b),strum:strokes(strum.bars[i])
}))));
"""

def playback(folder,src):
    chart=(folder/'chart.json').read_bytes()
    bars=subprocess.check_output(['node','-e',runner,str(src/'guitar_poc/arranger.js')],input=chart)
    return json.loads(chart),json.loads(bars)


with (out/'mixes.csv').open('w',encoding='utf-8-sig',newline='') as file:
    writer=csv.writer(file)
    writer.writerow('曲名 软件小节 开始秒 结束秒 v0.6和弦 v0.7和弦 v0.6音数 v0.7音数 逐音事件有变化 扫弦音高或起音有变化'.split())
    for name in ['OdeToFebruary','LittleMissLovelyEyes','PerfectRecipe']:
        old,a=playback(Path('output/songbook-v06')/name,Path('output/bench07/baseline'))
        new,b=playback(Path('output/songbook-v07')/name,Path('src'))
        assert old['source_sha256']==new['source_sha256'] and len(a)==len(b)
        for i,(left,right) in enumerate(zip(a,b)):
            assert (left['start'],left['end'])==(right['start'],right['end'])
            writer.writerow([new['title'],i+1,left['start'],left['end'],' → '.join(left['chords']),
                ' → '.join(right['chords']),len(left['notes']),len(right['notes']),
                int(left['notes']!=right['notes']),int(left['strum']!=right['strum'])])
        print(name,len(a),sum(x['notes']!=y['notes'] for x,y in zip(a,b)),
              sum(x['strum']!=y['strum'] for x,y in zip(a,b)))
