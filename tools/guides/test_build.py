"""tools/guides/build.py の単体テスト（許可リストSVG埋め込み・リンク解決・再現性）。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from build import (
    discover_sources,
    load_and_validate_svg,
    render_guide_html,
)

VALID_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 240" role="img" aria-labelledby="t1">
  <title id="t1">テスト図解</title>
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="#0f2942"/>
    </marker>
  </defs>
  <rect x="10" y="10" width="700" height="220" rx="8" fill="#ffffff" stroke="#0f2942" stroke-width="2"/>
  <line x1="60" y1="120" x2="200" y2="120" stroke="#0f2942" stroke-width="2" marker-end="url(#arr)"/>
  <text x="360" y="120" text-anchor="middle" font-size="14" fill="#0f2942">テストラベル</text>
</svg>
"""


class GuideBuildTest(unittest.TestCase):
    def _make_temp_repo(self) -> tuple[tempfile.TemporaryDirectory, Path]:
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        (root / "LICENSE").write_text("CC BY 4.0 Test License", encoding="utf-8")
        (root / "planning").mkdir(parents=True)
        (root / "planning" / "research-policy.md").write_text("# Policy\n", encoding="utf-8")
        (root / "lab").mkdir(parents=True)
        (root / "lab" / "sample.py").write_text("print('ok')\n", encoding="utf-8")
        (root / "lab" / "data.json").write_text("{}\n", encoding="utf-8")
        return tmp, root

    def test_valid_inline_svg_embedded_and_reserialized_without_p_wrapper(self):
        tmp, root = self._make_temp_repo()
        with tmp:
            gdir = root / "docs" / "guides" / "sample"
            (gdir / "diagrams").mkdir(parents=True)
            (gdir / "diagrams" / "01-flow.svg").write_text(VALID_SVG, encoding="utf-8")
            md_path = gdir / "01_sample-guide.md"
            md_path.write_text(
                "# サンプルガイド\n\n![サンプル図解の説明](./diagrams/01-flow.svg)\n\n本文です。\n",
                encoding="utf-8",
            )
            html = render_guide_html(md_path, {md_path.resolve()}, root)
            self.assertIn('<figure class="diagram-figure">', html)
            self.assertIn('<div class="diagram-canvas" tabindex="0"', html)
            self.assertIn('xmlns="http://www.w3.org/2000/svg"', html)
            self.assertIn("<figcaption>サンプル図解の説明</figcaption>", html)
            self.assertIn("テストラベル", html)
            self.assertNotIn("<p><figure", html)
            self.assertNotIn("</figure></p>", html)

    def test_rejects_external_and_traversal_image_paths(self):
        tmp, root = self._make_temp_repo()
        with tmp:
            gdir = root / "docs" / "guides" / "sample"
            (gdir / "diagrams").mkdir(parents=True)
            (gdir / "diagrams" / "ok.svg").write_text(VALID_SVG, encoding="utf-8")
            bad_cases = [
                "https://example.com/a.svg",
                "http://example.com/a.svg",
                "../outside.svg",
                "./diagrams/../ok.svg",
                "./diagrams/sub/nested.svg",
                "./diagrams/photo.png",
                "/etc/passwd",
            ]
            for src in bad_cases:
                md_path = gdir / "01_bad.md"
                md_path.write_text(f"# テスト\n\n![図解]({src})\n", encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"should reject {src}"):
                    render_guide_html(md_path, {md_path.resolve()}, root)

    def test_rejects_empty_alt_caption(self):
        tmp, root = self._make_temp_repo()
        with tmp:
            gdir = root / "docs" / "guides" / "sample"
            (gdir / "diagrams").mkdir(parents=True)
            (gdir / "diagrams" / "01-flow.svg").write_text(VALID_SVG, encoding="utf-8")
            md_path = gdir / "01_noalt.md"
            md_path.write_text("# テスト\n\n![](./diagrams/01-flow.svg)\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                render_guide_html(md_path, {md_path.resolve()}, root)

    def test_rejects_unsafe_non_allowlisted_and_inaccessible_svgs(self):
        tmp, root = self._make_temp_repo()
        with tmp:
            ddir = root / "diagrams"
            ddir.mkdir()
            bad_svgs = {
                "script.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><script>alert(1)</script></svg>',
                "onload.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x" onload="alert(1)"/>',
                "style_attr.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><rect x="0" y="0" width="5" height="5" style="fill:red"/></svg>',
                "style_tag.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><style>rect{fill:red}</style></svg>',
                "foreign.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><foreignObject/></svg>',
                "xhtml_ns.svg": '<svg xmlns="http://www.w3.org/2000/svg" xmlns:h="http://www.w3.org/1999/xhtml" viewBox="0 0 10 10" role="img" aria-label="x"><h:div>bad</h:div></svg>',
                "unlisted_elem.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><use href="#a"/></svg>',
                "unlisted_attr.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><rect x="0" y="0" width="5" height="5" data-x="1"/></svg>',
                "ext_url.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><rect x="0" y="0" width="5" height="5" fill="url(https://evil.example/a)"/></svg>',
                "dangling_ref.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><line x1="0" y1="0" x2="5" y2="5" marker-end="url(#missing)"/></svg>',
                "dangling_aria.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-labelledby="missing"><rect x="0" y="0" width="5" height="5"/></svg>',
                "dup_id.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><rect id="a" x="0" y="0" width="5" height="5"/><rect id="a" x="1" y="1" width="5" height="5"/></svg>',
                "comment.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><!-- comment --><rect x="0" y="0" width="5" height="5"/></svg>',
                "cdata.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><title><![CDATA[x]]></title></svg>',
                "doctype.svg": '<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"/>',
                "no_ns.svg": '<svg viewBox="0 0 10 10" role="img" aria-label="x"><rect x="0" y="0" width="5" height="5"/></svg>',
                "no_viewbox.svg": '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="x"/>',
                "no_role.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" aria-label="x"/>',
                "no_title.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img"/>',
                "bad_transform.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img" aria-label="x"><g transform="matrix(1,0,0,1,0,0)"/></svg>',
            }
            for fname, content in bad_svgs.items():
                p = ddir / fname
                p.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"should reject {fname}"):
                    load_and_validate_svg(p, ddir)

    def test_cross_guide_and_repo_markdown_link_rewriting(self):
        tmp, root = self._make_temp_repo()
        with tmp:
            g1_dir = root / "docs" / "guides" / "architecture"
            g2_dir = root / "docs" / "guides" / "governance"
            g1_dir.mkdir(parents=True)
            g2_dir.mkdir(parents=True)
            g1 = g1_dir / "07_arch.md"
            g2 = g2_dir / "08_gov.md"
            g1.write_text(
                "# アーキテクチャ\n\n[ガバナンス](../governance/08_gov.md) / [方針](../../../planning/research-policy.md) / [スクリプト](../../../lab/sample.py) / [JSON](../../../lab/data.json)\n",
                encoding="utf-8",
            )
            g2.write_text("# ガバナンス\n", encoding="utf-8")
            html = render_guide_html(g1, {g1.resolve(), g2.resolve()}, root)
            self.assertIn('href="../governance/08_gov.html"', html)
            self.assertIn(
                'href="https://github.com/LGUG-jp/lg-security-lab/blob/main/planning/research-policy.md"',
                html,
            )
            self.assertIn(
                'href="https://github.com/LGUG-jp/lg-security-lab/blob/main/lab/sample.py"',
                html,
            )
            self.assertIn(
                'href="https://github.com/LGUG-jp/lg-security-lab/blob/main/lab/data.json"',
                html,
            )
            bad = g1_dir / "07_bad_link.md"
            bad.write_text("# テスト\n\n[外部](../../../../etc/passwd.json)\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                render_guide_html(bad, {bad.resolve()}, root)

    def test_discovers_all_guides(self):
        sources = discover_sources()
        numbers = [s.name[:2] for s in sources]
        self.assertEqual(numbers, ["01", "01", "02", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19"])

    def test_favicon_embedding_normalizes_crlf_and_prefers_root_dir(self):
        import base64

        tmp, root = self._make_temp_repo()
        with tmp:
            g_dir = root / "docs" / "guides" / "sample"
            g_dir.mkdir(parents=True)
            g = g_dir / "01_sample.md"
            g.write_text("# サンプル\n\n## 本文\n\nテスト\n", encoding="utf-8")
            fav = root / "docs" / "favicon.svg"
            svg_lf = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">\n<rect width="8" height="8"/>\n</svg>\n'
            fav.write_bytes(svg_lf.encode("utf-8"))
            html_lf = render_guide_html(g, {g.resolve()}, root)
            fav.write_bytes(svg_lf.replace("\n", "\r\n").encode("utf-8"))
            html_crlf = render_guide_html(g, {g.resolve()}, root)
            self.assertEqual(html_lf, html_crlf)
            expected_b64 = base64.b64encode(svg_lf.encode("utf-8")).decode("ascii")
            self.assertIn(f'href="data:image/svg+xml;base64,{expected_b64}"', html_crlf)

    def test_renders_lead_summary_cards_and_doc_meta(self):
        tmp, root = self._make_temp_repo()
        with tmp:
            g_dir = root / "docs" / "guides" / "sample"
            g_dir.mkdir(parents=True)
            g = g_dir / "01_sample.md"
            g2 = g_dir / "02_other.md"
            g2.write_text("# 他ガイド\n", encoding="utf-8")
            g.write_text(
                "# サンプル実務ガイド\n\n"
                "> **版・情報基準日**：第1.0版 ／ 2026年12月26日\n\n"
                "**最初の15分で確認すること（実務提案）**\n\n"
                "**何が分かったか**　結論Aが分かりました。\n\n"
                "**自治体にどう関係するか**　主管課の確認が漏れると対応が遅れます。\n\n"
                "**明日から何をすればよいか**　[他ガイド](02_other.md)を開いて確認します。\n\n"
                "**作成できる成果物**　確認記録メモ。\n\n"
                "## 1. 本文\n\n詳細です。\n",
                encoding="utf-8",
            )
            html = render_guide_html(g, {g.resolve(), g2.resolve()}, root)
            self.assertIn('<div class="doc-meta">', html)
            self.assertIn('<section class="lead-summary">', html)
            self.assertIn('<h2 id="lead-summary" class="lead-summary-title">この記事の要点</h2>', html)
            self.assertIn('<p class="lead-summary-kicker">最初の15分で確認すること（実務提案）</p>', html)
            self.assertIn('summary-card--finding', html)
            self.assertIn('summary-card--impact', html)
            self.assertIn('summary-card--action', html)
            self.assertIn('<span class="summary-step" aria-hidden="true">01</span><span>何が分かったか</span>', html)
            self.assertIn('<a href="02_other.html">他ガイド</a>', html)
            self.assertIn('<div class="summary-deliverable"><h3 class="summary-deliverable-title">作成できる成果物</h3><p>確認記録メモ。</p></div>', html)
            self.assertIn('<li class="level-2"><a href="#lead-summary">この記事の要点</a></li>\n<li class="level-2"><a href="#section-1">1. 本文</a></li>', html)

    def test_renders_lead_summary_with_bullet_list_deliverables(self):
        tmp, root = self._make_temp_repo()
        with tmp:
            g_dir = root / "docs" / "guides" / "sample"
            g_dir.mkdir(parents=True)
            g = g_dir / "01_sample.md"
            g.write_text(
                "# サンプル研究\n\n"
                "**何が分かったか**　事実1。\n\n"
                "**自治体にどう関係するか**　影響1。\n\n"
                "**明日から何をすればよいか**　行動1。\n\n"
                "**作成できる成果物**\n"
                "- 成果物A\n"
                "- 成果物B\n\n"
                "## 1. 詳細\n",
                encoding="utf-8",
            )
            html = render_guide_html(g, {g.resolve()}, root)
            self.assertNotIn('<div class="doc-meta">', html)
            self.assertNotIn('<p class="lead-summary-kicker">', html)
            self.assertIn('<div class="summary-deliverable"><h3 class="summary-deliverable-title">作成できる成果物</h3><ul>\n<li>成果物A</li>\n<li>成果物B</li>\n</ul>\n</div>', html)


if __name__ == "__main__":
    unittest.main()
