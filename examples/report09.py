"""Offline, small experiment overview linking to the embedded listening tests."""
from pathlib import Path
from html import escape
import csv
import json

dest = Path('output/review-v09')
scores = json.loads((dest/'metrics.json').read_bytes())


def read(name):
    with (dest/name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def table(headers, rows):
    header = ''.join(f'<th scope="col">{h}</th>' for h in headers)
    body = ''.join('<tr>'+''.join(f'<td>{s}</td>' for s in r)+'</tr>' for r in rows)
    return f'<div class="table"><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>'


def score_row(label, data):
    top = max(data)
    return [label] + [f'<strong>{v:.2f}</strong>' if v==top else f'{v:.2f}' for v in data]


def link(text, i, bar=1, arm='B'):
    return f'<a href="index.html#track={i}&amp;arm={arm}&amp;bar={bar}">{escape(text)}</a>'


def buttons(rows):
    html = []
    for r in rows:
        n, a, b = r['小节'], r['A_音符F1'], r['B_音符F1']
        kind = 'up' if float(b)>float(a) else 'down' if float(b)<float(a) else 'same'
        tip = f'第 {n} 小节　F1 {a} → {b}　多音 {r["A_多音"]} → {r["B_多音"]}　漏音 {r["A_漏音"]} → {r["B_漏音"]}'
        html.append(f'<a class="{kind}" title="{tip}" aria-label="{tip}" href="index.html#track=0-0&amp;arm=B&amp;bar={n}">{n}</a>')
    return ''.join(html)


def per_song(r, arm):
    h, e, m = (int(r[arm+'_'+k]) for k in ('命中','多音','漏音'))
    return 200*h/(2*h+e+m)


headers = ['音符 F1（%）','A 原版','B 默认','C 加数据','D 加参数']
groups = [('旧材料 47 段','old'),('其中外部实录 8 首','ext'),('其中《月亮》','moon'),('独立新曲 5 首','new')]
main = [score_row(n, [scores[k][a]['f1'] for a in 'ABCD']) for n,k in groups]
fresh = [r for r in read('tracks.csv') if r['分组']=='独立新曲']
assert len(fresh)==5
songs = [score_row(link(t['曲目'].split(' · ')[0],f'1-{i}',arm='C'),
                  [per_song(t,a) for a in 'ABCD']) for i,t in enumerate(fresh)]
moon = read('moon.csv')
assert len(moon)==58 and moon[37]['B_新增漏音'].endswith('A3')
page = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DuskTab · v0.9 实验总览</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f7f3eb;color:#30271f;font:16px/1.7 system-ui,"Microsoft YaHei",sans-serif}
header{background:#211f1d;color:#f8ebd5}header div,main{width:min(92%,890px);margin:auto}
header div,footer{display:flex;align-items:center;gap:20px;flex-wrap:wrap;padding:17px 0}
header b{letter-spacing:1px;margin-right:auto}header b:before{content:'';display:inline-block;width:20px;height:11px;background:#d55b42;border-radius:20px 20px 0 0;margin-right:9px}
header a{color:#f9e7cd}a{color:#93412b;text-underline-offset:4px}a:hover{color:#d76a43}
h1,h2{font-family:Georgia,"Songti SC",SimSun,serif;line-height:1.4}h1{font-size:clamp(26px,4vw,38px);margin:34px 0 9px}h2{font-size:24px;margin:25px 0 10px}
p{margin:10px 0 16px}small,footer{font-size:14px;color:#685e53}
section{padding:8px 0 18px;border-bottom:1px solid #d5cabb}
.table{overflow:auto}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;white-space:nowrap;margin:4px 0 10px}
td,th{padding:8px 13px;text-align:right}td:first-child,th:first-child{text-align:left;padding-left:0}
th{border-block:1px solid #96846d;font-weight:500;font-size:14px}tbody{border-bottom:1px solid #96846d}strong{color:#95391e}
.grid{display:grid;grid-template-columns:repeat(15,1fr);gap:5px;margin:14px 0 10px}
.grid a,.key b{font:600 14px/36px system-ui;text-align:center;background:#e8e2d8;border-radius:4px;text-decoration:none;color:#493c34}
.grid .up,.key .up{background:#cbb28b;color:#2b241e}
.grid .down,.key .down{background:#963d29;color:white}
.grid a:hover,.grid a:focus-visible{outline:2px solid #221f1a;outline-offset:1px}
.key b{padding:4px 8px;font-weight:500}.key{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.key b{line-height:22px}
footer{padding-bottom:40px}#detail{display:block;min-height:24px}
@media(max-width:670px){.grid{grid-template-columns:repeat(8,1fr)}td,th{font-size:13px;padding:8px 7px}p{font-size:15px}header div{gap:10px}header b{font-size:15px}}
</style>
<header><div><b>DuskTab　/　0.9</b><a href="listen.html">盲听室</a><a href="index.html">逐小节试听 →</a></div></header>
<main><h1>加训练数据，还是加模型参数？</h1>
<p>这次加数据更有效。旧外部实录领先扩容组 <strong>4.48</strong> 个百分点，到了五首新曲，优势缩小到 <strong>0.47</strong> 个百分点。逐曲重采样的区间跨过零，仍需更多独立演奏验证。</p>
<section>"""+table(headers,main)+"""
<small>每行合并音符计算，最佳值加粗。A 为 v0.8。B 用相同权重减少重复、修正部分小节线。C 增加 20 首真实演奏。D 把参数量提高到约 3.6 倍。C、D 都沿用原版后处理。</small></section>
<section><h2>月亮代表我的心 · 58 小节</h2>
<p>默认版少报了 46 个多余音，其中 42 个是重复音。真实连拨命中从 68 降到 66。按事先约定的「最多多漏 2 个音」，只有 A、B 入围，B 的旧外部实录得分更高。</p>
<div class="key"><b class="up">32 节 F1 上升</b><b>24 节持平</b><b class="down">2 节下降</b><small>点小节号试听</small></div>
<div class="grid">"""+buttons(moon)+"""</div>
<small id="detail">悬停查看各节多音和漏音的变化。</small>
<p>先听 """+link('第 52 节','0-0',52)+"""，多音从 6 个减到 3 个。再听 """+link('第 38 节','0-0',38)+""" 与 """+link('第 39 节','0-0',39)+"""，分别少了 A3 和 B3。第 38 节同时也去掉了一个多音。参考谱 58 节，自动切分仍有 64 节。</p></section>
<section><h2>五首训练外新曲 · 464 小节</h2>
<p>点曲名对照 A 和 C。B 在新曲上减少了 92 个多音，也多漏了 73 个音，其中 65 个是连拨。快速连续拨同一音时，建议同时试听 A 和 C。</p>"""+table(headers,songs)+"""
<small>音高含八度，起音误差不超过 50 毫秒，每音最多匹配一次。五首均来自 GAPS 测试集。C 组增加的训练数据也来自 GAPS，训练和测试的录音、演奏者及谱面标识均已隔离。此次检验覆盖木吉他独奏。</small></section>
<footer><a href="moon.csv" download>月亮逐节表</a><a href="tracks.csv" download>逐曲统计</a><a href="arms.csv" download>四组全部小节</a></footer>
</main><script>
for(const a of document.querySelectorAll('.grid a')){
 const preview=()=>document.getElementById('detail').textContent=a.title;
 a.onfocus=a.onmouseenter=preview;
}
</script></html>"""
(dest/'results.html').write_text(page,encoding='utf8')
