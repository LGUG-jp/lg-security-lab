"""標準構成の出力、原稿との対応、印刷と閲覧の検査。"""
import base64
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from html import unescape

import fitz
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
EXPECTED = {'フル版': (38, 54), '短縮版': (28, 40), '要点版': (18, 28)}


def read(path):
    return path.read_text(encoding='utf-8')


def check_notice(value):
    compact = ''.join(value.split())
    for token in ('v0.1', 'レビュー版', '2026-12-28', 'Copyright(c)2026LGUG-jpandcontributors',
                  'CCBY4.0', 'https://creativecommons.org/licenses/by/4.0/',
                  '初版企画・制作：@yu-k5', '変更の有無', '第三者', '配布元', 'github.com/LGUG-jp/lg-security-lab'):
        assert token in compact, token


def check(browser, label, count, total):
    folder = ROOT/'build'/label
    source = json.loads(read(ROOT/'course.json'))
    notes = json.loads(read(ROOT/'notes.json'))
    ids = source['profiles'][label]['include']
    assert len(ids) == count
    guide = read(folder/'README_JA.txt')
    author = '初版企画・制作：@yu-k5'
    assert guide.count(author) == guide.count('教材作成者による講義では') == 1
    assert guide.index('第8章の事例を選ぶ') < guide.index('■ 講師による研修')
    section = guide.split('■ 講師による研修')[1].split('\n\n')[1].splitlines()
    assert section[0] == '■ ライセンス・クレジット'
    assert section[1].startswith('配布元：') and section[2] == author
    csv = folder/'CSV講師補足.md'
    assert csv.exists() == ('03' in ids)
    office = re.findall(r'data:image/png;base64,([A-Za-z0-9+/=]+)', read(ROOT/'slides/19・20・21.html'))
    assert len(office) == 1
    assert b'caBX' in base64.b64decode(office[0], validate=True)
    path = next(folder.glob('自治*.pdf'))
    raw = path.read_bytes()
    pdf = fitz.open(path)
    assert len(pdf) == total
    for file in folder.glob('*.pdf'):
        result = subprocess.run(['pdftotext', str(file), '-'], capture_output=True, check=True)
        assert not result.stderr, result.stderr[:400]
    compact = lambda value: ''.join(value.split())
    if label == 'フル版':
        assert 'DejaVu' in pdf[-1].get_text()
        font = read(ROOT/'licenses/DejaVu.txt').replace('\n .\n','\n\n')
        for chunk in font.split('Arev Fonts Copyright'):
            assert compact(chunk) in compact(pdf[-1].get_text())
    tail = -2 if label == 'フル版' else -1
    for file in [folder/'README_JA.txt', folder/'講師用ノート.md', *folder.glob('CSV*.md')]:
        check_notice(read(file))
        assert label in read(file)
    for file in folder.glob('*.pdf'):
        with fitz.open(file) as doc:
            last = compact(doc[-1 if file.name.startswith('印刷') else tail].get_text())
            check_notice(last)
            assert label in last and '2026-12-28' in last
            if file.name.startswith('印刷'):
                assert len(doc) == (6 if label == 'フル版' else 3)
                assert '001068239.pdf' in last and 'nyusatsus20241204.pdf#page=91' in last
            else:
                assert '生成AI' in last and '図表22' in last and '微妙な影響' in last
    assert 'レビュー版' in pdf[tail].get_text()
    assert '業務外' in pdf[tail-1].get_text()
    assert '個人情報保護委員会' in pdf[tail-1].get_text()
    expected = re.findall(r'\]\((https://[^)]+)\)', read(ROOT/'SOURCES.md'))
    assert set(expected) == {link['uri'] for pg in pdf for link in pg.get_links()}
    must = ('001068239.pdf#page=159','001068239.pdf#page=161','nyusatsus20241204.pdf#page=91',
            '93903601_01.pdf#page=47','R8_security_common_view.html')
    assert all(any(url.endswith(end) for url in expected) for end in must)
    assert '確認時v1.2' in compact(''.join(pg.get_text() for pg in pdf))
    for path in sorted(folder.glob('*.html')):
        html = read(path)
        check_notice(html)
        assert '実装部分の権利表示' in html
        assert read(ROOT/'licenses/共通基盤_MIT_LICENSE.txt').strip() in unescape(html)
        data = json.loads(html.split('id="courseData"')[1].split('>',1)[1].split('</script>',1)[0])
        assert html.count(office[0]) == 1
        assert '省略' in html and '講師ノート' in html
        assert data['editable'] == ('_view' not in path.name)
        assert base64.b64decode(data['pdf']['data'].split(',')[1]) == raw
        items = data['items']
        assert len(items) == count + 10
        assert [i['num'] for i in items if i['num'].isdigit()] == ids
        links = re.findall('href="(https://[^"]+)"', unescape(data['files'][-1]['html']))
        assert links == expected
        assert bool(data.get('fontSheet')) == (label == 'フル版')
        assert read(ROOT/'licenses/DejaVu.txt').strip() in unescape(html)
        for source_file in data['files']:
            source_html = unescape(source_file['html'])
            assert set(re.findall('href="(https://[^"]+)"', source_html)) <= set(expected)
            assert '{{url:' not in source_html and '{{name:' not in source_html
            if 'R8_security_common_view.html' in source_html:
                assert '確認時v1.2' in source_html and '目次 → 16' in source_html
            if 'data:image/png;base64,' in source_html:
                assert '生成AIによる架空の場面' in source_html
        for i in items:
            n = i['num']
            original = notes[n].get(label, notes[n]['共通'])
            assert i['notes'].startswith(original.split('{{')[0])
            assert '{{' not in i['notes']
            assert set(re.findall(r'\]\((https://[^)]+)\)',i['notes'])) <= set(expected)
            if n == '13':
                assert all(end in i['notes'] for end in must[:2]) and '図表39' in i['notes']
            if n == '29':
                assert '確認時v1.2' in i['notes'] and '目次 → 16' in i['notes']
            if n == '03':
                assert read(csv).startswith('# 本編03　CSV講師補足\n\n' + i['notes'] + '\n')
            assert 'print' not in i
        for extra in data['supplements'] + ([data['fontSheet']] if 'fontSheet' in data else []):
            assert extra['print'].startswith('data:image/png;base64,')
        errors = []
        page = browser.new_page(offline=True, viewport={'width':1366, 'height':768})
        page.on('pageerror', lambda err: errors.append(str(err)))
        page.goto(path.as_uri())
        page.locator('#loading').wait_for(state='hidden')
        page.keyboard.press('ArrowRight')
        page.wait_for_function('Course.current===1', timeout=5000)
        page.set_viewport_size({'width':390, 'height':844})
        page.keyboard.press('ArrowLeft')
        page.wait_for_function('Course.current===0', timeout=5000)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('#printArea article').count() == total
        page.evaluate("document.getElementById('rightsBtn').click()")
        assert page.locator('#rightsDialog').evaluate('e=>e.scrollWidth<=e.clientWidth')
        page.keyboard.press('Escape')
        for button in ('notesSave','sourceBtn'):
            with page.expect_download() as downloaded:
                page.evaluate('id=>document.getElementById(id).click()',button)
            saved = read(downloaded.value.path())
            check_notice(saved)
            assert label in saved and '標準構成です' in saved
            if button == 'sourceBtn':
                assert read(ROOT/'licenses/共通基盤_MIT_LICENSE.txt').strip() in unescape(saved)
                assert 'standalone-rights' in saved and 'Bitstream Vera' in saved
            else:
                assert '確認時v1.2' in saved
        for width in (390, 320):
            page.set_viewport_size({'width':width, 'height':844})
            page.evaluate('Course.go(Course.d.items.length-1)')
            page.locator('#loading').wait_for(state='hidden')
            frame = page.locator('#stage iframe:not([hidden])').element_handle().content_frame()
            frame.evaluate('document.fonts.ready')
            assert frame.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.close()
        assert not errors, errors
        print(label, path.name, total, 'OK', flush=True)


if __name__ == '__main__':
    with sync_playwright() as w:
        browser = w.chromium.launch(executable_path=os.getenv('CHROMIUM') or shutil.which('chromium'))
        for label, values in EXPECTED.items():
            check(browser, label, *values)
        browser.close()
