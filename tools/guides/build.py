"""公開済み正本（実務ガイド・研究レポート・独立技術検証）からオフライン閲覧版HTMLを生成する。"""
from __future__ import annotations

import argparse
import base64
import re
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path
from string import Template

from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO_BLOB_BASE = "https://github.com/LGUG-jp/lg-security-lab/blob/main"
GUIDE_DIRS = [
    ROOT / "docs/guides/ai-vulnerability",
    ROOT / "docs/guides/architecture",
    ROOT / "docs/guides/governance",
    ROOT / "docs/research/global-threats/2026",
    ROOT / "docs/research/closed-network/2026",
    ROOT / "docs/research/policy-gap/2026",
    ROOT / "docs/research/ai-driven-dev/2026",
    ROOT / "docs/research/technical-validation",
]
PAGE = Template((HERE / "page.html").read_text(encoding="utf-8"))
URL_RE = re.compile(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9_./?=&%+#~-]*")
DIAGRAM_SRC_RE = re.compile(r"^(?:\./)?diagrams/[a-z0-9][a-z0-9_-]*\.svg$")
URL_FUNC_RE = re.compile(r"^url\(#([A-Za-z][A-Za-z0-9_-]*)\)$")
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
VIEWBOX_RE = re.compile(r"^-?\d+(?:\.\d+)?(?:\s+-?\d+(?:\.\d+)?){3}$")
TRANSFORM_RE = re.compile(
    r"^(?:\s*(?:translate|rotate|scale)\(\s*-?\d+(?:\.\d+)?(?:\s*[,\s]\s*-?\d+(?:\.\d+)?){0,2}\s*\))+\s*$"
)

SVG_NS = "http://www.w3.org/2000/svg"
COMMON_SVG_ATTRS = frozenset(
    {
        "id",
        "role",
        "aria-label",
        "aria-labelledby",
        "fill",
        "fill-opacity",
        "stroke",
        "stroke-width",
        "stroke-dasharray",
        "stroke-linecap",
        "stroke-linejoin",
        "stroke-opacity",
        "opacity",
        "transform",
    }
)
ALLOWED_SVG_ELEMENTS: dict[str, frozenset[str]] = {
    "svg": COMMON_SVG_ATTRS | {"viewBox", "width", "height", "preserveAspectRatio"},
    "title": frozenset({"id"}),
    "desc": frozenset({"id"}),
    "defs": frozenset({"id"}),
    "g": COMMON_SVG_ATTRS,
    "rect": COMMON_SVG_ATTRS | {"x", "y", "width", "height", "rx", "ry"},
    "circle": COMMON_SVG_ATTRS | {"cx", "cy", "r"},
    "ellipse": COMMON_SVG_ATTRS | {"cx", "cy", "rx", "ry"},
    "line": COMMON_SVG_ATTRS | {"x1", "y1", "x2", "y2", "marker-start", "marker-mid", "marker-end"},
    "polyline": COMMON_SVG_ATTRS | {"points", "marker-start", "marker-mid", "marker-end"},
    "polygon": COMMON_SVG_ATTRS | {"points", "marker-start", "marker-mid", "marker-end"},
    "path": COMMON_SVG_ATTRS | {"d", "marker-start", "marker-mid", "marker-end"},
    "text": COMMON_SVG_ATTRS
    | {
        "x",
        "y",
        "dx",
        "dy",
        "text-anchor",
        "dominant-baseline",
        "font-family",
        "font-size",
        "font-weight",
        "letter-spacing",
    },
    "tspan": COMMON_SVG_ATTRS
    | {
        "x",
        "y",
        "dx",
        "dy",
        "text-anchor",
        "dominant-baseline",
        "font-family",
        "font-size",
        "font-weight",
        "letter-spacing",
    },
    "marker": frozenset(
        {"id", "viewBox", "refX", "refY", "markerWidth", "markerHeight", "orient", "markerUnits"}
    ),
}
URL_REF_ATTRS = frozenset({"marker-start", "marker-mid", "marker-end"})
TEXT_CONTAINER_TAGS = frozenset({"title", "desc", "text", "tspan"})


def discover_sources(guide_dirs: list[Path] | None = None) -> list[Path]:
    dirs = GUIDE_DIRS if guide_dirs is None else guide_dirs
    found: list[Path] = []
    for d in dirs:
        if d.is_dir():
            found.extend(sorted(d.glob("[0-9][0-9]_*.md")))
    return sorted(found, key=lambda p: (p.name[:2], str(p)))


def _split_ns_tag(tag: str) -> tuple[str | None, str]:
    if tag.startswith("{") and "}" in tag:
        ns, local = tag[1:].split("}", 1)
        return ns, local
    return None, tag


def _serialize_svg_element(elem: ET.Element, is_root: bool = False) -> str:
    _, local = _split_ns_tag(elem.tag)
    attrs: list[str] = []
    if is_root:
        attrs.append(f'xmlns="{SVG_NS}"')
    for k, v in elem.attrib.items():
        attrs.append(f'{k}="{escape(v.strip(), quote=True)}"')
    open_tag = f"<{local}" + (" " + " ".join(attrs) if attrs else "")
    children = list(elem)
    text = elem.text or ""
    if not children and not text.strip():
        return f"{open_tag}/>"
    parts = [f"{open_tag}>"]
    if text:
        parts.append(escape(text))
    for child in children:
        parts.append(_serialize_svg_element(child, is_root=False))
        if child.tail:
            parts.append(escape(child.tail))
    parts.append(f"</{local}>")
    return "".join(parts)


def load_and_validate_svg(svg_path: Path, allowed_diagrams_dir: Path) -> str:
    resolved_dir = allowed_diagrams_dir.resolve()
    resolved_svg = svg_path.resolve()
    try:
        resolved_svg.relative_to(resolved_dir)
    except ValueError as exc:
        raise ValueError(f"許可されていないSVGパスです: {svg_path}") from exc
    if not resolved_svg.is_file():
        raise ValueError(f"SVGファイルが見つかりません: {svg_path}")

    raw = resolved_svg.read_text(encoding="utf-8").strip()
    # XML宣言・DOCTYPE・ENTITY・CDATA・XMLコメント・処理命令を拒否（パーサー差異を遮断）
    if "<!" in raw or "<?" in raw:
        raise ValueError(
            f"SVGに禁止された宣言・コメント・処理命令（<! / <?）が含まれています: {svg_path.name}"
        )

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError(f"SVGのXML構文が不正です: {svg_path.name}") from exc

    root_ns, root_local = _split_ns_tag(root.tag)
    if root_ns != SVG_NS or root_local != "svg":
        raise ValueError(
            f"ルート要素はSVG名前空間の <svg> である必要があります: {svg_path.name}"
        )
    view_box = (root.attrib.get("viewBox") or "").strip()
    if not VIEWBOX_RE.fullmatch(view_box):
        raise ValueError(f"SVGに有効なviewBox属性がありません: {svg_path.name}")
    if root.attrib.get("role") != "img":
        raise ValueError(f'SVGにrole="img"がありません: {svg_path.name}')

    all_ids: set[str] = set()
    referenced_ids: list[str] = []
    has_title = False

    for elem in root.iter():
        ns, local = _split_ns_tag(elem.tag)
        if ns != SVG_NS:
            raise ValueError(
                f"SVG名前空間以外の要素は禁止されています（<{local}>, ns={ns!r}）: {svg_path.name}"
            )
        allowed_attrs = ALLOWED_SVG_ELEMENTS.get(local)
        if allowed_attrs is None:
            raise ValueError(f"SVGに許可されていない要素 <{local}> が含まれています: {svg_path.name}")

        if local == "title" and (elem.text or "").strip():
            has_title = True
        if local not in TEXT_CONTAINER_TAGS and (elem.text or "").strip():
            raise ValueError(f"テキストを持たない要素 <{local}> に本文があります: {svg_path.name}")

        for attr_name, attr_val in elem.attrib.items():
            attr_ns, attr_local = _split_ns_tag(attr_name)
            if attr_ns is not None:
                raise ValueError(
                    f"名前空間付き属性 {attr_name} は禁止されています: {svg_path.name}"
                )
            if attr_local not in allowed_attrs:
                raise ValueError(
                    f"要素 <{local}> で許可されていない属性 {attr_local} が含まれています: {svg_path.name}"
                )
            aval = attr_val.strip()
            if re.search(r"(?:https?:|javascript:|data:|//)", aval, re.IGNORECASE):
                raise ValueError(f"SVG属性に外部URLまたは危険スキームが含まれています: {svg_path.name}")
            if attr_local == "id":
                if not ID_RE.fullmatch(aval):
                    raise ValueError(f"SVGのid属性が不正です: {aval!r} ({svg_path.name})")
                if aval in all_ids:
                    raise ValueError(f"SVG内でidが重複しています: {aval!r} ({svg_path.name})")
                all_ids.add(aval)
            elif attr_local == "transform":
                if not TRANSFORM_RE.fullmatch(aval):
                    raise ValueError(f"SVGのtransform属性が許可形式外です: {aval!r} ({svg_path.name})")
            elif attr_local in URL_REF_ATTRS:
                m = URL_FUNC_RE.fullmatch(aval)
                if not m:
                    raise ValueError(
                        f"SVGの {attr_local} は url(#内部ID) のみ許可されます: {aval!r} ({svg_path.name})"
                    )
                referenced_ids.append(m.group(1))
            elif "url(" in aval.lower():
                m = URL_FUNC_RE.fullmatch(aval)
                if not m:
                    raise ValueError(
                        f"SVGのurl()参照は内部#IDのみ許可されます: {aval!r} ({svg_path.name})"
                    )
                referenced_ids.append(m.group(1))

    for ref_id in referenced_ids:
        if ref_id not in all_ids:
            raise ValueError(
                f"SVG内の参照先ID #{ref_id} が存在しません: {svg_path.name}"
            )

    aria_label = (root.attrib.get("aria-label") or "").strip()
    labelled_by = (root.attrib.get("aria-labelledby") or "").strip()
    if labelled_by:
        missing = [ref for ref in labelled_by.split() if ref not in all_ids]
        if missing:
            raise ValueError(
                f"SVGのaria-labelledby参照先IDが存在しません: {missing} ({svg_path.name})"
            )
    if not (has_title or bool(labelled_by) or aria_label):
        raise ValueError(
            f"SVGに<title>または有効なaria-labelledby/aria-labelがありません: {svg_path.name}"
        )

    # 検証済みElementTreeから正規化・再シリアライズして埋め込む
    return _serialize_svg_element(root, is_root=True)


def create_markdown_renderer(source_set: set[Path], root_dir: Path) -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False}).enable("table").disable("lheading")

    def render_text(tokens, index, options, env):
        value = tokens[index].content
        if env.get("link"):
            return escape(value)
        parts = []
        start = 0
        for match in URL_RE.finditer(value):
            parts.append(escape(value[start:match.start()]))
            url = escape(match.group())
            parts.append(f'<a href="{url}">{url}</a>')
            start = match.end()
        return "".join(parts) + escape(value[start:])

    def link(tokens, index, options, env):
        token = tokens[index]
        env["link"] = token.type == "link_open"
        if env["link"]:
            href = token.attrGet("href") or ""
            current_source: Path = env["current_source"]
            if href.startswith("https://"):
                if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[^\s\\]*", href):
                    raise ValueError(f"未許可のリンク先があります: {href}")
            elif href.startswith("#"):
                if not re.fullmatch(r"#[A-Za-z0-9_-]+", href):
                    raise ValueError(f"未許可のアンカーリンクがあります: {href}")
            elif Path(href).suffix in {".md", ".json", ".py", ".csv"} and "://" not in href and not href.startswith("/"):
                resolved = (current_source.parent / href).resolve()
                try:
                    rel_to_root = resolved.relative_to(root_dir.resolve())
                except ValueError as exc:
                    raise ValueError(f"リポジトリ外へのリンクは禁止されています: {href}") from exc
                if resolved in source_set:
                    token.attrSet("href", href[:-3] + ".html")
                elif resolved.is_file():
                    token.attrSet("href", f"{REPO_BLOB_BASE}/{rel_to_root.as_posix()}")
                else:
                    raise ValueError(f"リンク先のファイルが見つかりません: {href}")
            else:
                raise ValueError(f"未許可のリンク先があります: {href}")
        return md.renderer.renderToken(tokens, index, options, env)

    def render_image(tokens, index, options, env):
        token = tokens[index]
        src = (token.attrGet("src") or "").strip()
        alt = "".join(t.content for t in (token.children or [])).strip()
        if not DIAGRAM_SRC_RE.fullmatch(src):
            raise ValueError(
                f"未許可の画像参照です（同ディレクトリ配下の diagrams/*.svg のみ許可）: {src}"
            )
        if not alt:
            raise ValueError(f"図解の代替テキスト（キャプション）が空です: {src}")
        current_source: Path = env["current_source"]
        svg_path = current_source.parent / src
        svg_markup = load_and_validate_svg(svg_path, current_source.parent / "diagrams")
        return (
            f'<figure class="diagram-figure">'
            f'<div class="diagram-canvas" tabindex="0" role="region" aria-label="図解の拡大・横スクロール表示">{svg_markup}</div>'
            f'<figcaption>{escape(alt)}</figcaption>'
            f'</figure>'
        )

    def strong(state, silent):
        if silent or not state.src.startswith("**", state.pos):
            return False
        end = state.src.find("**", state.pos + 2, state.posMax)
        if end <= state.pos + 2:
            return False
        state.push("strong_open", "strong", 1)
        limit = state.posMax
        state.pos += 2
        state.posMax = end
        state.md.inline.tokenize(state)
        state.posMax = limit
        state.pos = end + 2
        state.push("strong_close", "strong", -1)
        return True

    md.inline.ruler.before("emphasis", "ja_strong", strong)
    md.renderer.rules.update(
        text=render_text,
        link_open=link,
        link_close=link,
        image=render_image,
    )
    return md


