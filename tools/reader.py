"""给本地实验报告和逐字复盘生成可离线阅读的双向链接。"""
import re
from pathlib import Path

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

STYLE = """
html{scroll-padding-top:80px}body{background:#f6f7f5;color:#20374a;overflow-wrap:anywhere}
nav{background:#f6f7f5;gap:1.3em;align-items:center;z-index:5}
button{border:0;background:#deeeea;color:#075950;padding:7px 12px;cursor:pointer;font:inherit;font-size:14px}
details{margin:12px 0;background:white;border:1px solid #dce4e6;padding:0 2.2%}
details[open]{padding-bottom:16px}details details{border-width:1px 0 0;padding:0}
summary{padding:14px 0;cursor:pointer;color:#007269}
summary:hover{background:#f0f6f5}summary>*{display:inline;margin:0;padding:0;border:0}
summary h2{font-size:21px}summary h3{font-size:17px}summary h4{font-size:16px}
small{display:block;padding-left:21px;color:#536775;font-size:14px}
aside{padding:20px 4%;margin:20px 0;background:#143750;color:white}
aside a,aside strong{color:#abf1de}aside b{font-size:26px;display:block;line-height:1.35}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:12px 0}
.facts span{color:#dde9ec;font-size:14px;border-top:1px solid #557286;padding-top:12px}
.scroll{max-height:68vh;overflow:auto}th{position:sticky;top:0;z-index:1}td{min-width:5em}
td:nth-last-child(2){min-width:10em}img,svg{max-width:100%}pre{overflow:auto}
blockquote{margin:1em 0;padding:4px 22px;background:#e5f1ee;border-left:4px solid #007269}
@media(max-width:600px){nav{font-size:14px;gap:14px}h1{margin-top:20px}summary h2{font-size:18px}td:first-child{min-width:60px}}
@media print{nav,button,audio{display:none}details{border:0;padding:0}.scroll{max-height:none;overflow:visible}
table{table-layout:fixed}th,td,td:first-child,td:nth-last-child(2){min-width:0;white-space:normal;position:static}summary{break-after:avoid}}
"""
SCRIPT = """
const panels=[...document.querySelectorAll('details')];
function jump(hash){
 if(!hash)return;
 const target=document.getElementById(decodeURIComponent(hash.slice(1)));
 if(!target)return;
 for(let el=target;el;el=el.parentElement)if(el.tagName==='DETAILS')el.open=true;
 requestAnimationFrame(()=>target.scrollIntoView({block:'start'}));
}
window.onhashchange=()=>jump(location.hash);
document.addEventListener('click',e=>{
 const a=e.target.closest('a');
 if(a && a.hash===location.hash && a.href===location.href)jump(a.hash);
});
document.querySelector('#expand').onclick=()=>panels.forEach(d=>d.open=true);
document.querySelector('#fold').onclick=()=>{panels.forEach(d=>d.open=false);location.hash='top';scrollTo(0,0)};
let closed=[];
window.onbeforeprint=()=>{closed=panels.filter(d=>!d.open);closed.forEach(d=>d.open=true)};
window.onafterprint=()=>closed.forEach(d=>d.open=false);
jump(location.hash);
"""
HINTS = [
    '现行方案、保留条件和早期判断的适用范围',
    '模拟速度、LCD 更新、音频缺样分别如何计算',
    '按场景查看 CPU、绘制和采样耗时',
    '隔帧渲染节省多少计算，SPI 传输占多少时间',
    '从版本索引进入试听、跨游戏对照和战斗长测',
    '早期方案的收益、代价与回退',
    '主控、片内存储、Flash 与 TF 卡分别解决什么问题',
    '继续投入的条件，以及已执行的历史计划',
    '论文证据清单、复核限制、日志与脚本',
]


def render(path, source, css, review=False):
    doc = BeautifulSoup(source, 'html.parser')
    if review:
        for node in doc.find_all(re.compile('^h[1-5]$'))[1:]:
            node.name = 'h' + str(int(node.name[1])+1)
    else:
        source_menu = doc.h1.find_previous_sibling('div')
        if source_menu:
            source_menu.decompose()
    stack = []
    toc = []
    serial = 0
    for node in list(doc.contents):
        if node.name in ('h2', 'h3', 'h4'):
            level = int(node.name[1])
            while stack and stack[-1][0] >= level:
                stack.pop()
            parent = stack[-1][1] if stack else doc
            serial += 1
            node.attrs.setdefault('id', f'topic-{serial}')
            box = doc.new_tag('details')
            parent.append(box)
            summary = doc.new_tag('summary')
            box.append(summary)
            summary.append(node.extract())
            if level == 2:
                if not review:
                    hint = doc.new_tag('small')
                    hint.string = HINTS[len(toc)]
                    summary.append(hint)
                toc.append(node['id'])
            stack.append((level, box))
        elif stack:
            stack[-1][1].append(node.extract())
        else:
            doc.append(node.extract())
    assert len(toc) == 9
    if review:
        nav = '<a href="专项报告.html">返回总体报告</a><a href="专项报告.html#paper">证据边界</a>'
        intro = '<aside>历史原文　·　截至 av68　　下文保留当时的判断与预测。<br><a href="整体优化复盘.md">逐字 Markdown</a>　<a href="专项报告.html#s08">当前计划</a></aside>'
    else:
        nav = '<a href="整体优化复盘.html">完整复盘</a><a href="#audio-index">版本 Index</a><a href="#demo50">ABC 试听</a><a href="#audio79">延迟与场景</a><a href="#long74">15 分钟</a><a href="#fence73">双核收益</a><a href="#wait72">按键与重置</a><a href="#cost">帧耗时</a><a href="#soak68">长稳</a><a href="#paper">论文证据</a>'
        intro = """<aside>《红宝石》首战　·　av68 动态绘制　·　同一快照循环，剔除首轮预热
<div class="facts"><span><b>62.39%</b>平均模拟速度</span><span><b>61.12%</b>最慢 120 帧的原速比例</span>
<span><b>13.04 Hz</b>每秒提交的新画面</span><span><b>0 点</b>长测数字输出缺样</span></div>
首次中断，重测扣除预热后连续运行 1,816 秒。<a href="#audio79">最新验证</a>　<a href="#s01">查看现行决策</a>　<a href="#s08">下一步</a></aside>"""
    for table in doc.find_all('table'):
        if 'scroll' not in table.parent.get('class', []):
            table.wrap(doc.new_tag('div', attrs={'class': 'scroll'}))
        table.parent['tabindex'] = '0'
    first = doc.find('details')
    first.insert_before(BeautifulSoup(intro, 'html.parser'))
    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{doc.h1.get_text()}</title>
<style>{css}{STYLE}</style></head><body id="top"><nav><a href="#top">目录</a>{nav}
<button id="expand">展开全部</button><button id="fold">收起全部</button></nav>
{doc}<script>{SCRIPT}</script></body></html>"""
    Path(path).write_text(page, encoding='utf-8')


def publish_reader(body, css):
    render('专项报告.html', body, css)
    source = Path('整体优化复盘.md').read_text(encoding='utf-8')
    source = re.sub(r'\]\(/[^)]*/专项报告.html', '](专项报告.html', source)
    source = re.sub(r'\\\[\s*240\\times160.*?\\\]', '240 × 160 × 2 = 76,800 Bytes', source, flags=re.S)
    render('整体优化复盘.html', MarkdownIt().enable('table').render(source), css, True)
