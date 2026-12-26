"""Create a self-contained, private listening report and a paired CSV."""
import base64
import csv
import io
import json
from collections import Counter
from pathlib import Path
import soundfile as sf
import numpy as np
from benchmark07 import base, OUT, ROOT, PLAN, read, summary, VERSIONS, MOON

DEST = Path('output/review-v07')
NAMES = {'Jasmine':'茉莉花','Sunny':'晴天','RedBean':'红豆','305_Cc1wc':'月亮代表我的心 · Jérémy Jouve',
         '298_Cpswc':'Preludio in E Minor · Dale Harris','349_3k1wc':'Vuelvo al sur · Damien Kelly'}
SECTIONS = [
    ('实录独奏','gaps','GAPS 真人演奏与配套谱。月亮两版均使用 Drop D。该组没有独立的和弦标签。'),
    ('中文谱回放','cn','Guitartoday 指弹编配，每首 8 小节，经采样吉他回放。红豆按变调夹 2 品换算实音。'),
    ('吉他伴奏','comp','上次的 6 段 GuitarSet 伴奏，按演奏和弦标签计分。'),
    ('即兴独奏','solo','上次的 3 段独奏。旋律无法完整揭示参考伴奏的和声。'),
    ('新增验证','new','6 段新增爵士与巴萨诺瓦伴奏，拟合和调参均未使用这些录音。'),
    ('开发样本','dev','上次的 6 段开发录音。含伴奏与即兴独奏。'),
    ('标准调弦补测','standard','月亮的原编配使用 Drop D。此处两个版本均假定标准调弦，不计入主表。')]
def generate(DEST, OUT, PLAN, VERSIONS, NAMES, SECTIONS, reference, source, enrich=None):
    DEST.mkdir(parents=True,exist_ok=True)
    records = [d for split in PLAN for d in read(OUT/(split+'.results.json'))]
    report,lines,stats=[],[],[]
    audio={}
    for title,split,note in SECTIONS:
        tracks=[]
        for record in records:
            name,scene=record['name'],record['scene']
            key=name.split('_')[-1] if record['split']=='test' else record['split']
            if key!=split:
                continue
            ref=reference(name)
            if name not in audio:
                f=source(name)
                data,rate=sf.read(f,dtype='float32')
                mem=io.BytesIO()
                sf.write(mem,data,rate,format='MP3')
                audio[name]=base64.b64encode(mem.getvalue()).decode()
            else:
                data,rate=sf.read(source(name),dtype='float32')
            # A compact peak envelope for the original recording in each reference bar.
            waveform=[]
            for begin,end in zip(ref['edges'],ref['edges'][1:]):
                clip=np.abs(data[max(0,round(begin*rate)):round(end*rate)])
                peaks=np.array([chunk.max(initial=0) for chunk in np.array_split(clip,192)])
                waveform.append(np.rint(100*np.sqrt(peaks/max(peaks.max(),1e-8))).astype(int).tolist())
            item=dict(name=NAMES.get(name,name),source=name,scene=scene,real=split!='cn',ref=ref['notes'],waveform=waveform)
            for v in VERSIONS:
                plan=read(OUT/(name+'.'+scene+'.'+v+'.plan'))
                result=record['versions'][v]
                result.update(audio=plan['audio'],notes=plan['notes'],starts=plan['starts'])
                item[v]=result
            tracks.append(item)
            for a,b in zip(item[VERSIONS[0]]['bars'],item[VERSIONS[1]]['bars']):
                values=[title,item['name'],scene,b['bar'],b['begin'],b['end'],b['line'],' → '.join(b['ref'])]
                for r in (a,b):
                    c=r['counts']
                    for metric,numerator,denominator in [('quality','quality_hit','time'),('extension','ext_hit','extension')]:
                        r[metric]=round(100*c.get(numerator,0)/c[denominator],1) if c.get(denominator) else None
                    values.extend([' → '.join(r['pred']),r['chord'],r['quality'],r['extension'],r['rhythm'],r['pitch'],
                                   r['hits'],r['misses'],r['extras'],round(r['offset']*1000),c.get('repeat_extra',0),
                                   ' / '.join(r['miss']),' / '.join(r['extra'])])
                values.extend(' / '.join(b[k]) for k in ('lost','restored','removed','added'))
                if VERSIONS[-1] in ('v08','v09'):
                    values.extend([b['counts'].get('repeat_ref',0),a['counts'].get('repeat_hit',0),b['counts'].get('repeat_hit',0)])
                lines.append(values)
        group={}
        for v in VERSIONS:
            rows=[b for t in tracks for b in t[v]['bars']]
            down=sum((Counter(t[v]['barlines']) for t in tracks),Counter())
            group[v]=summary(rows,down)
        report.append(dict(title=title,tracks=tracks,stats=group,count=len(rows),note=note))
        stats.append(dict(title=title,count=len(rows),**group))
    with (DEST/'bars.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        header='分组 曲名 模式 参考小节 开始秒 结束秒 参考线秒 参考和弦'.split()
        fields='识别和弦 大小三和弦% 和弦性质% 扩展命中% 节奏F1 音符F1 命中 漏音 多音 最近小节线偏差ms 重复多音 漏音明细 多音明细'.split()
        extra=['参考连拨',*[v+'_命中连拨' for v in VERSIONS]] if VERSIONS[-1] in ('v08','v09') else []
        writer.writerow(header+[v+'_'+field for v in VERSIONS for field in fields]+['新增漏音','找回音','去掉的多音','新增多音']+extra)
        writer.writerows(lines)
    (DEST/'summary.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
    page=Path('examples/review07.html').read_text(encoding='utf8')
    for key,version in zip(('v07','v06'),reversed(VERSIONS)):
        page=page.replace(key,version).replace(key[:2]+'.'+key[2:],version[:2]+'.'+version[2:])
    page=page.replace('__SYNTH__',Path('src/guitar_poc/guitar.js').read_text(encoding='utf8'))
    if enrich:
        page=enrich(report,page)
    payload=json.dumps(dict(groups=report,audio=audio),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    (DEST/'index.html').write_text(page.replace('__DATA__',payload),encoding='utf8')
    print(len(lines),len(audio),len(payload))


if __name__=='__main__':
    def source(name):
        return ROOT/(name+'.wav') if name in NAMES else base.DATA/'guitarset'/(name+'_mic.wav')
    generate(DEST,OUT,PLAN,VERSIONS,NAMES,SECTIONS,base.reference,source)