LEAD_SUMMARY_CARDS = (
    ("01", "何が分かったか", "finding"),
    ("02", "自治体にどう関係するか", "impact"),
    ("03", "明日から何をすればよいか", "action"),
)
DELIVERABLE_LABELS = frozenset({"作成できる成果物", "本ガイドと付属様式で作成できる成果物"})


def _split_top_level_blocks(tokens: list) -> list[list]:
    blocks: list[list] = []
    cur: list = []
    depth = 0
    for tok in tokens:
        cur.append(tok)
        depth += tok.nesting
        if depth == 0:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    return blocks


def _extract_labeled_paragraph(block: list, expected_labels: set[str] | frozenset[str]):
    """先頭が **ラベル** で始まる単独段落から (ラベル, 本文インライントークン列) を抽出する。"""
    if len(block) != 3 or block[0].type != "paragraph_open" or block[1].type != "inline":
        return None
    children = list(block[1].children or [])
    if len(children) < 3 or children[0].type != "strong_open":
        return None
    close_idx = None
    for idx in range(1, len(children)):
        if children[idx].type == "strong_close":
            close_idx = idx
            break
    if close_idx is None:
        return None
    label = "".join(t.content for t in children[1:close_idx]).strip()
    if label not in expected_labels:
        return None
    rest = children[close_idx + 1 :]
    if rest and rest[0].type == "text":
        trimmed = rest[0].content.lstrip(" \t\u3000：:")
        if trimmed:
            from copy import copy
            first = copy(rest[0])
            first.content = trimmed
            rest = [first, *rest[1:]]
        else:
            rest = rest[1:]
    return label, rest


