"""LG-Security-Lab ポータルカタログおよびHTML整合性の検証ツール（標準ライブラリのみ・ビルド不要構成）。"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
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


REQUIRED_PORTAL_ASSETS = (
    "assets/portal-header.css",
    "assets/portal-header.js",
    "assets/portal-home.css",
    "assets/portal/app.js",
    "assets/portal/catalog.js",
    "assets/portal/file-guard.js",
    "assets/portal/hero-art.js",
    "assets/portal/render.js",
    "assets/portal/state.js",
    "assets/portal/topic-sync.js",
)


def discover_shared_header_pages(docs_dir: Path) -> list[tuple[Path, str]]:
    """共通ヘッダーを採用する全ページ（相対ルート接頭辞付き）を自動検出する。"""
    pages: list[tuple[Path, str]] = []
    index_html = docs_dir / "index.html"
    if index_html.is_file():
        pages.append((index_html, "./"))
    quiz_index = docs_dir / "quiz" / "index.html"
    if quiz_index.is_file():
        pages.append((quiz_index, "../"))
    topics_dir = docs_dir / "topics"
    if topics_dir.is_dir():
        for topic_html in sorted(topics_dir.glob("*/index.html")):
            pages.append((topic_html, "../../"))
    return pages


def validate_portal_files(docs_dir: Path, catalog: dict[str, Any] | None = None) -> None:
    """ビルド不要構成における docs/ 配下のHTML・JS・CSS整合性を検証する。"""
    for rel in REQUIRED_PORTAL_ASSETS:
        target = docs_dir / rel
        if not target.is_file():
            raise ValidationError(f"必須ポータルアセットが存在しません: {rel}")

    header_js = (docs_dir / "assets" / "portal-header.js").read_text(encoding="utf-8")
    for required_header_token in (
        "#catalog?purpose=learn",
        "#catalog?purpose=research",
        "#catalog?purpose=practice",
        "#catalog?purpose=trends",
        "#catalog",
        '"学ぶ"',
        '"調べる"',
        '"実務に使う"',
        '"研究・動向"',
        '"資料を探す"',
    ):
        if required_header_token not in header_js:
            raise ValidationError(
                f"docs/assets/portal-header.js に必須ナビ定義がありません: {required_header_token}"
            )

    index_path = docs_dir / "index.html"
    if not index_path.is_file():
        raise ValidationError("docs/index.html が存在しません")
    index_html = index_path.read_text(encoding="utf-8")

    if "${" in index_html:
        raise ValidationError("docs/index.html に未展開のテンプレート変数が残っています")
    if 'id="portal-catalog-data"' in index_html:
        raise ValidationError("docs/index.html に廃止済みのインラインJSON埋め込みが残っています")
    if index_html.count("</head>") != 1:
        raise ValidationError(f"docs/index.html の </head> 数が不正です: {index_html.count('</head>')}")

    ids = re.findall(r'\bid="([^"]+)"', index_html)
    seen: set[str] = set()
    dups: list[str] = []
    for item_id in ids:
        if item_id in seen:
            dups.append(item_id)
        seen.add(item_id)
    if dups:
        raise ValidationError(f"docs/index.html に重複IDがあります: {sorted(set(dups))}")

    for required_fragment in (
        'href="assets/portal-header.css"',
        'href="assets/portal-home.css"',
        'src="assets/portal-header.js"',
        'src="assets/portal/file-guard.js"',
        'type="module" src="assets/portal/app.js"',
        'id="portal-file-protocol-notice"',
        'id="portal-load-error"',
        'id="count-purpose-all"',
        'id="count-purpose-learn"',
        'id="count-purpose-research"',
        'id="count-purpose-practice"',
        'id="count-purpose-trends"',
        'id="filter-type"',
        'id="hero-ai-hub-title"',
        'id="hero-ai-hub-breakdown"',
    ):
        if required_fragment not in index_html:
            raise ValidationError(f"docs/index.html に必須要素がありません: {required_fragment}")

    known_theme_ids = {
        t["id"] for t in (catalog or {}).get("taxonomies", {}).get("themes", []) if isinstance(t, dict) and "id" in t
    }

    for target_html, rel_prefix in discover_shared_header_pages(docs_dir):
        raw = target_html.read_text(encoding="utf-8")
        asset_prefix = "" if rel_prefix == "./" else rel_prefix
        if f'href="{asset_prefix}assets/portal-header.css"' not in raw:
            raise ValidationError(f"共通ヘッダーCSSの読み込みがありません: {target_html}")
        if f'src="{asset_prefix}assets/portal-header.js"' not in raw:
            raise ValidationError(f"共通ヘッダーJSの読み込みがありません: {target_html}")
        if '<header class="site-header"' not in raw:
            raise ValidationError(f"共通ヘッダープレースホルダがありません: {target_html}")
        if '<nav class="main-nav"' in raw:
            raise ValidationError(
                f"重複した手書きヘッダーHTMLが残っています（portal-header.js で一元管理してください）: {target_html}"
            )
        if target_html.parent.parent == docs_dir / "topics":
            slug = target_html.parent.name
            if f'data-topic-theme="{slug}"' not in raw:
                raise ValidationError(f"テーマページに data-topic-theme=\"{slug}\" がありません: {target_html}")
            if 'src="../../assets/portal/topic-sync.js"' not in raw:
                raise ValidationError(f"テーマページに topic-sync.js の読み込みがありません: {target_html}")
            if known_theme_ids and slug not in known_theme_ids:
                raise ValidationError(f"テーマページ {slug} が catalog.json の taxonomies.themes に未定義です")


def validate_portal(
    catalog_path: Path,
    docs_dir: Path,
    *,
    validate_only: bool = False,
) -> dict[str, Any]:
    catalog = load_catalog(catalog_path)
    counts = validate_catalog(catalog, docs_dir)
    if not validate_only:
        validate_portal_files(docs_dir, catalog)
    return {"counts": counts, "synced": True}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="LG-Security-Lab ポータルカタログ・HTML整合性検証ツール（ビルド不要構成）"
    )
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--docs", type=Path, default=DEFAULT_DOCS)
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="catalog.json のスキーマとリンク実在性のみ検証する",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="catalog.json および docs/ 配下のポータルHTML・アセット整合性を検証する（互換オプション）",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = validate_portal(
            args.catalog,
            args.docs,
            validate_only=args.validate_only,
        )
    except (ValidationError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    counts = result["counts"]
    print(
        f"OK: items={counts['items']} (published={counts['published_items']}), "
        f"collections={counts['collections']}, roadmap={counts['roadmap']}, "
        f"changelog={counts['changelog']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
