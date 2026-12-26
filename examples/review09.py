"""Build a private four-way offline audition and the full paired audit."""
import csv,shutil
from arms09 import (OUT,ALL,SPEC,MAIN,MOON,VERSIONS,source,reference,compare,read,
                    summary,pool,aggregate,cases,obs,Path,json,Counter,old)
from review07 import generate
from review08 import TITLES,GROUPS

DEST=Path('output/review-v09')
PAIRS={}
SPLITS=[*MAIN,'unseen']
for r in csv.DictReader(open('output/bench06/gaps.csv',encoding='utf-8-sig')):
    if r['id'] in SPEC['holdout']:
        TITLES[r['id']]=r['title']+' · '+r['performer_name']
SECTIONS=[GROUPS[0],('独立新曲','unseen','方案锁定后首次评分。五首 GAPS 测试集录音，按谱面调弦。'),
    ('前三首留出实录','fresh','v0.8 的三首留出曲，现作为回归材料。'),
    ('原五首实录','external','五首 GAPS 演奏，和前三首合计八首，供方案选择。'),*GROUPS[3:]]
LABELS={'B':'B · v0.9 减少重复','C':'C · 增加训练数据','D':'D · 增加参数'}

def pair_all():
    for split in SPLITS:
        table={arm:read(OUT/f'{split}.{arm}.json') for arm in 'ABCD'}
        records=[]
        for i,(name,group,scene) in enumerate(cases(split)):
            key=name+'.'+scene
            raw=obs(name,scene)[0]
            plans={k:read(OUT/f'{key}.{k}.plan') for k in 'ABCD'}
            for arm in 'BCD':
                def predict(n,v,s):
                    return plans['A' if v=='v08' else arm],raw
                pair=compare(name,group,scene,versions=VERSIONS,reference=reference,predictor=predict)
                for version,code in zip(VERSIONS,['A',arm]):
                    assert pair['versions'][version]['summary']==table[code][i]['result']['summary']
                    for bar in pair['versions'][version]['bars']:
                        c=bar['counts']
                        for field,k,den in [('quality','quality_hit','time'),('extension','ext_hit','extension')]:
                            bar[field]=round(100*c.get(k,0)/c[den],1) if c.get(den) else None
                if arm=='B':
                    records.append(pair)
                    for v,a in zip(VERSIONS,'AB'):
                        shutil.copyfile(OUT/f'{key}.{a}.plan',OUT/f'{key}.{v}.plan')
                else:
                    alt=pair['versions']['v09']
                    alt.update({k:plans[arm][k] for k in ['audio','notes','starts']})
                    PAIRS[name,scene,arm]=alt
        (OUT/f'{split}.results.json').write_text(json.dumps(records),encoding='utf8')

