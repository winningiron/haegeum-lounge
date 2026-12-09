#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전곡 도약(음정) 분포 · 활 기호 감사.

- 초견연습 360곡: pieces.PIECES 를 그 자리에서 조판해 음을 센다
- 실전·모의고사 250곡: tools/source/practice250_cfgs.pkl 의 _mxs 를 쓴다
  (--rebuild 를 주면 캐시 대신 다시 조판해 센다)

음정은 '앞 음 → 다음 음' 반음 차이이며, 장식음(꾸밈음)은 세지 않는다.
"""
import os
import sys
import json
import pickle
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g
from pieces import PIECES
import practice_lib as P

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SRC = os.path.join(REPO, 'tools', 'source')

BANDS = [(1, 120, '초급'), (121, 240, '중급'), (241, 360, '고급')]


def band_of(no):
    for lo, hi, name in BANDS:
        if lo <= no <= hi:
            return name
    return '?'


def notes_of_mxs(mxs):
    """마디 목록 → (연주 음 midi 배열, 마디별 배열)"""
    per_bar = []
    for mx in mxs:
        ns = []
        for it in mx['items']:
            if it.get('grace') or it['rest']:
                continue
            ns.append(g.midi_of(*it['pitch']))
        per_bar.append(ns)
    flat = [n for ns in per_bar for n in ns]
    return flat, per_bar


def intervals(flat):
    return [b - a for a, b in zip(flat, flat[1:])]


def stat(seqs, label):
    """seqs: {no: [interval,...]}"""
    n_notes = sum(len(s) + 1 for s in seqs.values())
    n_int = sum(len(s) for s in seqs.values())
    c6 = sum(1 for s in seqs.values() for x in s if abs(x) >= 7)     # 5도 이상
    c8 = sum(1 for s in seqs.values() for x in s if abs(x) >= 12)    # 옥타브 이상
    c10 = sum(1 for s in seqs.values() for x in s if abs(x) >= 16)   # 10도 이상
    per100 = 100.0 * c6 / max(1, n_int)
    o_per100 = 100.0 * c8 / max(1, n_int)
    songs8 = [no for no, s in seqs.items() if any(abs(x) >= 12 for x in s)]
    return dict(label=label, songs=len(seqs), notes=n_notes, intervals=n_int,
                p5plus=c6, p5_pct=round(per100, 2),
                oct_plus=c8, oct_pct=round(o_per100, 2), oct_songs=len(songs8),
                tenth_plus=c10)


def collect_sight():
    out = {}
    bows = 0
    for cfg in PIECES:
        xml, b, mxs = g.build_piece(cfg, breaks_at=g.line_breaks(cfg))
        bows += xml.count('<down-bow') + xml.count('<up-bow')
        flat, per_bar = notes_of_mxs(mxs)
        out[cfg['no']] = intervals(flat)
    return out, bows


def collect_practice(rebuild=False):
    path = os.path.join(SRC, 'practice250_cfgs.pkl')
    pcs = pickle.load(open(path, 'rb'))
    out = {}
    bows = 0
    stage = {}
    for cfg in pcs:
        if rebuild:
            xml, mxs = P.build_one(cfg)
        else:
            xml, mxs = cfg.get('_xml', ''), cfg['_mxs']
        bows += (xml or '').count('<down-bow') + (xml or '').count('<up-bow')
        flat, per_bar = notes_of_mxs(mxs)
        out[cfg['no']] = intervals(flat)
        stage[cfg['no']] = (cfg['stage'], cfg['stage_name'], cfg['stars'], cfg['tier'])
    return out, bows, stage


def main():
    rebuild = '--rebuild' in sys.argv
    sight, sbow = collect_sight()
    prac, pbow, stage = collect_practice(rebuild)
    print('=== 활 기호 ===')
    print('초견연습 360곡 활 기호:', sbow, '  실전·모의고사 250곡 활 기호:', pbow)
    print()
    print('=== 초견연습 360곡 도약 ===')
    print('(5도↑ = 7반음 이상, 옥타브↑ = 12반음 이상 / 100음당)')
    rows = []
    for lo, hi, name in BANDS:
        seqs = {no: s for no, s in sight.items() if lo <= no <= hi}
        st = stat(seqs, name)
        rows.append(st)
        print(f"{name}: 곡 {st['songs']} 음 {st['notes']} / 5도↑ {st['p5plus']} ({st['p5_pct']}%)"
              f" · 옥타브↑ {st['oct_plus']} ({st['oct_pct']}%) {st['oct_songs']}곡"
              f" · 10도↑ {st['tenth_plus']}")
    st = stat(sight, '전체')
    print(f"전체: 음 {st['notes']} / 5도↑ {st['p5plus']} ({st['p5_pct']}%)"
          f" · 옥타브↑ {st['oct_plus']} ({st['oct_pct']}%) {st['oct_songs']}곡")
    octsongs = sorted(no for no, s in sight.items() if any(abs(x) >= 12 for x in s))
    print('옥타브↑ 곡:', octsongs[:40], '...' if len(octsongs) > 40 else '')
    print()
    print('=== 실전·모의고사 250곡 도약 (단계별) ===')
    bystage = collections.defaultdict(dict)
    for no, s in prac.items():
        bystage[stage[no][0]][no] = s
    order = ['basic', 'gutgeori', 'jungmori', 'jajinmori', 'byeonbak',
             'five', 'sixseven', 'nine', 'modulation', 'final']
    for key in order:
        seqs = bystage[key]
        st = stat(seqs, key)
        name = stage[next(iter(seqs))][1]
        print(f"{name:16s}: 음 {st['notes']} / 5도↑ {st['p5plus']} ({st['p5_pct']}%)"
              f" · 옥타브↑ {st['oct_plus']} ({st['oct_pct']}%) {st['oct_songs']}곡")
    st = stat(prac, '전체')
    print(f"전체: 음 {st['notes']} / 5도↑ {st['p5plus']} ({st['p5_pct']}%)"
          f" · 옥타브↑ {st['oct_plus']} ({st['oct_pct']}%) {st['oct_songs']}곡")
    octsongs = sorted(no for no, s in prac.items() if any(abs(x) >= 12 for x in s))
    print('옥타브↑ 곡:', len(octsongs), octsongs[:30])
    # 최대 음정
    biggest = sorted(((max((abs(x) for x in s), default=0), no) for no, s in
                      list(sight.items()) + list(prac.items())), reverse=True)[:10]
    print('가장 큰 음정(반음, 곡):', biggest)
    out = dict(sight=sight, prac=prac,
               stage={str(k): v for k, v in stage.items()})
    with open(os.path.join(REPO, 'work', 'leap_audit.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f)


if __name__ == '__main__':
    main()
