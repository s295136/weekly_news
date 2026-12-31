#!/usr/bin/env python3
"""檢查一期內容（來源、結構、字數）；加 --render 會用瀏覽器檢查溢出並輸出 preview_*.jpg。"""
import json, re, sys
from pathlib import Path
from urllib.parse import urlparse
R = Path(__file__).resolve().parents[1]
SRC = {k: v for k, v in json.loads((R / 'scripts/sources.json').read_text()).items() if isinstance(v, dict)}
a = [x for x in sys.argv[1:] if not x.startswith('--')]
date = a[0] if a else sorted(p.stem for p in (R / 'issues').glob('2*.json'))[-1]
J = json.loads((R / f'issues/{date}.json').read_text())
err, warn, seen, urls = [], [], set(), 0
W = lambda s: sum(1 if ord(c) > 0x2E7F else .55 for c in str(s))


def lim(x, n, w):
    if W(x) > n: err.append(f'{w} 過長（{W(x):.0f}>{n}）：{x}')


names = ['中東', '美國總經', '美中關係', '俄烏戰爭', '印太安全', '對台軍售', '全球市值', '台灣股市', '台灣房市']
if [t['name'] for t in J['topics']] != names: err.append('議題名稱或順序不符')
def sources(w, name, L, intl):
    global urls
    ok = False
    for o in L:
        hit = [(c, d) for c, v in SRC.items() for n, d in v.items() if n == o['name'].split('（')[0]]
        if hit: seen.add(hit[0][0])
        if not o.get('url'):
            (warn if date == '2026-12-27' else err).append(f'{w}「{name}」{o["name"]} 缺網址'); ok = ok or bool(hit); continue
        urls += 1; host = urlparse(o['url']).netloc
        if hit and not any(host == d or host.endswith('.' + d) for d in hit[0][1] + ['yahoo.com']): err.append(f'{w} 網址與媒體不符：{o["name"]} {host}')
        if intl and not hit and not o.get('extra'): err.append(f'{w} {o["name"]} 不在七國名單，須標 extra')
        ok = ok or bool(hit)
    return ok


def review(w, t):
    r = t.get('review')
    if not r:
        if date > '2026-12-27': warn.append(f'{w} 沒有 review；若事件起點早於本月，須補事件回顧')
        return False
    if not 2 <= len(r) <= 4: err.append(w + ' 回顧須 2 至 4 個節點')
    for a, b in r: lim(a, 8, w + ' 回顧日期'); lim(b, {2: 48, 3: 30, 4: 22}.get(len(r), 22), w + ' 回顧')
    return True


def fresh(w, s):
    """國際新聞必須是出刊前 7 天內的新進展。"""
    if date <= '2026-12-27': return
    import datetime as dt
    d = dt.date.fromisoformat(date)
    m = re.findall(r'(\d{1,2})/(\d{1,2})', s['date'])
    if not m: err.append(f'{w}「{s["title"]}」日期須寫到日：{s["date"]}'); return
    mo, da = map(int, m[-1])
    tail = re.search(r'[–-](\d{1,2})$', s['date'])
    if tail: da = int(tail[1]) if '/' not in s['date'].split('–')[-1] else da
    e = dt.date(d.year - (mo > d.month + 6), mo, da)
    if not 0 <= (d - e).days <= 7: err.append(f'{w}「{s["title"]}」不是本週新增（{s["date"]}）')


def story(w, s, intl, rv=False):
    if intl: fresh(w, s)
    lim(s['title'], 22, w + ' 新聞標題'); lim(s['body'], 68 if rv else 88, w + ' 新聞內文')
    if not sources(w, s['title'], s['sources'], intl) and intl: err.append(f'{w}「{s["title"]}」沒有名單內媒體')


