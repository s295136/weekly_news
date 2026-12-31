#!/usr/bin/env python3
"""由 issues/YYYY-MM-DD.json 產生單一 HTML 簡報。
用法：python3 scripts/build.py [日期] [--images]   （--images 才會連網抓報導配圖，供 GitHub Actions 使用）"""
import base64, html, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from embed_fonts import embed
R = Path(__file__).resolve().parents[1]
P = '全球與台灣焦點簡報'
STOCK = json.loads((R / 'stock/stock.json').read_text())
SRC = json.loads((R / 'scripts/sources.json').read_text())
E = lambda x: html.escape(str(x), quote=True)


def picture(p, online):
    """回傳 (data uri, 圖說, 出處, 物件位置)。抓不到報導配圖時改用資料照片並換成通用圖說。"""
    if p.get('article') and online:
        from images import fetch
        uri = fetch(p['article'])
        if uri:
            return uri, p['caption'], p['credit'], '50% 30%'
    s = STOCK[p['stock']]
    fallback = bool(p.get('article'))
    uri = 'data:image/jpeg;base64,' + base64.b64encode((R / f"stock/{p['stock']}.jpg").read_bytes()).decode()
    return uri, (s['caption'] if fallback else p['caption']), ('資料照片' if fallback else p['credit']), s.get('pos', '50% 50%')


