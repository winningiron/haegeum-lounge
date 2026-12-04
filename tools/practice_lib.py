#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해금 실전·모의고사 조판 도우미 — 대금 라운지(tools/gen_mock200.py)의
리듬 배합표·계량·평가 코드를 해금 음역(A3~C6)과 조표(E♭·A♭ 중심)에 맞게 옮긴 것.

- MockBuilder : 마디마다 다른 리듬 성격(cfg['mix'])을 골라 섞는 PieceBuilder
- make_recipe  : 한 곡 안에 붓점·당김·쉼표·긴 음·잇단이 예측 없이 섞이게 배합표를 만든다
- plan_lines   : A4 세로 7단 줄 나눔 (12/8 줄은 5마디, 4/4 줄은 6마디까지)
- measure_metrics / raw_score / evaluation / focus_text : 실제 악보 데이터로 난이도 계량
"""
import os
import sys
import random
from functools import lru_cache

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SCORES = os.path.join(REPO, 'scores')
THUMBS = os.path.join(SCORES, 'thumb')

METER_TAG = {(4, 4): '4/4', (3, 4): '3/4', (2, 4): '2/4', (6, 8): '6/8', (9, 8): '9/8',
             (12, 8): '12/8', (5, 8): '5/8', (7, 8): '7/8'}


# ---------------------------------------------------------------------------
# 줄 나눔 · 마디 고르기
# ---------------------------------------------------------------------------
def plan_lines(sections, total):
    """7단으로 나누는 줄 나눔. 12/8 이 든 줄은 5마디, 4/4 는 6마디를 넘지 않는다."""
    meter_at = [None]
    for c, m in sections:
        meter_at += [m] * c
    meter_at += [None] * 8

    def valid(i, j):
        n = j - i + 1
        if n < 1 or n > g.MEASURES_PER_SYSTEM:
            return False
        span = meter_at[i:j + 1]
        if (12, 8) in span and n > g.MAX_TWELVE_EIGHT_PER_SYSTEM:
            return False
        if span.count((4, 4)) > g.MAX_FOUR_FOUR_PER_SYSTEM:
            return False
        return True

    @lru_cache(maxsize=None)
    def best(i, lines):
        if lines == 0:
            return (0, ()) if i == total + 1 else None
        out = None
        for j in range(i, min(total, i + 7) + 1):
            if not valid(i, j):
                continue
            rest = best(j + 1, lines - 1)
            if rest is None:
                continue
            seg = (j - i + 1,) + rest[1]
            cost = rest[0] + (seg[0] - 7.5) ** 2
            if out is None or cost < out[0]:
                out = (cost, seg)
        return out

    res = best(1, g.SYSTEMS_PER_PAGE)
    return list(res[1]) if res else None


def pick_measure(rng, total, used, count):
    """아직 쓰지 않은 마디를 count 개 고른다 (앞뒤 한 마디는 띄운다)."""
    cands = [m for m in range(2, total) if m not in used]
    rng.shuffle(cands)
    out = []
    for m in cands:
        if all(abs(m - u) > 1 for u in out + list(used)):
            out.append(m)
        if len(out) >= count:
            break
    return out


# ---------------------------------------------------------------------------
# 리듬 배합표
# ---------------------------------------------------------------------------
def _supports(meter, tag):
    if tag.startswith('tup'):
        return meter in g.TUPLET_POOLS
    if tag in ('tup6', 'tup7', 'run32'):
        return meter in ((4, 4), (3, 4), (2, 4))
    return True


def make_recipe(rng, sections, tier, sig=None, fill=None, sig_scale=1.0):
    """마디마다 어떤 리듬 성격을 쓸지 정한다.

    sig  — 그 단계의 얼굴 리듬 [(tag, 개수)]
    fill — 나머지 마디에 뿌릴 성격 [(tag, 가중치)]
    """
    meter_of = {}
    for si, (c, m) in enumerate(sections):
        start = sum(x for x, _ in sections[:si]) + 1
        for k in range(c):
            meter_of[start + k] = m
    total = max(meter_of)
    recipe, used = {}, set()

    if sig is None:
        sig = [('trip', 2), ('dot16', 2), ('rest_mid', 2), ('rest_start', 1)]
    if fill is None:
        fill = [('', 3), ('dot16', 2), ('trip', 2), ('rest_mid', 2), ('run', 1), ('long', 1)]

    def place(tag):
        cands = [m for m in range(2, total) if m not in used and _supports(meter_of[m], tag)]
        rng.shuffle(cands)
        for m in cands:
            if all(abs(m - u) > 1 for u in used):
                recipe[m] = tag
                used.add(m)
                return True
        return False

    for tag, n0 in sig:
        n = max(1, int(round(n0 * sig_scale)))
        for _ in range(n):
            place(tag)
    bag = [t for t, n in fill for _ in range(n)]
    for m in range(2, total):
        if m in recipe:
            continue
        tag = rng.choice(bag)
        if not _supports(meter_of[m], tag):
            opts = [t for t in bag if _supports(meter_of[m], t)]
            tag = rng.choice(opts) if opts else ''
        recipe[m] = tag
    return recipe, meter_of


class MockBuilder(g.PieceBuilder):
    """gen_scores.PieceBuilder + 곡별 리듬 배합표(cfg['mix'])."""

    def pick_pattern(self, meter, pref_tags, cadence=False, groups=None):
        if cadence or 'mix' not in self.cfg:
            return super().pick_pattern(meter, pref_tags, cadence=cadence, groups=groups)
        self._pi = getattr(self, '_pi', 0) + 1
        mnum = self._pi
        tag = self.cfg['mix'].get(mnum, '')
        r = self.rng
        if groups:
            pool = list(g.group_pool(meter, tuple(groups)))
            cands = [p for p in pool if p[1] in ('rest_mid', 'rest_start')] if tag in (
                'rest_mid', 'rest_start') else pool
            if not cands:
                cands = pool
            cands2 = [p for p in cands if p[0] != self.prev_pattern] or cands
            txt = r.choice(cands2)[0]
            self.prev_pattern = txt
            return txt
        pool = None
        if tag.startswith('tup') and meter in g.TUPLET_POOLS:
            cands = [p for p in g.TUPLET_POOLS[meter] if p[1] == tag]
            if not cands and tag == 'tup5':
                cands = [p for p in g.TUPLET_POOLS[meter] if p[1] in ('tup5', 'long5')]
            if cands:
                pool = cands
        if pool is None:
            base = g.POOLS[meter]
            cands = [p for p in base if p[1] == tag]
            # 2026-12-04 — 붓점 마디에 두 박 당김·붓점(e q e · dq e)도 섞는다
            # (입문 단계 tier1 은 제외 — 한 박 결만 익히는 구간이다)
            if tag == 'dot16' and self.cfg.get('tier', 0) >= 2:
                cands = cands + [p for p in base if p[1] == 'sync']
            if not cands:
                cands = base
            pool = cands
        cands2 = [p for p in pool if p[0] != self.prev_pattern] or pool
        txt = r.choice(cands2)[0]
        self.prev_pattern = txt
        return txt


g.PieceBuilder = MockBuilder


# ---------------------------------------------------------------------------
# 계량 · 난이도
# ---------------------------------------------------------------------------
LOW_REG_MAX = 62      # A3~D4 — 해금의 낮은 자리
HIGH_REG_MIN = 79     # G5~ — 해금의 높은 자리

PC = ['C', 'D♭', 'D', 'E♭', 'E', 'F', 'G♭', 'G', 'A♭', 'A', 'B♭', 'B']


def note_name(midi):
    return f'{PC[midi % 12]}{midi // 12 - 1}'


def measure_metrics(cfg, mxs):
    notes = []
    tuples = 0
    tup_bars = 0
    tup5_bars = 0
    accs = 0
    ties = 0
    leaps = 0
    graces = 0
    mords = 0
    trills = 0
    bows = 0
    prev_midi = None
    rest_on_beat = 0
    for mx in mxs:
        items = mx['items']
        bar_tup = bar_tup5 = False
        beat_bounds = g.beat_bounds(mx['meter'], mx.get('groups'))
        t = 0
        for it in items:
            if it.get('grace'):
                graces += 1
                continue
            if it['rest']:
                if t not in (0,) and t in beat_bounds[:-1]:
                    rest_on_beat += 1
                t += it['dur']
                continue
            midi = g.midi_of(*it['pitch'])
            notes.append(midi)
            if it.get('tup'):
                tuples += 1
                bar_tup = True
                if (it['tup'] or (3, 2))[0] >= 5:
                    bar_tup5 = True
            if it.get('acc'):
                accs += 1
            if it.get('tie'):
                ties += 1
            if it.get('trill'):
                trills += 1
            if it.get('mordent') or it.get('mordent_low'):
                mords += 1
            if it.get('bow'):
                bows += 1
            if prev_midi is not None and abs(midi - prev_midi) >= 7:
                leaps += 1
            prev_midi = midi
            t += it['dur']
        tup_bars += bar_tup
        tup5_bars += bar_tup5
    n = max(1, len(notes))
    meters = [m for _, m in cfg['sections']]
    meter_changes = sum(1 for a, b in zip(meters, meters[1:]) if a != b)
    meter_of = [m for c, m in cfg['sections'] for _ in range(c)]
    odd = sum(1 for m in meter_of if m in ((5, 8), (7, 8), (9, 8)))
    high = sum(1 for x in notes if x >= HIGH_REG_MIN)
    low = sum(1 for x in notes if x <= LOW_REG_MAX)
    tempos = [cfg['tempos'][k] for k in sorted(cfg['tempos'])]
    return dict(
        notes=n, bpm=max(tempos), tempo_changes=len(tempos) - 1,
        key=cfg['key'], key_diff=KEY_DIFF.get(cfg['key'], 0.0),
        meter_changes=meter_changes, odd_bars=odd, odd_share=odd / max(1, len(meter_of)),
        key_changes=len(cfg['key_changes']),
        acc_pct=100.0 * accs / n, high_pct=100.0 * high / n, low_pct=100.0 * low / n,
        tup_pct=100.0 * tuples / n, tup_bars=tup_bars, tup5_bars=tup5_bars,
        sync_pct=100.0 * (ties + rest_on_beat) / n,
        leap_pct=100.0 * leaps / n, orn_pct=100.0 * (graces + mords + trills) / n,
        graces=graces, mords=mords, trills=trills, bows=bows,
        bars=sum(c for c, _ in cfg['sections']),
        lo=min(notes) if notes else 57, hi=max(notes) if notes else 57,
    )


# 해금 조표 난이도 — E♭(♭3)·A♭(♭4)가 기본 자리, B♭(♭2)·D♭(♭5)가 그다음,
# F(♭1)·G♭(♭6), 샵조(G·D)·C는 엇갈린 운지가 많아 극상.
KEY_DIFF = {'Eb': 0.0, 'Ab': 0.0, 'Bb': 0.10, 'Db': 0.30,
            'F': 0.45, 'Gb': 0.55, 'C': 0.85, 'G': 1.0, 'D': 1.0}


def key_difficulty(cfg):
    keys = [cfg['key']] + list(cfg['key_changes'].values())
    d = max(KEY_DIFF.get(k, 0.5) for k in keys)
    if any(KEY_DIFF.get(k, 0.5) >= 0.85 for k in cfg['key_changes'].values()):
        d = min(1.0, d + 0.05)
    return d


def clamp01(x):
    return max(0.0, min(1.0, x))


def raw_score(mt, cfg=None):
    """1.0~5.0 눈금. 해금은 고음역(관용 '바른 자리 위쪽')과 도약·당김·잇단이 난이도를 만든다."""
    z = clamp01
    kd = key_difficulty(cfg) if cfg else KEY_DIFF.get(mt['key'], 0.0)
    parts = [
        (0.07, z((mt['bpm'] - 60) / 56.0)),
        (0.09, z(mt['meter_changes'] / 6.0)),
        (0.09, z(mt['odd_share'] / 0.5)),
        (0.06, z(mt['key_changes'] / 2.0)),
        (0.09, z(mt['acc_pct'] / 12.0)),
        (0.08, z(mt['high_pct'] / 30.0)),
        (0.04, z(mt['low_pct'] / 12.0)),
        (0.04, z(mt['tup_pct'] / 14.0)),
        (0.07, z(mt['tup5_bars'] / 8.0)),
        (0.09, z(mt['sync_pct'] / 16.0)),
        (0.08, z(mt['leap_pct'] / 16.0)),
        (0.06, z(mt['orn_pct'] / 14.0)),
        (0.05, z(mt['tempo_changes'] / 4.0)),
        (0.04, z((mt['bars'] - 40) / 16.0)),
        (0.09, kd),
    ]
    return 1.0 + 4.0 * sum(w * v for w, v in parts)


STAR_LABEL = {1.0: '아주 쉬움', 1.5: '쉬움', 2.0: '기초', 2.5: '기초 이상', 3.0: '중간',
              3.5: '중간 이상', 4.0: '어려움', 4.5: '매우 어려움', 5.0: '최상급'}
STAR_TXT = {s: '★' * int(s) + '☆' * (5 - int(s)) for s in STAR_LABEL}


def evaluation(mt):
    bits = []
    if mt['meter_changes']:
        bits.append(f"변박 {mt['meter_changes']}회")
    if mt['key_changes']:
        bits.append(f"조바꿈 {mt['key_changes']}회")
    if mt['tup5_bars']:
        bits.append(f"5·6·7·9잇단 {mt['tup5_bars']}마디")
    elif mt['tup_bars'] >= 4:
        bits.append(f"3연음 {mt['tup_bars']}마디")
    if mt['high_pct'] >= 4:
        bits.append(f"고음역 {mt['high_pct']:.0f}%")
    if mt['sync_pct'] >= 6:
        bits.append(f"당김·붙임 {mt['sync_pct']:.0f}%")
    if mt['mords'] + mt['trills'] >= 5:
        bits.append(f"모르덴트·트릴 {mt['mords'] + mt['trills']}곳")
    elif mt['graces'] >= 10:
        bits.append(f"장식음 {mt['graces']}음")
    if mt['leap_pct'] >= 8:
        bits.append(f"5도↑ 도약 {mt['leap_pct']:.0f}%")
    if not bits:
        bits.append('순차 위주의 기본 리듬')
    return ' · '.join(bits[:4])


def focus_text(cfg, mt):
    bits = [f"{note_name(mt['lo'])}~{note_name(mt['hi'])}"]
    if mt['meter_changes']:
        bits.append(f"변박 {mt['meter_changes']}회")
    if mt['key_changes']:
        bits.append(f"조바꿈 {mt['key_changes']}회")
    if mt['high_pct'] >= 3:
        bits.append(f"고음역 {mt['high_pct']:.0f}%")
    return ' · '.join(bits)


def meters_label(sections):
    labels = []
    for c, m in sections:
        lab = g.METER_LABEL[m]
        if not labels or labels[-1] != lab:
            labels.append(lab)
    return labels


# ---------------------------------------------------------------------------
# 조판
# ---------------------------------------------------------------------------
def build_one(cfg):
    br = g.line_breaks(cfg)
    total = g.piece_total(cfg)
    xml, b, mxs = g.build_piece(cfg, breaks_at=br)
    g.validate_xml(xml, cfg)
    counts = g.system_measure_counts(xml, g.LAYOUT)
    if counts != g.line_counts(br, total):
        raise RuntimeError(f"{cfg.get('m') or cfg['no']}: 줄 마디 수 {counts} != 계획 {g.line_counts(br, total)}")
    return xml, mxs


def render_one(cfg, xml):
    png, pdf, size = g.render(xml, cfg['no'], SCORES, layout=dict(breaks='encoded'),
                              total=g.piece_total(cfg), label=cfg.get('m'))
    im = Image.open(png)
    th = im.convert('RGB')
    th.thumbnail((560, 800), Image.LANCZOS)
    th.save(os.path.join(THUMBS, f"{cfg['no']:03d}.jpg"), quality=82, optimize=True)
    return png, pdf
