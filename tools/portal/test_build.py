"""tools/portal/build.py の自己テスト。"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build  # noqa: E402


class PortalBuildTest(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = build.load_catalog(build.DEFAULT_CATALOG)

    def test_production_catalog_is_valid(self) -> None:
        counts = build.validate_catalog(self.catalog, build.DEFAULT_DOCS)
        self.assertEqual(counts["items"], 15)
        self.assertEqual(counts["published_items"], 15)
        self.assertGreaterEqual(counts["roadmap"], 1)
        self.assertGreaterEqual(counts["changelog"], 1)

    def test_rejects_duplicate_item_id(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"].append(copy.deepcopy(broken["items"][0]))
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_unknown_audience(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["audiences"] = ["nonexistent"]
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_missing_local_file(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["primary_action"]["href"] = "training/not-found.html"
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_path_traversal_and_unsafe_urls(self) -> None:
        for bad_href in (
            "../README.md",
            "http://example.com/insecure",
            "javascript:alert(1)",
            "/etc/passwd",
        ):
            broken = copy.deepcopy(self.catalog)
            broken["items"][0]["primary_action"]["href"] = bad_href
            with self.assertRaises(build.ValidationError):
                build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_invalid_date_format(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["updated_at"] = "2026/12/17"
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_rejects_dangling_changelog_reference(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["changelog"][0]["item_id"] = "missing-item-id"
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_inline_json_escapes_script_close(self) -> None:
        payload = {"text": "</script><!-- --> & \u2028\u2029"}
        encoded = build.render_inline_json(payload)
        self.assertNotIn("</script>", encoded)
        self.assertNotIn("<!--", encoded)
        self.assertNotIn("-->", encoded)
        # RFC 8259 有効JSONとして前処理なしでそのまま読み込めること
        self.assertEqual(json.loads(encoded), payload)

    def test_noscript_catalog_escapes_html(self) -> None:
        sample = copy.deepcopy(self.catalog)
        sample["items"][0]["title"] = "<script>alert(1)</script>"
        html_out = build.render_noscript_catalog(sample)
        self.assertNotIn("<script>alert(1)</script>", html_out)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_out)

    def test_template_build_and_check_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            docs_dir = tmp_root / "docs"
            tmpl_dir = tmp_root / "templates"
            (docs_dir / "topics" / "governance").mkdir(parents=True)
            (docs_dir / "topics" / "governance" / "index.html").write_text(
                "<!-- SHARED_HEADER_START --><!-- SHARED_HEADER_END -->\n",
                encoding="utf-8",
            )
            (docs_dir / "guide.html").write_text("ok", encoding="utf-8")
            tmpl_dir.mkdir()
            (tmpl_dir / "index.html.tmpl").write_text(
                "<!doctype html><title>${site_title}</title>"
                "<p>${published_count}</p>"
                '<script src="assets/portal-home.js?v=${portal_home_js_v}" defer></script>'
                "<noscript>${noscript_catalog_html}</noscript>\n",
                encoding="utf-8",
            )
            (tmpl_dir / "portal-header.css").write_text(":root{--max-w:1200px;--header-h:64px;}\n", encoding="utf-8")
            (tmpl_dir / "portal-header.js").write_text("'use strict';\n", encoding="utf-8")
            (tmpl_dir / "portal-home.css").write_text(":root{--accent:#0369a1;}\n", encoding="utf-8")
            (tmpl_dir / "portal-home.js").write_text("'use strict';\n", encoding="utf-8")

            mini_catalog = {
                "schema_version": "1.0",
                "site": {"title": "LG-Security-Lab", "updated_at": "2026-12-18"},
                "taxonomies": {
                    "purposes": [{"id": "learn", "label": "学ぶ"}],
                    "management_categories": [{"id": "training", "label": "研修"}],
                    "types": [{"id": "training", "label": "研修"}],
                    "audiences": [{"id": "general", "label": "一般職員"}],
                    "themes": [
                        {
                            "id": "governance",
                            "label": "法制度",
                            "topic_href": "topics/governance/index.html",
                        }
                    ],
                    "formats": [{"id": "html-view", "label": "HTML閲覧版"}],
                },
                "items": [
                    {
                        "id": "sample-1",
                        "title": "サンプル研修",
                        "summary": "概要テキスト",
                        "purpose": "learn",
                        "management_category": "training",
                        "type": "training",
                        "audiences": ["general"],
                        "theme": "governance",
                        "version": "v1.0",
                        "fiscal_year": "R8",
                        "updated_at": "2026-12-18",
                        "published": True,
                        "formats": ["html-view"],
                        "primary_action": {"label": "開く", "href": "guide.html"},
                        "secondary_actions": [],
                    }
                ],
                "collections": [],
                "roadmap": [],
                "changelog": [],
            }
            cat_path = tmp_root / "catalog.json"
            cat_path.write_text(json.dumps(mini_catalog, ensure_ascii=False), encoding="utf-8")

            rc_before = build.main(
                ["--catalog", str(cat_path), "--templates", str(tmpl_dir), "--docs", str(docs_dir), "--check", "--sync-data"]
            )
            self.assertEqual(rc_before, 1)

            rc_build = build.main(
                ["--catalog", str(cat_path), "--templates", str(tmpl_dir), "--docs", str(docs_dir), "--sync-data"]
            )
            self.assertEqual(rc_build, 0)
            self.assertTrue((docs_dir / "index.html").is_file())
            self.assertTrue((docs_dir / "assets" / "portal-header.css").is_file())
            self.assertTrue((docs_dir / "assets" / "portal-header.js").is_file())
            self.assertTrue((docs_dir / "assets" / "portal-home.css").is_file())
            self.assertTrue((docs_dir / "assets" / "portal-home.js").is_file())
            self.assertTrue((docs_dir / "data" / "catalog.json").is_file())

            rc_after = build.main(
                ["--catalog", str(cat_path), "--templates", str(tmpl_dir), "--docs", str(docs_dir), "--check", "--sync-data"]
            )
            self.assertEqual(rc_after, 0)


    def test_rejects_invalid_cover_style(self) -> None:
        broken = copy.deepcopy(self.catalog)
        broken["items"][0]["cover"] = {"style": 'evil"><script>', "role": "x", "caption": "y"}
        with self.assertRaises(build.ValidationError):
            build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_generated_index_has_single_head_close(self) -> None:
        index_html = (build.DEFAULT_DOCS / "index.html").read_text(encoding="utf-8")
        self.assertEqual(index_html.count("<head>"), 1)
        self.assertEqual(index_html.count("</head>"), 1)

    def test_noscript_includes_secondary_downloads_and_legacy_anchors(self) -> None:
        html_out = build.render_noscript_catalog(self.catalog)
        for expected in (
            'id="categories"',
            'id="training"',
            'id="training-ai-vuln"',
            'id="guides"',
            'id="guide-08"',
            'id="topics"',
            'id="updates"',
            'id="howto"',
            'id="contribute"',
            'download="08_local-government-cybersecurity-governance-guide.md"',
            'download="R8_security_common.html"',
            'href="training/general/2026/README_JA.txt"',
        ):
            self.assertIn(expected, html_out)

    def test_generated_index_has_no_duplicate_ids(self) -> None:
        import re
        index_html = (build.DEFAULT_DOCS / "index.html").read_text(encoding="utf-8")
        # Exclude inline JSON script block
        stripped = re.sub(r'<script id="portal-catalog-data".*?</script>', "", index_html, flags=re.DOTALL)
        ids = re.findall(r'\bid="([^"]+)"', stripped)
        self.assertEqual(len(ids), len(set(ids)), f"Duplicate IDs found: {[x for x in ids if ids.count(x) > 1]}")

    def test_rejects_invalid_cover_image(self) -> None:
        for bad_img in (
            "assets/thumbnails/missing.svg",
            "https://example.com/thumb.png",
            "../README.md",
            "index.html",
            "guides/governance/08_local-government-cybersecurity-governance-guide.md",
        ):
            broken = copy.deepcopy(self.catalog)
            broken["items"][0]["cover"]["image"] = bad_img
            with self.assertRaises(build.ValidationError):
                build.validate_catalog(broken, build.DEFAULT_DOCS)

    def test_generated_index_has_synced_counts_and_ai_hub_links(self) -> None:
        index_html = (build.DEFAULT_DOCS / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("${", index_html)
        self.assertNotIn("整備計画中", index_html)
        self.assertNotIn('id="portal-catalog-data"', index_html)
        self.assertIn('id="portal-file-protocol-notice"', index_html)
        self.assertIn('id="count-purpose-all"', index_html)
        self.assertIn('id="count-purpose-learn"', index_html)
        self.assertIn('id="count-purpose-research"', index_html)
        self.assertIn('id="count-purpose-practice"', index_html)
        self.assertIn('id="count-purpose-trends"', index_html)
        self.assertIn('id="filter-type"', index_html)
        self.assertIn('href="topics/ai-vulnerability/index.html"', index_html)

    def test_ai_vulnerability_hub_has_all_steps_and_valid_local_links(self) -> None:
        import re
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
        hrefs = re.findall(r'href="([^"]+)"', hub_html)
        for href in hrefs:
            if href.startswith(("http://", "https://", "#")):
                continue
            target = (hub_path.parent / href.split("#", 1)[0]).resolve()
            self.assertTrue(target.exists(), f"Broken local link in AI hub: {href} -> {target}")
        # Verify AI hub counts stay in sync with catalog.json (P3-1)
        ai_items = [
            it for it in self.catalog["items"]
            if it.get("published") and it.get("theme") == "ai-vulnerability"
        ]
        self.assertIn(f"全{len(ai_items)}点", hub_html)
        self.assertIn(f"実務ガイド（{sum(1 for it in ai_items if it['type'] == 'guide')}本）", hub_html)
        self.assertIn(f"オフラインWebツール（{sum(1 for it in ai_items if it['type'] == 'tool')}本）", hub_html)
        self.assertIn(f"実践研修スライド（{sum(1 for it in ai_items if it['type'] == 'training')}本）", hub_html)

    def test_build_portal_tracks_catalog_count_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            docs_dir = tmp_root / "docs"
            tmpl_dir = tmp_root / "templates"
            (docs_dir / "topics" / "ai-vulnerability").mkdir(parents=True)
            (docs_dir / "topics" / "ai-vulnerability" / "index.html").write_text(
                "<!-- SHARED_HEADER_START --><!-- SHARED_HEADER_END -->\n",
                encoding="utf-8",
            )
            (docs_dir / "item.html").write_text("ok", encoding="utf-8")
            tmpl_dir.mkdir()
            (tmpl_dir / "index.html.tmpl").write_text(
                "pub=${published_count};tr=${training_count};gu=${guide_count};"
                "tl=${tool_count};rs=${research_count};ai=${theme_ai_vuln_count};"
                "<script src=\"assets/portal-home.js?v=${portal_home_js_v}\"></script><noscript>${noscript_catalog_html}</noscript>\n",
                encoding="utf-8",
            )
            (tmpl_dir / "portal-header.css").write_text(":root{--max-w:1200px;--header-h:64px;}\n", encoding="utf-8")
            (tmpl_dir / "portal-header.js").write_text("'use strict';\n", encoding="utf-8")
            (tmpl_dir / "portal-home.css").write_text("body{}\n", encoding="utf-8")
            (tmpl_dir / "portal-home.js").write_text("'use strict';\n", encoding="utf-8")

            sample = copy.deepcopy(self.catalog)
            base_item = copy.deepcopy(sample["items"][0])
            base_item["primary_action"] = {"label": "開く", "href": "item.html"}
            base_item["secondary_actions"] = []
            base_item.pop("cover", None)

            def make_item(item_id: str, item_type: str, purpose: str, mgmt: str) -> dict:
                it = copy.deepcopy(base_item)
                it.update({
                    "id": item_id,
                    "type": item_type,
                    "purpose": purpose,
                    "management_category": mgmt,
                    "theme": "ai-vulnerability",
                    "published": True,
                })
                return it

            sample["taxonomies"]["themes"] = [
                {"id": "ai-vulnerability", "label": "AI脆弱性診断", "topic_href": "topics/ai-vulnerability/index.html"}
            ]
            sample["items"] = [
                make_item("t1", "training", "learn", "training"),
                make_item("g1", "guide", "research", "guides"),
                make_item("g2", "guide", "research", "guides"),
                make_item("w1", "tool", "practice", "tools"),
                make_item("r1", "research", "trends", "research"),
            ]
            sample["collections"] = []
            sample["changelog"] = []
            cat_path = tmp_root / "catalog.json"
            cat_path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")

            rc = build.main(["--catalog", str(cat_path), "--templates", str(tmpl_dir), "--docs", str(docs_dir)])
            self.assertEqual(rc, 0)
            rendered = (docs_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("pub=5;tr=1;gu=2;tl=1;rs=1;ai=5;", rendered)

    def test_topic_pages_share_unified_header_width_and_new_tab_content_links(self) -> None:
        import re

        portal_header_css = (build.DEFAULT_DOCS / "assets" / "portal-header.css").read_text(encoding="utf-8")
        portal_header_js = (build.DEFAULT_DOCS / "assets" / "portal-header.js").read_text(encoding="utf-8")
        portal_home_css = (build.DEFAULT_DOCS / "assets" / "portal-home.css").read_text(encoding="utf-8")
        portal_css = (build.DEFAULT_DOCS / "assets" / "portal.css").read_text(encoding="utf-8")
        self.assertIn("--max-w: 1200px;", portal_header_css)
        self.assertIn("--header-h: 64px;", portal_header_css)
        self.assertNotIn("--max-w:", portal_home_css)
        self.assertNotIn("--header-h:", portal_home_css)
        self.assertNotIn("--max-w:", portal_css)
        self.assertNotIn("--header-h:", portal_css)
        self.assertIn("menu-toggle", portal_header_js)
        self.assertIn("LGPortalHeader", portal_header_js)

        portal_home_js = (build.DEFAULT_DOCS / "assets" / "portal-home.js").read_text(encoding="utf-8")
        self.assertNotIn('getElementById("menu-toggle")', portal_home_js)
        self.assertNotIn("getElementById('menu-toggle')", portal_home_js)

        index_html = (build.DEFAULT_DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="assets/portal-header.css?v=', index_html)
        self.assertIn('src="assets/portal-header.js?v=', index_html)
        self.assertIn('<span class="hero-line">自治体の情報セキュリティを、</span>', index_html)
        self.assertIn('<span class="hero-line">共に支える。</span>', index_html)
        self.assertIn('id="updates-scroll-box"', index_html)
        self.assertIn('aria-expanded="false"', index_html)
        self.assertIn('aria-controls="updates-scroll-box"', index_html)

        for slug in ("ai-vulnerability", "architecture", "governance", "global-threats"):
            html = (build.DEFAULT_DOCS / "topics" / slug / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="../../assets/portal-header.css"', html, slug)
            self.assertIn('src="../../assets/portal-header.js"', html, slug)
            self.assertIn("<!-- SHARED_HEADER_START -->", html, slug)
            self.assertIn('<header class="site-header">', html, slug)
            self.assertIn('id="menu-toggle"', html, slug)
            self.assertIn('id="mobile-drawer"', html, slug)
            for nav_href in (
                'href="../../index.html#catalog?purpose=learn"',
                'href="../../index.html#catalog?purpose=research"',
                'href="../../index.html#catalog?purpose=practice"',
                'href="../../index.html#catalog?purpose=trends"',
                'href="../../index.html#catalog"',
            ):
                self.assertIn(nav_href, html, f"{slug}: missing {nav_href}")
            for m in re.finditer(
                r'<a\b[^>]*\bhref="\.\./\.\./(?:guides|research|tools|training)/[^"]+\.html(?:#[^"]*)?"[^>]*>',
                html,
            ):
                tag = m.group(0)
                if "download" in tag:
                    continue
                self.assertIn('target="_blank"', tag, f"{slug}: {tag}")
                self.assertIn('rel="noopener"', tag, f"{slug}: {tag}")
            for m in re.finditer(
                r'<a\b[^>]*\bhref="\.\./\.\./(?:guides|research|tools|training)/[^"]+\.html(?:#[^"]*)?"[^>]*target="_blank"[^>]*>(.*?)</a>',
                html,
                flags=re.S,
            ):
                self.assertIn("↗", m.group(1), f"{slug}: missing ↗ in {m.group(0)}")

        quiz_html = (build.DEFAULT_DOCS / "quiz" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="../assets/portal-header.css"', quiz_html)
        self.assertIn('src="../assets/portal-header.js"', quiz_html)
        self.assertIn("<!-- SHARED_HEADER_START -->", quiz_html)
        self.assertIn('<header class="site-header">', quiz_html)
        self.assertIn('href="../index.html#catalog?purpose=learn"', quiz_html)


    def test_rejects_missing_required_template_asset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            docs_dir = tmp_root / "docs"
            tmpl_dir = tmp_root / "templates"
            (docs_dir / "topics" / "governance").mkdir(parents=True)
            (docs_dir / "topics" / "governance" / "index.html").write_text(
                "<!-- SHARED_HEADER_START --><!-- SHARED_HEADER_END -->\n",
                encoding="utf-8",
            )
            (docs_dir / "guide.html").write_text("ok", encoding="utf-8")
            tmpl_dir.mkdir()
            (tmpl_dir / "index.html.tmpl").write_text("${site_title}\n", encoding="utf-8")
            # Intentionally omit portal-header.css / portal-header.js
            (tmpl_dir / "portal-home.css").write_text("body{}\n", encoding="utf-8")
            (tmpl_dir / "portal-home.js").write_text("'use strict';\n", encoding="utf-8")

            mini_catalog = {
                "schema_version": "1.0",
                "site": {"title": "LG-Security-Lab", "updated_at": "2026-12-18"},
                "taxonomies": {
                    "purposes": [{"id": "learn", "label": "学ぶ"}],
                    "management_categories": [{"id": "training", "label": "研修"}],
                    "types": [{"id": "training", "label": "研修"}],
                    "audiences": [{"id": "general", "label": "一般職員"}],
                    "themes": [{"id": "governance", "label": "法制度", "topic_href": "topics/governance/index.html"}],
                    "formats": [{"id": "html-view", "label": "HTML閲覧版"}],
                },
                "items": [{
                    "id": "sample-1", "title": "サンプル", "summary": "概要",
                    "purpose": "learn", "management_category": "training", "type": "training",
                    "audiences": ["general"], "theme": "governance", "version": "v1.0",
                    "fiscal_year": "R8", "updated_at": "2026-12-18", "published": True,
                    "formats": ["html-view"], "primary_action": {"label": "開く", "href": "guide.html"},
                    "secondary_actions": [],
                }],
                "collections": [], "roadmap": [], "changelog": [],
            }
            cat_path = tmp_root / "catalog.json"
            cat_path.write_text(json.dumps(mini_catalog, ensure_ascii=False), encoding="utf-8")

            with self.assertRaises(ValueError):
                build.build_portal(cat_path, tmpl_dir, docs_dir, check=True)
            rc = build.main(["--catalog", str(cat_path), "--templates", str(tmpl_dir), "--docs", str(docs_dir), "--check"])
            self.assertEqual(rc, 1)

    def test_rejects_missing_or_malformed_shared_header_markers(self) -> None:
        bad_variants = [
            "<!doctype html><body>no markers</body>\n",
            "<!-- SHARED_HEADER_END --><!-- SHARED_HEADER_START -->\n",
            "<!-- SHARED_HEADER_START --><!-- SHARED_HEADER_START --><!-- SHARED_HEADER_END -->\n",
        ]
        for bad_html in bad_variants:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_root = Path(tmp)
                docs_dir = tmp_root / "docs"
                tmpl_dir = tmp_root / "templates"
                (docs_dir / "topics" / "governance").mkdir(parents=True)
                (docs_dir / "topics" / "governance" / "index.html").write_text(bad_html, encoding="utf-8")
                (docs_dir / "guide.html").write_text("ok", encoding="utf-8")
                tmpl_dir.mkdir()
                (tmpl_dir / "index.html.tmpl").write_text("${site_title}\n", encoding="utf-8")
                for name in ("portal-header.css", "portal-header.js", "portal-home.css", "portal-home.js"):
                    (tmpl_dir / name).write_text("/* ok */\n", encoding="utf-8")

                mini_catalog = {
                    "schema_version": "1.0",
                    "site": {"title": "LG-Security-Lab", "updated_at": "2026-12-18"},
                    "taxonomies": {
                        "purposes": [{"id": "learn", "label": "学ぶ"}],
                        "management_categories": [{"id": "training", "label": "研修"}],
                        "types": [{"id": "training", "label": "研修"}],
                        "audiences": [{"id": "general", "label": "一般職員"}],
                        "themes": [{"id": "governance", "label": "法制度", "topic_href": "topics/governance/index.html"}],
                        "formats": [{"id": "html-view", "label": "HTML閲覧版"}],
                    },
                    "items": [{
                        "id": "sample-1", "title": "サンプル", "summary": "概要",
                        "purpose": "learn", "management_category": "training", "type": "training",
                        "audiences": ["general"], "theme": "governance", "version": "v1.0",
                        "fiscal_year": "R8", "updated_at": "2026-12-18", "published": True,
                        "formats": ["html-view"], "primary_action": {"label": "開く", "href": "guide.html"},
                        "secondary_actions": [],
                    }],
                    "collections": [], "roadmap": [], "changelog": [],
                }
                cat_path = tmp_root / "catalog.json"
                cat_path.write_text(json.dumps(mini_catalog, ensure_ascii=False), encoding="utf-8")

                with self.assertRaises(ValueError):
                    build.build_portal(cat_path, tmpl_dir, docs_dir, check=True)
                rc = build.main(["--catalog", str(cat_path), "--templates", str(tmpl_dir), "--docs", str(docs_dir), "--check"])
                self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
