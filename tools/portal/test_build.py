"""tools/portal/build.py（カタログ・HTML整合性検証）の自己テスト。"""
from __future__ import annotations

import copy
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402


class PortalValidationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = build.load_catalog(build.DEFAULT_CATALOG)

    def test_production_catalog_and_portal_files_are_valid(self) -> None:
        result = build.validate_portal(build.DEFAULT_CATALOG, build.DEFAULT_DOCS)
        counts = result["counts"]
        self.assertGreaterEqual(counts["published_items"], 15)
        self.assertGreaterEqual(counts["changelog"], 15)

    def test_rejects_duplicate_item_id(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"].append(copy.deepcopy(broken["items"][0]))
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_unknown_audience(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["audiences"] = ["nonexistent_role"]
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_invalid_date_format(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["updated_at"] = "2026/12/20"
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_missing_local_file(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["primary_action"]["href"] = "does/not/exist.html"
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_path_traversal_and_unsafe_urls(self) -> None:
        for bad_href in (
            "../README.md",
            "/etc/passwd",
            "javascript:alert(1)",
            "http://example.com/insecure",
        ):
            broken = copy.deepcopy(self.catalog)
            broken["items"][0]["primary_action"]["href"] = bad_href
            with self.assertRaises(build.ValidationError):
                build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_dangling_changelog_reference(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["changelog"][0]["item_id"] = "no-such-item-id"
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_invalid_cover_style(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["cover"] = {"style": "evil-class", "role": "全職員向け", "caption": "SEC"}
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_invalid_cover_image(self) -> None:
        for bad_img in (
            "assets/thumbnails/does-not-exist.svg",
            "../README.md",
            "https://example.com/thumb.svg",
            "training/general/2026/README_JA.txt",
        ):
            broken = copy.deepcopy(self.catalog)
            broken["items"][0]["cover"]["image"] = bad_img
            with self.assertRaises(build.ValidationError):
                build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_missing_required_portal_asset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs_dir = Path(tmp) / "docs"
            docs_dir.mkdir()
            with self.assertRaises(build.ValidationError):
                build.validate_portal_files(docs_dir)

    def test_rejects_duplicated_manual_header_nav_markup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs_dir = Path(tmp) / "docs"
            for rel in build.REQUIRED_PORTAL_ASSETS:
                target = docs_dir / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(
                    (build.DEFAULT_DOCS / rel).read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
            (docs_dir / "index.html").write_text(
                (build.DEFAULT_DOCS / "index.html").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            gov = docs_dir / "topics" / "governance" / "index.html"
            gov.parent.mkdir(parents=True, exist_ok=True)
            gov.write_text(
                '<html><body data-topic-theme="governance">'
                '<link rel="stylesheet" href="../../assets/portal-header.css">'
                '<header class="site-header" data-root="../../"><nav class="main-nav"></nav></header>'
                '<script src="../../assets/portal-header.js" defer></script>'
                '<script type="module" src="../../assets/portal/topic-sync.js"></script>'
                "</body></html>",
                encoding="utf-8",
            )
            with self.assertRaises(build.ValidationError):
                build.validate_portal_files(docs_dir, self.catalog)

    def test_ai_vulnerability_hub_has_all_steps_and_valid_local_links(self) -> None:
        hub_path = build.DEFAULT_DOCS / "topics" / "ai-vulnerability" / "index.html"
        hub_html = hub_path.read_text(encoding="utf-8")
        for expected in (
            'data-topic-theme="ai-vulnerability"',
            'src="../../assets/portal/topic-sync.js"',
            'id="role-routes"',
            'id="roadmap"',
            'id="step-1"',
            'id="step-2"',
            'id="step-3"',
            'id="step-4"',
            'id="step-5"',
            'id="all-resources"',
            'href="../../assets/topic-hub.css"',
        ):
            self.assertIn(expected, hub_html)
        for href in re.findall(r'href="([^"]+)"', hub_html):
            if href.startswith(("http://", "https://", "#")):
                continue
            target = (hub_path.parent / href.split("#", 1)[0]).resolve()
            self.assertTrue(target.is_file(), f"broken link in AI hub: {href}")

    def test_all_discovered_pages_use_single_source_header_and_topic_sync(self) -> None:
        discovered = build.discover_shared_header_pages(build.DEFAULT_DOCS)
        self.assertGreaterEqual(len(discovered), 6)
        for page, rel_prefix in discovered:
            html = page.read_text(encoding="utf-8")
            asset_prefix = "" if rel_prefix == "./" else rel_prefix
            self.assertIn(f'href="{asset_prefix}assets/portal-header.css"', html, str(page))
            self.assertIn(f'src="{asset_prefix}assets/portal-header.js"', html, str(page))
            self.assertIn('<header class="site-header"', html, str(page))
            self.assertNotIn('<nav class="main-nav"', html, str(page))
            if page.parent.parent == build.DEFAULT_DOCS / "topics":
                slug = page.parent.name
                self.assertIn(f'data-topic-theme="{slug}"', html, str(page))
                self.assertIn('src="../../assets/portal/topic-sync.js"', html, str(page))

    def test_shared_header_css_is_self_contained(self) -> None:
        css = (build.DEFAULT_DOCS / "assets" / "portal-header.css").read_text(encoding="utf-8")
        for token in (
            "--header-font-sans:",
            "font-family: var(--header-font-sans);",
            "font-size: 15px;",
            "line-height: 1.65;",
            ".site-header button,\n.site-header a",
            ".site-header .header-inner",
            ".site-header .main-nav,\n  .site-header .github-link",
            ".site-header .menu-toggle",
        ):
            self.assertIn(token, css, f"missing self-contained header rule: {token}")

    def test_shared_header_js_single_source_defines_nav_labels_and_quiz_font(self) -> None:
        header_js = (build.DEFAULT_DOCS / "assets" / "portal-header.js").read_text(encoding="utf-8")
        for expected in (
            'label: "学ぶ"',
            'label: "調べる"',
            'label: "実務に使う"',
            'label: "研究・動向"',
            'label: "資料を探す"',
            'hash: "#catalog?purpose=learn"',
            'hash: "#catalog?purpose=research"',
            'hash: "#catalog?purpose=practice"',
            'hash: "#catalog?purpose=trends"',
            'hash: "#catalog"',
        ):
            self.assertIn(expected, header_js)

        quiz_css = (build.DEFAULT_DOCS / "quiz" / "quiz.css").read_text(encoding="utf-8")
        self.assertIn('"BIZ UDPGothic"', quiz_css)

    def test_emergency_package_hub_has_all_steps_and_valid_local_links(self) -> None:
        hub_path = build.DEFAULT_DOCS / "topics" / "emergency-package" / "index.html"
        hub_html = hub_path.read_text(encoding="utf-8")
        for expected in (
            'data-topic-theme="emergency-package"',
            'data-topic-collection="course-emergency-package"',
            'src="../../assets/portal/file-guard.js"',
            'id="portal-file-protocol-notice"',
            'src="../../assets/portal/topic-sync.js"',
            'id="role-routes"',
            'id="roadmap"',
            'id="step-1"',
            'id="step-2"',
            'id="step-3"',
            'id="step-4"',
            'id="official-sources"',
            'id="all-resources"',
            'href="../../assets/topic-hub.css"',
        ):
            self.assertIn(expected, hub_html)
        collection = next(c for c in self.catalog["collections"] if c["id"] == "course-emergency-package")
        links = {item["id"]: item["primary_action"]["href"] for item in self.catalog["items"]}
        fallback = hub_html.split('id="all-resources"', 1)[1]
        for item_id in collection["item_ids"]:
            self.assertIn(f'href="../../{links[item_id]}"', fallback)
        for href in re.findall(r'href="([^"]+)"', hub_html):
            if href.startswith(("http://", "https://", "#")):
                continue
            target = (hub_path.parent / href.split("#", 1)[0]).resolve()
            self.assertTrue(target.is_file(), f"broken link in emergency-package hub: {href}")


if __name__ == "__main__":
    unittest.main()
