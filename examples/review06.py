"""Pack the local, private bar comparison. Only the generator belongs in source control."""
import base64
import csv
import io
import json
from collections import Counter
from pathlib import Path
import soundfile as sf
from benchmark06 import ROOT, DATA, reference, ratios

OUT = Path('output/review-v06')
OUT.mkdir(parents=True,exist_ok=True)
dataset = json.loads((ROOT/'dev-test-cn.results.json').read_bytes())
dataset += json.loads((ROOT/'gaps.results.json').read_bytes())
names = {'Jasmine':'茉莉花','Sunny':'晴天','RedBean':'红豆'}
names.update({'305_Cc1wc':'月亮代表我的心 · Jérémy Jouve','298_Cpswc':'Preludio in E Minor · Dale Harris',
              '349_3k1wc':'Vuelvo al sur · Damien Kelly'})
groups = [
    ('验证 · 吉他伴奏',lambda d:d['split']=='test' and d['name'].endswith('comp')),
    ('验证 · 即兴独奏',lambda d:d['split']=='test' and d['name'].endswith('solo')),
    ('中文 · 谱面回放',lambda d:d['split']=='cn'),
    ('实录 · 原谱演奏',lambda d:d['split']=='gaps'),
    ('开发 · 真人演奏',lambda d:d['split']=='dev')]
report = []
lines = []
for label,belongs in groups:
    tracks=[]
    for d in filter(belongs,dataset):
        name=d['name']
        f=ROOT/(name+'.wav') if name in names else DATA/'guitarset'/(name+'_mic.wav')
        data,rate=sf.read(f,dtype='float32')
        mem=io.BytesIO()
        sf.write(mem,data,rate,format='MP3')
        ref=reference(name)
        item=dict(name=names.get(name,name),source=name,real=d['split']!='cn',
                  recording=base64.b64encode(mem.getvalue()).decode(),ref=ref['notes'])
        for v in ['v05','v06']+(['drop_d'] if 'drop_d' in d['versions'] else []):
            plan=json.loads((ROOT/(name+'.'+v+'.plan')).read_bytes())
            result=d['versions'][v]
            result.update(audio=plan['audio'],notes=plan['notes'],starts=plan['starts'])
            item[v]=result
            for r in result['bars']:
                lines.append([label,item['name'],r['bar'],r['begin'],r['end'],v,result.get('failure',''),
                    ' → '.join(r['ref']),' → '.join(r['pred']),r['chord'],r['rhythm'],r['pitch'],
                    r['hits'],r['misses'],r['extras'],'' if result.get('failure') else ' / '.join(sorted(r['miss'])),
                    ' / '.join(sorted(r['extra']))])
        tracks.append(item)
    stats={}
    for v in ['v05','v06']:
        paired=[t for t in tracks if not any('failure' in t[w] for w in ['v05','v06'])]
        rows=[b for t in paired for b in t[v]['bars']]
        bars=sum((Counter(t[v]['barlines']) for t in paired),Counter())
        stats[v]=ratios(sum((Counter(b['counts']) for b in rows),Counter()))
        stats[v]['bar']=round(200*bars['hit']/(2*bars['hit']+bars['extra']+bars['miss']),1)
    report.append(dict(title=label,tracks=tracks,stats=stats,count=sum(len(t['v06']['bars']) for t in tracks)))
with (OUT/'bars.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f)
    writer.writerow('样本组 曲名 原小节 开始秒 结束秒 版本 未出谱原因 参考和弦 生成和弦 和弦时长匹配率 节奏F1 音高与起音F1 匹配数 漏音数 多音数 漏音明细 多音明细'.split())
    writer.writerows(lines)
payload=json.dumps(report,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
page=Path('examples/review06.html').read_text(encoding='utf8')
page=page.replace('__SYNTH__',Path('src/guitar_poc/guitar.js').read_text(encoding='utf8'))
(OUT/'index.html').write_text(page.replace('__DATA__',payload),encoding='utf8')
print(sum(g['count'] for g in report),'bars',len(page),len(payload))