def _extract_kicker_paragraph(block: list):
    """段落全体が単一の **...** で囲まれた見出し行（キッカー）のインライントークン列を返す。"""
    if len(block) != 3 or block[0].type != "paragraph_open" or block[1].type != "inline":
        return None
    children = list(block[1].children or [])
    if len(children) < 3 or children[0].type != "strong_open" or children[-1].type != "strong_close":
        return None
    depth = 0
    for idx, tok in enumerate(children):
        depth += tok.nesting
        if depth == 0 and idx != len(children) - 1:
            return None
    inner = children[1:-1]
    text = "".join(t.content for t in inner).strip()
    if not text or len(text) > 100 or text in DELIVERABLE_LABELS:
        return None
    return inner


def _render_inline_tokens(renderer: MarkdownIt, inline_tokens: list, env: dict) -> str:
    return renderer.renderer.renderInline(inline_tokens, renderer.options, env)


def _render_blocks(renderer: MarkdownIt, blocks: list[list], env: dict) -> str:
    flat = [tok for blk in blocks for tok in blk]
    return renderer.renderer.render(flat, renderer.options, env)


def _render_lead_summary_section(
    renderer: MarkdownIt,
    env: dict,
    kicker_tokens: list | None,
    card_contents: list[list],
    deliverable_html: str | None,
) -> str:
    parts = [
        '<section class="lead-summary">',
        '<div class="lead-summary-header">',
        '<h2 id="lead-summary" class="lead-summary-title">この記事の要点</h2>',
    ]
    if kicker_tokens:
        kicker_html = _render_inline_tokens(renderer, kicker_tokens, env)
        parts.append(f'<p class="lead-summary-kicker">{kicker_html}</p>')
    parts.append("</div>")
    parts.append('<div class="summary-grid">')
    for (step_num, label, mod), content_tokens in zip(LEAD_SUMMARY_CARDS, card_contents):
        body_html = _render_inline_tokens(renderer, content_tokens, env)
        parts.append(
            f'<article class="summary-card summary-card--{mod}">'
            f'<h3 class="summary-card-title">'
            f'<span class="summary-step" aria-hidden="true">{step_num}</span>'
            f"<span>{escape(label)}</span>"
            f"</h3>"
            f'<p class="summary-card-body">{body_html}</p>'
            f"</article>"
        )
    parts.append("</div>")
    if deliverable_html:
        parts.append(
            '<div class="summary-deliverable">'
            '<h3 class="summary-deliverable-title">作成できる成果物</h3>'
            f"{deliverable_html}"
            "</div>"
        )
    parts.append("</section>\n")
    return "".join(parts)