def build(date, online=False):
    J = json.loads((R / f'issues/{date}.json').read_text())
    dot = date.replace('-', '.')
    pages, notes, start = [], [], {}
    oil = J['oil']

    def hd(sec, d=dot):
        return f'<header class="hd"><div class="hd-l"><b>{P}</b></div><div class="hd-c">{sec}</div><div class="hd-r">{d}　<span data-pg></span>／<span data-total></span></div></header>'
    br = lambda x: re.sub(r'(2027 年)(?=「)|([，：])', lambda m: m[0] + '<br>', E(x), count=1)
    title = lambda x: f'<h2 class="ti a">{E(x)}</h2><div class="r2 rl a" style="--a:grow-x"></div>'
    keys = lambda k, c='': f'<div class="kp{c}">' + ''.join(f'<div class="a" style="--d:{.35+j*.1:.2f}s"><b>{E(a)}</b><p>{E(b)}</p><small>{E(s)}</small></div>' for j, (a, b, s) in enumerate(k)) + '</div>'

    def add(s, n):
        pages.append(s); notes.append(n)
    # 先算起始頁：封面 1、導讀 2、專題 3 起；第一個議題後面接油價頁
    U = J.get('us_actions')
    n = 3
    if U:
        start['專題'] = 3
        n += 2 if U.get('focus') else 1
    for i, t in enumerate(J['topics']):
        start[t['name']] = n
        n += (1 if t['type'] == 'market' else 2) + (1 if i == 0 else 0)
    T = {t['name']: t for t in J['topics']}
    if U: T['專題'] = U
    c = J['cover']
    uri, cap, cr, pos = picture(c['photo'], online)
    cpos = '50% 100%' if c['photo']['stock'] == 'UKR_2' and not c['photo'].get('article') else pos
    picks = ''.join(f'<a class="a" href="#{start[k]}" style="--d:{.8+j*.1:.1f}s"><b>{E(k)}</b>{br(T[k]["headline"])}</a>' for j, k in enumerate(c['picks']))
    add(f'''<section class="slide fc"><img class="fc-bg" src="{uri}" alt="{E(cap)}" style="object-position:{cpos}"><div class="fc-sh"></div>
<h1 class="fc-m a" style="--a:ink;--ad:1.2s">焦點</h1><p class="fc-n a" style="--a:fade;--d:.3s">{P}</p>
<p class="fc-d a" style="--a:fade;--d:.3s"><b>{dot}</b>{E(c['note'])}<small>{E(cap)}<br>{E(cr)}</small></p>
<h2 class="fc-h a" style="--d:.5s">{'<br>'.join(map(E, c['title']))}</h2><p class="fc-s a" style="--d:.75s">{'<br>'.join(map(E, c['sub']))}</p><div class="fc-l">{picks}</div></section>''', c['notes'])
    cells = ''.join(f'<a class="ix-c a" href="#{start[t["name"]]}" style="--d:{.2+i*.06:.2f}s"><i>{i+1}</i><div><b>{E(t["name"])}</b><p>{br(t["index"])}</p></div></a>' for i, t in enumerate(J['topics']))
    spc = f'<a class="ix-s a" href="#3" style="--d:.15s"><i>專題</i>{E(U["index"])}</a>' if U else ''
    add(f'<section class="slide">{hd("本期導讀")}{title("九個議題，一頁看完重點")}{spc}<div class="ix">{cells}</div></section>', '本期導讀。點選任一議題可直接跳到該版。')
    def srcs(s):
        one = lambda o: f'<a href="{E(o["url"])}" target="_blank" rel="noopener">{E(o["name"])}</a>' if o.get('url') else E(o['name'])
        a = [one(o) for o in s if not o.get('extra')]; b = [one(o) for o in s if o.get('extra')]
        return ('來源：' if a else '') + '、'.join(a) + (('；' if a else '') + '補充：' + '、'.join(b) if b else '')

    def stories(L):
        st = ''.join(f'<article class="a" style="--d:{.2+j*.12:.2f}s"><time>{E(s["date"])}</time><h3>{br(s["title"])}</h3><p>{E(s["body"])}</p><small>{srcs(s["sources"])}</small></article>' for j, s in enumerate(L))
        full = '\n\n'.join(f'【{s["date"]}】{s["title"]}\n{s.get("detail") or s["body"]}\n' + '\n'.join('・' + o['name'] + ('（補充）' if o.get('extra') else '') + (' ' + o['url'] if o.get('url') else '') for o in s['sources']) for s in L)
        return st, full

    def review(t):
        if not t.get('review'): return '', ''
        li = ''.join(f'<li><time>{E(a)}</time>{E(b)}</li>' for a, b in t['review'])
        return f'<div class="rv a" style="--d:.6s"><b>回顧</b><ol>{li}</ol></div>', '\n\n事件回顧\n' + '\n'.join(f'{a} {b}' for a, b in t['review'])
    if U:
        ST = {'升級': 'r', '新增': 'r', '持續': 'k', '緩和': 'g'}
        rows = ''.join(f'<div class="ua-r a" style="--d:{.2+j*.08:.2f}s"><b>{E(x["country"])}</b><em>{E(x["type"])}</em><p>{E(x["event"])}<small>{srcs(x["sources"])}</small></p><u class="{ST[x["status"]]}">{E(x["status"])}</u></div>' for j, x in enumerate(U['rows']))
        full = U['headline'] + '\n' + '\n'.join(f'【{x["country"]}｜{x["type"]}｜{x["status"]}】{x["event"]}\n' + '\n'.join('・' + o['name'] + ' ' + o.get('url', '') for o in x['sources']) for x in U['rows']) + '\n' + U['footnote'] + '\n' + U.get('detail', '')
        add(f'<section class="slide">{hd("<i>專題</i>美國對外行動追蹤", "更新至 " + U["asof"])}{title(U["headline"])}<div class="ua">{rows}</div><p class="mc-s">{E(U["footnote"])}</p></section>', full)
        if U.get('focus'):
            st, full = stories(U['focus']['stories'])
            rv, rn = review(U['focus'])
            add(f'<section class="slide">{hd("<i>專題</i>" + E(U["focus"]["name"]), "更新至 " + U["asof"])}<div class="st{" sr" if rv else ""}">{st}</div>{rv}</section>', full + rn)
    for i, t in enumerate(J['topics']):
        sec = f'<i>{i+1}</i>{E(t["name"])}'
        if t['type'] == 'market':
            m = J['market']
            mx = max(v for tb in m['tables'] for _, v in tb['rows'])
            btn = ''.join(f'<button{" class=on" if j == 0 else ""} data-s="mc{j}">{E(tb["name"])}</button>' for j, tb in enumerate(m['tables']))
            lst = ''.join(f'<div class="mc-l" id="mc{j}"{" hidden" if j else ""}>' + ''.join(f'<div class="mc-r{" tw" if a == "台灣" else ""}"><em>{r+1}</em><b>{E(a)}</b><span><s style="width:{v/mx*100:.2f}%"></s></span><u>{v:.2f}</u></div>' for r, (a, v) in enumerate(tb['rows'])) + '</div>' for j, tb in enumerate(m['tables']))
            add(f'<section class="slide">{hd(sec)}{title(t["headline"])}<div class="mc" data-noclick><div class="mc-t"><b>各國股市總市值（兆美元）</b><div>{btn}</div></div>{lst}</div>{keys(m["key"], " mk")}<p class="mc-s">{E(m["footnote"])}</p></section>', m['notes'])
            continue
        uri, cap, cr, pos = picture(t['image'], online)
        add(f'''<section class="slide">{hd(sec)}{title(t['headline'])}<figure class="fig ph a" style="--a:wipe;--ad:1s;--d:.2s"><img src="{uri}" alt="{E(cap)}" style="object-position:{pos}"></figure><p class="ph-c">{E(cap)}<span>{E(cr)}</span></p>{keys(t['key'])}<div class="tk a" style="--d:.7s"><b>觀察</b><p>{E(t['watch'])}</p></div></section>''',
            (t.get('notes') or [t['headline'] + '\n觀察：' + t['watch']])[0])

        st, full = stories(t['stories'])
        rv, rn = review(t)
        add(f'<section class="slide">{hd(sec)}<div class="st{" sr" if rv else ""}">{st}</div>{rv}</section>', (t['notes'][1] if t.get('notes') else full) + rn)
        if i == 0:
            add(oil_page(oil, hd), oil['notes'])
    x = J['next']
    rows = ''.join(f'<div class="a" style="--d:{.2+j*.1:.1f}s"><time>{E(a)}</time><b>{E(b)}</b><p>{E(d)}</p></div>' for j, (a, b, d) in enumerate(x['items']))
    out = '｜'.join(k + ' ' + '、'.join(v) for k, v in SRC.items() if isinstance(v, dict))
    add(f'<section class="slide">{hd("後續觀察")}{title(x["headline"])}<div class="nx">{rows}</div><p class="nx-s"><b>國際新聞採用媒體</b>（依路透新聞學研究所 2026 年數位新聞報告的線上觸及率，取各國前三大；其他來源標為「補充」）<br>{E(out)}</p></section>', x['notes'])
    h = (R / 'shell.html').read_text()
    nt = '[\n' + ',\n'.join(json.dumps(v, ensure_ascii=False).replace('<', '\\u003c') for v in notes) + '\n]'
    h = h.replace('%%TITLE%%', f'{P} {dot}').replace('%%SLIDES%%', '\n'.join(pages)).replace('%%NOTES%%', nt)
    h, rep = embed(h)
    if rep['missing_chars']:
        print('缺字：', rep['missing_chars'])
    d = R / 'dist'; d.mkdir(exist_ok=True)
    (d / 'index.html').write_text(h); (d / '.nojekyll').write_text('')
    print(f'{date}：{len(pages)} 頁，{len(h)//1024} KB')


