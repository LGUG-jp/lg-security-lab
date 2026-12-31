"""収録する項目だけを組み立て、共通スライド基盤で閲覧版と編集版を生成する。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html import escape, unescape
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
SLIDES = HERE.parent
OUT = SLIDES.parents[1] / 'docs/training/newcomer/2026'
PATTERN = SLIDES / 'patterns/newcomer.src.html'
STEM = 'R8_newcomer_security'
sys.path.insert(0, str(SLIDES))
import build


def read(name: str) -> str:
    return (HERE / name).read_text(encoding='utf-8')


def pages(text: str) -> list[str]:
    # 分冊に入れるのは、先頭の固有 CSS を除けば section.slide の列だけ。
    result = []
    end = 0
    for match in re.finditer(r'<section\b.*?</section>', text, re.S):
        if text[end:match.start()].strip():
            raise ValueError(f'スライド外の要素: {text[end:match.start()].strip()[:90]}')
        result.append(match[0])
        end = match.end()
    if not result or text[end:].strip():
        raise ValueError('スライド以外の要素または閉じ忘れがあります')
    return result


def attribute(page: str, name: str) -> str:
    match = re.search(fr'\s{name}="([^"]*)"', page[:page.index('>')])
    if not match:
        raise ValueError(f'{name} がありません: {page[:90]}')
    return unescape(match[1])


def with_note(page: str, note: str) -> str:
    short = attribute(page, 'data-note')
    text = '\n\n'.join(filter(None, [short.strip(), note.strip()]))
    return re.sub(r'data-note="[^"]*"', lambda _: f'data-note="{escape(text)}"', page, count=1)


def assemble(course, notes, edition, profile, pattern):
    meta, rights, css, body = pattern
    symbols, _, first = body.partition('<section')
    sample = {attribute(p, 'id'): p for p in pages('<section' + first)}
    include = profile['include']
    if ('34' in include) != ('35' in include):
        raise ValueError('誤送信の問いと第一報の例は必ず一緒に収録します')
    if '13' not in include:
        # 12でも使う端末などの小図だけを残し、未収録モデルの構成図は含めない。
        symbols = symbols[:symbols.index('<g id="net-monitor"')] + '</defs>\n</svg>'

    version = course['version']
    label = f'{edition} {version}'
    title = course['title']
    meta = dict(meta, title=f'{title}｜{label}', pill=label,
                material_version=version, reference_date=course['reference_date'])
    minutes = profile['minutes']
    styles = [css]
    deck = []
    contents = []
    keys = ['表紙', '目的', *include, '出典']
    for key in keys:
        if key in course['patterns']:
            group = [sample[ident] for ident in course['patterns'][key]]
        else:
            name = {'表紙': 'cover', '目的': 'intro', '出典': 'refs'}.get(key, key)
            part = read(f'slides/{name}.html').strip()
            if key in ('表紙', '目的'):
                part = Template(part).substitute(edition=edition, subtitle=profile['subtitle'],
                                                 version=version, minutes=minutes)
            if part.startswith('<style>'):
                style, _, part = part.partition('</style>')
                styles.append(style.removeprefix('<style>').strip())
            group = pages(part)
        if key.isdecimal():
            heading = attribute(group[0], 'data-title').partition('｜')[2]
            contents.append(f'{key}：{len(deck) + 1}ページ　{heading}')
        variants = notes[key]
        note = variants.get(edition, variants['共通'])
        for i in range(len(group) if key == '出典' else 1):
            group[i] = with_note(group[i], note)
        # 共通エディターは「数字＋空白」を見出し編集後にも残す。
        deck.extend(re.sub(r'data-title="(\d+)(?:-解説)?｜', r'data-title="\1 ', p, count=1)
                    for p in group)

    if len({attribute(p, 'id') for p in deck}) != len(deck):
        raise ValueError(f'{edition}: ページIDが重複しています')
    total = len(deck)
    for i, page in enumerate(deck, 1):
        deck[i - 1], count = re.subn(r'<span class="slide-num">[^<]*</span>',
                                   f'<span class="slide-num">{i} / {total}</span>', page)
        if count != 1:
            raise ValueError(f'{edition}: {i}ページの通し番号欄が不正です')

    # 版に収録した比較図の値だけを使う。ラジオボタンの選択は保存用 HTML に書き戻さない。
    panels = sorted({value for page in deck for value in re.findall(r'data-panel="([a-z-]+)"', page)})
    panel_rules = '\n    '.join(
        f'.js-ready[data-view="present"] .n-demo:not(:has(.n-switch input[value="{value}"]:checked)) '
        f'[data-panel="{value}"] {{ display:none; }}' for value in panels)
    styles.append(Template(read('demos.css')).substitute(panel_rules=panel_rules))
    rights = (f'<p>{title}　{label}（改訂日：{course["date"]}）。配布元：LGUG-jp / LG-Security-Lab。'
              '初版企画・制作：@yu-k5（<a href="https://github.com/LGUG-jp/lg-security-lab/pull/146">原案 v0.1</a>）。'
              'LG-Security-Lab が共通基盤に移行し、図解・構成・講師ノートを改訂。巻末と SOURCES.md に出典を掲載。</p>\n'
              '<p>事例は業務・人数・会話などを組み替えた架空の例です。個別の出典は団体の特定を避けるため非掲載。'
              '19は分類の加工例、20は生成AIによる架空の執務室（原画の変更なし）。巻末は3版共通です。</p>\n'
              '<p>32の相談場面：LGUG-jp and contributors「研修イラスト集 v1.0」scenes/consult.svg（CC BY 4.0）。図の説明を省き、装飾用に変更しました。</p>\n'
              + rights[rights.index('<p>Copyright'):].replace('本文・図解・画像', '本文・講師ノート・図解・画像'))
    source = '\n'.join([
        '<script type="application/json" id="deck-meta">', json.dumps(meta, ensure_ascii=False), '</script>',
        '<template id="deck-sources">', rights, '</template>',
        '<style id="deck-style">', *styles, '</style>', symbols, *deck,
    ])
    guide = Template(read('guide.txt')).substitute(
        title=title, edition=edition, version=version, subtitle=profile['subtitle'],
        directory=profile['directory'], minutes=minutes, units=len(include), pages=total, contents='\n'.join(contents))
    return source, guide


def outputs():
    course = json.loads(read('course.json'))
    notes = json.loads(read('notes.json'))
    pattern = build.parse_manuscript(PATTERN)
    with TemporaryDirectory() as tmp:
        for edition, profile in course['profiles'].items():
            root = OUT / profile['directory']
            manuscript, guide = assemble(course, notes, edition, profile, pattern)
            source = Path(tmp) / f'{root.name}.src.html'
            source.write_text(manuscript, encoding='utf-8', newline='\n')
            for editable, suffix in [(False, '_view'), (True, '')]:
                deck = build.build_deck(source, editable=editable)
                # 一時ファイルでなく、再生成に使う正本とコマンドをヘッダーに示す。
                deck = re.sub(r'  Source: .*', '  Source: tools/slides/newcomer/course.json', deck, count=1)
                deck = re.sub(r'  Build: .*', '  Build: python3 tools/slides/newcomer/generate.py', deck, count=1)
                yield root / f'{STEM}{suffix}.html', deck
            yield root / 'README_JA.txt', guide
            for name in ('SOURCES.md', 'CHANGELOG.md'):
                yield root / name, read(name)
            for path in sorted((HERE / 'licenses').glob('*.txt')):
                yield root / 'licenses' / path.name, path.read_text(encoding='utf-8')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='書き込まず、全版の生成結果と配布ファイルを照合')
    args = parser.parse_args()
    errors = []
    expected = set()
    for path, content in outputs():
        expected.add(path)
        if args.check:
            if not path.is_file() or path.read_text(encoding='utf-8') != content:
                errors.append(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8', newline='\n')
    if args.check:
        errors.extend(p for p in OUT.rglob('*') if p.is_file() and p not in expected)
    for path in errors:
        print('不一致:', path.relative_to(OUT))
    if errors:
        return 1
    print('照合完了' if args.check else '生成完了', len(expected), 'ファイル')
    return 0


if __name__ == '__main__':
    sys.exit(main())
