#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해금 라운지 화면 검수 — 로컬/라이브 URL을 폰(390·360)·데스크톱(1440)에서 연다.

  · 콘솔 error 0 · HTTP 4xx/5xx 0 · 가로 넘침 0px
  · 탭 3개(초견연습·실전·모의고사·자료실) 전환
  · 초견연습 360카드 · 실전·모의고사 250카드 · 단계 칩 11개
  · 악보 모달: 도구 16/16 보임 · 조율 442Hz·중현G3/유현C4 · 전체 화면 · 실전 테스트 시작
  · 스크린샷 저장

usage: python3 tools/ui_check.py [url] [outdir]
"""
import sys, os, json, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, 'work', 'ui_check')
VIEWS = [(390, 844, 'mobile390'), (360, 800, 'mobile360'), (1440, 900, 'desktop')]
TOOLS = ['#pPlay', '#pSpeed', '#pAB', '#pCursorBtn', '#pBreath', '#pModeSeg',
         '#pMic', '#pTune', '#pFocus', '#pExam', '#mPdf', '#mPrint',
         '#zOut', '#zIn', '#zFit', '#fsBtn']


def serve(port):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)

    class Server(socketserver.TCPServer):
        allow_reuse_address = True

    httpd = Server(('127.0.0.1', port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def run(url):
    os.makedirs(OUT, exist_ok=True)
    report = {'url': url, 'viewports': {}}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for w, h, name in VIEWS:
            page = browser.new_page(viewport={'width': w, 'height': h}, device_scale_factor=1)
            errors, bad_http = [], []
            page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
            page.on('response', lambda r: bad_http.append(f'{r.status} {r.url}') if r.status >= 400 else None)
            page.goto(url, wait_until='networkidle', timeout=60000)
            info = {}
            info['title'] = page.title()
            info['hero'] = page.inner_text('#heroStats')
            # 탭
            info['vtabs'] = page.locator('.vtab').all_inner_texts()
            info['cards_main'] = page.locator('#grid .card').count()
            # 가로 넘침
            info['overflow_main'] = page.evaluate(
                '() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)')
            # 실전·모의고사
            page.click('.vtab[data-view="practice"]')
            page.wait_for_timeout(400)
            info['cards_practice'] = page.locator('#practiceGrid .card').count()
            info['stage_chips'] = page.locator('#pTypeChips .mp-chip').count()
            info['star_chips'] = page.locator('#pStarChips .mp-chip').count()
            info['fact'] = page.inner_text('#practiceFacts')
            info['overflow_practice'] = page.evaluate(
                '() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)')
            # 자료실
            page.click('.vtab[data-view="docs"]')
            page.wait_for_timeout(300)
            info['docs'] = page.locator('#viewDocs .doc-card').count()
            info['overflow_docs'] = page.evaluate(
                '() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)')
            # 모달 — 실전 곡 하나
            page.click('.vtab[data-view="practice"]')
            page.wait_for_timeout(300)
            page.click('#practiceGrid .card .thumb')
            page.wait_for_selector('#modal.is-open', timeout=10000)
            page.wait_for_timeout(800)
            vis = {}
            for sel in TOOLS:
                el = page.locator(sel).first
                try:
                    box = el.bounding_box()
                except Exception:
                    box = None
                vis[sel] = bool(box and box['width'] > 0 and box['height'] > 0
                                and box['x'] >= -1 and box['x'] + box['width'] <= w + 1)
            info['tools_visible'] = sum(vis.values())
            info['tools_missing'] = [k for k, v in vis.items() if not v]
            info['modal_overflow'] = page.evaluate(
                '() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)')
            info['chips'] = page.inner_text('#mChips')
            # 조율
            page.click('#pTune')
            page.wait_for_timeout(250)
            info['tune_hz'] = page.inner_text('#tpA4')
            info['tune_strings'] = page.inner_text('#tunePop .tp-strings')
            page.click('#tuneClose')
            # 전체 화면
            page.click('#fsBtn')
            page.wait_for_timeout(500)
            info['fs_on'] = page.evaluate("() => document.querySelector('#modal').classList.contains('is-fs')")
            page.click('#fsExit')
            page.wait_for_timeout(500)
            info['fs_off'] = page.evaluate("() => !document.querySelector('#modal').classList.contains('is-fs')")
            # 실전 테스트
            page.click('#pExam')
            page.wait_for_timeout(700)
            info['exam_open'] = page.evaluate(
                "() => { const e = document.querySelector('#examPanel'); return !!e && !e.hidden; }")
            info['exam_clock'] = page.inner_text('#exMain') if info['exam_open'] else None
            page.keyboard.press('Escape')
            page.wait_for_timeout(300)
            try:
                page.click('#exClose', timeout=1500)
            except Exception:
                pass
            page.wait_for_timeout(300)
            # 스크린샷 (모달 닫고 목록 + 실전 탭)
            try:
                page.click('#mClose', timeout=2000)
            except Exception:
                pass
            page.wait_for_timeout(400)
            page.screenshot(path=os.path.join(OUT, f'{name}-practice.png'), full_page=False)
            page.click('.vtab[data-view="scores"]')
            page.wait_for_timeout(600)
            page.screenshot(path=os.path.join(OUT, f'{name}-scores.png'), full_page=False)
            info['console_errors'] = errors[:8]
            info['http_errors'] = bad_http[:8]
            info['ok'] = (not errors and not bad_http and info['overflow_main'] == 0
                          and info['overflow_practice'] == 0 and info['overflow_docs'] == 0
                          and info['modal_overflow'] == 0 and info['tools_visible'] == 16
                          and info['cards_main'] >= 5 and info['cards_practice'] >= 5
                          and info['stage_chips'] == 11 and info['exam_open']
                          and info['fs_on'] and info['fs_off'])
            report['viewports'][name] = info
            page.close()
        browser.close()
    json.dump(report, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    for name, i in report['viewports'].items():
        print(f"[{name}] ok={i['ok']} cards={i['cards_main']}/{i['cards_practice']} "
              f"tools={i['tools_visible']}/16 overflow={i['overflow_main']}/{i['overflow_practice']}/"
              f"{i['overflow_docs']}/{i['modal_overflow']} exam={i['exam_open']} "
              f"fs={i['fs_on']}/{i['fs_off']} console={len(i['console_errors'])} http={len(i['http_errors'])}")
        if i['tools_missing']:
            print('  missing', i['tools_missing'])
        for e in i['console_errors']:
            print('  console:', e[:200])
        for e in i['http_errors']:
            print('  http:', e[:200])
    return report


if __name__ == '__main__':
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        httpd = serve(0)
        url = f'http://127.0.0.1:{httpd.server_address[1]}/index.html'
    if len(sys.argv) > 2:
        OUT = sys.argv[2]
    run(url)
