#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""data/tl/*.json 타임라인 전수 점검 — 악보(마디·items)와 타임라인이 어긋나지 않는지.

  · 마디 수 · 7단
  · 악보의 연주 음 수와 타임라인 음 수 (붙임줄은 하나로 합쳐 세므로 같아야 한다)
  · 같은 시각·같은 음 중복 (동시각 겹침) 0
  · 마디 길이 d · 마디 시작 t 가 이어지는지
  · 좌표(x·y·w·h) 0~1 범위

usage: python3 tools/check_timeline.py
"""
import os
import sys
import json
import pickle

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g
import extract_timeline as et
from pieces import PIECES

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
TL = os.path.join(REPO, 'data', 'tl')


def check_one(cfg, mxs):
    path = os.path.join(TL, f"{cfg['no']:03d}.json")
    if not os.path.exists(path):
        return ['타임라인 없음'], {}
    tl = json.load(open(path, encoding='utf-8'))
    bad = []
    total = g.piece_total(cfg)
    if len(tl['bars']) != total:
        bad.append(f"마디 {len(tl['bars'])} != {total}")
    if len(tl['systems']) != 7:
        bad.append(f"단 {len(tl['systems'])}")
    want = et.score_notes(cfg, mxs)
    if len(want) != len(tl['notes']):
        bad.append(f"음 {len(tl['notes'])} != 악보 {len(want)}")
    seen = {}
    dup = 0
    for n in tl['notes']:
        key = (n[0], n[2])
        if key in seen:
            dup += 1
        seen[key] = 1
    if dup:
        bad.append(f"동시각 같은 음 중복 {dup}")
    t = 0.0
    for b in tl['bars']:
        if abs(b['t'] - t) > 5e-3:
            bad.append(f"m{b['n']} 시작 {b['t']} != {round(t, 4)}")
            break
        t = round(t + b['d'], 4)
        if not (0 <= b['x'] <= 1 and 0 <= b['y'] <= 1 and b['w'] > 0 and b['h'] > 0):
            bad.append(f"m{b['n']} 좌표 밖")
            break
    lo = min((n[2] for n in tl['notes']), default=0)
    hi = max((n[2] for n in tl['notes']), default=0)
    if lo < 57 or hi > 84:
        bad.append(f"음역 {lo}~{hi}")
    return bad, dict(notes=len(tl['notes']), dup=dup)


def main():
    fails = []
    tot_notes = 0
    for cfg in PIECES:
        xml, b, mxs = g.build_piece(cfg, breaks_at=g.line_breaks(cfg))
        bad, info = check_one(cfg, mxs)
        tot_notes += info.get('notes', 0)
        if bad:
            fails.append((cfg['no'], bad))
    pcs = pickle.load(open(os.path.join(REPO, 'tools', 'source', 'practice250_cfgs.pkl'), 'rb'))
    for cfg in pcs:
        bad, info = check_one(cfg, cfg['_mxs'])
        tot_notes += info.get('notes', 0)
        if bad:
            fails.append((cfg['no'], bad))
    for no, bad in fails[:20]:
        print('ERR', no, '; '.join(bad)[:200])
    print(f"타임라인 점검 360 + {len(pcs)}곡 · 오류 {len(fails)} · 음 {tot_notes}")
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
