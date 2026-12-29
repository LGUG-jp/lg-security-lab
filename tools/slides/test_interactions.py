"""共通演習と、編集版から配布版へ渡る情報のブラウザー回帰検査。"""
from __future__ import annotations

import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path

import build
import check_visual_regression as vr

ROOT = Path(__file__).resolve().parent


class InteractionTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.cdp = stack.enter_context(vr._browser_session(os.environ.get('SLIDES_TEST_SANDBOX') != '1'))
        self.cdp.call('Emulation.setDeviceMetricsOverride', {
            'width': 1366, 'height': 768, 'deviceScaleFactor': 1, 'mobile': False,
        })
        self.blocked = []
        self.js = self.cdp.eval

    def tearDown(self):
        self.assertEqual(self.blocked, [])
        self.assertFalse([e for e in self.cdp.events if e['method'] == 'Runtime.exceptionThrown'])

    def load(self, html):
        path = self.tmp / 'case.html'
        path.write_text(html, encoding='utf-8')
        vr._install_request_blocker(self.cdp, path.resolve(), self.blocked, self.blocked)
        self.cdp.call('Page.navigate', {'url': path.as_uri()})
        vr._wait_for_page_ready(self.cdp)
        self.js('''window.q = s => document.querySelector(s);
            window.click = s => q(s).click();
            window.shown = s => [...document.querySelectorAll(s)].filter(e => e.offsetWidth).length;
            window.go = n => {click('#btn-toc'); document.querySelectorAll('.toc-btn')[n].click()};''')

    def download(self, button):
        # 保存ボタンから渡された実際の Blob を、ファイル選択画面を開かず読み取る。
        return self.js(f'''new Promise(resolve => {{
            document.addEventListener('click', e => {{
                e.preventDefault();
                const reader = new FileReader();
                reader.onload = () => resolve(reader.result);
                reader.readAsText(blob);
            }}, {{once:true}});
            let blob;
            const create = URL.createObjectURL;
            URL.createObjectURL = b => {{ blob = b; return create(b); }};
            click('#{button}');
            URL.createObjectURL = create;
        }})''', await_promise=True)

    def test_case_roundtrip(self):
        src = ROOT / 'patterns/patterns.src.html'
        html = build.build_deck(src, editable=True)
        self.load(html.replace('<section class="slide layout-hero', '<!-- 下書き識別子 --><section class="slide layout-hero', 1))
        total = self.js("document.querySelectorAll('section.slide').length")
        self.js('''click('#btn-edit'); click('#ed-structure'); click('#ed-visible'); click('#ed-case');
            q('#ed-heading').value='非表示の例'; q('#ed-body').value='下書き本文';
            q('#ed-note').value='下書きノート'; click('#ed-apply'); click('#ed-structure')''')
        self.assertEqual(self.js("q('#ed-slide').value"), 'p02')
        self.js('''click('#ed-case'); q('#ed-heading').value='事例の見出し';
            q('#ed-body').value='見本町 <例> & 確認'; q('#ed-note').value='進行メモ'; click('#ed-apply')''')
        self.assertEqual(self.js("q('#notes-body').textContent"), '進行メモ')
        self.js("click('#ed-undo'); click('#ed-redo'); click('#ed-compare')")
        self.assertEqual(self.js("document.querySelectorAll('.toc-btn').length"), total)
        self.js("click('#ed-compare')")
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
        self.assertEqual(self.js("shown('section.slide')"), total - 1)
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'screen'})
        saved = self.download('ed-backup')
        self.assertIn('下書き本文', saved)
        self.load(saved)
        self.js("click('#btn-edit')")
        public = self.download('ed-publish')
        for text in ('下書き本文', '下書き識別子', '下書きノート', '非表示の例', 'data-ed-source'):
            self.assertNotIn(text, public, text)
        self.js('''click('#ed-structure'); q('#ed-slide').selectedIndex=0;
            q('#ed-slide').dispatchEvent(new Event('change')); click('#ed-visible'); click('#ed-case'); click('#ed-apply')''')
        self.assertEqual(self.js("document.querySelectorAll('.toc-btn').length"), total)
        self.assertTrue(self.js("!!q('#p01 .hero-title')"))
        self.load(public)
        self.assertEqual(self.js("q('.is-active .slide-body p').textContent"), '見本町 <例> & 確認')
        self.assertEqual(self.js("q('.is-active .slide-num').textContent"), f'01 / {total - 1}')
        self.assertEqual(self.js("q('#counter').textContent"), f'1 / {total - 1}')
        self.assertEqual(self.js("q('#notes-body').textContent"), '進行メモ')
        self.assertFalse(self.js("!!q('#btn-edit, #p01, template[data-ed-source]')"))

    def test_newcomer_handout(self):
        self.load(build.build_deck(ROOT / 'patterns/newcomer.src.html'))
        self.js('go(1)')
        self.assertEqual(self.js("shown('#n02 table')"), 0)
        self.js('go(3)')
        self.assertEqual(self.js("shown('#n12 .n-route')"), 0)
        self.js("go(6); q('#n25 select').value = 'after'; q('#n25 select').dispatchEvent(new Event('change', {bubbles:true}))")
        self.assertEqual(self.js("shown('#n25 [data-panel=after]')"), 1)
        self.assertEqual(self.js("shown('#n25 .n-signature')"), 0)
        self.js("click('#btn-mode')")
        self.assertEqual(self.js("shown('#n12 .n-route')"), 3)
        self.assertIn('kouza@example.invalid', self.js("q('#n25').innerText"))
        self.assertIn('.xlsm', self.js("q('#n02').innerText"))
        self.assertEqual(self.js("shown('#n13 [data-panel]')"), 4)
        self.assertEqual(self.js("shown('#n20 [data-answer]')"), 7)
        self.js("click('#btn-mode'); go(0)")
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
        self.assertEqual(self.js("shown('#n12 .n-route')"), 3)
        self.assertEqual(self.js("shown('#n25 .n-signature')"), 1)
        self.assertEqual(self.js("shown('#n02 table tr')"), 10)
        self.assertEqual(self.js("shown('#n13 [data-panel]')"), 4)
        self.assertEqual(self.js("shown('#n20 [data-answer]')"), 7)

    def test_first_report_before_model_answer(self):
        self.cdp.call('Emulation.setEmulatedMedia', {
            'features': [{'name': 'prefers-reduced-motion', 'value': 'no-preference'}],
        })
        self.load(build.build_deck(ROOT / 'patterns/newcomer.src.html'))
        self.js('go(7)')
        self.assertTrue(self.js("q('#n34 .n-alert').closest('[inert]') !== null"))
        self.js("click('#btn-next'); click('#btn-next')")
        self.assertTrue(self.js("q('#n34').classList.contains('is-active')"))
        self.assertTrue(self.js("q('#n34 .n-alert').closest('[inert]') === null"))
        self.assertIn('声に出して', self.js("q('.is-active').innerText"))
        self.assertNotIn('第一報の例', self.js("q('.is-active').innerText"))
        self.js("click('#btn-next')")
        self.assertTrue(self.js("q('#n35 blockquote').inert"))
        self.js("click('#btn-next')")
        self.assertFalse(self.js("q('#n35 blockquote').inert"))
        self.assertIn('第一報の例', self.js("q('.is-active blockquote').innerText"))
        self.js("click('#btn-prev')")
        self.assertTrue(self.js("q('#n35 blockquote').inert"))
        self.cdp.call('Emulation.setEmulatedMedia', {
            'features': [{'name': 'prefers-reduced-motion', 'value': 'reduce'}],
        })
        vr._wait_for_page_ready(self.cdp)
        self.js('go(7)')
        self.assertIn('声に出して', self.js("q('.is-active').innerText"))
        self.assertNotIn('第一報の例', self.js("q('.is-active').innerText"))
        self.js("click('#btn-next')")
        self.assertFalse(self.js("q('#n35 blockquote').inert"))

    def test_missing_choice_keeps_panels_readable_and_later_exercises_active(self):
        html = build.build_deck(ROOT / 'patterns/patterns.src.html')
        start = html.index('<select data-choice>')
        end = html.index('</select>', start) + len('</select>')
        self.load(html[:start] + html[end:])
        self.js('go(8)')
        self.assertEqual(self.js("shown('[data-panel]')"), 2)
        self.js("go(9); click('[data-action=all]')")
        self.assertEqual(self.js("shown('[data-answer]')"), 3)
        self.js("click('[data-action=reset]')")
        self.assertEqual(self.js("shown('[data-answer]')"), 0)

    def test_exercise_modes(self):
        html = build.build_deck(ROOT / 'patterns/patterns.src.html', editable=True)
        self.load(html)
        all_content = self.js("document.querySelectorAll('[data-answer], [data-panel]').length")
        self.js("go(8); q('[data-choice]').focus()")
        self.cdp.call('Input.dispatchKeyEvent', {'type': 'keyDown', 'key': 'ArrowRight', 'windowsVirtualKeyCode': 39})
        self.assertTrue(self.js("q('#p09').classList.contains('is-active')"))
        self.js("q('[data-choice]').selectedIndex=1; q('[data-choice]').dispatchEvent(new Event('change'))")
        self.assertEqual(self.js("shown('[data-panel=remote]')"), 1)
        self.js('go(8)')
        self.cdp.call('Input.dispatchKeyEvent', {'type': 'keyDown', 'key': 'ArrowRight', 'windowsVirtualKeyCode': 39})
        self.assertTrue(self.js("q('#p10').classList.contains('is-active')"))
        self.js("click('[data-action=hint]')")
        self.assertEqual(self.js("shown('[data-hint]')"), 1)
        self.js("click('.exercise-map button')")
        self.assertEqual(self.js("shown('[data-answer]')"), 1)
        self.js("click('[data-action=all]')")
        self.assertEqual(self.js("shown('[data-answer]')"), 3)
        self.js("click('[data-action=reset]')")
        self.assertEqual(self.js("shown('[data-answer]')"), 0)
        self.js("click('#btn-mode')")
        self.assertEqual(self.js("shown('[data-answer], [data-panel]')"), all_content)
        self.js("go(9)")
        self.assertEqual(self.js("document.activeElement.id"), 'p10')
        self.js("click('#btn-mode'); click('[data-action=all]'); click('#btn-edit')")
        self.load(self.download('ed-publish'))
        self.js('go(9)')
        self.assertEqual(self.js("shown('[data-answer]')"), 0)
        self.assertEqual(self.js("q('[data-choice]').selectedIndex"), 0)
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
        self.assertEqual(self.js("shown('[data-answer], [data-panel]')"), all_content)