def render_guide_html(
    source: Path,
    source_set: set[Path],
    root_dir: Path = ROOT,
    md: MarkdownIt | None = None,
) -> str:
    renderer = md or create_markdown_renderer(source_set, root_dir)
    tokens = renderer.parse(source.read_text(encoding="utf-8"))
    if not tokens or tokens[0].tag != "h1" or not re.fullmatch(r"[0-9]{2}_[a-z0-9_-]+\.md", source.name):
        raise ValueError(f"不正な正本ファイルです: {source}")
    toc = []
    chapter = False
    for i, token in enumerate(tokens):
        if token.type == "th_open" and tokens[i + 1].content == "No.":
            token.attrSet("class", "number")
        if token.type != "heading_open" or i == 0:
            continue
        # 資料名のみをh1とし、最初の章より前の導入は元の階層を維持。
        chapter |= token.tag == "h1"
        level = int(token.tag[1]) + chapter
        token.tag = tokens[i + 2].tag = f"h{level}"
        anchor = f"section-{len(toc) + 1}"
        token.attrSet("id", anchor)
        label = escape("".join(t.content for t in tokens[i + 1].children))
        toc.append(f'<li class="level-{level}"><a href="#{anchor}">{label}</a></li>')

    env = {"current_source": source}
    blocks = _split_top_level_blocks(tokens)
    first_heading_idx = len(blocks)
    for idx in range(1, len(blocks)):
        if blocks[idx][0].type == "heading_open":
            first_heading_idx = idx
            break

    intro_blocks = blocks[1:first_heading_idx]
    summary_start = None
    card_contents: list[list] = []
    for idx in range(len(intro_blocks) - 2):
        c1 = _extract_labeled_paragraph(intro_blocks[idx], {LEAD_SUMMARY_CARDS[0][1]})
        c2 = _extract_labeled_paragraph(intro_blocks[idx + 1], {LEAD_SUMMARY_CARDS[1][1]})
        c3 = _extract_labeled_paragraph(intro_blocks[idx + 2], {LEAD_SUMMARY_CARDS[2][1]})
        if c1 and c2 and c3:
            summary_start = idx
            card_contents = [c1[1], c2[1], c3[1]]
            break

    if summary_start is not None:
        kicker_tokens = None
        meta_end = summary_start
        if summary_start > 0:
            maybe_kicker = _extract_kicker_paragraph(intro_blocks[summary_start - 1])
            if maybe_kicker is not None:
                kicker_tokens = maybe_kicker
                meta_end = summary_start - 1

        summary_end = summary_start + 3
        deliverable_html = None
        if summary_end < len(intro_blocks):
            deliv = _extract_labeled_paragraph(intro_blocks[summary_end], DELIVERABLE_LABELS)
            if deliv is not None:
                if deliv[1]:
                    deliverable_html = f"<p>{_render_inline_tokens(renderer, deliv[1], env)}</p>"
                    summary_end += 1
                elif (
                    summary_end + 1 < len(intro_blocks)
                    and intro_blocks[summary_end + 1][0].type == "bullet_list_open"
                ):
                    deliverable_html = _render_blocks(renderer, [intro_blocks[summary_end + 1]], env)
                    summary_end += 2

        html_parts = [_render_blocks(renderer, [blocks[0]], env)]
        meta_blocks = intro_blocks[:meta_end]
        if meta_blocks:
            html_parts.append(f'<div class="doc-meta">\n{_render_blocks(renderer, meta_blocks, env)}</div>\n')
        html_parts.append(
            _render_lead_summary_section(renderer, env, kicker_tokens, card_contents, deliverable_html)
        )
        toc.insert(0, '<li class="level-2"><a href="#lead-summary">この記事の要点</a></li>')
        remaining_blocks = intro_blocks[summary_end:] + blocks[first_heading_idx:]
        if remaining_blocks:
            html_parts.append(_render_blocks(renderer, remaining_blocks, env))
        body = "".join(html_parts)
    else:
        body = renderer.renderer.render(tokens, renderer.options, env)

    # 単独図解ブロックの <p><figure ...>...</figure></p> を妥当なHTML5へ整形
    body = re.sub(
        r"<p>(<figure class=\"diagram-figure\">.*?</figure>)</p>",
        r"\1",
        body,
        flags=re.DOTALL,
    )
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    license_text = (root_dir / "LICENSE").read_text(encoding="utf-8").strip()
    favicon_path = root_dir / "docs/favicon.svg"
    if not favicon_path.is_file():
        favicon_path = ROOT / "docs/favicon.svg"
    favicon_b64 = base64.b64encode(
        favicon_path.read_text(encoding="utf-8").encode("utf-8")
    ).decode("ascii")
    return PAGE.substitute(
        favicon=favicon_b64,
        title=escape("".join(t.content for t in tokens[1].children)),
        number=source.name[:2],
        source=source.name,
        toc="\n".join(toc),
        body=body,
        license=escape(license_text),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="実務ガイドHTMLの生成および再現性チェック")
    parser.add_argument(
        "--check",
        action="store_true",
        help="既存のHTMLと生成結果が一致するかを検証する（書き込みなし）",
    )
    args = parser.parse_args(argv)

    sources = discover_sources()
    if not sources:
        raise ValueError("対象のMarkdownファイルが見つかりません")
    source_set = {s.resolve() for s in sources}
    md = create_markdown_renderer(source_set, ROOT)

    diffs: list[Path] = []
    for source in sources:
        rendered = render_guide_html(source, source_set, ROOT, md)
        out_path = source.with_suffix(".html")
        if args.check:
            if not out_path.is_file() or out_path.read_text(encoding="utf-8") != rendered:
                diffs.append(out_path)
        else:
            out_path.write_text(rendered, encoding="utf-8")

    if args.check:
        if diffs:
            for d in diffs:
                print(f"DIFF: {d.relative_to(ROOT)}", file=sys.stderr)
            return 1
        print(f"OK: {len(sources)} guides are up to date")
        return 0

    print(f"BUILT: {len(sources)} guides")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
