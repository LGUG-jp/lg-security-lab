#!/usr/bin/env python3
"""tools/slides/build.py と共通スライド基盤の自動テスト。"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.slides import build as slide_build
from tools.slides.assets import catalog

ROOT = Path(__file__).resolve().parents[2]
STARTER_SRC = ROOT / "tools/slides/starter/deck.src.html"
STARTER_OUT = ROOT / "tools/slides/starter/starter_view.html"
PATTERNS_SRC = ROOT / "tools/slides/patterns/patterns.src.html"
PATTERNS_OUT = ROOT / "tools/slides/patterns/patterns_view.html"
NEWCOMER_SRC = ROOT / "tools/slides/patterns/newcomer.src.html"
NEWCOMER_OUT = ROOT / "tools/slides/patterns/newcomer_view.html"
PUB_V11_SRC = ROOT / "docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training.src.html"
PUB_V11_OUT = ROOT / "docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training_view.html"
PUB_V11_EDIT = ROOT / "docs/training/topics/ai-vulnerability/2026/ai-vulnerability-training.html"
EDITOR_JS = slide_build.SCRIPTS_DIR / "editor.js"
MGMT_SRC = slide_build.ROOT / "docs/training/management/2026/R8_management.src.html"
MGMT_VIEW_OUT = slide_build.ROOT / "docs/training/management/2026/R8_management_view.html"
MGMT_EDIT_OUT = slide_build.ROOT / "docs/training/management/2026/R8_management.html"
VIEWER_JS = ROOT / "tools/slides/scripts/viewer.js"
EXERCISES_JS = ROOT / "tools/slides/scripts/exercises.js"


def make_min_manuscript(body: str, meta_extra: str = "") -> str:
    return (
        '<script type="application/json" id="deck-meta">\n'
        "{\n"
        '  "title": "テスト教材",\n'
        '  "theme": "general",\n'
        '  "material_version": "v1.2",\n'
        '  "reference_date": "2026年12月19日",\n'
        '  "license_content": "CC BY 4.0",\n'
        '  "license_code": "MIT License"'
        f"{meta_extra}\n"
        "}\n"
        "</script>\n"
        f"{body}\n"
    )


class SlideBuilderTests(unittest.TestCase):
    def test_catalog_matches_assets_and_builds_inline(self) -> None:
        self.assertEqual(catalog.render(), (catalog.ROOT / "catalog.html").read_text(encoding="utf-8"))
        figures = [catalog.read_svg(path)[1] for path in sorted(catalog.ROOT.glob("*/*.svg"))]
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "figures.src.html"
            body = '<section class="slide" id="sample">' + "".join(figures) + "</section>"
            src.write_text(make_min_manuscript(body), encoding="utf-8")
            for editable in (False, True):
                deck = slide_build.build_deck(src, editable=editable)
                for svg in figures:
                    self.assertIn(svg, deck)

    def test_starter_deterministic_and_check(self) -> None:
        first = slide_build.build_deck(STARTER_SRC)
        second = slide_build.build_deck(STARTER_SRC)
        self.assertEqual(
            hashlib.sha256(first.encode("utf-8")).hexdigest(),
            hashlib.sha256(second.encode("utf-8")).hexdigest(),
        )
        # Generated starter_view.html must match --check
        rc = slide_build.main(["--check", str(STARTER_SRC), "-o", str(STARTER_OUT)])
        self.assertEqual(rc, 0)
        for src, out in ((PATTERNS_SRC, PATTERNS_OUT), (NEWCOMER_SRC, NEWCOMER_OUT)):
            with self.subTest(src=src):
                self.assertEqual(slide_build.main(["--check", str(src), "-o", str(out)]), 0)

    def test_check_fails_when_output_tampered(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.html"
            rc = slide_build.main([str(STARTER_SRC), "-o", str(out)])
            self.assertEqual(rc, 0)
            self.assertEqual(slide_build.main(["--check", str(STARTER_SRC), "-o", str(out)]), 0)
            out.write_text(out.read_text(encoding="utf-8") + "\n<!-- edited -->\n", encoding="utf-8")
            self.assertEqual(slide_build.main(["--check", str(STARTER_SRC), "-o", str(out)]), 1)

    def test_versions_and_csp_embedded_separately(self) -> None:
        built = slide_build.build_deck(STARTER_SRC)
        self.assertIn('<meta name="lgsl-material-version" content="v0.1">', built)
        self.assertIn(
            f'<meta name="lgsl-foundation-version" content="{slide_build.FOUNDATION_VERSION}">',
            built,
        )
        self.assertIn('http-equiv="Content-Security-Policy"', built)
        self.assertIn("default-src 'none'", built)
        self.assertIn("GENERATED FILE — DO NOT EDIT DIRECTLY.", built)

    def test_rejects_inline_event_handler(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "bad.src.html"
            src.write_text(
                make_min_manuscript('<section class="slide"><button onclick="alert(1)">x</button></section>'),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                slide_build.build_deck(src)

    def test_rejects_external_assets_and_script(self) -> None:
        bad_bodies = [
            '<section class="slide"><img src="https://example.com/a.png" alt="x"></section>',
            '<section class="slide"><script>alert(1)</script></section>',
            '<section class="slide"><a href="javascript:alert(1)">x</a></section>',
            '<section class="slide"><div style="background:url(https://example.com/bg.png)">x</div></section>',
        ]
        with tempfile.TemporaryDirectory() as td:
            for idx, body in enumerate(bad_bodies):
                src = Path(td) / f"bad_{idx}.src.html"
                src.write_text(make_min_manuscript(body), encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"Should reject: {body}"):
                    slide_build.build_deck(src)

    def test_rejects_inaccessible_svg_and_allows_accessible_or_decorative(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad_svg.src.html"
            bad.write_text(
                make_min_manuscript('<section class="slide"><svg viewBox="0 0 10 10"><rect width="10" height="10"/></svg></section>'),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                slide_build.build_deck(bad)

            bad_rel = Path(td) / "bad_rel.src.html"
            bad_rel.write_text(
                make_min_manuscript(
                    '<style id="deck-style">.bg { background: url(./local.png); }</style>'
                    '<section class="slide"><p>ng</p></section>'
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                slide_build.build_deck(bad_rel)

            ok_frag = Path(td) / "ok_frag.src.html"
            ok_frag.write_text(
                make_min_manuscript(
                    '<style id="deck-style">.g { fill: url(#hero-glow); }</style>'
                    '<section class="slide"><p>ok</p></section>'
                ),
                encoding="utf-8",
            )
            self.assertIn("url(#hero-glow)", slide_build.build_deck(ok_frag))

            good = Path(td) / "good_svg.src.html"
            good.write_text(
                make_min_manuscript(
                    '<section class="slide">'
                    '<svg viewBox="0 0 10 10" role="img" aria-labelledby="t1"><title id="t1">図</title><rect width="10" height="10"/></svg>'
                    '<svg viewBox="0 0 10 10" aria-hidden="true"><rect width="10" height="10"/></svg>'
                    "</section>"
                ),
                encoding="utf-8",
            )
            built = slide_build.build_deck(good)
            self.assertIn("<title id=\"t1\">図</title>", built)

    def test_rejects_invalid_theme(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "bad_theme.src.html"
            src.write_text(
                make_min_manuscript('<section class="slide"><p>ok</p></section>').replace('"general"', '"unknown"'),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                slide_build.build_deck(src)

    def test_script_syntax(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not available")
        for script in (VIEWER_JS, EDITOR_JS, EXERCISES_JS):
            with self.subTest(script=script.name):
                res = subprocess.run([node, "--check", str(script)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_print_and_study_sync_guards(self) -> None:
        built = slide_build.build_deck(STARTER_SRC)
        self.assertIn(".layer-item.is-focus", built)
        self.assertIn(".svg-layer.is-lit", built)
        self.assertIn("scrollY: window.scrollY", built)
        self.assertIn("getInitialStep(", built)
        self.assertNotIn('e.key === "n"', built)
        self.assertNotIn('e.key === "m"', built)
        self.assertIn('data-density="spacious"', built)
        self.assertIn('data-density="compact"', built)
        self.assertIn('data-show-layout-labels="true"', built)
        self.assertIn('el.inert = !visible', built)
        self.assertIn('data-compose="fill"', built)
        self.assertIn('class="print-rights-sheet"', built)

    def test_published_ai_vuln_hides_layout_labels_and_uses_density(self) -> None:
        built = slide_build.build_deck(PUB_V11_SRC)
        self.assertIn('data-show-layout-labels="false"', built)
        for label in ("Comparison型", "Split型", "Process型", "Statement型", "Scenario型", "Explanation型", "Reference型"):
            self.assertNotIn(label, built)
        self.assertIn("@layer deck {", built)
        self.assertIn('id="s23" data-compose="fill"', built)

    def test_published_ai_vuln_deterministic(self) -> None:
        first = slide_build.build_deck(PUB_V11_SRC)
        second = slide_build.build_deck(PUB_V11_SRC)
        self.assertEqual(
            hashlib.sha256(first.encode("utf-8")).hexdigest(),
            hashlib.sha256(second.encode("utf-8")).hexdigest(),
        )
        rc = slide_build.main(["--check", str(PUB_V11_SRC), "-o", str(PUB_V11_OUT)])
        self.assertEqual(rc, 0)
        items = json.loads((ROOT / "docs/data/catalog.json").read_text(encoding="utf-8"))["items"]
        version = next(item["version"] for item in items if item["id"] == "training-ai-vuln-2026")
        self.assertIn(f'<meta name="lgsl-material-version" content="{version}">', first)
        self.assertIn(f'<meta name="lgsl-foundation-version" content="{slide_build.FOUNDATION_VERSION}">', first)
        self.assertIn('data-show-layout-labels="false"', first)
        self.assertEqual(len(re.findall(r'<section\b[^>]*class="[^"]*\bslide\b', first)), 25)
        self.assertEqual(len(re.findall(r'\bdata-note="[^"]+"', first)), 25)
        self.assertGreaterEqual(len(re.findall(r'<svg\b[^>]*\brole="img"', first)), 7)



    def test_deck_style_extracted_into_layer_and_blocks_external_urls(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "deck.src.html"
            src.write_text(
                make_min_manuscript(
                    '<style id="deck-style">.custom-box { padding: 24px; }</style>'
                    '<section class="slide"><div class="custom-box">ok</div></section>'
                ),
                encoding="utf-8",
            )
            built = slide_build.build_deck(src)
            self.assertIn("@layer deck {", built)
            self.assertIn(".custom-box { padding: 24px; }", built)
            self.assertNotIn('id="deck-style"', built)

            bad = Path(td) / "bad.src.html"
            bad.write_text(
                make_min_manuscript(
                    '<style id="deck-style">body { background: url(https://evil.example/a.png); }</style>'
                    '<section class="slide"><p>ng</p></section>'
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                slide_build.build_deck(bad)



    def test_watch_helpers_and_mutual_exclusion_with_check(self) -> None:
        targets = slide_build.watch_targets(STARTER_SRC)
        self.assertIn(STARTER_SRC, targets)
        self.assertIn(slide_build.TEMPLATE_PATH, targets)
        self.assertIn(VIEWER_JS, targets)
        snap = slide_build.snapshot_mtimes(targets)
        self.assertTrue(all(v > 0 for v in snap.values()))
        rc = slide_build.main(["--check", "--watch", str(STARTER_SRC), "-o", str(STARTER_OUT)])
        self.assertEqual(rc, 2)


    def test_management_view_and_editable_deterministic(self) -> None:
        view_first = slide_build.build_deck(MGMT_SRC)
        view_second = slide_build.build_deck(MGMT_SRC)
        self.assertEqual(
            hashlib.sha256(view_first.encode("utf-8")).hexdigest(),
            hashlib.sha256(view_second.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(slide_build.main(["--check", str(MGMT_SRC), "-o", str(MGMT_VIEW_OUT)]), 0)
        self.assertEqual(len(re.findall(r'<section\b[^>]*class="[^"]*\bslide\b', view_first)), 21)
        self.assertEqual(len(re.findall(r'\bdata-note="[^"]+"', view_first)), 21)
        self.assertGreaterEqual(len(re.findall(r'<svg\b[^>]*\brole="img"', view_first)), 12)
        self.assertIn("data-toggle-target", view_first)
        self.assertIn("@yu-k5", view_first)
        self.assertNotIn("data-editor-only", view_first)

        edit_first = slide_build.build_deck(MGMT_SRC, editable=True)
        edit_second = slide_build.build_deck(MGMT_SRC, editable=True)
        self.assertEqual(
            hashlib.sha256(edit_first.encode("utf-8")).hexdigest(),
            hashlib.sha256(edit_second.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(
            slide_build.main(["--check", "--editable", str(MGMT_SRC), "-o", str(MGMT_EDIT_OUT)]),
            0,
        )
        self.assertIn('id="btn-edit"', edit_first)
        self.assertIn('id="editor-bar"', edit_first)
        self.assertIn("serializeDocument", edit_first)
        self.assertIn("el.childElementCount > 0", edit_first)
        self.assertIn("syncSlideTitles", edit_first)
        self.assertIn(".is-focus, .is-lit, .is-dim", edit_first)
        self.assertIn("data-editor-only", edit_first)
        self.assertIn(".print-rights-sheet [data-change]", edit_first)
        self.assertEqual(edit_first.count("<p data-change></p>"), 2)
        self.assertNotIn('key === "e"', edit_first)
        self.assertIn(EDITOR_JS, slide_build.watch_targets(MGMT_SRC, editable=True))


    def test_general_view_and_editable_deterministic(self) -> None:
        src = ROOT / "docs/training/general/2026/R8_security_common.src.html"
        view_out = ROOT / "docs/training/general/2026/R8_security_common_view.html"
        edit_out = ROOT / "docs/training/general/2026/R8_security_common.html"
        self.assertEqual(slide_build.main(["--check", str(src), "-o", str(view_out)]), 0)
        self.assertEqual(slide_build.main(["--check", "--editable", str(src), "-o", str(edit_out)]), 0)
        built = slide_build.build_deck(src)
        self.assertEqual(len(re.findall(r'<section\b[^>]*class="[^"]*\bslide\b', built)), 21)
        self.assertIn('class="print-rights-sheet"', built)
        self.assertIn('@yu-k5', built)


if __name__ == "__main__":
    unittest.main()
