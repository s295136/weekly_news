#!/usr/bin/env python3
"""把簡報用到的字型裁切後內嵌進 HTML（離線，字型來自 assets/fonts）。

中文字型只收錄檔案裡實際出現的字；--common 會再加入 5,401 個常用字，
讓使用者之後在瀏覽器按 E 改字時也不缺字。需要 fonttools 與 brotli。
"""

import argparse
import base64
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / 'fonts'
EMBEDDED = re.compile(r'<style id="embedded-fonts">.*?</style>', re.S)
CJK_FAMILIES = {'Noto Sans TC', 'Noto Serif TC', 'Iansui', 'Huninn', 'LXGW WenKai TC'}


def common_chars():
    chars = set()
    for high in range(0xA4, 0xC7):
        for low in [*range(0x40, 0x7F), *range(0xA1, 0xFF)]:
            try:
                chars.add(bytes([high, low]).decode('big5'))
            except UnicodeDecodeError:
                pass
    return chars


def subset(path, chars):
    try:
        from fontTools import subset as fs
        from fontTools.ttLib import TTFont
        import brotli  # noqa: F401
    except ImportError:
        sys.exit('缺少套件，請先執行：pip install fonttools brotli（容器內可加 --break-system-packages）')
    options = fs.Options()
    options.flavor = 'woff2'
    options.layout_features = ['kern', 'liga', 'palt', 'halt', 'vert', 'vrt2', 'locl', 'ccmp', 'mark', 'mkmk', 'tnum', 'pnum']
    options.notdef_outline = True
    font = TTFont(path)
    covered = set(font.getBestCmap())
    tool = fs.Subsetter(options)
    tool.populate(unicodes=[ord(c) for c in chars])
    tool.subset(font)
    out = io.BytesIO()
    font.flavor = 'woff2'
    font.save(out)
    return out.getvalue(), covered


def embed(html, common=False):
    """回傳 (新 HTML, 報告)。"""
    if not EMBEDDED.search(html):
        html = html.replace('</title>', '</title>\n<style id="embedded-fonts"></style>', 1)
    body = EMBEDDED.sub('', html)
    chars = {c for c in body if ord(c) >= 0x20} | {chr(i) for i in range(0x20, 0x7F)}
    if common:
        chars |= common_chars()
    catalog = json.loads((FONTS / 'fonts.json').read_text(encoding='utf-8'))
    css, families, covered = [], [], set()
    for family, faces in catalog.items():
        if not re.search(r'["\']' + re.escape(family) + r'["\']', body):
            continue
        families.append(family)
        for face in faces:
            path = FONTS / face['file']
            if family in CJK_FAMILIES:
                data, cmap = subset(path, chars)
                covered |= cmap
            else:
                data = path.read_bytes()
            stretch = f"font-stretch:{face['stretch']};" if 'stretch' in face else ''
            css.append(f"@font-face{{font-family:'{family}';font-style:{face['style']};font-weight:{face['weight']};"
                       f"{stretch}font-display:block;src:url(data:font/woff2;base64,"
                       f"{base64.b64encode(data).decode('ascii')}) format('woff2')}}")
    style = ('<style id="embedded-fonts">/* 內嵌字型：SIL Open Font License；由 scripts/embed_fonts.py 產生 */\n'
             + '\n'.join(css) + '\n</style>')
    missing = sorted(c for c in chars if '\u3400' <= c <= '\u9fff' and ord(c) not in covered)
    out = EMBEDDED.sub(lambda _: style, html, count=1)
    return out, {'families': families, 'size_kb': round(len(style) / 1024), 'missing_chars': ''.join(missing)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file', type=Path)
    ap.add_argument('-o', '--output', type=Path, help='另存新檔；省略時直接更新原檔')
    ap.add_argument('--common', action='store_true', help='加入 5,401 個常用字，方便之後在瀏覽器改字')
    args = ap.parse_args()
    out, report = embed(args.file.read_text(encoding='utf-8'), args.common)
    (args.output or args.file).write_text(out, encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
    if report['missing_chars']:
        print('以上缺字不在內建字型中，會改用系統字型；若是簡體字請改為繁體。', file=sys.stderr)


if __name__ == '__main__':
    main()
