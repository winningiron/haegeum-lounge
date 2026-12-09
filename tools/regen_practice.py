#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""실전·모의고사 250곡을 새 선율 규칙(도약 축소·활 기호 없음)으로 다시 만든다.

  python3 tools/regen_practice.py build    # cfg → xml/mxs/_mt/_idx 다시 만들고 pkl 저장
  python3 tools/regen_practice.py render   # 악보 PNG/PDF + 썸네일 (병렬)
  python3 tools/regen_practice.py tl       # data/tl/NNN.json 타임라인 (병렬)
  python3 tools/regen_practice.py rows     # data/practice.js · tools/source/practice250.json

곡 번호(P001~)·별점은 그대로 둔다 — 즐겨찾기·진도가 다른 곡으로 옮겨가지 않게.
"""
import os
import sys
import json
import pickle
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g
import gen_practice250 as gp
import practice_lib as P
import extract_timeline as et

CACHE = os.path.join(gp.SOURCE, 'practice250_cfgs.pkl')
# 옥타브 시퀀스(옥타브 도약)를 남길 곡 — 단계의 마지막 곡 하나씩 (2026-12-09)
KEEP_OCT = {('sixseven', 24), ('nine', 24), ('modulation', 24), ('final', 24)}


def load():
    return pickle.load(open(CACHE, 'rb'))


def do_build():
    pcs = load()
    t0 = time.time()
    for i, cfg in enumerate(pcs):
        cfg.pop('bowing', None)
        if cfg.get('octave_seq'):
            if (cfg['stage'], cfg.get('local', -1)) not in KEEP_OCT:
                cfg['octave_seq'] = []
        xml, mxs = P.build_one(cfg)
        cfg['_xml'], cfg['_mxs'] = xml, mxs
        cfg['_mt'] = P.measure_metrics(cfg, mxs)
        cfg['_idx'] = P.raw_score(cfg['_mt'], cfg)
        if (i + 1) % 25 == 0:
            print('built', i + 1, round(time.time() - t0, 1), 's', flush=True)
    with open(CACHE, 'wb') as f:
        pickle.dump(pcs, f)
    print('저장', CACHE, '곡', len(pcs))


def _job_render(no):
    pcs = load()
    cfg = [c for c in pcs if c['no'] == no][0]
    if not cfg.get('_xml'):
        cfg['_xml'], cfg['_mxs'] = P.build_one(cfg)
    P.render_one(cfg, cfg['_xml'])
    return no


def _job_tl(no):
    pcs = load()
    cfg = [c for c in pcs if c['no'] == no][0]
    if not cfg.get('_xml'):
        cfg['_xml'], cfg['_mxs'] = P.build_one(cfg)
    svg_sys, mxs, total = et.svg_systems(cfg)
    png_sys, W, H = et.png_systems(cfg['no'])
    boxes, systems = et.measure_boxes(cfg, svg_sys, png_sys, W, H,
                                      g.line_counts(g.line_breaks(cfg), total))
    tl = et.build_timeline(cfg, total, mxs, boxes, systems, H)
    os.makedirs(et.OUT, exist_ok=True)
    with open(os.path.join(et.OUT, f"{cfg['no']:03d}.json"), 'w', encoding='utf-8') as f:
        json.dump(tl, f, ensure_ascii=False, separators=(',', ':'))
    return no, len(tl['notes'])


def run(fn, procs=4, label=''):
    pcs = load()
    nos = [c['no'] for c in pcs]
    t0 = time.time()
    with Pool(procs) as pool:
        out = pool.map(fn, nos, chunksize=2)
    print(label, len(out), '곡', round(time.time() - t0, 1), 's')


def do_rows():
    pcs = load()
    gp.save_rows([gp.make_row(c) for c in pcs])
    print('목록 갱신', len(pcs))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'build'
    if cmd == 'build':
        do_build()
    elif cmd == 'render':
        run(_job_render, 4, 'render')
    elif cmd == 'tl':
        run(_job_tl, 4, 'tl')
    elif cmd == 'rows':
        do_rows()
    else:
        raise SystemExit('unknown: ' + cmd)
