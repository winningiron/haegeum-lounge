#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해금 실전·모의고사 250곡 전수 검증.

  · validate_xml      음역 A3~C6 · 마디 시가 합 · divisions
  · 활 기호           내림활/올림활이 실제로 들어갔는지 (해금은 활 기호를 쓴다)
  · check_grouping    박 묶음·빔·슬러 시작 자리 + 타임라인 박/묶음 대조
  · check_slur_dir    슬러가 기둥 반대쪽에 그려졌는지 (조판 SVG)
  · check_ornaments   모르덴트 방향 · 트릴 겹침
  · check_grace_tail  장식음 끝음=본음 0
  · 별점·변박 규칙    단계 내 비내림, 단계 마지막 = 단계 최고, 입문(★1.0~1.5) 변박 ≤2
  · 타임라인          7단 · 마디 수

usage
  python3 tools/verify_practice250.py 1401 1450     # 구간 검증 → work/practice_verify/*.json
  python3 tools/verify_practice250.py --merge       # 구간 결과 합치기 + 통계
"""
import os, sys, json, glob, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g
import gen_practice250 as gp
import check_grouping, check_slur_dir, check_ornaments, check_grace_tail

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(REPO, 'work', 'practice_verify')
TL = os.path.join(REPO, 'data', 'tl')
ALL = gp.practice_pieces()


def verify(cfg):
    errs = []
    xml, mxs = gp.P.build_one(cfg)
    mt = gp.P.measure_metrics(cfg, mxs)
    try:
        g.validate_xml(xml, cfg)
    except AssertionError as e:
        errs.append(str(e))
    if '<down-bow' in xml or '<up-bow' in xml:
        errs.append('활 기호 남음 (2026-12-09 제거 지시)')
    try:
        gbad, _used = check_grouping.check_piece(cfg, use_timeline=True)
    except Exception as e:
        gbad = [f'exception {e}']
    if gbad:
        errs.append(f'박 묶음 {len(gbad)}건 {gbad[:3]}')
    try:
        slur = [r for r in check_slur_dir.analyse(cfg) if not r['ok']]
    except Exception as e:
        slur = [dict(why=str(e))]
    if slur:
        errs.append(f'슬러 방향 {len(slur)}건 {slur[:2]}')
    orn = check_ornaments.scan(cfg)
    if orn['bad'] or orn['both']:
        errs.append(f"모르덴트 방향 {orn['bad']} · 겹침 {orn['both']}")
    groups, bad = check_grace_tail.scan(cfg)
    if bad:
        errs.append(f'장식음 끝음=본음 {bad}/{groups}')
    tl_path = os.path.join(TL, f"{cfg['no']:03d}.json")
    if os.path.exists(tl_path):
        tl = json.load(open(tl_path, encoding='utf-8'))
        if len(tl['bars']) != g.piece_total(cfg):
            errs.append(f"타임라인 마디 {len(tl['bars'])}")
        if len(tl['systems']) != 7:
            errs.append(f"타임라인 단 {len(tl['systems'])}")
        lo = min(n[2] for n in tl['notes'])
        hi = max(n[2] for n in tl['notes'])
        if lo < 57 or hi > 84:
            errs.append(f'음역 이탈 {lo}~{hi}')
    else:
        errs.append('타임라인 없음')
    return dict(no=cfg['no'], m=cfg['m'], stage=cfg['stage'], stars=cfg['stars'],
                key=cfg['key'], bars=mt['bars'], notes=mt['notes'],
                meter_changes=mt['meter_changes'], key_changes=mt['key_changes'],
                tuplets=mt['tup_bars'], tuplets5=mt['tup5_bars'],
                high_pct=round(mt['high_pct'], 1), low_pct=round(mt['low_pct'], 1),
                acc_pct=round(mt['acc_pct'], 1), leap_pct=round(mt['leap_pct'], 1),
                sync_pct=round(mt['sync_pct'], 1),
                graces=mt['graces'], mords=mt['mords'], trills=mt['trills'],
                bows=mt['bows'], bpm=mt['bpm'], lo=gp.P.note_name(mt['lo']),
                hi=gp.P.note_name(mt['hi']), errs=errs)


def main(a, b):
    os.makedirs(OUT, exist_ok=True)
    out = []
    for cfg in ALL:
        if not (a <= cfg['no'] <= b):
            continue
        r = verify(cfg)
        out.append(r)
        flag = 'OK ' if not r['errs'] else 'ERR'
        print(f"{flag} {cfg['m']} {r['key']:2s} ★{r['stars']} {r['bars']}마디 "
              f"{r['lo']}~{r['hi']} " + ('; '.join(r['errs'])[:110]), flush=True)
    path = os.path.join(OUT, f'{a}-{b}.json')
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    print('saved', path, 'errors', sum(1 for r in out if r['errs']))


def merge():
    rows = []
    for p in sorted(glob.glob(os.path.join(OUT, '*.json'))):
        if os.path.basename(p) == 'report.json':
            continue
        rows += json.load(open(p, encoding='utf-8'))
    seen = {}
    for r in rows:
        seen[r['no']] = r
    rows = [seen[k] for k in sorted(seen)]
    by_stage = collections.defaultdict(list)
    for r in rows:
        by_stage[r['stage']].append(r)
    mono = []
    for k, v in by_stage.items():
        v.sort(key=lambda r: r['m'])
        ss = [r['stars'] for r in v]
        if any(b < a for a, b in zip(ss, ss[1:])):
            mono.append(k)
    intro = [r for r in rows if r['stars'] <= 1.5]
    last_ok = all(by_stage[k][-1]['stars'] == max(r['stars'] for r in by_stage[k]) for k in by_stage)
    report = dict(
        pieces=len(rows), errors=sum(1 for r in rows if r['errs']),
        error_rows=[(r['m'], r['errs']) for r in rows if r['errs']][:10],
        keys=dict(collections.Counter(r['key'] for r in rows)),
        stars=dict(sorted(collections.Counter(r['stars'] for r in rows).items())),
        stage_monotonic_fail=mono, stage_last_is_max=last_ok,
        intro_var=dict(n=len(intro),
                       max=max((r['meter_changes'] for r in intro), default=0),
                       avg=round(sum(r['meter_changes'] for r in intro) / max(1, len(intro)), 2)),
        bars=[min(r['bars'] for r in rows), max(r['bars'] for r in rows)],
        lo=min((r['lo'] for r in rows), key=lambda x: int(x[-1])),
        hi=max((r['hi'] for r in rows), key=lambda x: int(x[-1])),
        graces=sum(r['graces'] for r in rows), mords=sum(r['mords'] for r in rows),
        trills=sum(r['trills'] for r in rows), bows=sum(r['bows'] for r in rows),
        variants=sum(1 for r in rows if r['meter_changes'] >= 3),
        mods=sum(1 for r in rows if r['key_changes']),
        tuplet5=sum(1 for r in rows if r['tuplets5']),
    )
    json.dump(report, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    if '--merge' in sys.argv:
        merge(); sys.exit(0)
    args = [int(x) for x in sys.argv[1:] if x.isdigit()]
    main(args[0], args[1])