def enrich(report,page):
    for g in report:
        for arm in 'CD':
            results=[]
            for t in g['tracks']:
                a=PAIRS[t['source'],t['scene'],arm]
                t[arm]=a
                results.append(dict(result=a))
            g['stats'][arm]=pool(results)
    top="""<div class="lineup" id="experiments" style="margin-top:18px;flex-wrap:wrap">
    <label for="arm">对照 A · v0.8</label>
    <select id="arm" style="max-width:100%;font:inherit;border:1px solid #bca98f;border-radius:7px;padding:7px;background:#faf4e5;color:#382919">
    <option value="B">B · v0.9 减少重复</option><option value="C">C · 增加训练数据</option><option value="D">D · 增加参数</option></select>
    <a id="roomLink" href="listen.html">盲听本节</a><a href="results.html">实验总览</a><a href="arms.csv" download>四组逐节数据</a><a href="moon.csv" download>月亮专表</a></div>"""
    page=page.replace('</header>','</header>'+top).replace('下载全部小节 CSV','下载 A / B 逐节表')
    page=page.replace('各列从 v0.8 到 v0.9','左侧为 A · v0.8，右侧为当前选项').replace('v0.9 和弦','对照和弦')
    page=page.replace("'v0.9'",'armName()')
    script="""
const armName=()=>({B:'v0.9',C:'C 加数据',D:'D 扩容'}[$('arm').value]);
for(const g of data.groups){
 g.stats.B=g.stats.v09;
 for(const t of g.tracks)t.B=t.v09;
}
$('arm').onchange=()=>{
 const keep=index, code=$('arm').value;
 for(const g of data.groups){
   g.stats.v09=g.stats[code];
   for(const t of g.tracks)t.v09=t[code];
 }
 $('new').textContent=armName();
 $('track').onchange();
 if(keep!=null&&keep<song.v09.bars.length)choose(keep);
};
"""
    page=page.replace("data.groups.forEach((g,i)=>{",script+"data.groups.forEach((g,i)=>{")
    jump="""
function fromReport(){
 const p=new URLSearchParams(location.hash.slice(1)), t=p.get('track');
 if(!Array.from($('track').options).some(o=>o.value===t))return;
 $('track').value=t;
 $('arm').value=['B','C','D'].includes(p.get('arm'))?p.get('arm'):'B';
 $('arm').onchange();
 const n=song.v09.bars.findIndex(b=>+b.bar===Number(p.get('bar')));
 choose(n<0?0:n);
}
window.addEventListener('hashchange',fromReport);
fromReport();
"""
    page=page.replace("function choose(i){","function choose(i){\n $('roomLink').href='listen.html#song='+encodeURIComponent(song.source)+'&bar='+song.v09.bars[i].bar+'&span=1';")
    return page.replace('</script></body>',jump+'</script></body>')

def tables():
    data=json.loads((DEST/'index.html').read_text(encoding='utf8').split('<script id="data" type="application/json">')[1].split('</script>')[0])
    tracks=[]
    bars=[]
    for g in data['groups']:
        for track in g['tracks']:
            code=[track[k] for k in ('v08','v09','C','D')]
            main=[g['title'],track['name'],track['source'],track['scene']]
            row=main+[len(code[0]['bars'])]
            for a in code:
                s=a['summary']
                row+=[s[k] for k in ('hits','extras','misses','pitch','rhythm','bar','repeat_hit','repeat_extra','quality','extension')]
            tracks.append(row)
            for bb in zip(*[a['bars'] for a in code],strict=True):
                row=main+[bb[0][k] for k in ['bar','begin','end','line']]+[' → '.join(bb[0]['ref'])]
                for b in bb:
                    c=b['counts']
                    row+=[b[k] for k in ('pitch','hits','extras','misses','rhythm')]+[round(1000*b['offset']),
                        c.get('repeat_extra',0),c.get('repeat_hit',0),' → '.join(b['pred']),
                        ' / '.join(b['extra']),' / '.join(b['miss'])]
                for b in bb[1:]:
                    row+=[' / '.join(b[k]) for k in ('removed','added','restored','lost')]
                bars.append(row)
    def cols(labels,arms='ABCD'):
        return [arm+'_'+k for arm in arms for k in labels.split()]
    def save(name,head,items):
        with (DEST/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow('分组 曲目 编号 调弦'.split()+head)
            for row in items:
                assert len(row)==len(head)+4
                w.writerow(row)
    headers='小节 开始秒 结束秒 参考线秒 参考和弦'.split()+cols('音符F1 命中 多音 漏音 节奏F1 小节线偏差ms 重复多音 连拨命中 识别和弦 多音明细 漏音明细')+cols('去掉多音 新增多音 找回音 新增漏音','BCD')
    save('tracks',['参考小节']+cols('命中 多音 漏音 音符F1 节奏F1 小节线F1 连拨命中 重复多音 和弦性质 扩展命中'),tracks)
    save('arms',headers,bars)
    save('moon',headers,[r for r in bars if r[2]==MOON and r[3]=='drop_d'])

if __name__=='__main__':
    assert read(OUT/'selection.json')['selected']=='B'
    pair_all()
    generate(DEST,OUT,ALL,VERSIONS,TITLES,SECTIONS,reference,source,enrich)
    tables()
