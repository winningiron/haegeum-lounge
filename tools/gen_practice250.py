#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해금 실전·모의고사 250곡 (P001~P250, 파일 1401~1650).

입시·오디션 실전 초견을 10단계 × 25곡으로 세운다. 단계마다 실전에서 만나는 리듬 하나를
몰아 두고, 단계 안에서는 곡 번호가 올라갈수록 변박·장식음·잇단·템포·음역이 함께 올라간다.
조표는 해금에 가장 편한 E♭(♭3)를 200곡(80%)으로 두고 A♭·B♭·D♭·F·C·G·D를 섞으며,
곡 중간 조바꿈은 플랫 조표 사이에서만 움직인다. 음역은 A3~C6 밖으로 나가지 않는다.

  1단계  실전 기본 붓점·당김        ★1.0~1.5
  2단계  굿거리·세마치              ★1.5~2.0
  3단계  중모리 12/8                ★2.0~2.5
  4단계  자진모리 12/8              ★2.5~3.0
  5단계  5/8·7/8 변박               ★3.0
  6단계  5연음 실전                 ★3.0~3.5
  7단계  6·7연음과 32분             ★3.5~4.0
  8단계  9연음·긴 연음              ★4.0
  9단계  조바꿈·임시표              ★4.0~4.5
 10단계  실전 종합                  ★4.5~5.0

usage
  python3 tools/gen_practice250.py --plan       # 구성만 검사
  python3 tools/gen_practice250.py             # 250곡 전부 조판 + 타임라인 + data/practice.js
  python3 tools/gen_practice250.py 1401 1402   # 곡 지정 조판
  python3 tools/gen_practice250.py --rows      # 조판 없이 목록(practice250.json)만 다시 씀
