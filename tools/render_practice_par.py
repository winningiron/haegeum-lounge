#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해금 실전·모의고사 250곡을 병렬로 다시 조판한다 (곡 구성·P 번호·별점은 그대로).

tools/source/practice250_cfgs.pkl 의 곡 구성은 그대로 두고, 미리 조판해 둔
_xml·_mxs·_mt 만 새 생성기로 다시 만든다 — 같은 곡이 새 리듬·선율로 다시 그려진다.

usage: python3 tools/render_practice_par.py [--procs 2] [--from 1401] [--to 1650]
"""
import json
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g
import gen_practice250 as gp
import extract_timeline as et

REPO = gp.REPO


def job(cfg):
    for k in ('_xml', '_mxs', '_mt', '_idx'):
        cfg.pop(k, None)
    xml, mxs = gp.P.build_one(cfg)
    mt = gp.P.measure_metrics(cfg, mxs)
    cfg['_xml'], cfg['_mxs'], cfg['_mt'] = xml, mxs, mt
    cfg['_idx'] = gp.P.raw_score(mt, cfg)
    gp.P.render_one(cfg, xml)
    svg_sys, mxs2, total = et.svg_systems(cfg)
    png_sys, W, H = et.png_systems(cfg['no'])
    boxes, systems = et.measure_boxes(cfg, svg_sys, png_sys, W, H,
                                      g.line_counts(g.line_breaks(cfg), total))
    tl = et.build_timeline(cfg, total, mxs2, boxes, systems, H)
    os.makedirs(et.OUT, exist_ok=True)
    with open(os.path.join(et.OUT, f"{cfg['no']:03d}.json"), 'w', encoding='utf-8') as f:
        json.dump(tl, f, ensure_ascii=False, separators=(',', ':'))
    row = gp.make_row(cfg)
    return row, f"{row['code']} {row['stage'][:10]:10s} {row['bars']}마디 {mt['notes']}음 {len(tl['notes'])}"


def main(argv):
    procs = 2
    if '--procs' in argv:
        procs = int(argv[argv.index('--procs') + 1])
    a = 1401
    b = 1650
    if '--from' in argv:
        a = int(argv[argv.index('--from') + 1])
    if '--to' in argv:
        b = int(argv[argv.index('--to') + 1])
    t0 = time.time()
    todo = [c for c in gp.practice_pieces() if a <= c['no'] <= b]
    with Pool(procs) as pool:
        out = pool.map(job, todo, chunksize=2)
    for _r, line in out:
        print(line, flush=True)
    rows = [r for r, _l in out]
    gp.save_rows(rows)
    print('elapsed', round(time.time() - t0, 1), 's', len(rows), '곡')


if __name__ == '__main__':
    main(sys.argv[1:])
