"""抓報導的 og:image，縮圖後回傳 data URI；失敗回傳 None（改用資料照片）。"""
import base64, io
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from PIL import Image
H = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0 Safari/537.36', 'Accept-Language': 'en,zh-TW;q=0.8'}


def fetch(url):
    try:
        r = requests.get(url, headers=H, timeout=20); r.raise_for_status()
        s = BeautifulSoup(r.text, 'html.parser')
        for a, v in (('property', 'og:image'), ('name', 'twitter:image')):
            m = s.find('meta', attrs={a: v})
            if not (m and m.get('content')):
                continue
            q = requests.get(urljoin(r.url, m['content']), headers={**H, 'Referer': r.url}, timeout=20); q.raise_for_status()
            im = Image.open(io.BytesIO(q.content)).convert('RGB')
            if im.width < 600 or not 1.2 <= im.width / im.height <= 2.4:
                print('圖片尺寸不合用', im.size, url); continue
            im.thumbnail((1920, 1920)); b = io.BytesIO(); im.save(b, 'JPEG', quality=82)
            print('已取得配圖', url)
            return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()
    except Exception as e:
        print('抓圖失敗', url, str(e)[:120])
    return None
