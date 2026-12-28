#!/usr/bin/env python3
"""LG-Security-Lab 共通スライド基盤 単体HTMLビルダー（Python標準ライブラリのみ）

通常のHTML原稿（*.src.html）を正本とし、共通CSS（tokens/themes/base/layouts/
components/responsive/print）と viewer.js を埋め込んだオフライン単体HTMLを
決定的に生成する。公開済み版の一括再生成は行わず、常に明示指定した対象のみを処理する。

使い方:
  python3 tools/slides/build.py tools/slides/starter/deck.src.html -o tools/slides/starter/starter_view.html
  python3 tools/slides/build.py --check tools/slides/starter/deck.src.html -o tools/slides/starter/starter_view.html
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from string import Template

FOUNDATION_VERSION = "1.3.0"

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STYLES_DIR = HERE / "styles"
SCRIPTS_DIR = HERE / "scripts"
TEMPLATE_PATH = HERE / "templates" / "deck.html.tmpl"

CSS_ORDER = (
    "tokens.css",
    "themes.css",
    "base.css",
    "layouts.css",
    "components.css",
    "responsive.css",
    "print.css",
)

ALLOWED_THEMES = {
    "ai-vuln": "テーマ：AI診断（ネイビー×ティール）",
    "general": "テーマ：一般職員（ネイビー×ブルー）",
    "management": "テーマ：管理職（バーガンディ）",
    "onboarding": "テーマ：新人職員（試作：スレート×グリーン）",
}

REQUIRED_META_KEYS = (
    "title",
    "theme",
    "material_version",
    "reference_date",
    "license_content",
    "license_code",
)

EXTERNAL_URL_RE = re.compile(r"(?:https?:|//)", re.IGNORECASE)
CSS_EXT_URL_RE = re.compile(r"url\(\s*['\"]?(?!data:|#)[^\)'\"]+", re.IGNORECASE)
CSS_IMPORT_RE = re.compile(r"@import\b", re.IGNORECASE)
JS_URL_RE = re.compile(r"^\s*javascript:", re.IGNORECASE)
INLINE_EVENT_RE = re.compile(r"^on[a-z]+$", re.IGNORECASE)


class ManuscriptValidator(HTMLParser):
    """原稿HTMLの安全性・アクセシビリティ・構造を検証する。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.errors: list[str] = []
        self.slide_count = 0
        self._in_svg_stack: list[dict[str, bool]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        for k, v in attrs:
            kl = k.lower()
            if INLINE_EVENT_RE.match(kl):
                self.errors.append(f"インラインイベント属性は禁止されています: <{t} {kl}=...>")
            if kl in ("href", "src", "xlink:href", "action", "formaction") and v:
                if JS_URL_RE.match(v):
                    self.errors.append(f"javascript: URL は禁止されています: <{t} {kl}>")
                if kl == "src" and EXTERNAL_URL_RE.match(v.strip()):
                    self.errors.append(f"外部アセット読み込みは禁止されています: <{t} src=\"{v}\">")
                if t == "link" and kl == "href" and EXTERNAL_URL_RE.match(v.strip()):
                    self.errors.append(f"外部 <link> は禁止されています: {v}")
            if kl == "style" and v and (CSS_EXT_URL_RE.search(v) or CSS_IMPORT_RE.search(v)):
                self.errors.append(f"style属性内の外部URL/@importは禁止されています: <{t}>")

        if t == "script":
            is_meta = attr_map.get("id") == "deck-meta" and attr_map.get("type", "").lower() == "application/json"
            if not is_meta:
                self.errors.append("原稿内に実行可能な <script> を記述できません（#deck-meta JSON のみ許可）")

        if t == "section":
            classes = attr_map.get("class", "").split()
            if "slide" in classes:
                self.slide_count += 1

        if t == "svg":
            aria_hidden = attr_map.get("aria-hidden", "").lower() == "true"
            has_role_img = attr_map.get("role", "").lower() == "img"
            self._in_svg_stack.append(
                {
                    "aria_hidden": aria_hidden,
                    "has_role_img": has_role_img,
                    "has_title": False,
                }
            )
        elif t == "title" and self._in_svg_stack:
            self._in_svg_stack[-1]["has_title"] = True

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "svg" and self._in_svg_stack:
            info = self._in_svg_stack.pop()
            if not info["aria_hidden"] and not (info["has_role_img"] and info["has_title"]):
                self.errors.append(
                    "装飾以外の <svg> には role=\"img\" と <title> の両方が必須です（装飾は aria-hidden=\"true\"）"
                )


def extract_block(html: str, tag: str, elem_id: str) -> tuple[str | None, str]:
    """指定 id の要素の中身を取り出し、元のHTMLから除去して返す。"""
    pattern = re.compile(
        rf"<{tag}\b[^>]*\bid=[\"']{re.escape(elem_id)}[\"'][^>]*>(.*?)</{tag}>",
        re.IGNORECASE | re.DOTALL,
    )
    m = pattern.search(html)
    if not m:
        return None, html
    inner = m.group(1).strip()
    rest = html[: m.start()] + html[m.end() :]
    return inner, rest


def parse_manuscript(source_path: Path) -> tuple[dict, str, str, str]:
    """原稿HTMLからメタデータ・出典HTML・スライド本体HTMLを抽出・検証する。"""
    raw = source_path.read_text(encoding="utf-8")

    validator = ManuscriptValidator()
    validator.feed(raw)
    validator.close()
    if validator.errors:
        joined = "\n  - ".join(validator.errors)
        raise ValueError(f"原稿の検証に失敗しました ({source_path}):\n  - {joined}")
    if validator.slide_count == 0:
        raise ValueError(f"スライド（<section class=\"slide ...\">）が見つかりません: {source_path}")

    meta_raw, rest = extract_block(raw, "script", "deck-meta")
    if meta_raw is None:
        raise ValueError(f"<script type=\"application/json\" id=\"deck-meta\"> が見つかりません: {source_path}")

    try:
        meta = json.loads(meta_raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"#deck-meta のJSON構文が不正です ({source_path}): {exc}") from exc

    if not isinstance(meta, dict):
        raise ValueError("#deck-meta はJSONオブジェクトである必要があります")

    missing = [k for k in REQUIRED_META_KEYS if not str(meta.get(k, "")).strip()]
    if missing:
        raise ValueError(f"#deck-meta に必須項目が不足しています: {', '.join(missing)}")

    theme = str(meta["theme"]).strip()
    if theme not in ALLOWED_THEMES:
        raise ValueError(f"未対応のテーマです: {theme}（許可: {', '.join(sorted(ALLOWED_THEMES))}）")

    sources_raw, rest = extract_block(rest, "template", "deck-sources")
    sources_html = sources_raw if sources_raw is not None else ""

    deck_style_raw, rest = extract_block(rest, "style", "deck-style")
    deck_css = deck_style_raw if deck_style_raw is not None else ""
    if deck_css and (CSS_EXT_URL_RE.search(deck_css) or CSS_IMPORT_RE.search(deck_css)):
        raise ValueError("#deck-style 内に外部URL参照または @import が含まれています")

    body_match = re.search(r"<body\b[^>]*>(.*)</body>", rest, re.IGNORECASE | re.DOTALL)
    slides_html = (body_match.group(1) if body_match else rest).strip()

    if CSS_EXT_URL_RE.search(slides_html) or CSS_IMPORT_RE.search(slides_html):
        raise ValueError("原稿内に外部URL参照または @import が含まれています")

    return meta, sources_html, deck_css, slides_html


def load_inline_css() -> str:
    parts: list[str] = []
    for name in CSS_ORDER:
        css_path = STYLES_DIR / name
        content = css_path.read_text(encoding="utf-8").strip()
        if CSS_EXT_URL_RE.search(content) or CSS_IMPORT_RE.search(content):
            raise ValueError(f"共通CSSに外部参照が含まれています: {css_path}")
        parts.append(content)
    return "\n\n".join(parts)


def load_inline_js() -> str:
    js_path = SCRIPTS_DIR / "viewer.js"
    return js_path.read_text(encoding="utf-8").strip()

EDITOR_BTN_HTML = '\n        <button type="button" id="btn-edit" class="tb-btn" aria-pressed="false" data-editor-only>編集</button>'

EDITOR_CREDIT_HTML = '\n      <p data-change></p>'

EDITOR_UI_HTML = """  <aside class="ed-bar" id="editor-bar" hidden aria-label="スライド編集ツールバー" data-editor-only>
    <div class="ed-group">
      <button type="button" class="ed-btn" id="ed-undo" disabled>元に戻す</button>
      <button type="button" class="ed-btn" id="ed-redo" disabled>やり直す</button>
      <button type="button" class="ed-btn" id="ed-less" disabled>文字−</button>
      <button type="button" class="ed-btn" id="ed-size" disabled title="クリックで標準サイズに戻す">文字</button>
      <button type="button" class="ed-btn" id="ed-more" disabled>文字＋</button>
      <button type="button" class="ed-btn" id="ed-compare">変更前</button>
      <button type="button" class="ed-btn" id="ed-preview">プレビュー</button>
    </div>
    <div class="ed-status">
      <span id="ed-mode"></span>
      <span id="ed-dirty" class="ed-dirty"></span>
      <span id="ed-flash" class="ed-flash" aria-live="polite"></span>
      <span id="ed-dest"></span>
    </div>
    <div class="ed-group">
      <button type="button" class="ed-btn" id="ed-overwrite">上書き保存</button>
      <button type="button" class="ed-btn" id="ed-save-as">別名で保存</button>
      <button type="button" class="ed-btn" id="ed-backup">コピーを取得</button>
      <button type="button" class="ed-btn is-primary" id="ed-publish">配布用を出力</button>
      <button type="button" class="ed-btn" id="ed-help">使い方</button>
      <button type="button" class="ed-btn" id="ed-leave">終了</button>
    </div>
  </aside>

  <dialog class="deck-dialog" id="ed-help-dialog" aria-labelledby="ed-help-heading" data-editor-only>
    <div class="dialog-head">
      <h2 id="ed-help-heading">編集モードの使い方</h2>
      <button type="button" class="tb-btn" data-close-dialog>閉じる</button>
    </div>
    <div class="dialog-body">
      <p><strong>1. 文字の編集:</strong> ツールバーの「編集」を押すと、点線枠の文章をクリックして自自治体向けに書き換えられます（Esc で確定、Ctrl+Z / Ctrl+Y でやり直し）。</p>
      <p>「構成」で事例の差し替えや表示ページの選択ができます。編集版には非表示のページと差し替え前の内容が残ります。配布には「配布用を出力」を使い、表示ページのノートや出典も確認してください。</p>
      <p><strong>2. 保存（再編集用）:</strong> 「上書き保存」「別名で保存」（対応ブラウザ）または「コピーを取得」で、次回も編集できるHTMLを保存します。</p>
      <p><strong>3. 配布用を出力:</strong> 受講者へ配布する閲覧専用HTML（編集バーなし・実演や段階表示を初期状態へリセット済み）を書き出します。</p>
      <p><strong>4. 出典・ライセンス:</strong> 本文を改変して保存・出力すると、「出典・権利」に改変の旨が自動記録されます。</p>
    </div>
  </dialog>

"""


def load_editor_css() -> str:
    css_path = STYLES_DIR / "editor.css"
    content = css_path.read_text(encoding="utf-8").strip()
    if CSS_EXT_URL_RE.search(content) or CSS_IMPORT_RE.search(content):
        raise ValueError(f"編集用CSSに外部参照が含まれています: {css_path}")
    return content


def load_editor_js() -> str:
    js_path = SCRIPTS_DIR / "editor.js"
    return js_path.read_text(encoding="utf-8").strip()



def render_theme_selector(active_theme: str, allow_switch: bool) -> str:
    if not allow_switch:
        return ""
    opts = []
    for key, label in ALLOWED_THEMES.items():
        sel = " selected" if key == active_theme else ""
        opts.append(f'          <option value="{escape(key)}"{sel}>{escape(label)}</option>')
    options_str = "\n".join(opts)
    return (
        '      <div class="toolbar-group">\n'
        '        <label class="sr-only" for="theme-select">テーマ切替</label>\n'
        '        <select id="theme-select" class="tb-select" aria-label="テーマ切替">\n'
        f"{options_str}\n"
        "        </select>\n"
        "      </div>\n"
    )


def count_slides(slides_html: str) -> int:
    return len(re.findall(r"<section\b[^>]*\bclass=[\"'][^\"']*\bslide\b[^\"']*[\"'][^>]*>", slides_html, re.IGNORECASE))


def build_deck(source_path: Path, theme_override: str | None = None, editable: bool = False) -> str:
    """原稿HTMLから決定的な単体HTML文字列を生成する。"""
    meta, sources_html, deck_css, slides_html = parse_manuscript(source_path)

    theme = theme_override or str(meta["theme"]).strip()
    if theme not in ALLOWED_THEMES:
        raise ValueError(f"未対応のテーマです: {theme}（許可: {', '.join(sorted(ALLOWED_THEMES))}）")

    slide_count = count_slides(slides_html)
    if slide_count == 0:
        raise ValueError(f"有効なスライドが見つかりません: {source_path}")

    try:
        rel_source = source_path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        rel_source = source_path.name

    allow_theme_switch = bool(meta.get("allow_theme_switch", False))
    show_layout_labels = "true" if bool(meta.get("show_layout_labels", False)) else "false"
    tmpl = Template(TEMPLATE_PATH.read_text(encoding="utf-8"))

    inline_css = load_inline_css()
    inline_js = load_inline_js()
    if re.search(r"\sdata-exercise\s*=", slides_html, re.IGNORECASE):
        css = (STYLES_DIR / "exercises.css").read_text(encoding="utf-8").strip()
        if CSS_EXT_URL_RE.search(css) or CSS_IMPORT_RE.search(css):
            raise ValueError("演習CSSに外部参照が含まれています")
        inline_css += "\n\n" + css
        inline_js += "\n\n" + (SCRIPTS_DIR / "exercises.js").read_text(encoding="utf-8").strip()

    rendered = tmpl.substitute(
        source_path=rel_source,
        material_version=escape(str(meta["material_version"])),
        foundation_version=FOUNDATION_VERSION,
        lang=escape(str(meta.get("lang", "ja"))),
        theme=escape(theme),
        show_layout_labels=show_layout_labels,
        title=escape(str(meta["title"])),
        brand=escape(str(meta.get("brand", "LG-Security-Lab"))),
        pill=escape(str(meta.get("pill", meta["material_version"]))),
        reference_date=escape(str(meta["reference_date"])),
        license_content=escape(str(meta["license_content"])),
        license_code=escape(str(meta["license_code"])),
        slide_count=str(slide_count),
        theme_selector_html=render_theme_selector(theme, allow_theme_switch),
        slides_html=slides_html,
        sources_html=sources_html,
        inline_css=inline_css,
        deck_css_block=(f"\n\n/* ===== deck-style ===== */\n@layer deck {{\n{deck_css}\n}}" if deck_css else ""),
        inline_js=inline_js,
        editor_css_block=(f"\n<style data-editor-only>\n{load_editor_css()}\n</style>" if editable else ""),
        editor_btn_html=(EDITOR_BTN_HTML if editable else ""),
        editor_credit_html=(EDITOR_CREDIT_HTML if editable else ""),
        editor_ui_html=(EDITOR_UI_HTML if editable else ""),
        editor_js_block=(f"\n<script data-editor-only>\n{load_editor_js()}\n</script>" if editable else ""),
    )

    return rendered.replace("\r\n", "\n").replace("\r", "\n")


def watch_targets(source_path: Path, editable: bool = False) -> list[Path]:
    """--watch で監視する対象ファイル一覧（原稿・テンプレート・共通CSS/JS）を返す。"""
    targets = [source_path, TEMPLATE_PATH, SCRIPTS_DIR / "viewer.js"]
    targets.extend(STYLES_DIR / name for name in CSS_ORDER)
    targets.extend([STYLES_DIR / "exercises.css", SCRIPTS_DIR / "exercises.js"])
    if editable:
        targets.extend([STYLES_DIR / "editor.css", SCRIPTS_DIR / "editor.js"])
    return targets


def snapshot_mtimes(paths: list[Path]) -> dict[Path, int]:
    """監視対象ファイルの更新時刻（ns）スナップショットを取得する。"""
    snap: dict[Path, int] = {}
    for p in paths:
        try:
            snap[p] = p.stat().st_mtime_ns
        except OSError:
            snap[p] = -1
    return snap


def build_once(source_path: Path, output_path: Path, theme_override: str | None = None, editable: bool = False) -> int:
    """単発ビルドを実行して出力ファイルを書き出す。"""
    try:
        built = build_deck(source_path, theme_override=theme_override, editable=editable)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(built, encoding="utf-8", newline="\n")
    print(f"BUILT: {output_path} <- {source_path} (foundation v{FOUNDATION_VERSION}, {len(built.encode('utf-8')):,} bytes)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="LG-Security-Lab 共通スライド基盤 単体HTMLビルダー（対象指定ビルド / --check / --watch）"
    )
    parser.add_argument("source", type=Path, help="原稿HTMLファイル（例: tools/slides/starter/deck.src.html）")
    parser.add_argument("-o", "--output", type=Path, required=True, help="出力先の単体HTMLファイルパス")
    parser.add_argument("--check", action="store_true", help="書き出さず、既存出力と生成結果がバイト一致するか検証する")
    parser.add_argument("--watch", action="store_true", help="原稿や共通基盤の変更を監視し、保存時に自動で再ビルドする（Ctrl+C で終了）")
    parser.add_argument("--interval", type=float, default=0.5, help="--watch 時の監視間隔（秒・既定 0.5）")
    parser.add_argument("--editable", action="store_true", help="自治体向けカスタマイズ編集バー＋配布用出力機能を組み込んだ編集可能版HTMLを生成する")
    parser.add_argument(
        "--theme",
        choices=sorted(ALLOWED_THEMES),
        default=None,
        help="原稿の theme 指定を一時上書きする（検証用）",
    )
    args = parser.parse_args(argv)

    if args.check and args.watch:
        print("ERROR: --check と --watch は同時に指定できません", file=sys.stderr)
        return 2

    if not args.source.is_file():
        print(f"ERROR: 原稿ファイルが見つかりません: {args.source}", file=sys.stderr)
        return 1

    try:
        built = build_deck(args.source, theme_override=args.theme, editable=args.editable)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.check:
        if not args.output.is_file():
            print(f"CHECK FAILED: 出力ファイルが存在しません: {args.output}", file=sys.stderr)
            return 1
        existing = args.output.read_text(encoding="utf-8").replace("\r\n", "\n")
        if existing != built:
            diff = list(
                difflib.unified_diff(
                    existing.splitlines(),
                    built.splitlines(),
                    fromfile=str(args.output),
                    tofile="<generated>",
                    n=2,
                )
            )
            preview = "\n".join(diff[:30])
            print(
                f"CHECK FAILED: 生成物が原稿または共通基盤と一致しません ({args.output})\n{preview}",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {args.output} matches {args.source} (foundation v{FOUNDATION_VERSION}, {len(built.encode('utf-8')):,} bytes)")
        return 0

    if args.watch:
        rc = build_once(args.source, args.output, theme_override=args.theme, editable=args.editable)
        targets = watch_targets(args.source, editable=args.editable)
        prev = snapshot_mtimes(targets)
        interval = max(0.1, float(args.interval))
        print(f"WATCHING: {args.source} (+ foundation files) -> {args.output} (Ctrl+C to stop)")
        try:
            while True:
                time.sleep(interval)
                curr = snapshot_mtimes(targets)
                if curr != prev:
                    prev = curr
                    build_once(args.source, args.output, theme_override=args.theme, editable=args.editable)
        except KeyboardInterrupt:
            print("\nSTOPPED: watch mode ended.")
            return 0
        return rc

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(built, encoding="utf-8", newline="\n")
    print(f"BUILT: {args.output} <- {args.source} (foundation v{FOUNDATION_VERSION}, {len(built.encode('utf-8')):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
