"""tools/guides/build.py の単体テスト（SVG安全性・アクセシビリティ・リンク解決・HTML生成）。"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build  # noqa: E402

VALID_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 240" role="img" aria-labelledby="t1">
  <title id="t1">テスト図解</title>
  <rect x="10" y="10" width="620" height="220" rx="8" fill="#ffffff" stroke="#0369a1" stroke-width="2"/>
  <text x="320" y="120" text-anchor="middle" font-size="16" fill="#0b1f3a">サンプル図解</text>
</svg>
"""


class GuideBuildTest(unittest.TestCase):
    def _make_workspace(self, tmp: Path) -> tuple[Path, Path]:
        (tmp / "LICENSE").write_text("CC BY 4.0 / MIT\n", encoding="utf-8")
        guide_dir = tmp / "docs" / "guides" / "sample"
        (guide_dir / "diagrams").mkdir(parents=True)
        return tmp, guide_dir

    def test_embeds_valid_inline_svg_without_p_wrapper(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root, gdir = self._make_workspace(Path(d))
            (gdir / "diagrams" / "sample-flow.svg").write_text(VALID_SVG, encoding="utf-8")
            src = gdir / "01_sample-guide.md"
            src.write_text(
                "# サンプルガイド\n\n## 概要\n\n![サンプル図解のキャプション](./diagrams/sample-flow.svg)\n",
                encoding="utf-8",
            )
            html = build.render_guide_html(src, {src.resolve()}, root)
            self.assertIn('<figure class="diagram-figure">', html)
            self.assertIn("<svg ", html)
            self.assertIn("<figcaption>サンプル図解のキャプション</figcaption>", html)
            self.assertNotIn('<p><figure class="diagram-figure">', html)

    def test_rejects_external_image_and_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root, gdir = self._make_workspace(Path(d))
            (gdir / "diagrams" / "ok.svg").write_text(VALID_SVG, encoding="utf-8")
            for bad_src in (
                "https://example.com/a.svg",
                "http://example.com/a.svg",
                "../outside.svg",
                "./diagrams/../ok.svg",
                "./diagrams/photo.png",
                "/etc/passwd",
                "./diagrams/sub/nested.svg",
            ):
                src = gdir / "01_bad.md"
                src.write_text(f"# テスト\n\n![説明]({bad_src})\n", encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"Should reject {bad_src}"):
                    build.render_guide_html(src, {src.resolve()}, root)

    def test_rejects_empty_alt_caption(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root, gdir = self._make_workspace(Path(d))
            (gdir / "diagrams" / "ok.svg").write_text(VALID_SVG, encoding="utf-8")
            src = gdir / "01_empty_alt.md"
            src.write_text("# テスト\n\n![](./diagrams/ok.svg)\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                build.render_guide_html(src, {src.resolve()}, root)

    def test_rejects_unsafe_svg_contents(self) -> None:
        bad_svgs = [
            # script tag
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img"><title>x</title><script>alert(1)</script></svg>',
            # event handler
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img" onload="alert(1)"><title>x</title></svg>',
            # style tag
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img"><title>x</title><style>body{color:red}</style></svg>',
            # inline style attribute
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img"><title>x</title><rect style="fill:red" width="10" height="10"/></svg>',
            # external href
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img"><title>x</title><use href="https://evil.example/a.svg#x"/></svg>',
            # foreignObject
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img"><title>x</title><foreignObject><div/></foreignObject></svg>',
            # DOCTYPE / ENTITY
            '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img"><title>x</title></svg>',
            # missing role="img"
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><title>x</title></svg>',
            # missing title / aria-label
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" role="img"><rect width="10" height="10"/></svg>',
            # missing viewBox
            '<svg xmlns="http://www.w3.org/2000/svg" role="img"><title>x</title></svg>',
        ]
        with tempfile.TemporaryDirectory() as d:
            root, gdir = self._make_workspace(Path(d))
            for idx, svg_code in enumerate(bad_svgs):
                svg_file = gdir / "diagrams" / f"bad-{idx}.svg"
                svg_file.write_text(svg_code, encoding="utf-8")
                src = gdir / "01_bad_svg.md"
                src.write_text(f"# テスト\n\n![テスト](./diagrams/bad-{idx}.svg)\n", encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"Should reject bad SVG #{idx}"):
                    build.render_guide_html(src, {src.resolve()}, root)

    def test_rewrites_cross_guide_and_repo_markdown_links(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root, gdir = self._make_workspace(Path(d))
            other_dir = root / "docs" / "guides" / "other"
            other_dir.mkdir(parents=True)
            (root / "planning").mkdir(parents=True)
            (root / "planning" / "policy.md").write_text("# Policy\n", encoding="utf-8")
            g1 = gdir / "01_a.md"
            g2 = other_dir / "02_b.md"
            g1.write_text(
                "# A\n\n[他ガイド](../other/02_b.md) / [方針](../../../planning/policy.md)\n",
                encoding="utf-8",
            )
            g2.write_text("# B\n", encoding="utf-8")
            html = build.render_guide_html(g1, {g1.resolve(), g2.resolve()}, root)
            self.assertIn('href="../other/02_b.html"', html)
            self.assertIn('href="https://github.com/LGUG-jp/lg-security-lab/blob/main/planning/policy.md"', html)

    def test_production_guides_build_cleanly(self) -> None:
        sources = build.discover_sources()
        self.assertEqual(len(sources), 8)
        self.assertEqual([s.name[:2] for s in sources], ["01", "02", "03", "04", "05", "06", "07", "08"])


if __name__ == "__main__":
    unittest.main()