U = J.get('us_actions')
if not U: err.append('缺少專題 us_actions（美國對外行動追蹤）')
else:
    lim(U['headline'], 24, '專題標題'); lim(U['index'], 17, '專題導讀'); lim(U['footnote'], 76, '專題註解')
    if not 3 <= len(U['rows']) <= 5: err.append('專題須 3 至 5 國')
    for x in U['rows']:
        lim(x['country'], 4.5, '專題國家'); lim(x['type'], 6, '專題類型'); lim(x['event'], 60, '專題事件 ' + x['country'])
        if x['status'] not in ('升級', '新增', '持續', '緩和'): err.append('專題狀態只能是 升級／新增／持續／緩和')
        if not sources('專題', x['country'], x['sources'], True) and not any('treasury.gov' in o.get('url', '') or 'state.gov' in o.get('url', '') for o in x['sources']): err.append('專題 ' + x['country'] + ' 沒有名單內媒體或美國官方來源')
    if U.get('focus'):
        rv = review('專題', U['focus'])
        for s in U['focus']['stories']: story('專題', s, True, rv)
for t in J['topics']:
    w = t['name']; lim(t['headline'], 24, w + ' 標題'); lim(t['index'], 25, w + ' 導讀')
    if t['type'] == 'market': continue
    if len(t['key']) != 3 or len(t['stories']) != 3: err.append(w + ' 須有 3 個關鍵數字與 3 則新聞')
    lim(t['watch'], 78, w + ' 觀察'); lim(t['image']['caption'], 36, w + ' 圖說')
    for k in t['key']: lim(k[0], 9, w + ' 數字'); lim(k[1], 19, w + ' 說明'); lim(k[2], 24, w + ' 補充')
    rv = review(w, t)
    for s in t['stories']: story(w, s, t['type'] == 'intl', rv)
if set(SRC) - seen: warn.append('本期沒有引用到：' + '、'.join(sorted(set(SRC) - seen)))
o = J['oil']
if not o['pre'] == 72.48: err.append('開戰前油價應固定為 72.48')
if o['peak'] < 126.41 or o['now'] > o['peak']: err.append('戰時最高價有誤')
if len(J['next']['items']) != 5: err.append('後續觀察須 5 項')
for it in J['next']['items']: lim(it[1], 16, '後續觀察'); lim(it[2], 21, '後續觀察說明')
for x in J['cover']['title']: lim(x, 7, '封面標題')
for x in J['cover']['sub']: lim(x, 20, '封面副標')
print('錯誤：', *err or ['無'], sep='\n  '); print('提醒：', *warn or ['無'], sep='\n  ')
if '--render' in sys.argv:
    import io, os, shutil
    from PIL import Image
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ch = next((c for c in (shutil.which('google-chrome'), shutil.which('chromium')) if c), None)
        b = p.chromium.launch(executable_path=ch, args=['--no-sandbox']); g = b.new_page(viewport={'width': 1920, 'height': 1080}); js = []
        g.on('pageerror', lambda e: js.append(str(e))); g.goto((R / 'dist/index.html').as_uri()); g.wait_for_timeout(1500); n = g.evaluate('deck.n'); I = []
        for i in range(1, n + 1):
            g.evaluate(f'deck.go({i})'); g.wait_for_timeout(2300); I.append(Image.open(io.BytesIO(g.screenshot())).convert('RGB').resize((960, 540)))
        ov = g.evaluate('''()=>[...document.querySelectorAll('.slide')].flatMap((s,i)=>[...s.querySelectorAll('h1,h2,h3,p,b,small,time,u,li')].filter(e=>{if(e.closest('[hidden]'))return 0;const r=e.getBoundingClientRect(),a=e.closest('article,.rv,.tk,.ua-r,.kp>div,.ix-c,.nx>div'),z=a&&a.getBoundingClientRect();return r.right>1850||r.bottom>1056||z&&(r.bottom>z.bottom+1||r.top<z.top-1)}).map(e=>(i+1)+'頁：'+e.textContent.slice(0,24)))''')
        for k in range(0, n, 6):
            im = Image.new('RGB', (1930, 1650), 'white')
            for j, x in enumerate(I[k:k + 6]): im.paste(x, (j % 2 * 970, j // 2 * 550))
            im.save(R / f'preview_{k//6}.jpg', quality=85)
        print('頁數', n, '程式錯誤', js, '版面溢出', ov)
        if js or ov: err.append('render')
sys.exit(bool(err))
