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

    def test_rejects_malformed_shared_header_markers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs_dir = Path(tmp) / "docs"
            for rel in build.REQUIRED_PORTAL_ASSETS:
                target = docs_dir / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("// ok\n", encoding="utf-8")
            (docs_dir / "index.html").write_text(
                (build.DEFAULT_DOCS / "index.html").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            gov = docs_dir / "topics" / "governance" / "index.html"
            gov.parent.mkdir(parents=True, exist_ok=True)
            gov.write_text("<html><body>no markers</body></html>", encoding="utf-8")
            with self.assertRaises(build.ValidationError):
                build.validate_portal_files(docs_dir)

    def test_ai_vulnerability_hub_has_all_steps_and_valid_local_links(self) -> None:
        hub_path = build.DEFAULT_DOCS / "topics" / "ai-vulnerability" / "index.html"
        hub_html = hub_path.read_text(encoding="utf-8")
        for expected in (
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

    def test_topic_and_quiz_pages_share_unified_header_assets(self) -> None:
        for slug in ("ai-vulnerability", "architecture", "governance", "global-threats"):
            html = (build.DEFAULT_DOCS / "topics" / slug / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="../../assets/portal-header.css"', html, slug)
            self.assertIn('src="../../assets/portal-header.js"', html, slug)
            self.assertIn('<header class="site-header">', html, slug)
        quiz_html = (build.DEFAULT_DOCS / "quiz" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="../assets/portal-header.css"', quiz_html)
        self.assertIn('src="../assets/portal-header.js"', quiz_html)
        self.assertIn('<header class="site-header">', quiz_html)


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

    def test_all_shared_header_pages_have_identical_nav_labels_and_base_font(self) -> None:
        pages = (
            build.DEFAULT_DOCS / "index.html",
            build.DEFAULT_DOCS / "quiz" / "index.html",
            build.DEFAULT_DOCS / "topics" / "ai-vulnerability" / "index.html",
            build.DEFAULT_DOCS / "topics" / "architecture" / "index.html",
            build.DEFAULT_DOCS / "topics" / "global-threats" / "index.html",
            build.DEFAULT_DOCS / "topics" / "governance" / "index.html",
        )
        expected_labels = ["学ぶ", "調べる", "実務に使う", "研究・動向", "資料を探す"]
        for page in pages:
            html = page.read_text(encoding="utf-8")
            m = re.search(r'<nav class="main-nav"[^>]*>(.*?)</nav>', html, re.S)
            self.assertIsNotNone(m, f"missing .main-nav in {page}")
            labels = [
                re.sub(r"<[^>]+>", "", raw).strip()
                for raw in re.findall(r'<(?:a|button)[^>]*class="nav-btn"[^>]*>(.*?)</(?:a|button)>', m.group(1), re.S)
            ]
            self.assertEqual(labels, expected_labels, f"nav labels mismatch in {page}")

        quiz_css = (build.DEFAULT_DOCS / "quiz" / "quiz.css").read_text(encoding="utf-8")
        self.assertIn('"BIZ UDPGothic"', quiz_css)

if __name__ == "__main__":
    unittest.main()
