# -*- coding: utf-8 -*-
"""300곡 통계·검증 — 음역, 조표, 박자, 연음 무리(시가 균일·마디 합), 32분, 시퀀스."""
import os, sys, json, re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import gen_scores as g
from pieces import PIECES

XML_TUP = re.compile(r'<actual-notes>(\d+)</actual-notes><normal-notes>(\d+)</normal-notes>')


def main():
    stats = dict(notes=0, midi=Counter(), keys=Counter(), meters=Counter(),
                 tuplets=Counter(), tuplet_groups=0, tuplet_uneven=0,
                 measure_bad=0, n32=0, seq=0, oct_seq=0, mod=0, sections=Counter(),
                 grace=0, groups=Counter(), levels=Counter(), bars=0)
    low_pieces, high_pieces = [], []
    for cfg in PIECES:
        xml, b, mxs = g.build_piece(cfg, breaks_at=g.line_breaks(cfg))
        stats['levels'][cfg['level']] += 1
        stats['keys'][g.KEY_LABEL[cfg['key']]] += 1
        stats['bars'] += len(mxs)
        if cfg.get('key_changes'):
            stats['mod'] += 1
            stats['sections'][len(set(cfg['key_changes'].values()))] += 0
        for mx in mxs:
            stats['meters'][g.METER_LABEL[mx['meter']]] += 1
            if mx.get('seq'):
                stats['seq'] += 1
                if abs(mx.get('seq_shift', 0)) == 7:
                    stats['oct_seq'] += 1
            # 마디 합 = 박자×divisions (MusicXML duration 기준)
            total = 0
            i = 0
            items = mx['items']
            while i < len(items):
                it = items[i]
                if it.get('grace'):
                    i += 1
                    continue
                total += it['dur']
                i += 1
            if total != g.METER_TOTAL[mx['meter']]:
                stats['measure_bad'] += 1
            # 연음 무리: start..stop 의 시가가 모두 같은가
            i = 0
            while i < len(items):
                it = items[i]
                if it.get('tuplet') == 'start':
                    j = i
                    durs = []
                    while True:
                        durs.append(items[j]['dur'])
                        if items[j].get('tuplet') == 'stop':
                            break
                        j += 1
                    ratio = items[i].get('tup')
                    stats['tuplet_groups'] += 1
                    stats['tuplets'][f'{ratio[0]}:{ratio[1]}'] += len(durs)
                    if len(set(durs)) != 1:
                        stats['tuplet_uneven'] += 1
                    i = j + 1
                else:
                    i += 1
            stats['n32'] += sum(1 for it in items if it.get('ntype') == '32nd')
            stats['grace'] += sum(1 for it in items if it.get('grace'))
        # 음역
        for note in xml.split('<note>')[1:]:
            m = re.search(r'<step>([A-G])</step>.*?<octave>(\d)</octave>', note, re.S)
            if not m:
                continue
            alter = 0
            ma = re.search(r'<alter>(-?\d)</alter>', note)
            if ma:
                alter = int(ma.group(1))
            midi = g.midi_of(m.group(1), int(m.group(2)), alter)
            stats['notes'] += 1
            stats['midi'][midi] += 1
        midis = [k for k, v in stats['midi'].items()]
        if 57 in stats['midi']:
            low_pieces.append(cfg['no'])
        if 84 in stats['midi']:
            high_pieces.append(cfg['no'])
    out = dict(notes=stats['notes'], low=min(stats['midi']), high=max(stats['midi']),
               midi=dict(sorted(stats['midi'].items())),
               keys=dict(stats['keys']), meters=dict(stats['meters']),
               tuplets=dict(stats['tuplets']), tuplet_groups=stats['tuplet_groups'],
               tuplet_uneven=stats['tuplet_uneven'], measure_bad=stats['measure_bad'],
               n32=stats['n32'], seq=stats['seq'], oct_seq=stats['oct_seq'],
               mod=stats['mod'], grace=stats['grace'], bars=stats['bars'],
               levels=dict(stats['levels']),
               low_piece=low_pieces[0] if low_pieces else None,
               low_pieces=len(low_pieces), high_pieces=len(high_pieces))
    json.dump(out, open(os.path.join(HERE, 'audit_300.json'), 'w'), ensure_ascii=False, indent=1)
    for k, v in out.items():
        if k != 'midi':
            print(k, v)
    print('midi span', out['low'], out['high'])


if __name__ == '__main__':
    main()
