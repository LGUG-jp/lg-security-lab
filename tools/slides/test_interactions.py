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

    def test_newcomer_editions(self):
        # 同じ事例を各版で差し替える。通し番号は版固有、管理番号は全版共通。
        folder = ROOT.parents[1] / 'docs/training/newcomer'
        for edition in ('フル版', '短縮版', '要点版'):
            with self.subTest(edition=edition):
                self.load((folder / edition / 'R8_newcomer_security.html').read_text(encoding='utf-8'))
                total = self.js("document.querySelectorAll('.toc-btn').length")
                self.js('''click('#btn-edit');
                    go([...document.querySelectorAll('.slide')].indexOf(q('#n37')));
                    const title = q('#n37 .slide-title');
                    title.textContent = '身近な例の振り返り';
                    title.dispatchEvent(new Event('input', {bubbles: true}));''')
                self.assertEqual(self.js("q('#n37').dataset.title"), '37 身近な例の振り返り')
                self.assertEqual(self.js("""[...q('#n37').querySelectorAll('dd')].filter(row =>
                    row.firstElementChild.isContentEditable && row.lastElementChild.isContentEditable).length"""), 4)
                self.js('''window.selectCase = id => {
                        click('#ed-structure');
                        q('#ed-slide').value = id;
                        q('#ed-slide').dispatchEvent(new Event('change'));
                    };
                    selectCase('n37'); click('#ed-case'); click('#ed-visible');
                    q('#ed-heading').value='非配布の架空事例'; q('#ed-body').value='非配布本文';
                    q('#ed-note').value='非配布メモ'; click('#ed-apply');
                    selectCase('n36'); click('#ed-case');
                    q('#ed-heading').value='架空の電話応対'; q('#ed-body').value='所属先の手順で本人確認';
                    q('#ed-note').value='見本の問い'; click('#ed-apply')''')
                saved = self.download('ed-backup')
                self.assertIn('非配布メモ', saved)
                self.load(saved)
                self.js("click('#btn-edit')")
                public = self.download('ed-publish')
                self.js('''click('#ed-structure'); q('#ed-slide').value='n37';
                    q('#ed-slide').dispatchEvent(new Event('change')); click('#ed-visible'); click('#ed-apply')''')
                self.assertEqual(self.js("q('#n37').dataset.note"), '非配布メモ')
                self.assertEqual(self.js("document.querySelectorAll('.toc-btn').length"), total)
                for value in ('非配布', 'data-ed-source', 'data-editor-only'):
                    self.assertNotIn(value, public, value)
                self.load(public)
                self.assertEqual(self.js("document.querySelectorAll('.toc-btn').length"), total - 1)
                self.assertFalse(self.js("!!q('#n37, #btn-edit')"))
                self.assertEqual(self.js("q('#n36').dataset.note"), '見本の問い')
                self.assertIn('所属先の手順で本人確認', self.js("q('#n36').textContent"))
                self.assertEqual(self.js("q('#n36').nextElementSibling.id"), 'n38')
                # 配布版の初回投影では、宛先の比較を始めるまで受信画面を見せない。
                self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n26')))")
                self.assertEqual(self.js("shown('#n26 [data-panel]')"), 0)
                self.js("click('#n26 input[value=bcc]')")
                inbox = '#n26 .n26-window:nth-child(3)'
                self.assertIn('アドレスは見えません', self.js(f"q('{inbox}').innerText"))
                self.assertNotIn('ito@example.net', self.js(f"q('{inbox}').innerText"))
                self.js("click('#n26 input[value=cc]')")
                self.assertIn('ito@example.net', self.js(f"q('{inbox}').innerText"))
                self.js("click('#btn-mode')")
                self.assertIn('アドレスは見えません', self.js(f"q('{inbox}').innerText"))
                self.assertIn('ito@example.net', self.js(f"q('{inbox}').innerText"))
                self.assertEqual(self.js("!!q('#n20 img')"), edition == 'フル版')
                self.assertEqual(self.js("!!q('#n02')"), edition != '要点版')

    def test_newcomer_notification(self):
        path = ROOT.parents[1] / 'docs/training/newcomer/フル版/R8_newcomer_security_view.html'
        self.load(path.read_text(encoding='utf-8'))
        self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n24')))")
        position = """['.phone24', '.phone24 label:has([value=denied])', '.phone24 label:has([value=approved])',
                       '.question24'].map(s => {
            const {x, y} = q('#n24 '+s).getBoundingClientRect(); return [x, y];
        })"""
        start = self.js(position)
        self.assertEqual(self.js("shown('#n24 [data-panel]')"), 0)
        for value, report in [('pending', '承認していません'), ('denied', '拒否しました'),
                              ('approved', '承認を押しました')]:
            self.js(f"click('#n24 input[value={value}]')")
            self.assertEqual(self.js(position), start)
            self.assertIn(report, self.js("q('#n24').innerText"))
            self.assertEqual(self.js("shown('#n24 [data-panel]')"), 1)
        self.js("click('#n24 input[value=think]')")
        self.assertEqual(self.js("shown('#n24 [data-panel]')"), 0)
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
        self.assertEqual(self.js("shown('#n24 [data-panel]')"), 3)

    def test_newcomer_pdf_preview(self):
        path = ROOT.parents[1] / 'docs/training/newcomer/短縮版/R8_newcomer_security.html'
        self.load(path.read_text(encoding='utf-8'))
        self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n15'))); click('#btn-next')")
        self.js("q('#n15 input').focus()")
        self.cdp.call('Input.insertText', {'text': '架空の入力見本'})
        self.assertEqual(self.js("q('#n15 input').value"), '架空の入力見本')
        self.js("click('#n15 .n15-form button')")
        self.assertIn('見本 太郎', self.js("q('#n15 dialog:modal').innerText"))
        # 記入例の上を横に払っても、背後のスライドに移動しない。
        self.cdp.call('Emulation.setTouchEmulationEnabled', {'enabled': True})
        for action, points in [('touchStart', [{'x': 655, 'y': 382}]),
                               ('touchMove', [{'x': 480, 'y': 372}]), ('touchEnd', [])]:
            self.cdp.call('Input.dispatchTouchEvent', {'type': action, 'touchPoints': points})
        self.assertTrue(self.js("q('#n15').offsetWidth > 0 && !!q('#n15 dialog:modal')"))
        self.js("click('#n15 dialog button')")
        self.assertFalse(self.js("!!q('#n15 dialog[open]')"))
        self.assertEqual(self.js("q('#n15 input').value"), '架空の入力見本')
        self.assertEqual(self.js("shown('#n15 .n15-form :is(input,button,a)')"), 2)
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
        self.assertEqual(self.js("shown('#n15 input')"), 0)
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'screen'})
        self.js("click('#btn-edit')")
        self.assertEqual(self.js("shown('#n15 input')"), 0)
        self.js("click('#ed-preview')")
        self.assertEqual(self.js("shown('#n15 input')"), 1)
        self.js("click('#ed-preview')")
        for button in ('ed-backup', 'ed-publish'):
            self.assertNotIn('架空の入力見本', self.download(button))
    def test_newcomer_file_demo(self):
        path = ROOT.parents[1] / 'docs/training/newcomer/フル版/R8_newcomer_security_view.html'
        self.load(path.read_text(encoding='utf-8'))
        self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n29')))")
        phone, email = '000-0000-0001', 'aoki@example.org'
        for action, visible in [(None, []), ('column', [phone]), ('sheet', [email]),
                                ('received', []), ('pdf', []), ('paste', [email]),
                                ('covered', []), ('excel', [])]:
            with self.subTest(action=action):
                if action:
                    self.assertEqual(self.js(f"shown('#n29 input[value={action}]')"), 1)
                    self.js(f"click('#n29 input[value={action}]')")
                screen = self.js("q('#n29').innerText")
                self.assertEqual([item for item in (phone, email) if item in screen], visible)
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
        handout = self.js("q('#n29').innerText")
        self.assertIn(phone, handout)
        self.assertEqual(handout.count(email), 2)

    def test_newcomer_handout(self):
        self.load(build.build_deck(ROOT / 'patterns/newcomer.src.html'))
        # 1経路目で別ページに移動しても、縦表示で両方の本文を読めること。
        self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n13-services'))); go(1)")
        self.assertEqual(self.js("shown('#file-demo .file-row b')"), 0)
        self.js("click('#file-demo button')")
        self.assertIn('会場図.pdf.exe', self.js("q('#file-demo').innerText"))
        self.js("click('#file-demo button')")
        self.assertNotIn('.exe', self.js("q('#file-demo').innerText"))
        self.js("click('#btn-mode')")
        for mode in ('study', 'print'):
            with self.subTest(mode=mode):
                if mode == 'print':
                    self.js("click('#btn-mode'); go(0)")
                    self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
                self.assertEqual(self.js("shown('#file-demo .file-row b')"), 2)
                self.assertIn('.xlsm', self.js("q('#n02-list').innerText"))
                self.assertIn('kouza@example.invalid', self.js("q('#n25-2').innerText"))
                self.assertEqual(self.js("""[...document.querySelectorAll('.service-route, .hunt-pin span, .slide .model-map')]
                    .filter(e => e.getBoundingClientRect().width > 0 && getComputedStyle(e).visibility === 'visible'
                              && getComputedStyle(e).opacity === '1').length"""), 13)
                self.assertFalse(self.js("[...document.querySelectorAll('.service-route p')].some(p => p.closest('[inert]'))"))
                self.assertEqual(self.js("shown('.hunt-checks li')"), 7)

    def test_print_keeps_diagram_positions_after_projection(self):
        self.load(build.build_deck(ROOT / 'patterns/newcomer.src.html'))
        self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n06')))")
        self.cdp.call('Emulation.setEmulatedMedia', {'media': 'print'})
        self.assertTrue(self.js("""(() => {
            const [top, right, left] = [...document.querySelectorAll('#n06 [data-svg-layer]')]
                .map(g => g.getBoundingClientRect());
            return top.bottom < left.top && top.bottom < right.top && left.right < right.left;
        })()"""))

    def test_hunt_progress_and_hint(self):
        self.load(build.build_deck(ROOT / 'patterns/newcomer.src.html'))
        self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n20')))")
        self.assertTrue(self.js("q('.hunt-map img').naturalWidth > 0"))
        self.js("click('.hunt-list label'); click('#hunt-hint')")
        self.assertEqual(self.js("[...document.querySelectorAll('.hunt-pin span')].filter(e => getComputedStyle(e).opacity === '1').map(e => e.textContent)"), ['1', '2'])
        self.js("click('#hunt-all')")
        self.assertEqual(self.js("[...document.querySelectorAll('.hunt-pin span')].filter(e => getComputedStyle(e).opacity === '1').length"), 7)
        self.assertEqual(self.js("shown('.hunt-pin input:checked')"), 1)
        self.js("click('.hunt-pin input'); click('#hunt-all'); click('#hunt-hint')")
        self.assertEqual(self.js("shown('.hunt-pin input:checked')"), 0)
        self.js("click('.hunt-pin input'); click('.hunt button[type=reset]')")
        self.assertEqual(self.js("shown('.hunt :checked')"), 0)

    def test_first_report_before_model_answer(self):
        self.load(build.build_deck(ROOT / 'patterns/newcomer.src.html'))
        for motion in ('no-preference', 'reduce'):
            with self.subTest(motion=motion):
                self.cdp.call('Emulation.setEmulatedMedia', {
                    'features': [{'name': 'prefers-reduced-motion', 'value': motion}],
                })
                vr._wait_for_page_ready(self.cdp)
                self.js("go([...document.querySelectorAll('.slide')].indexOf(q('#n34')))")
                if motion == 'no-preference':
                    self.js("click('#btn-next')")
                self.assertIn('声に出して', self.js("q('.is-active').innerText"))
                self.assertNotIn('第一報の例', self.js("q('.is-active').innerText"))
                self.js("click('#btn-next')")
                if motion == 'no-preference':
                    self.assertTrue(self.js("q('.is-active .c5-turn').inert"))
                    self.js("click('#btn-next')")
                self.assertFalse(self.js("q('.is-active .c5-turn').inert"))
                self.assertIn('送信済みメール', self.js("q('.is-active .c5-turn').innerText"))
                if motion == 'no-preference':
                    self.js("click('#btn-prev')")
                    self.assertTrue(self.js("q('.is-active .c5-turn').inert"))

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