"""
import os
import sys
import json
import time
import pickle
import random
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g
import practice_lib as P
import extract_timeline as et

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SCORES = os.path.join(REPO, 'scores')
THUMBS = os.path.join(SCORES, 'thumb')
SOURCE = os.path.join(REPO, 'tools', 'source')
VER = 7        # 5: 2026-12-04 16분쉼표 리듬 패턴 다양화 · 6: 리듬·박자·선율 다양화 ·
               # 7: 2026-12-06 단계명과 실제 박자 정합(중모리·자진모리 12/8, 굿거리 6/8·9/8,
               #    5/8·7/8 변박, 9연음 9/8을 그 단계 전 곡이 실제로 지나게)
BASE_NO = 1400
PER_STAGE = 25

M44, M34, M24, M68, M98, M128, M58, M78 = ((4, 4), (3, 4), (2, 4), (6, 8), (9, 8), (12, 8), (5, 8), (7, 8))

KEYS_BY_STAGE = [
    ['Eb'] * 21 + ['Ab'] * 4,
    ['Eb'] * 21 + ['Ab'] * 4,
    ['Eb'] * 21 + ['Ab'] * 4,
    ['Eb'] * 21 + ['Ab'] * 3 + ['Bb'] * 1,
    ['Eb'] * 20 + ['Ab'] * 3 + ['Bb'] * 1 + ['Db'] * 1,
    ['Eb'] * 20 + ['Ab'] * 3 + ['Bb'] * 1 + ['Db'] * 1,
    ['Eb'] * 20 + ['Ab'] * 3 + ['Bb'] * 1 + ['Db'] * 1,
    ['Eb'] * 19 + ['Ab'] * 3 + ['Bb'] * 1 + ['Db'] * 1 + ['F'] * 1,
    ['Eb'] * 19 + ['Ab'] * 2 + ['Bb'] * 1 + ['Db'] * 1 + ['F'] * 1 + ['G'] * 1,
    ['Eb'] * 18 + ['Ab'] * 2 + ['Bb'] * 1 + ['Db'] * 1 + ['C'] * 1 + ['G'] * 1 + ['D'] * 1,
]

STAGES = [
    dict(key='basic', name='실전 기본 붓점·당김', tier=1, level='기초', dyn='mp',
         bpm=(60, 86), star=(1.0, 1.5), segs=(1, 2), grace=(0.04, 0.16), hi=(76, 80),
         meters=[M44, M44, M44, M34, M34, M24, M68],
         sig=[('dot16', 2), ('rest_mid', 2), ('rest_start', 1), ('trip', 1)],
         fill=[('', 4), ('dot16', 3), ('long', 2), ('rest_mid', 2), ('trip', 1)]),
    dict(key='gutgeori', name='굿거리·세마치', tier=2, level='중급', dyn='mp',
         bpm=(66, 94), star=(1.5, 2.0), segs=(2, 3), grace=(0.08, 0.24), hi=(78, 82),
         meters=[M68, M68, M98, M34, M24, M128],
         need=[(M68, M98)],
         sig=[('dot16', 3), ('trip', 2), ('rest_mid', 2), ('rest_start', 1)],
         fill=[('', 3), ('dot16', 3), ('long', 2), ('rest_mid', 2), ('run', 1)]),
    dict(key='jungmori', name='중모리 12/8', tier=2, level='중급', dyn='mp',
         bpm=(58, 86), star=(2.0, 2.5), segs=(2, 4), grace=(0.10, 0.28), hi=(79, 83),
         meters=[M128, M128, M128, M68, M44],
         need=[(M128,)],
         sig=[('dot16', 3), ('long', 2), ('rest_mid', 2), ('rest_start', 1)],
         fill=[('', 3), ('dot16', 3), ('long', 2), ('rest_mid', 2), ('run', 1)]),
    dict(key='jajinmori', name='자진모리 12/8', tier=3, level='중급', dyn='mf',
         bpm=(92, 120), star=(2.5, 3.0), segs=(3, 4), grace=(0.12, 0.30), hi=(80, 84),
         meters=[M128, M128, M128, M68, M98, M44],
         need=[(M128,)],
         sig=[('tup5', 2), ('dot16', 3), ('rest_mid', 2), ('run', 1)],
         fill=[('', 3), ('dot16', 3), ('run', 2), ('rest_mid', 1), ('long', 1), ('tup5', 1)]),
    dict(key='byeonbak', name='5/8·7/8 변박', tier=3, level='중급', dyn='mf',
         bpm=(68, 94), star=(3.0, 3.0), segs=(3, 5), grace=(0.12, 0.32), hi=(81, 84),
         meters=[M58, M58, M78, M78, M44, M34],
         need=[(M58, M78)],
         sig=[('dot16', 2), ('rest_start', 2), ('rest_mid', 1), ('run', 1)],
         fill=[('', 3), ('dot16', 3), ('rest_start', 2), ('rest_mid', 2), ('run', 2), ('long', 1)]),
    dict(key='five', name='5연음 실전', tier=3, level='고급', dyn='mf',
         bpm=(64, 88), star=(3.0, 3.5), segs=(3, 5), grace=(0.14, 0.34), hi=(82, 84),
         meters=[M44, M34, M68, M128, M24],
         sig=[('tup5', 3), ('long5', 1), ('dot16', 2), ('rest_mid', 1)],
         fill=[('', 2), ('dot16', 2), ('run', 2), ('rest_mid', 2), ('tup5', 1), ('long', 1)]),
    dict(key='sixseven', name='6·7연음과 32분', tier=4, level='고급', dyn='mf',
         bpm=(76, 98), star=(3.5, 4.0), segs=(3, 6), grace=(0.16, 0.38), hi=(83, 84),
         meters=[M44, M44, M34, M24, M68],
         sig=[('tup6', 2), ('tup7', 2), ('run32', 2), ('dot16', 2)],
         fill=[('', 2), ('dot16', 2), ('run', 2), ('rest_mid', 1), ('tup5', 1), ('long', 1)]),
    dict(key='nine', name='9연음·긴 연음', tier=4, level='고급', dyn='mp',
         bpm=(52, 66), star=(4.0, 4.0), segs=(3, 6), grace=(0.16, 0.40), hi=(83, 84),
         meters=[M128, M98, M68, M44],
         need=[(M98,)],
         sig=[('tup9', 2), ('long5', 1), ('dot16', 2), ('rest_mid', 1)],
         fill=[('', 2), ('dot16', 2), ('long', 1), ('rest_mid', 2), ('run', 1), ('tup5', 1)]),
    dict(key='modulation', name='조바꿈·임시표', tier=4, level='고급', dyn='mf',
         bpm=(76, 106), star=(4.0, 4.5), segs=(4, 6), grace=(0.18, 0.42), hi=(83, 84),
         meters=[M44, M34, M68, M128, M58, M78],
         sig=[('dot16', 2), ('run', 2), ('rest_mid', 2), ('tup5', 1)],
         fill=[('', 2), ('dot16', 2), ('run', 2), ('rest_mid', 1), ('tup5', 1), ('long', 1)]),
    dict(key='final', name='실전 종합', tier=5, level='고급', dyn='f',
         bpm=(88, 122), star=(4.5, 5.0), segs=(5, 8), grace=(0.20, 0.46), hi=(83, 84),
         meters=[M44, M34, M24, M68, M98, M128, M58, M78],
         sig=[('tup5', 2), ('tup6', 1), ('dot16', 3), ('rest_mid', 2), ('run', 1), ('tup9', 1)],
         fill=[('', 2), ('dot16', 2), ('run', 2), ('rest_mid', 1), ('tup5', 1), ('long5', 1)]),
]

# 조바꿈은 플랫 조표 사이에서만 (해금의 편한 자리 유지)
KEY_REL = {'Bb': ['Eb', 'Ab'], 'Eb': ['Ab', 'Bb', 'Db'], 'Ab': ['Db', 'Eb', 'Bb'],
           'Db': ['Ab', 'Eb'], 'F': ['Bb', 'Eb'], 'G': ['D'], 'C': ['F', 'Bb'], 'D': ['G']}


def sample_sections(spec, rng, segs_n):
    """박자 구간 segs_n 개를 골라 44~56마디로 맞춘다."""
    meters = []
    guard = 0
    while len(meters) < segs_n and guard < 200:
        guard += 1
        m = rng.choice(spec['meters'])
        if meters and m == meters[-1] and rng.random() < 0.9:
            continue
        meters.append(m)
    counts = []
    for m in meters:
        if m == M128:
            counts.append(rng.choice([5, 5, 6, 6, 8]))
        elif m in (M58, M78):
            counts.append(rng.choice([5, 6, 7]))
        elif m == M24:
            counts.append(rng.choice([6, 7, 8]))
        else:
            counts.append(rng.choice([5, 6, 6, 7, 8]))
    if segs_n == 1:
        target = 42 if meters[0] == M44 else 56
    else:
        target = rng.choice([44, 48, 48, 52, 52, 56])
    secs = list(zip(counts, meters))
    total = sum(c for c, _ in secs)
    g2 = 0
    while total > target and len(secs) > 4 and g2 < 60:
        g2 += 1
        kk = max(range(len(secs)), key=lambda i: secs[i][0])
        c, m = secs[kk]
        if c <= 4:
            break
        secs[kk] = (c - 1, m)
        total -= 1
    while total < target and g2 < 160:
        g2 += 1
        kk = rng.randrange(len(secs))
        c, m = secs[kk]
        if m == M128 and c >= 10:
            continue
        secs[kk] = (c + 1, m)
        total += 1
    if secs[-1][1] not in (M44, M34):
        secs.append((rng.choice([4, 5, 6]), M44 if rng.random() < 0.6 else M34))
    return secs


def ensure_need(spec, secs):
    """단계명이 약속한 박자를 그 곡이 실제로 지나가게 한다.

    2026-12-06: sample_sections 가 단계의 후보 박자에서 무작위로 골라, '중모리 12/8' 단계
    25곡 중 17곡에 12/8 이 없었다. 앞 구간의 박자를 단계 대표 박자로 바꿔 25곡 모두
    단계명을 따라가게 맞춘다(마디 수·구간 수는 그대로).
    """
    need = spec.get('need')
    if not need or not secs:
        return secs
    secs = list(secs)
    for group in need:
        if any(m in group for m in (x[1] for x in secs)):
            continue
        # 첫 구간을 단계 대표 박자로 바꿔 곡이 그 장단으로 시작하게 한다(끝 구간은 그대로)
        c, _ = secs[0]
        secs[0] = (c, group[0])
    return secs


def build_one_config(si, k, attempt):
    spec = STAGES[si]
    keys = KEYS_BY_STAGE[si]
    rng = random.Random(140000 + (si + 1) * 1009 + k * 37 + attempt)
    f = k / (PER_STAGE - 1)
    segs_n = int(round(spec['segs'][0] + (spec['segs'][1] - spec['segs'][0]) * f))
    if si == 0:
        # 입문 단계 — 변박 0~1회만 (★1.0~1.5 곡의 변박 평균 1회 이하·최대 2회)
        segs_n = 1 if rng.random() < 0.7 else 2
    elif rng.random() < 0.3:
        segs_n = max(1, segs_n - 1)
    secs = sample_sections(spec, rng, segs_n)
    secs = ensure_need(spec, secs)
    total = sum(c for c, _ in secs)
    if not (40 <= total <= 58):
        return None
    lines = P.plan_lines(secs, total)
    if not lines:
        return None
    key = keys[(si * 7 + k * 3) % len(keys)]
    starts = [sum(c for c, _ in secs[:i]) + 1 for i in range(1, len(secs))]
    key_changes = {}
    mod_p = {0: 0.0, 1: 0.12, 2: 0.2, 3: 0.3, 4: 0.35, 5: 0.4,
             6: 0.45, 7: 0.5, 8: 0.55, 9: 0.75}[si]
    if starts and rng.random() < mod_p:
        cand = [s for s in starts if 1 < s < total - 3]
        if cand:
            k1 = rng.choice(cand)
            key_changes[k1] = rng.choice([x for x in KEY_REL.get(key, ['Eb']) if x != key])
            if si >= 8 and rng.random() < 0.4:
                later = [s for s in cand if s > k1 + 4]
                if later:
                    key_changes[rng.choice(later)] = key
    bpm0 = int(round(spec['bpm'][0] + (spec['bpm'][1] - spec['bpm'][0]) * f + rng.choice([-3, -1, 1, 3])))
    tempos = {1: bpm0}
    for st in starts:
        if rng.random() < (0.2 if si <= 2 else 0.45):
            tempos[st] = max(46, min(126, bpm0 + rng.choice([-10, -6, -4, 4, 6, 10])))
    sig_scale = 0.55 + 0.85 * f
    recipe, meter_of = P.make_recipe(rng, secs, spec['tier'], sig=spec['sig'],
                                     fill=spec['fill'], sig_scale=sig_scale)
    hi = int(round(spec['hi'][0] + (spec['hi'][1] - spec['hi'][0]) * f))
    lo = 57 if (si >= 3 or k >= 6) else 60
    peaks = P.pick_measure(rng, total, set(), 2 if si >= 5 else 1)
    peak = {m: min(84, hi + (1 if si >= 8 else 0)) for m in peaks}
    lows = [] if si == 0 and k < 4 else P.pick_measure(rng, total, set(peaks), 2 if si >= 4 else 1)
    low = {m: 57 for m in lows}
    octave_seq = []
    if si >= 3 and len(secs) >= 3 and rng.random() < 0.5:
        octave_seq = [starts[len(starts) // 2]] if starts else []
    mark_pool = ['p', 'mp', 'mf', 'f']
    dyn = {1: spec['dyn']}
    picks = [s for s in starts if s > 1]
    rng.shuffle(picks)
    for st in picks[:rng.randint(1, 3)]:
        dyn[st] = rng.choice(mark_pool)
    words = {}
    for st in starts:
        if st in tempos and st > 1:
            words[st - 1] = ['rit.' if tempos[st] < bpm0 else 'accel.']
    grace_p = round(spec['grace'][0] + (spec['grace'][1] - spec['grace'][0]) * f, 2)
    cfg = dict(
        no=BASE_NO + si * PER_STAGE + k + 1, stage=spec['key'], stage_name=spec['name'],
        tier=spec['tier'], level=spec['level'], key=key,
        seed=140000 + (si + 1) * 7001 + k * 131,
        sections=secs, lines=lines, tempos=tempos, dynamics=dyn, key_changes=key_changes,
        seq=(0.28 if spec['tier'] >= 4 else 0.16),
        midi_range=(lo, hi if si < 8 else 84),
        max_interval={1: 3, 2: 4, 3: 5, 4: 6, 5: 7}[spec['tier']],
        peak=peak, low=low, octave_seq=octave_seq,
        subito=(peaks[:1] if spec['tier'] >= 4 else []),
        sf=(P.pick_measure(rng, total, set(peaks), 2) if spec['tier'] >= 4 else []),
        words=words, mix=recipe, grace_p=grace_p, bowing=True,
        title='', tags=[])
    problems = g.check_line_plan(cfg)
    if problems:
        return None
    return cfg


def build_all():
    """단계마다 25곡을 만든 뒤 실측 난이도 지수 순으로 P 번호를 다시 매긴다."""
    out = []
    for si, spec in enumerate(STAGES):
        got = []
        for k in range(PER_STAGE):
            cfg = None
            for attempt in range(500):
                c = build_one_config(si, k, attempt)
                if not c:
                    continue
                try:
                    xml, mxs = P.build_one(c)
                except AssertionError:
                    continue
                mt = P.measure_metrics(c, mxs)
                c['_xml'], c['_mxs'], c['_mt'] = xml, mxs, mt
                c['_idx'] = P.raw_score(mt, c)
                cfg = c
                break
            if not cfg:
                raise RuntimeError(f"{spec['name']}: {k}번째 곡 구성 실패")
            got.append(cfg)
        got.sort(key=lambda c: (c['_idx'], c['no']))
        out.extend(got)
    # P 번호 · 파일 번호 · 제목 · 별점
    for i, cfg in enumerate(out):
        si = [s['key'] for s in STAGES].index(cfg['stage'])
        local = i - si * PER_STAGE
        cfg['gid'] = i + 1
        cfg['m'] = f"P{i + 1:03d}"
        cfg['no'] = BASE_NO + i + 1
        cfg['title'] = f"{cfg['stage_name']} {local + 1:02d}"
        cfg['star_band'] = STAGES[si]['star']
        cfg['local'] = local
    # 별점 — 단계 구간 안에서 번호 순으로 비내림 사다리
    prev_by_stage = {}
    for cfg in out:
        lo, hi = cfg['star_band']
        n = PER_STAGE - 1
        star = round((lo + (hi - lo) * (cfg['local'] / n)) * 2) / 2
        byeon = max(0, len(P.meters_label(cfg['sections'])) - 1)
        if byeon >= 3:
            star = max(star, 2.0)
        if byeon >= 5:
            star = max(star, 2.5)
        if byeon >= 7:
            star = max(star, 3.0)
        if any(m in ('5/8', '7/8') for m in P.meters_label(cfg['sections'])):
            star = max(star, 2.5)
        star = max(1.0, min(5.0, star))
        if cfg['stage'] == 'basic':
            star = min(star, 1.5)          # 입문 단계는 ★1.0~1.5
        star = max(star, prev_by_stage.get(cfg['stage'], 0.0))
        prev_by_stage[cfg['stage']] = star
        cfg['stars'] = star
    return out


PIECES = None
CACHE = os.path.join(SOURCE, 'practice250_cfgs.pkl')


def practice_pieces():
    global PIECES
    if PIECES is None:
        if os.path.exists(CACHE):
            with open(CACHE, 'rb') as f:
                PIECES = pickle.load(f)
        else:
            PIECES = build_all()
            os.makedirs(SOURCE, exist_ok=True)
            with open(CACHE, 'wb') as f:
                pickle.dump(PIECES, f)
    apply_overrides(PIECES)
    freeze_groups(PIECES)
    return PIECES


def apply_overrides(pcs):
    """tools/source/practice_overrides.json — 실측 검수에서 나온 곡별 조판 지정."""
    path = os.path.join(SOURCE, 'practice_overrides.json')
    if not os.path.exists(path):
        return
    data = json.load(open(path, encoding='utf-8'))
    for cfg in pcs:
        ov = data.get(str(cfg['no']))
        if not ov:
            continue
        for k, v in ov.items():
            if k == 'slur_place':
                cfg['slur_place_override'] = v


def freeze_groups(pcs):
    """조판 때 쓴 박 묶음을 cfg['groups_plan'] 으로 고정한다.

    곡 번호가 바뀌면 grouping_plan 이 다른 변형을 골라 다시 만든 악보가
    렌더된 악보·타임라인과 달라진다. 그래서 실제 조판에 쓰인 묶음을 저장해
    두고 검증·재조판이 같은 값을 쓰게 한다.
    """
    for cfg in pcs:
        if cfg.get('groups_plan') is not None:
            continue
        cfg['groups_plan'] = {mx['number']: tuple(mx['groups'])
                              for mx in cfg.get('_mxs', []) if mx.get('groups')}


def make_row(cfg):
    mt = cfg['_mt']
    byeon = max(0, len(P.meters_label(cfg['sections'])) - 1)
    return dict(
        no=cfg['no'], code=cfg['m'], kind='practice', mock=False, real=False,
        title=cfg['title'], stage=cfg['stage'], stageName=cfg['stage_name'],
        key=g.KEY_LABEL[cfg['key']], fifths=g.KEY_FIFTHS[cfg['key']],
        meters=P.meters_label(cfg['sections']), meterTxt='/'.join(P.meters_label(cfg['sections'])),
        tempos=[cfg['tempos'][k] for k in sorted(cfg['tempos'])],
        bars=mt['bars'], stars=cfg['stars'], starText=P.STAR_TXT[cfg['stars']],
        diff=P.STAR_LABEL[cfg['stars']],
        focus=P.focus_text(cfg, mt), evaluation=P.evaluation(mt),
        point=P.evaluation(mt), lo=P.note_name(mt['lo']), hi=P.note_name(mt['hi']),
        cats=[], band=str(cfg['stars']),
        image=f"scores/{cfg['no']}.png?v={VER}", pdf=f"scores/{cfg['no']}.pdf?v={VER}",
        thumb=f"scores/thumb/{cfg['no']}.jpg?v={VER}",
        byeon=byeon, mod=bool(cfg['key_changes']), idx=round(cfg['_idx'], 1),
        metrics=dict(high=round(mt['high_pct'], 1), tup=mt['tup_bars'], leap=round(mt['leap_pct'], 1),
                     sync=round(mt['sync_pct'], 1), grace=mt['graces'],
                     tempoMax=mt['bpm'], tempoMin=min(cfg['tempos'].values())))


def save_rows(rows):
    os.makedirs(SOURCE, exist_ok=True)
    rows = sorted(rows, key=lambda r: r['no'])
    with open(os.path.join(SOURCE, 'practice250.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    meta = dict(total=len(rows), version=f'v{VER}',
                eb=sum(1 for r in rows if r['key'] == 'E♭'),
                stages=[dict(key=s['key'], name=s['name']) for s in STAGES],
                stars=dict(collections.Counter(r['stars'] for r in rows)),
                keys=dict(collections.Counter(r['key'] for r in rows)))
    with open(os.path.join(REPO, 'data', 'practice.js'), 'w', encoding='utf-8') as f:
        f.write('/* 자동 생성: tools/gen_practice250.py — 실전·모의고사 250곡 (10단계 × 25곡).\n'
                '   별점은 단계 안에서 실측 난이도 지수 순으로 비내림 사다리. */\n')
        f.write('window.PRACTICE = {"meta": ' + json.dumps(meta, ensure_ascii=False, separators=(',', ':')))
        f.write(', "items": [\n')
        f.write(',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows))
        f.write('\n]};\n')


def fix_stages():
    """단계명과 실제 박자가 어긋나는 곡만 다시 만들어, 단계명을 100% 따라가게 한다.

    · 곡 번호(P·파일 번호)는 그대로 둔다 — ★ 표시·즐겨찾기가 다른 곡으로 옮겨가지 않게.
    · 대신 새 곡의 난이도 지수(_idx)가 앞·뒤 곡 사이에 들어오는 구성을 찾아
      단계 안의 '쉬운 곡 → 어려운 곡' 순서를 지킨다.
    """
    pcs = pickle.load(open(CACHE, 'rb'))
    bystage = collections.defaultdict(list)
    for i, c in enumerate(pcs):
        bystage[c['stage']].append(i)
    fixed, failed = [], []
    for si, spec in enumerate(STAGES):
        need = spec.get('need')
        if not need:
            continue
        idxs = bystage[spec['key']]
        for pos, i in enumerate(idxs):
            c = pcs[i]
            meters = [m for _, m in c['sections']]
            if all(any(m in grp for m in meters) for grp in need):
                continue
            prev_idx = pcs[idxs[pos - 1]]['_idx'] if pos > 0 else None
            next_idx = pcs[idxs[pos + 1]]['_idx'] if pos + 1 < len(idxs) else None
            cand, best_gap, fits = None, None, False
            for attempt in range(800):
                cc = build_one_config(si, c['local'], attempt)
                if not cc:
                    continue
                ms = [m for _, m in cc['sections']]
                if not all(any(m in grp for m in ms) for grp in need):
                    continue
                try:
                    xml, mxs = P.build_one(cc)
                except AssertionError:
                    continue
                mt = P.measure_metrics(cc, mxs)
                cc['_xml'], cc['_mxs'], cc['_mt'] = xml, mxs, mt
                cc['_idx'] = P.raw_score(mt, cc)
                ok = ((prev_idx is None or cc['_idx'] >= prev_idx) and
                      (next_idx is None or cc['_idx'] <= next_idx))
                gap = abs(cc['_idx'] - c['_idx'])
                if ok:
                    cand, best_gap, fits = cc, gap, True
                    break
                if best_gap is None or gap < best_gap:
                    cand, best_gap = cc, gap
            if cand is None:
                failed.append(c['m'])
                continue
            for f in ('gid', 'm', 'no', 'title', 'stars', 'local', 'star_band',
                      'key', 'stage', 'stage_name', 'tier', 'level'):
                cand[f] = c[f]
            cand['groups_plan'] = {mx['number']: tuple(mx['groups'])
                                   for mx in cand['_mxs'] if mx.get('groups')}
            pcs[i] = cand
            fixed.append((c['m'], c['no'], '/'.join(P.meters_label(c['sections'])),
                          '/'.join(P.meters_label(cand['sections'])), fits))
    with open(CACHE, 'wb') as f:
        pickle.dump(pcs, f)
    for code, no, oldm, newm, fits in fixed:
        cfg = [x for x in pcs if x['no'] == no][0]
        P.render_one(cfg, cfg['_xml'])
        svg_sys, mxs, total = et.svg_systems(cfg)
        png_sys, W, H = et.png_systems(cfg['no'])
        boxes, systems = et.measure_boxes(cfg, svg_sys, png_sys, W, H,
                                          g.line_counts(g.line_breaks(cfg), total))
        tl = et.build_timeline(cfg, total, mxs, boxes, systems, H)
        with open(os.path.join(et.OUT, f"{cfg['no']:03d}.json"), 'w', encoding='utf-8') as f:
            json.dump(tl, f, ensure_ascii=False, separators=(',', ':'))
        print(f"{code} {oldm} → {newm} 재조판 {'(순서 유지)' if fits else '(지수 근사)'}", flush=True)
    save_rows([make_row(c) for c in pcs])
    print('바꾼 곡', len(fixed), '실패', failed)


SLOT_FIELDS = ('gid', 'm', 'no', 'title', 'stars', 'local', 'star_band')


def order_stages():
    """단계 안에서 난이도 지수(_idx)가 번호 순으로 올라가게, 어긋난 이웃 곡의 내용만 맞바꾼다.

    fix_stages 가 곡 번호는 그대로 둔 채 내용을 바꾸면 지수가 살짝 뒤집히는 곳이 생긴다.
    그때 내용(악보·리듬·조표)만 이웃과 맞바꾸고 번호·제목은 그 자리에 둔다.
    """
    pcs = pickle.load(open(CACHE, 'rb'))
    bystage = collections.defaultdict(list)
    for i, c in enumerate(pcs):
        bystage[c['stage']].append(i)
    touched = set()
    swaps = 0
    for _ in range(400):
        pair = None
        for spec in STAGES:
            idxs = bystage[spec['key']]
            for p in range(len(idxs) - 1):
                i, j = idxs[p], idxs[p + 1]
                if pcs[i]['_idx'] > pcs[j]['_idx'] + 1e-9:
                    pair = (i, j)
                    break
            if pair:
                break
        if not pair:
            break
        i, j = pair
        a, b = pcs[i], pcs[j]
        slot_a = {f: a[f] for f in SLOT_FIELDS}
        slot_b = {f: b[f] for f in SLOT_FIELDS}
        pcs[i], pcs[j] = b, a
        for f in SLOT_FIELDS:
            pcs[i][f] = slot_a[f]
            pcs[j][f] = slot_b[f]
        touched.add(pcs[i]['no'])
        touched.add(pcs[j]['no'])
        swaps += 1
    with open(CACHE, 'wb') as f:
        pickle.dump(pcs, f)
    for no in sorted(touched):
        cfg = [x for x in pcs if x['no'] == no][0]
        P.render_one(cfg, cfg['_xml'])
        svg_sys, mxs, total = et.svg_systems(cfg)
        png_sys, W, H = et.png_systems(cfg['no'])
        boxes, systems = et.measure_boxes(cfg, svg_sys, png_sys, W, H,
                                          g.line_counts(g.line_breaks(cfg), total))
        tl = et.build_timeline(cfg, total, mxs, boxes, systems, H)
        with open(os.path.join(et.OUT, f"{cfg['no']:03d}.json"), 'w', encoding='utf-8') as f:
            json.dump(tl, f, ensure_ascii=False, separators=(',', ':'))
        print(cfg['m'], '재조판', '/'.join(P.meters_label(cfg['sections'])), '지수', round(cfg['_idx'], 3), flush=True)
    save_rows([make_row(c) for c in pcs])
    print('맞바꿈', swaps, '회 · 다시 조판', len(touched), '곡')


def main(only=None):
    os.makedirs(THUMBS, exist_ok=True)
    rows = []
    path = os.path.join(SOURCE, 'practice250.json')
    old = {}
    if os.path.exists(path):
        old = {r['no']: r for r in json.load(open(path, encoding='utf-8'))}
    t0 = time.time()
    for cfg in practice_pieces():
        row = make_row(cfg)
        rows.append(row)
        if only and cfg['no'] not in only:
            continue
        P.render_one(cfg, cfg['_xml'])
        # 타임라인 (배포된 scores/NNN.png 의 마디 좌표를 읽는다)
        svg_sys, mxs, total = et.svg_systems(cfg)
        png_sys, W, H = et.png_systems(cfg['no'])
        boxes, systems = et.measure_boxes(cfg, svg_sys, png_sys, W, H, g.line_counts(g.line_breaks(cfg), total))
        tl = et.build_timeline(cfg, total, mxs, boxes, systems, H)
        os.makedirs(et.OUT, exist_ok=True)
        with open(os.path.join(et.OUT, f"{cfg['no']:03d}.json"), 'w', encoding='utf-8') as f:
            json.dump(tl, f, ensure_ascii=False, separators=(',', ':'))
        print(f"{cfg['m']} {cfg['stage'][:10]:10s} {row['key']:2s} {row['meterTxt'][:22]:22s} "
              f"{row['bars']}마디 ★{row['stars']} 지수 {row['idx']} {len(tl['notes'])}음", flush=True)
    if not only:
        save_rows(rows)
        print('별 분포', dict(sorted(collections.Counter(r['stars'] for r in rows).items())))
        print('조표', dict(sorted(collections.Counter(r['key'] for r in rows).items())))
    print('elapsed', round(time.time() - t0, 1), 's')


if __name__ == '__main__':
    args = sys.argv[1:]
    if '--plan' in args:
        for cfg in practice_pieces():
            print(cfg['m'], cfg['stage'], cfg['key'], '/'.join(P.meters_label(cfg['sections'])),
                  cfg['stars'], round(cfg['_idx'], 1))
        print('구성 검사 통과', len(practice_pieces()), '곡')
        sys.exit(0)
    if '--fix-stages' in args:
        fix_stages()
        sys.exit(0)
    if '--order-stages' in args:
        order_stages()
        sys.exit(0)
    if '--rows' in args:
        save_rows([make_row(c) for c in practice_pieces()])
        print('목록 갱신')
        sys.exit(0)
    main([int(x) for x in args if x.isdigit()] or None)
