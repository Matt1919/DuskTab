"""Build the private v0.7 vs v0.8 audition page with per-song and per-bar data."""
import csv
from pathlib import Path
from review07 import generate, NAMES, SECTIONS
from benchmark08 import source, reference, PLAN, VERSIONS, OUT, read

DEST = Path('output/review-v08')
TITLES = {
    **NAMES,
    '039_Mc1wc':'圣母颂 · Humberto Amorim',
    '131_bD1wc':'Romance · Sandrine Luigi',
    '227_x41wc':'玛丽亚·路易莎 · Jonas Lefvert',
    '088_Yf1wc':'泪 · Rafael Elizondo',
    '165_jM1wc':'Love Story · Svilen Pronev',
    '212_y41wc':'月光奏鸣曲 · Bob Hooper',
    '361_141wc':'C 大调前奏曲 BWV 846 · Emre Sabuncuoglu',
    '365_4y1wc':'D 大调卡农 · Stacy Saythany',
}
GROUPS = [SECTIONS[0],
    ('最终留出实录','fresh','完成模型修正后首次评分的三首外部吉他独奏。按演奏顺序展开反复段。'),
    ('新曲实录','external','GAPS 五首外部实录。五位演奏者和曲目均未用于小模型训练、阈值选择。反复段按实际演奏展开。'),
    ('新曲式与演奏者','blind','GuitarSet 演奏者 05，Funk 2、Funk 3 和 Rock 2。三组曲式的其他版本也未用于训练与验证。'),
    *SECTIONS[1:4],
    ('上版新增验证','new','v0.7 引入的六段伴奏。此次仅用于回归对照。'),
    *SECTIONS[5:]]


def main():
    generate(DEST,OUT,PLAN,VERSIONS,TITLES,GROUPS,reference,source)
    with (DEST/'tracks.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w = csv.writer(f)
        labels = ['hits','extras','misses','pitch','rhythm','bar','repeat_hit','repeat_extra','quality','extension']
        titles = '命中 多音 漏音 音符F1 节奏F1 小节线F1 连拨命中 重复多音 和弦性质% 扩展命中%'.split()
        w.writerow(['分组','曲目','音频编号','模式','参考小节数','参考连拨']+
                   [v+'_'+k for v in VERSIONS for k in titles]+['找回音','新增漏音','去掉多音','新增多音'])
        for split in PLAN:
            for r in read(OUT/(split+'.results.json')):
                key = r['split'] if split!='test' else r['name'].split('_')[-1]
                title = next(g[0] for g in GROUPS if g[1]==key)
                a,b = [r['versions'][v] for v in VERSIONS]
                w.writerow([title,TITLES.get(r['name'],r['name']),r['name'],r['scene'],len(b['bars']),b['summary']['repeat_ref']]+
                           [x['summary'][k] for x in (a,b) for k in labels]+[r[k] for k in ('restored','lost','removed','added')])


if __name__=='__main__':
    main()
