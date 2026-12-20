"""公開済み正本（実務ガイド01〜08）からオフライン閲覧版HTMLを生成する。"""
from __future__ import annotations

import argparse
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
]
PAGE = Template((HERE / "page.html").read_text(encoding="utf-8"))
URL_RE = re.compile(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9_./?=&%+#~-]*")
DIAGRAM_SRC_RE = re.compile(r"^(?:\./)?diagrams/[a-z0-9][a-z0-9_-]*\.svg$")
URL_FUNC_RE = re.compile(r"url\s*\(\s*(['\"]?)([^)'\"]+)\1\s*\)", re.IGNORECASE)
FORBIDDEN_SVG_TAGS = {
    "script",
    "foreignobject",
    "iframe",
    "object",
    "embed",
    "audio",
    "video",
    "animate",
    "animatemotion",
    "animatetransform",
    "set",
    "handler",
    "style",
    "image",
    "feimage",
    "a",
}


def discover_sources(guide_dirs: list[Path] | None = None) -> list[Path]:
    dirs = GUIDE_DIRS if guide_dirs is None else guide_dirs
    found: list[Path] = []
    for d in dirs:
        if d.is_dir():
            found.extend(sorted(d.glob("[0-9][0-9]_*.md")))
    return sorted(found, key=lambda p: (p.name[:2], str(p)))


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1].lower()
    return tag.lower()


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
    if "<!" in raw:
        # DOCTYPE / ENTITY / CDATA / コメント由来の攻撃面を遮断
        if re.search(r"<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST)", raw, re.IGNORECASE):
            raise ValueError(f"SVGに禁止された宣言（DOCTYPE/ENTITY等）が含まれています: {svg_path.name}")

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError(f"SVGのXML構文が不正です: {svg_path.name}") from exc

    if _local_tag(root.tag) != "svg":
        raise ValueError(f"ルート要素がsvgではありません: {svg_path.name}")
    if not root.attrib.get("viewBox"):
        raise ValueError(f"SVGにviewBox属性がありません: {svg_path.name}")
    if root.attrib.get("role") != "img":
        raise ValueError(f"SVGにrole=\"img\"がありません: {svg_path.name}")

    # アクセシビリティ検査（<title> または有効な aria-labelledby / aria-label）
    all_ids: set[str] = set()
    has_title = False
    for elem in root.iter():
        tag = _local_tag(elem.tag)
        if tag in FORBIDDEN_SVG_TAGS:
            raise ValueError(f"SVGに禁止要素 <{tag}> が含まれています: {svg_path.name}")
        if tag == "title" and (elem.text or "").strip():
            has_title = True
        eid = elem.attrib.get("id")
        if eid:
            all_ids.add(eid)
        for attr_name, attr_val in elem.attrib.items():
            aname = _local_tag(attr_name)
            aval = attr_val.strip()
            if aname.startswith("on"):
                raise ValueError(f"SVGにイベント属性 {aname} が含まれています: {svg_path.name}")
            if aname == "style":
                raise ValueError(f"SVGにインラインstyle属性が含まれています（プレゼンテーション属性を使用してください）: {svg_path.name}")
            if aname in {"href", "src"}:
                if not aval.startswith("#"):
                    raise ValueError(f"SVGに外部または不正な参照 {aname}={aval!r} が含まれています: {svg_path.name}")
            if re.search(r"(?:https?:|javascript:|data:|//)", aval, re.IGNORECASE):
                raise ValueError(f"SVG属性に外部URLまたは危険スキームが含まれています: {svg_path.name}")
            for _, ref in URL_FUNC_RE.findall(aval):
                if not ref.strip().startswith("#"):
                    raise ValueError(f"SVGのurl()参照は内部#IDのみ許可されます: {svg_path.name}")

    aria_label = (root.attrib.get("aria-label") or "").strip()
    labelled_by = (root.attrib.get("aria-labelledby") or "").strip()
    valid_labelledby = bool(labelled_by) and all(ref in all_ids for ref in labelled_by.split())
    if not (has_title or valid_labelledby or aria_label):
        raise ValueError(f"SVGに<title>または有効なaria-labelledby/aria-labelがありません: {svg_path.name}")

    # XML宣言を除去してインライン埋め込み用に返す
    cleaned = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", raw, flags=re.IGNORECASE)
    return cleaned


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
            elif href.endswith(".md") and "://" not in href and not href.startswith("/"):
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
                    raise ValueError(f"リンク先のMarkdownが見つかりません: {href}")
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
            f'<div class="diagram-canvas">{svg_markup}</div>'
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

    body = renderer.renderer.render(tokens, renderer.options, {"current_source": source})
    # 単独図解ブロックの <p><figure ...>...</figure></p> を妥当なHTML5へ整形
    body = re.sub(
        r"<p>(<figure class=\"diagram-figure\">.*?</figure>)</p>",
        r"\1",
        body,
        flags=re.DOTALL,
    )
    body = body.replace("<table>", '<div class="scroll" role="region" aria-label="表" tabindex="0"><table>')
    body = body.replace("</table>", "</table></div>")
    return PAGE.substitute(
        title=escape(tokens[1].content),
        number=source.name[:2],
        source=source.name,
        toc="\n".join(toc),
        body=body,
        license=escape((root_dir / "LICENSE").read_text(encoding="utf-8").strip()),
    )


def build_all(guide_dirs: list[Path] | None = None, check: bool = False) -> int:
    sources = discover_sources(guide_dirs)
    source_set = {p.resolve() for p in sources}
    renderer = create_markdown_renderer(source_set, ROOT)
    diffs: list[Path] = []
    for source in sources:
        rendered = render_guide_html(source, source_set, ROOT, renderer).encode("utf-8")
        target = source.with_suffix(".html")
        if check:
            if not target.is_file() or target.read_bytes() != rendered:
                diffs.append(target)
        else:
            target.write_bytes(rendered)
    if check:
        if diffs:
            for d in diffs:
                print(f"DIFF: {d.relative_to(ROOT)}")
            return 1
        print(f"OK: {len(sources)} guides are up to date")
        return 0
    print(f"BUILT: {len(sources)} guides")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="実務ガイドHTML生成ツール")
    parser.add_argument("--check", action="store_true", help="差分がないか検証のみ行う")
    args = parser.parse_args(argv)
    return build_all(check=args.check)


if __name__ == "__main__":
    sys.exit(main())
