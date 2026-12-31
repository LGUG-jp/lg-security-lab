"""共通SVGから、原稿用コードを収めた単体HTMLを生成する。"""
import argparse
import re
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
GROUPS = {
    'scenes': '場面', 'diagrams': '図解', 'people': '人物', 'devices': '機器',
    'documents': '書類・メール', 'security': '安全管理', 'buildings': '組織・サービス',
}
NS = '{http://www.w3.org/2000/svg}'
ATTRS = set('xmlns viewBox role stroke stroke-width stroke-linejoin stroke-linecap '
            'fill d transform x y width height rx cx cy r'.split())


def read_svg(path):
    raw = path.read_text(encoding='utf-8').strip()
    if not re.fullmatch('[a-z-]+', path.stem) or '<!' in raw or '<?' in raw:
        raise ValueError(path)
    root = ET.fromstring(raw)
    for element in root.iter():
        if element.tag not in {NS + t for t in ('svg', 'title', 'g', 'path', 'circle', 'rect')}:
            raise ValueError(path)
        if set(element.attrib) - ATTRS:
            raise ValueError(path)
        for key in ('fill', 'stroke'):
            if not re.fullmatch('none|#[0-9a-fA-F]{6}', element.get(key, 'none')):
                raise ValueError(path)
    title = root.findtext(NS + 'title')
    if root.tag != NS + 'svg' or root.get('role') != 'img' or not title or not root.get('viewBox'):
        raise ValueError(path)
    return escape(title), raw


def render():
    nav, sections = [], []
    total = 0
    for group, name in GROUPS.items():
        cards = []
        for path in sorted((ROOT / group).glob('*.svg')):
            title, svg = read_svg(path)
            total += 1
            cards.append(f'''<article>
<div class="art">{svg}</div>
<h3>{title}</h3><code>{group}/{path.name}</code>
<details><summary>原稿用 SVG</summary>
<textarea aria-label="{title}のコード" readonly>{escape(svg)}</textarea></details>
</article>''')
        if not cards:
            raise ValueError(group)
        nav.append(f'<a href="#{group}">{name} <small>{len(cards)}</small></a>')
        width = 'wide' if group in ('scenes', 'diagrams') else 'square'
        sections.append(f'<section id="{group}"><h2>{name}</h2><div class="{width}">'
                        + '\n'.join(cards) + '</div></section>')
    if total != len(list(ROOT.rglob('*.svg'))):
        raise ValueError('未登録の素材があります')
    template = (ROOT / 'catalog.tmpl').read_text(encoding='utf-8')
    return (template.replace('@count', str(total)).replace('@nav', '\n'.join(nav))
            .replace('@license', escape((ROOT.parents[2] / 'LICENSE').read_text(encoding='utf-8')))
            .replace('@sections', '\n'.join(sections)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    target = ROOT / 'catalog.html'
    if parser.parse_args().check:
        if target.read_text(encoding='utf-8') != render():
            raise SystemExit('catalog.html を再生成してください')
    else:
        target.write_text(render(), encoding='utf-8', newline='\n')