def oil_page(o, hd):
    L = lambda g: g * o['fx'] / 3.785411784
    mx = max(L(v) for v in o['ca'] + o['ny'])
    top = max(o['pre'], o['peak'], o['now'])
    up, dn = (o['now'] / o['pre'] - 1) * 100, (1 - o['now'] / o['peak']) * 100
    a = ''.join(f'<div class="{k}"><p>{n}<small>{E(d)}</small></p><b>{v:.2f}</b><span><s style="width:{v/top*100:.1f}%"></s></span></div>' for n, d, v, k in (('開戰前', o['pre_label'], o['pre'], ''), ('戰時最高', o['peak_label'], o['peak'], ''), ('最新', o['now_label'], o['now'], 'on')))
    row = lambda n, u, t, k='': f'<div class="ol-r {k}"><b>{E(n)}</b><em>{u}</em><span><s style="width:{t/mx*100:.1f}%"></s></span><u>{t:.1f}</u></div>'
    us = lambda k: row('加州', f"{o['ca'][k]:.2f}", L(o['ca'][k])) + row('紐約州', f"{o['ny'][k]:.2f}", L(o['ny'][k]))
    g = us(0) + ''.join(row('中油 ' + n, '', v, 'tw') for n, v in o['cpc'])
    e = us(1) + row('中油超柴', '', o['cpcd'], 'tw')
    sg = lambda v: ('+' if v >= 0 else '−') + f'{abs(v):.0f}%'
    head = lambda n, k='': f'<div class="ol-h{k}"><h3>{n}</h3><em>美元／加侖</em><u>台幣／公升</u></div>'
    return f'''<section class="slide">{hd('<i>1</i>油價追蹤', '更新至 ' + o['asof'])}<h2 class="ti a">{E(o['headline'])}</h2><div class="r2 rl a" style="--a:grow-x"></div>
<div class="ol-l"><h3>國際原油<small>布蘭特，美元／桶</small></h3><div class="ol-b a" style="--d:.2s">{a}</div><p class="ol-w">較開戰前 {sg(up)}，較戰時高點 {sg(-dn)}。<br>西德州原油：開戰前 {o['wti'][0]:.2f}，最新 {o['wti'][1]:.2f}</p></div>
<div class="ol-g a" style="--d:.35s">{head('汽油')}{g}{head('柴油', ' d')}{e}</div><p class="ol-n">{E(o['footnote'])}</p></section>'''


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    build(a[0] if a else sorted(p.stem for p in (R / 'issues').glob('2*.json'))[-1], '--images' in sys.argv)
