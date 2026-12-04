#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해금 라운지 다이어트 — 악보 PNG 8-bit 팔레트 + Indexed PDF (2026-12-04).

  · scores/NNN.png 를 256색 팔레트(디더 없음)로 다시 저장한다. 흑백 활자·오선의
    안티에일리어싱 계조만 256단계로 줄어들 뿐 선·기둥은 그대로 남는다.
  · scores/NNN.pdf 를 같은 팔레트 PNG로 다시 만든다(Flate + Indexed, A4 판면 좌표 동일).
  · 곡마다 원본과의 픽셀 차이(최대·평균)와 검은 픽셀 수 변화를 재어 quality.json 에 남긴다.

실행: python3 tools/diet_haegeum.py [한 번에 처리할 곡 수, 기본 120]
      이미 팔레트인 PNG와 120KB 아래 PDF는 건너뛰므로 나눠 실행해도 된다.
"""
import json
import os
import re
import sys
import zlib

from PIL import Image
import pikepdf
from pikepdf import Name, Dictionary, Array, String

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SC = os.path.join(ROOT, 'scores')
PDF_SMALL = 120 * 1024
CTM = b'q 570.99136 0 0 814.6107 12 13.68848 cm /fzImg0 Do Q'
QUALITY = os.path.join(ROOT, 'work', 'diet_quality.json')


def quantize(path):
    im = Image.open(path)
    if im.mode == 'P' and len(im.getpalette() or []) == 768:
        return im, False, None
    rgb = im.convert('RGB')
    q = rgb.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    back = q.convert('RGB')
    import numpy as np
    a = np.asarray(rgb, dtype=np.int16)
    b = np.asarray(back, dtype=np.int16)
    d = abs(a - b)
    dark_a = int((a.max(axis=2) < 64).sum())
    dark_b = int((b.max(axis=2) < 64).sum())
    stat = dict(max=int(d.max()), mean=round(float(d.mean()), 3),
                dark_a=dark_a, dark_b=dark_b,
                dark_pct=round(100.0 * (dark_b - dark_a) / max(1, dark_a), 3))
    return q, True, stat


def build_pdf(png_path, out_path):
    im = Image.open(png_path)
    w, h = im.size
    pal = (im.getpalette() + [0] * 768)[:768]
    pdf = pikepdf.Pdf.new()
    img = pikepdf.Stream(
        pdf, zlib.compress(im.tobytes(), 9),
        Type=Name.XObject, Subtype=Name.Image, Width=w, Height=h, BitsPerComponent=8,
        Filter=Name.FlateDecode,
        ColorSpace=Array([Name.Indexed, Name.DeviceRGB, 255, String(bytes(pal))]))
    content = pikepdf.Stream(pdf, CTM)
    page = Dictionary(Type=Name.Page, MediaBox=[0, 0, 595, 842],
                      Resources=Dictionary(XObject=Dictionary(fzImg0=img)),
                      Contents=content)
    pdf.pages.append(pikepdf.Page(page))
    pdf.docinfo['/Producer'] = 'MuPDF 1.28.6'
    tmp = out_path + '.tmp'
    pdf.save(tmp, compress_streams=True, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    os.replace(tmp, out_path)


def size_of(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    names = sorted(f[:-4] for f in os.listdir(SC) if re.match(r'(\d+)\.png$', f))
    todo = []
    for no in names:
        png = os.path.join(SC, f'{no}.png')
        pdf = os.path.join(SC, f'{no}.pdf')
        if Image.open(png).mode != 'P' or size_of(pdf) > PDF_SMALL or not os.path.exists(pdf):
            todo.append(no)
    q = json.load(open(QUALITY, encoding='utf-8')) if os.path.exists(QUALITY) else {}
    png_o = png_n = pdf_o = pdf_n = 0
    done = 0
    for no in todo[:limit]:
        png = os.path.join(SC, f'{no}.png')
        pdf = os.path.join(SC, f'{no}.pdf')
        png_o += size_of(png)
        pdf_o += size_of(pdf)
        im, changed, stat = quantize(png)
        if changed:
            im.save(png, 'PNG', optimize=True, compress_level=9)
            if stat:
                q[str(no)] = stat
        png_n += size_of(png)
        build_pdf(png, pdf)
        pdf_n += size_of(pdf)
        done += 1
    os.makedirs(os.path.dirname(QUALITY), exist_ok=True)
    json.dump(q, open(QUALITY, 'w', encoding='utf-8'), ensure_ascii=False)
    print('이번에 %d곡 (남은 %d곡)' % (done, len(todo) - done))
    if done:
        mb = lambda b: '%.1fMB' % (b / 1048576)
        print('  PNG %s → %s · PDF %s → %s' % (mb(png_o), mb(png_n), mb(pdf_o), mb(pdf_n)))
    if q:
        mx = max(v['max'] for v in q.values())
        mean = sum(v['mean'] for v in q.values()) / len(q)
        dp = max(abs(v['dark_pct']) for v in q.values())
        print('  대조 %d곡 · 최대 픽셀차 %d/255 · 평균 %.2f/255 · 검은 픽셀 변화 최대 %.3f%%'
              % (len(q), mx, mean, dp))
    return 0 if len(todo) <= done else 2


if __name__ == '__main__':
    sys.exit(main())
