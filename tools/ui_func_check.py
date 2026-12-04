#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""해금 라운지 기능 검수 — 라이브에서 연주·배속·A–B·호흡·완료/복습·진도 저장을 직접 눌러 본다.

usage: python3 tools/ui_func_check.py https://winningiron.github.io/haegeum-lounge/
"""
import sys, os, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://winningiron.github.io/haegeum-lounge/'
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'ui_func')
os.makedirs(OUT, exist_ok=True)


def run():
    rep = {}
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        page = br.new_page(viewport={'width': 390, 'height': 844})
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        bad = []
        page.on('response', lambda r: bad.append(f'{r.status} {r.url}') if r.status >= 400 else None)
        page.goto(URL, wait_until='networkidle', timeout=60000)

        # 실전·모의고사 마지막 단계 곡 열기
        page.click('.vtab[data-view="practice"]')
        page.wait_for_timeout(300)
        page.click('#pTypeChips .mp-chip[data-type="final"]')
        page.wait_for_timeout(300)
        rep['final_cards'] = page.locator('#practiceGrid .card').count()
        page.click('#practiceGrid .card .thumb')
        page.wait_for_selector('#modal.is-open')
        page.wait_for_timeout(700)
        rep['code'] = page.inner_text('#mNo')
        rep['pdf'] = page.get_attribute('#mPdf', 'href')
        rep['pos'] = page.inner_text('#mPos')
        # 연주
        page.click('#pPlay')
        page.wait_for_timeout(1800)
        rep['playing'] = page.evaluate("() => document.querySelector('#pPlay').classList.contains('is-playing')")
        rep['time'] = page.inner_text('#pTime')
        # 배속
        page.click('#pSpeed [data-speed="0.5"]')
        page.wait_for_timeout(400)
        rep['speed_active'] = page.evaluate(
            "() => document.querySelector('#pSpeed [data-speed=\"0.5\"]').classList.contains('is-active')")
        # A–B (난구간)
        hard = page.locator('#hardChips .m-chip, #hardChips button')
        rep['hard_chips'] = hard.count()
        if hard.count():
            hard.first.click()
            page.wait_for_timeout(300)
            rep['ab_on'] = page.evaluate("() => document.querySelector('#pAB').getAttribute('aria-pressed')")
        # 호흡 표시
        page.click('#pBreath')
        page.wait_for_timeout(300)
        rep['breath_on'] = page.evaluate("() => document.querySelector('#pBreath').getAttribute('aria-pressed')")
        # 마디 표시 끄기/켜기
        page.click('#pCursorBtn')
        page.wait_for_timeout(200)
        rep['cursor_off'] = page.evaluate("() => document.querySelector('#pCursorBtn').getAttribute('aria-pressed')")
        page.click('#pCursorBtn')
        page.click('#pPlay')  # 정지
        page.wait_for_timeout(300)
        # 완료·복습
        page.click('#mMarks [data-mark="done"]')
        page.wait_for_timeout(200)
        page.click('#mMarks [data-mark="star"]')
        page.wait_for_timeout(200)
        rep['prog_key'] = page.evaluate("() => !!localStorage.getItem('hg_prog_v2')")
        rep['prog'] = page.evaluate("() => { try { const v = JSON.parse(localStorage.getItem('hg_prog_v2')); return {done: Object.keys(v.done||{}).length, star: Object.keys(v.star||{}).length}; } catch (e) { return null; } }")
        page.screenshot(path=os.path.join(OUT, 'modal-final.png'))
        page.click('#mClose')
        page.wait_for_timeout(300)
        rep['progbar'] = page.inner_text('#progPractice')
        # 복습 필터
        page.click('#pReviewChips .mp-chip')
        page.wait_for_timeout(300)
        rep['review_cards'] = page.locator('#practiceGrid .card').count()
        # 초견연습에서도 완료 표시가 보이는지
        page.click('.vtab[data-view="scores"]')
        page.wait_for_timeout(400)
        page.click('#tabs .tab[data-level="고급"]')
        page.wait_for_timeout(400)
        rep['advanced_cards'] = page.locator('#grid .card').count()
        page.screenshot(path=os.path.join(OUT, 'scores-advanced.png'))
        rep['console_errors'] = errs[:6]
        rep['http_errors'] = bad[:6]
        br.close()
    json.dump(rep, open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    run()
