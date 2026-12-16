"""公開済み正本からオフライン閲覧版を生成する。"""
import re
from html import escape
from pathlib import Path
from string import Template

from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GUIDES = ROOT / "docs/guides/ai-vulnerability"
SOURCES = sorted(GUIDES.glob("[0-9][0-9]_*.md"))
MD = MarkdownIt("commonmark", {"html": False}).enable("table").disable("lheading")
PAGE = Template((HERE / "page.html").read_text(encoding="utf-8"))
URL = re.compile(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9_./?=&%+#~-]*")


def render_text(tokens, index, options, env):
    # 出典一覧の裸のURLも明示的な操作で開けるようにする。
    value = tokens[index].content
    if env.get("link"):
        return escape(value)
    parts = []
    start = 0
    for match in URL.finditer(value):
        parts.append(escape(value[start:match.start()]))
        url = escape(match.group())
        parts.append(f'<a href="{url}">{url}</a>')
        start = match.end()
    return "".join(parts) + escape(value[start:])


def link(tokens, index, options, env):
    token = tokens[index]
    env["link"] = token.type == "link_open"
    if env["link"]:
        href = token.attrGet("href")
        if href in {f"./{p.name}" for p in SOURCES}:
            token.attrSet("href", href[:-3] + ".html")
        elif not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[^\s\\]*", href):
            raise ValueError("未許可のリンク先があります")
    return MD.renderer.renderToken(tokens, index, options, env)


def strong(state, silent):
    # 日本語の句読点・括弧に接する **…** も強調として扱う。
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


def reject_image(*args):
    raise ValueError("画像の収録には権利・配布方法の確認が必要です")


MD.inline.ruler.before("emphasis", "ja_strong", strong)
MD.renderer.rules.update(text=render_text, link_open=link, link_close=link, image=reject_image)


def build(source):
    tokens = MD.parse(source.read_text(encoding="utf-8"))
    if tokens[0].tag != "h1" or not re.fullmatch(r"[0-9]{2}_[a-z0-9_-]+\.md", source.name):
        raise ValueError(source)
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

    body = MD.renderer.render(tokens, MD.options, {})
    body = body.replace("<table>", '<div class="scroll" role="region" aria-label="表" tabindex="0"><table>')
    body = body.replace("</table>", "</table></div>")
    page = PAGE.substitute(
        title=escape(tokens[1].content), number=source.name[:2], source=source.name,
        toc="\n".join(toc), body=body,
        license=escape((ROOT / "LICENSE").read_text(encoding="utf-8").strip()),
    )
    source.with_suffix(".html").write_bytes(page.encode("utf-8"))


if __name__ == "__main__":
    for source in SOURCES:
        build(source)
