#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""실전·모의고사 250곡의 '단계명 ↔ 실제 곡' 정합성 전수 검사.

2026-12-06 피망 교차 검수에서 '중모리 12/8' 단계 25곡 중 17곡에 12/8 이 없고,
'자진모리 12/8' 13곡, '굿거리·세마치' 6곡, '5/8·7/8 변박' 1곡, '9연음·긴 연음' 2곡이
단계명과 다른 박자였던 문제를 고친 뒤, 다시 어긋나지 않는지 확인하는 검사기다.

검사 항목
  1) 10단계 × 25곡 = 250곡인지
  2) 단계명이 약속한 박자가 그 단계 25곡 모두에 실제로 있는지
     · 중모리 12/8 · 자진모리 12/8 → 12/8
     · 굿거리·세마치            → 6/8 또는 9/8 (굿거리)
     · 5/8·7/8 변박             → 5/8 또는 7/8
     · 9연음·긴 연음            → 9/8
  3) 연음 단계의 9연음(actual-notes 9)이 25곡 모두에 있는지
  4) 단계 안에서 번호가 올라갈수록 난이도 지수(idx)가 내려가지 않는지
  5) 음역이 A3~C6를 벗어나지 않는지

usage
  python3 tools/verify_stage_meters.py      # 0건이면 exit 0
"""
import collections
import json
import os
import pickle
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_practice250 as G

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROWS = os.path.join(REPO, 'data', 'practice.js')
CFGS = os.path.join(REPO, 'tools', 'source', 'practice250_cfgs.pkl')

NOTE_ORDER = ['A3', 'B♭3', 'B3', 'C4', 'C♯4', 'D4', 'E♭4', 'E4', 'F4', 'F♯4', 'G4', 'A♭4',
              'A4', 'B♭4', 'B4', 'C5', 'C♯5', 'D5', 'E♭5', 'E5', 'F5', 'F♯5', 'G5', 'A♭5',
              'A5', 'B♭5', 'B5', 'C6']


def load_rows():
    src = open(ROWS, encoding='utf-8').read()
    obj = json.loads(src[src.index('{', src.index('window.PRACTICE')):src.rindex('}') + 1])
    return obj['items'], obj['meta']


def mlabel(m):
    return '%d/%d' % (m[0], m[1])


def tuplets(xml):
    return collections.Counter(int(x) for x in
                               re.findall(r'<time-modification>\s*<actual-notes>(\d+)</actual-notes>', xml))


def main():
    items, meta = load_rows()
    bad = []
    if len(items) != 250:
        bad.append('곡 수 %d (250이 아님)' % len(items))
    by_stage = collections.defaultdict(list)
    for r in items:
        by_stage[r['stage']].append(r)

    cfgs = {}
    if os.path.exists(CFGS):
        cfgs = {c['no']: c for c in pickle.load(open(CFGS, 'rb'))}

    for spec in G.STAGES:
        rows = sorted(by_stage[spec['key']], key=lambda r: r['no'])
        if len(rows) != 25:
            bad.append('%s: %d곡' % (spec['name'], len(rows)))
        for grp in (spec.get('need') or []):
            glabels = {mlabel(m) for m in grp}
            miss = [r['code'] for r in rows
                    if not any(m in glabels for m in r['meters'])]
            if miss:
                bad.append('%s: %s 박자 없음 → %s'
                           % (spec['name'], ' 또는 '.join(sorted(glabels)), ', '.join(miss)))
        if spec['key'] == 'nine':
            for r in rows:
                c = cfgs.get(r['no'])
                if c and not tuplets(c['_xml']).get(9):
                    bad.append('%s: 9연음 없음' % r['code'])
        # 번호 순 난이도 지수
        for a, b in zip(rows, rows[1:]):
            if a['idx'] > b['idx'] + 1e-9:
                bad.append('%s→%s 난이도 지수 역전 (%.3f > %.3f)'
                           % (a['code'], b['code'], a['idx'], b['idx']))
        # 음역
        for r in rows:
            for name in (r['lo'], r['hi']):
                if name not in NOTE_ORDER:
                    bad.append('%s: 음이름 %s' % (r['code'], name))
                    continue
                if NOTE_ORDER.index(name) < NOTE_ORDER.index('A3') or NOTE_ORDER.index(name) > NOTE_ORDER.index('C6'):
                    bad.append('%s: 음역 이탈 %s' % (r['code'], name))

    # 단계별 요약
    print('%-22s %-6s %-24s %s' % ('단계', '곡수', '단계명 박자 충족', '서로 다른 박자 조합'))
    for spec in G.STAGES:
        rows = by_stage[spec['key']]
        cnt = collections.Counter(r['meterTxt'] for r in rows)
        has = ' · '.join(' 또는 '.join(mlabel(m) for m in g) + ' '
                         + str(sum(1 for r in rows if any(m in {mlabel(x) for x in g} for m in r['meters']))) + '/25'
                         for g in (spec.get('need') or []))
        print('%-22s %-6d %s  %s' % (spec['name'], len(rows), has or '-', len(cnt)))

    print()
    if bad:
        print('❌ 불일치 %d건' % len(bad))
        for b in bad:
            print('  -', b)
        return 1
    print('✅ 0건 불일치 — 250곡 모두 단계명과 박자·연음·난이도 순서·음역이 맞습니다.')
    print('meta:', {k: meta[k] for k in ('total', 'version', 'eb')})
    return 0


if __name__ == '__main__':
    sys.exit(main())
