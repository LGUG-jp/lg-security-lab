"""LG-Security-Lab ポータルカタログの検証および静的生成ツール（標準ライブラリのみ）。"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from html import escape
from pathlib import Path
from string import Template
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_TEMPLATES = HERE / "templates"
DEFAULT_DOCS = ROOT / "docs"
DEFAULT_CATALOG = DEFAULT_DOCS / "data" / "catalog.json"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
HTTPS_RE = re.compile(r"^https://[A-Za-z0-9.-]+(?:/[^\s\\]*)?$")
SUPPORTED_SCHEMA_VERSION = "1.0"
ALLOWED_COVER_STYLES = {"general", "management", "ai"}
ALLOWED_IMAGE_EXTENSIONS = {".svg", ".png", ".jpg", ".jpeg", ".webp"}


class ValidationError(ValueError):
    """catalog.json のスキーマまたは参照整合性エラー。"""


def load_catalog(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"JSONの解析に失敗しました ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise ValidationError("カタログのルートはJSONオブジェクトである必要があります")
    return data


def _require_str(obj: dict[str, Any], key: str, ctx: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValidationError(f"{ctx}.{key} は空でない文字列である必要があります")
    return val


def _validate_date(value: Any, ctx: str) -> None:
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        raise ValidationError(f"{ctx} は YYYY-MM-DD 形式で指定してください: {value!r}")


def _validate_href(href: Any, docs_dir: Path, ctx: str) -> None:
    if not isinstance(href, str) or not href.strip():
        raise ValidationError(f"{ctx} が空です")
    if href.startswith("https://"):
        if not HTTPS_RE.fullmatch(href):
            raise ValidationError(f"{ctx} のHTTPS URLが不正です: {href}")
        return
    if "://" in href or href.startswith(("/", "\\", "#")) or href.lower().startswith("javascript:"):
        raise ValidationError(f"{ctx} に未許可のリンク形式が含まれています: {href}")
    rel_parts = Path(href).parts
    if any(part == ".." for part in rel_parts):
        raise ValidationError(f"{ctx} に上位ディレクトリ参照(..)は使用できません: {href}")
    target = (docs_dir / href).resolve()
    docs_root = docs_dir.resolve()
    try:
        target.relative_to(docs_root)
    except ValueError as exc:
        raise ValidationError(f"{ctx} が docs 外を参照しています: {href}") from exc
    if not target.is_file():
        raise ValidationError(f"{ctx} の参照先ファイルが存在しません: {href}")


def _validate_taxonomy(entries: Any, name: str, docs_dir: Path) -> set[str]:
    if not isinstance(entries, list) or not entries:
        raise ValidationError(f"taxonomies.{name} は1件以上の配列である必要があります")
    seen: set[str] = set()
    for idx, entry in enumerate(entries):
        ctx = f"taxonomies.{name}[{idx}]"
        if not isinstance(entry, dict):
            raise ValidationError(f"{ctx} はオブジェクトである必要があります")
        entry_id = _require_str(entry, "id", ctx)
        if not ID_RE.fullmatch(entry_id):
            raise ValidationError(f"{ctx}.id の形式が不正です: {entry_id}")
        if entry_id in seen:
            raise ValidationError(f"taxonomies.{name} の id が重複しています: {entry_id}")
        seen.add(entry_id)
        _require_str(entry, "label", ctx)
        if name == "themes":
            _validate_href(entry.get("topic_href"), docs_dir, f"{ctx}.topic_href")
    return seen


def validate_catalog(catalog: dict[str, Any], docs_dir: Path) -> dict[str, int]:
    """カタログの構造・参照・実ファイル存在を検証し、件数サマリを返す。"""
    if catalog.get("schema_version") != SUPPORTED_SCHEMA_VERSION:
        raise ValidationError(
            f"schema_version は {SUPPORTED_SCHEMA_VERSION!r} である必要があります"
        )

    site = catalog.get("site")
    if not isinstance(site, dict):
        raise ValidationError("site はオブジェクトである必要があります")
    _require_str(site, "title", "site")
    _validate_date(site.get("updated_at"), "site.updated_at")
    if "repository_url" in site:
        _validate_href(site["repository_url"], docs_dir, "site.repository_url")

    taxonomies = catalog.get("taxonomies")
    if not isinstance(taxonomies, dict):
        raise ValidationError("taxonomies はオブジェクトである必要があります")

    purpose_ids = _validate_taxonomy(taxonomies.get("purposes"), "purposes", docs_dir)
    mgmt_ids = _validate_taxonomy(
        taxonomies.get("management_categories"), "management_categories", docs_dir
    )
    type_ids = _validate_taxonomy(taxonomies.get("types"), "types", docs_dir)
    audience_ids = _validate_taxonomy(taxonomies.get("audiences"), "audiences", docs_dir)
    theme_ids = _validate_taxonomy(taxonomies.get("themes"), "themes", docs_dir)
    format_ids = _validate_taxonomy(taxonomies.get("formats"), "formats", docs_dir)

    items = catalog.get("items")
    if not isinstance(items, list) or not items:
        raise ValidationError("items は1件以上の配列である必要があります")

    item_ids: set[str] = set()
    published_count = 0
    for idx, item in enumerate(items):
        ctx = f"items[{idx}]"
        if not isinstance(item, dict):
            raise ValidationError(f"{ctx} はオブジェクトである必要があります")
        item_id = _require_str(item, "id", ctx)
        if not ID_RE.fullmatch(item_id):
            raise ValidationError(f"{ctx}.id の形式が不正です: {item_id}")
        if item_id in item_ids:
            raise ValidationError(f"items の id が重複しています: {item_id}")
        item_ids.add(item_id)

        _require_str(item, "title", ctx)
        _require_str(item, "summary", ctx)
        _require_str(item, "version", ctx)
        _require_str(item, "fiscal_year", ctx)
        _validate_date(item.get("updated_at"), f"{ctx}.updated_at")
        if "reference_date" in item and item["reference_date"] is not None:
            _validate_date(item["reference_date"], f"{ctx}.reference_date")

        if item.get("purpose") not in purpose_ids:
            raise ValidationError(f"{ctx}.purpose が未定義です: {item.get('purpose')!r}")
        if item.get("management_category") not in mgmt_ids:
            raise ValidationError(
                f"{ctx}.management_category が未定義です: {item.get('management_category')!r}"
            )
        if item.get("type") not in type_ids:
            raise ValidationError(f"{ctx}.type が未定義です: {item.get('type')!r}")
        if item.get("theme") not in theme_ids:
            raise ValidationError(f"{ctx}.theme が未定義です: {item.get('theme')!r}")

        audiences = item.get("audiences")
        if not isinstance(audiences, list) or not audiences:
            raise ValidationError(f"{ctx}.audiences は1件以上の配列である必要があります")
        for aud in audiences:
            if aud not in audience_ids:
                raise ValidationError(f"{ctx}.audiences に未定義のIDがあります: {aud!r}")

        formats = item.get("formats")
        if not isinstance(formats, list) or not formats:
            raise ValidationError(f"{ctx}.formats は1件以上の配列である必要があります")
        for fmt in formats:
            if fmt not in format_ids:
                raise ValidationError(f"{ctx}.formats に未定義のIDがあります: {fmt!r}")

        published = item.get("published")
        if not isinstance(published, bool):
            raise ValidationError(f"{ctx}.published は真偽値である必要があります")
        if published:
            published_count += 1

        cover = item.get("cover")
        if cover is not None:
            if not isinstance(cover, dict):
                raise ValidationError(f"{ctx}.cover はオブジェクトである必要があります")
            if cover.get("style") not in ALLOWED_COVER_STYLES:
                raise ValidationError(f"{ctx}.cover.style が未許可です: {cover.get('style')!r}")
            cover_image = cover.get("image")
            if cover_image is not None:
                if not isinstance(cover_image, str) or cover_image.startswith("https://"):
                    raise ValidationError(
                        f"{ctx}.cover.image は docs/ 配下のローカル相対パスで指定してください: {cover_image!r}"
                    )
                if Path(cover_image).suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
                    raise ValidationError(
                        f"{ctx}.cover.image の拡張子が未許可です: {cover_image!r}"
                    )
                _validate_href(cover_image, docs_dir, f"{ctx}.cover.image")

        primary = item.get("primary_action")
        if not isinstance(primary, dict):
            raise ValidationError(f"{ctx}.primary_action はオブジェクトである必要があります")
        _require_str(primary, "label", f"{ctx}.primary_action")
        _validate_href(primary.get("href"), docs_dir, f"{ctx}.primary_action.href")

        secondary = item.get("secondary_actions", [])
        if not isinstance(secondary, list):
            raise ValidationError(f"{ctx}.secondary_actions は配列である必要があります")
        for s_idx, action in enumerate(secondary):
            s_ctx = f"{ctx}.secondary_actions[{s_idx}]"
            if not isinstance(action, dict):
                raise ValidationError(f"{s_ctx} はオブジェクトである必要があります")
            _require_str(action, "label", s_ctx)
            _validate_href(action.get("href"), docs_dir, f"{s_ctx}.href")

    collections = catalog.get("collections", [])
    if not isinstance(collections, list):
        raise ValidationError("collections は配列である必要があります")
    col_ids: set[str] = set()
    for idx, col in enumerate(collections):
        ctx = f"collections[{idx}]"
        if not isinstance(col, dict):
            raise ValidationError(f"{ctx} はオブジェクトである必要があります")
        col_id = _require_str(col, "id", ctx)
        if col_id in col_ids:
            raise ValidationError(f"collections の id が重複しています: {col_id}")
        col_ids.add(col_id)
        _require_str(col, "title", ctx)
        if col.get("status") not in {"published", "planned"}:
            raise ValidationError(f"{ctx}.status が不正です: {col.get('status')!r}")
        ref_items = col.get("item_ids", [])
        if not isinstance(ref_items, list):
            raise ValidationError(f"{ctx}.item_ids は配列である必要があります")
        for ref_id in ref_items:
            if ref_id not in item_ids:
                raise ValidationError(f"{ctx}.item_ids に存在しないitem idがあります: {ref_id!r}")

    roadmap = catalog.get("roadmap", [])
    if not isinstance(roadmap, list):
        raise ValidationError("roadmap は配列である必要があります")
    rm_ids: set[str] = set()
    for idx, entry in enumerate(roadmap):
        ctx = f"roadmap[{idx}]"
        if not isinstance(entry, dict):
            raise ValidationError(f"{ctx} はオブジェクトである必要があります")
        rm_id = _require_str(entry, "id", ctx)
        if rm_id in rm_ids:
            raise ValidationError(f"roadmap の id が重複しています: {rm_id}")
        rm_ids.add(rm_id)
        _require_str(entry, "title", ctx)
        if entry.get("purpose") not in purpose_ids:
            raise ValidationError(f"{ctx}.purpose が未定義です: {entry.get('purpose')!r}")
        if entry.get("status") not in {"planned", "in_progress"}:
            raise ValidationError(f"{ctx}.status が不正です: {entry.get('status')!r}")

    changelog = catalog.get("changelog", [])
    if not isinstance(changelog, list):
        raise ValidationError("changelog は配列である必要があります")
    for idx, entry in enumerate(changelog):
        ctx = f"changelog[{idx}]"
        if not isinstance(entry, dict):
            raise ValidationError(f"{ctx} はオブジェクトである必要があります")
        _validate_date(entry.get("date"), f"{ctx}.date")
        _require_str(entry, "label", ctx)
        _require_str(entry, "summary", ctx)
        item_ref = entry.get("item_id")
        if item_ref is not None and item_ref not in item_ids:
            raise ValidationError(f"{ctx}.item_id が存在しません: {item_ref!r}")
        theme_ref = entry.get("theme")
        if theme_ref is not None and theme_ref not in theme_ids:
            raise ValidationError(f"{ctx}.theme が未定義です: {theme_ref!r}")

    return {
        "items": len(items),
        "published_items": published_count,
        "collections": len(collections),
        "roadmap": len(roadmap),
        "changelog": len(changelog),
    }


def render_inline_json(catalog: dict[str, Any]) -> str:
    """<script type="application/json"> に安全に埋め込める有効なRFC 8259 JSON文字列を返す。"""
    raw = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


LEGACY_ITEM_ANCHORS = {
    "training-ai-vuln-2026": "training-ai-vuln",
    "guide-01-ai-vuln-hearing": "guide-01",
    "guide-02-ai-vuln-practical": "guide-02",
    "guide-03-ai-vuln-low-cost": "guide-03",
    "guide-04-ai-vuln-mic-13": "guide-04",
    "guide-05-ai-vuln-ciso": "guide-05",
    "research-06-global-threats": "guide-06",
    "guide-07-architecture": "guide-07",
    "guide-08-governance": "guide-08",
}


def _render_noscript_action(action: dict[str, Any]) -> str:
    href = escape(action["href"], quote=True)
    label = escape(action["label"])
    dl = action.get("download")
    if dl:
        return f'<a href="{href}" download="{escape(dl, quote=True)}">{label}</a>'
    return f'<a href="{href}">{label}</a>'


def _render_noscript_items(
    items: list[dict[str, Any]],
    type_labels: dict[str, str],
    theme_labels: dict[str, str],
) -> str:
    rows: list[str] = []
    for item in items:
        anchor = LEGACY_ITEM_ANCHORS.get(item["id"])
        id_attr = f' id="{escape(anchor, quote=True)}"' if anchor else ""
        type_label = escape(type_labels[item["type"]])
        theme_label = escape(theme_labels[item["theme"]])
        version = escape(item["version"])
        title = escape(item["title"])
        summary = escape(item["summary"])
        links = [_render_noscript_action(item["primary_action"])]
        for sec in item.get("secondary_actions", []):
            links.append(_render_noscript_action(sec))
        links_html = " · ".join(links)
        rows.append(
            f"<li{id_attr}><strong>{title}</strong> "
            f"({type_label} / {version} / {theme_label}) — {summary}<br>"
            f"配布・閲覧：{links_html}</li>"
        )
    return '<ul class="noscript-catalog">\n  ' + "\n  ".join(rows) + "\n</ul>"


def render_noscript_catalog(catalog: dict[str, Any]) -> str:
    """JavaScript無効・閉域環境向けの静的HTMLカタログと旧アンカー互換セクションを生成する。"""
    type_labels = {t["id"]: t["label"] for t in catalog["taxonomies"]["types"]}
    theme_labels = {t["id"]: t["label"] for t in catalog["taxonomies"]["themes"]}
    published = [item for item in catalog["items"] if item.get("published")]
    trainings = [i for i in published if i["type"] == "training"]
    guides_and_research = [i for i in published if i["type"] != "training"]

    parts: list[str] = []
    parts.append(
        '<nav id="categories" aria-label="ページ内目次">'
        '<a href="#training">セキュリティ研修</a> · '
        '<a href="#guides">実務ガイド・研究</a> · '
        '<a href="#topics">テーマ</a> · '
        '<a href="#updates">更新情報</a> · '
        '<a href="#howto">研修資料の使い方</a> · '
        '<a href="#contribute">改善への参加・ライセンス</a>'
        "</nav>"
    )

    if trainings:
        parts.append(
            '<section id="training"><h2>セキュリティ研修</h2>'
            + _render_noscript_items(trainings, type_labels, theme_labels)
            + "</section>"
        )

    if guides_and_research:
        parts.append(
            '<section id="guides"><h2>実務ガイド・研究</h2>'
            + _render_noscript_items(guides_and_research, type_labels, theme_labels)
            + "</section>"
        )

    themes = catalog["taxonomies"].get("themes", [])
    if themes:
        theme_rows = [
            f'<li><a href="{escape(t["topic_href"], quote=True)}">{escape(t["label"])}</a></li>'
            for t in themes
        ]
        parts.append(
            '<section id="topics"><h2>テーマから探す</h2><ul>'
            + "".join(theme_rows)
            + "</ul></section>"
        )

    changelog = catalog.get("changelog", [])
    if changelog:
        log_rows = [
            f'<li><time datetime="{escape(c["date"])}">{escape(c["date"])}</time> '
            f'{escape(c.get("title") or c["summary"])} — {escape(c["summary"])}</li>'
            for c in changelog
        ]
        parts.append(
            '<section id="updates"><h2>更新情報</h2><ul>'
            + "".join(log_rows)
            + "</ul></section>"
        )

    parts.append(
        '<section id="howto"><h2>研修資料の使い方</h2>'
        "<ol>"
        "<li><strong>閲覧用で確認する：</strong>閲覧用スライドHTMLをブラウザで開いて内容を確認します（オフライン対応）。</li>"
        "<li><strong>自団体向けにカスタマイズする：</strong>編集可能版HTMLをダウンロードしてブラウザで開き、Eキーで簡易エディターを起動して団体名や通報窓口を調整します。</li>"
        "<li><strong>配布用HTML・PDFを作成する：</strong>編集画面から配布用HTMLを出力するか、閲覧用HTMLから印刷（PDF保存）で配布資料を作成します。</li>"
        "</ol></section>"
    )

    repo_url = escape(
        catalog["site"].get("repository_url", "https://github.com/LGUG-jp/lg-security-lab"),
        quote=True,
    )
    parts.append(
        '<section id="contribute"><h2>改善への参加・ライセンス</h2>'
        f'<p>Issue・PR での改善提案を歓迎します（<a href="{repo_url}/issues">Issue</a> / '
        f'<a href="{repo_url}/blob/main/CONTRIBUTING.md">参加ガイド</a> / '
        f'<a href="{repo_url}/blob/main/LICENSE">MIT License</a> / '
        f'<a href="{repo_url}/blob/main/LICENSE-DOCS">CC BY 4.0</a> / '
        f'<a href="{repo_url}/blob/main/.github/SECURITY.md">SECURITY.md</a>）。</p>'
        "</section>"
    )
    return "\n".join(parts)



SHARED_HEADER_START = "<!-- SHARED_HEADER_START -->"
SHARED_HEADER_END = "<!-- SHARED_HEADER_END -->"


def render_shared_header(repo_url: str, *, prefix: str = "", interactive: bool = True) -> str:
    """ポータルトップ・全テーマページ共通のヘッダーHTMLを単一正本から生成する。"""
    safe_repo = escape(repo_url, quote=True)
    logo_svg = (
        '<span class="brand-mark" aria-hidden="true">'
        '<svg viewBox="0 0 40 40">'
        '<path fill="#38d9f5" d="M20 2L35 8V19C35 29 28 35 20 38C12 35 5 29 5 19V8L20 2Z"/>'
        '<path fill="none" stroke="#0b1f3a" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" d="M13 20L18 25L28 14"/>'
        "</svg>"
        "</span>"
        "<span>LG-Security-Lab</span>"
    )
    if interactive:
        brand_el = (
            '        <button type="button" class="brand-btn" id="brand-home-btn" aria-label="LG-Security-Lab トップページへ戻る">\n'
            f"          {logo_svg}\n"
            "        </button>"
        )
        nav_items = "\n".join([
            '        <button type="button" class="nav-btn" data-nav="learn">学ぶ</button>',
            '        <button type="button" class="nav-btn" data-nav="reference">調べる</button>',
            '        <button type="button" class="nav-btn" data-nav="practice">実務に使う</button>',
            '        <button type="button" class="nav-btn" data-nav="research">研究・動向</button>',
            '        <button type="button" class="nav-btn" data-nav="catalog">資料を探す</button>',
        ])
        mobile_items = "\n".join([
            '        <button type="button" class="nav-btn" data-nav="home">トップページ</button>',
            '        <button type="button" class="nav-btn" data-nav="learn">学ぶ（研修・理解度テスト）</button>',
            '        <button type="button" class="nav-btn" data-nav="reference">調べる（実務ガイド）</button>',
            '        <button type="button" class="nav-btn" data-nav="practice">実務に使う（Webツール）</button>',
            '        <button type="button" class="nav-btn" data-nav="research">研究・動向</button>',
            '        <button type="button" class="nav-btn" data-nav="catalog">資料を探す（全件カタログ）</button>',
        ])
    else:
        idx = f"{prefix}index.html"
        brand_el = (
            f'        <a class="brand-btn" href="{idx}" aria-label="LG-Security-Lab トップページへ戻る">\n'
            f"          {logo_svg}\n"
            "        </a>"
        )
        nav_items = "\n".join([
            f'        <a class="nav-btn" data-nav="learn" href="{idx}#catalog?purpose=learn">学ぶ</a>',
            f'        <a class="nav-btn" data-nav="reference" href="{idx}#catalog?purpose=research">調べる</a>',
            f'        <a class="nav-btn" data-nav="practice" href="{idx}#catalog?purpose=practice">実務に使う</a>',
            f'        <a class="nav-btn" data-nav="research" href="{idx}#catalog?purpose=trends">研究・動向</a>',
            f'        <a class="nav-btn" data-nav="catalog" href="{idx}#catalog">資料を探す</a>',
        ])
        mobile_items = "\n".join([
            f'        <a class="nav-btn" data-nav="home" href="{idx}">トップページ</a>',
            f'        <a class="nav-btn" data-nav="learn" href="{idx}#catalog?purpose=learn">学ぶ（研修・理解度テスト）</a>',
            f'        <a class="nav-btn" data-nav="reference" href="{idx}#catalog?purpose=research">調べる（実務ガイド）</a>',
            f'        <a class="nav-btn" data-nav="practice" href="{idx}#catalog?purpose=practice">実務に使う（Webツール）</a>',
            f'        <a class="nav-btn" data-nav="research" href="{idx}#catalog?purpose=trends">研究・動向</a>',
            f'        <a class="nav-btn" data-nav="catalog" href="{idx}#catalog">資料を探す（全件カタログ）</a>',
        ])

    return (
        '  <header class="site-header">\n'
        '    <div class="wrap header-inner">\n'
        '      <div class="brand-group">\n'
        f"{brand_el}\n"
        "      </div>\n\n"
        '      <nav class="main-nav" aria-label="メインナビゲーション">\n'
        f"{nav_items}\n"
        "      </nav>\n\n"
        '      <div class="header-right">\n'
        f'        <a class="github-link" href="{safe_repo}" target="_blank" rel="noopener">\n'
        '          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">\n'
        '            <path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77 5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.38 13.38 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"/>\n'
        "          </svg>\n"
        "          GitHub\n"
        "        </a>\n"
        '        <button type="button" class="menu-toggle" id="menu-toggle" aria-expanded="false" aria-controls="mobile-drawer" aria-label="メニューを開く">\n'
        '          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">\n'
        '            <line x1="4" y1="7" x2="20" y2="7"/>\n'
        '            <line x1="4" y1="12" x2="20" y2="12"/>\n'
        '            <line x1="4" y1="17" x2="20" y2="17"/>\n'
        "          </svg>\n"
        "        </button>\n"
        "      </div>\n"
        "    </div>\n\n"
        '    <div class="mobile-drawer" id="mobile-drawer">\n'
        '      <div class="mobile-nav-list">\n'
        f"{mobile_items}\n"
        "      </div>\n"
        "    </div>\n"
        "  </header>"
    )


def _sync_file(target: Path, content: bytes, check: bool) -> bool:
    """ファイルを書き込み、または check=True 時に差分有無を返す（一致ならTrue）。"""
    if check:
        return target.is_file() and target.read_bytes() == content
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return True


def build_portal(
    catalog_path: Path,
    templates_dir: Path,
    docs_dir: Path,
    *,
    validate_only: bool = False,
    check: bool = False,
    sync_data: bool = False,
) -> dict[str, Any]:
    catalog = load_catalog(catalog_path)
    counts = validate_catalog(catalog, docs_dir)
    if validate_only:
        return {"counts": counts, "synced": True, "written": []}

    written: list[str] = []
    in_sync = True

    data_target = docs_dir / "data" / "catalog.json"
    if sync_data and catalog_path.resolve() != data_target.resolve():
        data_bytes = (
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8")
        if not _sync_file(data_target, data_bytes, check=check):
            in_sync = False
        written.append(str(data_target.relative_to(docs_dir)))

    index_tmpl = templates_dir / "index.html.tmpl"
    if index_tmpl.is_file():
        asset_bytes: dict[str, bytes] = {}
        asset_versions: dict[str, str] = {}
        for asset_name in ("portal-header.css", "portal-header.js", "portal-home.css", "portal-home.js"):
            asset_src = templates_dir / asset_name
            if not asset_src.is_file():
                raise ValueError(f"必須アセットの正本が見つかりません: {asset_src}")
            raw_asset = asset_src.read_bytes()
            asset_bytes[asset_name] = raw_asset
            asset_versions[asset_name] = hashlib.sha256(raw_asset).hexdigest()[:8]

        tmpl = Template(index_tmpl.read_text(encoding="utf-8"))
        published_items = [i for i in catalog["items"] if i.get("published")]
        by_purpose = lambda pu: sum(1 for i in published_items if i.get("purpose") == pu)
        by_type = lambda t: sum(1 for i in published_items if i.get("type") == t)
        by_theme = lambda th: sum(1 for i in published_items if i.get("theme") == th)
        repo_url = catalog["site"].get("repository_url", "https://github.com/LGUG-jp/lg-security-lab")
        rendered = tmpl.substitute(
            site_title=escape(catalog["site"]["title"]),
            updated_at=escape(catalog["site"]["updated_at"]),
            shared_header_html=render_shared_header(repo_url, prefix="", interactive=True),
            portal_header_css_v=asset_versions["portal-header.css"],
            portal_header_js_v=asset_versions["portal-header.js"],
            portal_home_css_v=asset_versions["portal-home.css"],
            portal_home_js_v=asset_versions["portal-home.js"],
            published_count=str(counts["published_items"]),
            learn_count=str(by_purpose("learn")),
            research_purpose_count=str(by_purpose("research")),
            practice_count=str(by_purpose("practice")),
            trends_count=str(by_purpose("trends")),
            training_count=str(by_type("training")),
            guide_count=str(by_type("guide")),
            tool_count=str(by_type("tool")),
            research_count=str(by_type("research")),
            quiz_count=str(by_type("quiz")),
            theme_governance_count=str(by_theme("governance")),
            theme_architecture_count=str(by_theme("architecture")),
            theme_ai_vuln_count=str(by_theme("ai-vulnerability")),
            theme_global_threats_count=str(by_theme("global-threats")),
            theme_elearning_count=str(by_theme("elearning")),
            changelog_count=str(counts["changelog"]),
            noscript_catalog_html=render_noscript_catalog(catalog),
        )
        index_target = docs_dir / "index.html"
        if not _sync_file(index_target, rendered.encode("utf-8"), check=check):
            in_sync = False
        written.append("index.html")

        for asset_name, raw_asset in asset_bytes.items():
            asset_target = docs_dir / "assets" / asset_name
            if not _sync_file(asset_target, raw_asset, check=check):
                in_sync = False
            written.append(f"assets/{asset_name}")

        header_targets: list[tuple[Path, str]] = []
        topics_dir = docs_dir / "topics"
        if topics_dir.is_dir():
            for topic_html in sorted(topics_dir.glob("*/index.html")):
                header_targets.append((topic_html, "../../"))
        quiz_index = docs_dir / "quiz" / "index.html"
        if quiz_index.is_file():
            header_targets.append((quiz_index, "../"))

        if header_targets:
            header_re = re.compile(
                rf"[ \t]*{re.escape(SHARED_HEADER_START)}.*?{re.escape(SHARED_HEADER_END)}",
                flags=re.S,
            )
            for target_html, rel_prefix in header_targets:
                static_header = (
                    f"  {SHARED_HEADER_START}\n"
                    + render_shared_header(repo_url, prefix=rel_prefix, interactive=False)
                    + f"\n  {SHARED_HEADER_END}"
                )
                raw = target_html.read_text(encoding="utf-8")
                start_cnt = raw.count(SHARED_HEADER_START)
                end_cnt = raw.count(SHARED_HEADER_END)
                if start_cnt != 1 or end_cnt != 1:
                    raise ValueError(
                        f"共通ヘッダーマーカーが不正です（start={start_cnt}, end={end_cnt}）: {target_html}"
                    )
                if raw.index(SHARED_HEADER_START) > raw.index(SHARED_HEADER_END):
                    raise ValueError(f"共通ヘッダーマーカーの順序が不正です: {target_html}")
                updated, replaced = header_re.subn(lambda _: static_header, raw, count=1)
                if replaced != 1:
                    raise ValueError(f"共通ヘッダーの置換に失敗しました: {target_html}")
                if not _sync_file(target_html, updated.encode("utf-8"), check=check):
                    in_sync = False
                written.append(str(target_html.relative_to(docs_dir)))

    return {"counts": counts, "synced": in_sync, "written": written}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="LG-Security-Lab ポータルカタログ検証・静的生成ツール"
    )
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--templates", type=Path, default=DEFAULT_TEMPLATES)
    parser.add_argument("--docs", type=Path, default=DEFAULT_DOCS)
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="catalog.json のスキーマとリンク実在性のみ検証する",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="生成結果と既存 docs/ の一致を確認する（差分があれば終了コード1）",
    )
    parser.add_argument(
        "--sync-data",
        action="store_true",
        help="docs/data/catalog.json にも整形済みJSONを出力・照合する",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = build_portal(
            args.catalog,
            args.templates,
            args.docs,
            validate_only=args.validate_only,
            check=args.check,
            sync_data=args.sync_data,
        )
    except (ValidationError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    counts = result["counts"]
    summary = (
        f"OK: items={counts['items']} (published={counts['published_items']}), "
        f"collections={counts['collections']}, roadmap={counts['roadmap']}, "
        f"changelog={counts['changelog']}"
    )
    if args.check and not result["synced"]:
        print(f"DIFF: 生成物と docs/ に差分があります ({summary})", file=sys.stderr)
        return 1
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
