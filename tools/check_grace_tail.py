# -*- coding: utf-8 -*-
"""장식음 끝음 검증 — 장식음 무리의 마지막 음이 바로 뒤 본음(주음)과 같은 음인지 센다.

같은 음이면 같은 음을 두 번 치는 꼴이라 꾸밈으로 들리지 않는다.
`GRACE_PATTERNS` 의 오프셋이 본음 기준이므로 마지막 오프셋 `0` 이 곧 이 경우다.
MusicXML 을 곡마다 다시 읽어 step·octave·alter 가 모두 같은지 직접 비교한다.

usage: python3 tools/check_grace_tail.py [곡번호 ...]
종료 코드: 위반이 하나라도 있으면 1
"""
import sys, os
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_scores as g
from pieces import PIECES


def pitch_key(p):
    return (p.find('step').text,
            int(p.find('octave').text),
            int(p.find('alter').text) if p.find('alter') is not None else 0)


def scan(cfg):
    xml, _b, _mxs = g.build_piece(cfg, breaks_at=g.line_breaks(cfg))
    root = ET.fromstring(xml)
    groups = bad = 0
    for meas in root.iter('measure'):
        pending = []
        for note in meas.findall('note'):
            if note.find('rest') is not None:
                pending = []
                continue
            key = pitch_key(note.find('pitch'))
            if note.find('grace') is not None:
                pending.append(key)
            else:
                if pending:
                    groups += 1
                    if pending[-1] == key:
                        bad += 1
                pending = []
    return groups, bad


def main(only=None):
    tot_g = tot_b = 0
    for cfg in PIECES:
        if only and cfg['no'] not in only:
            continue
        groups, bad = scan(cfg)
        tot_g += groups
        tot_b += bad
        if bad:
            print(f"#{cfg['no']}: 장식음 {groups}무리 중 끝음=본음 {bad}")
    print(f"장식음 무리 {tot_g} · 끝음=본음 {tot_b}건")
    return 1 if tot_b else 0


if __name__ == '__main__':
    sys.exit(main([int(x) for x in sys.argv[1:]] or None))
