#!/usr/bin/env python3
"""check_visual_regression.py 自体の正常系・異常系回帰テスト。

公開済み教材を変更せず、一時ディレクトリ内のテスト用HTMLを使って
以下を検証する:
  1. 正常な教材 -> PASS（終了コード0）
  2. 本文のはみ出し -> FAIL
  3. スライド遷移の不具合（非表示・is-active不一致） -> FAIL
  4. 段階表示（data-step）の不具合 -> FAIL
  5. SVGの描画サイズ0（本体0x0／内部要素0x0） -> FAIL
  6. JavaScript例外 -> FAIL
  7. 外部通信の試行 -> FAIL かつ実際に通信遮断（ローカルプローブ受信0件）
  8. 対象外 file:// ローカルファイル参照の試行 -> FAIL かつ遮断
  9. 極端な余白 -> WARN（通常終了コード0 / --strict で終了コード1）
 10. URL分類・WebSocketハンドシェイク検証の単体テスト
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import build as slide_build  # noqa: E402
import check_visual_regression as cvr  # noqa: E402

ALLOW_NO_SANDBOX = os.environ.get("SLIDES_TEST_SANDBOX") != "1"


def _build_temp_deck(
    tmpdir: Path,
    name: str,
    slides_html: str,
    extra_js: str = "",
    post_html_inject: str = "",
) -> Path:
    src = tmpdir / f"{name}.src.html"
    out = tmpdir / f"{name}.html"
    meta = {
        "title": f"テスト用教材（{name}）",
        "theme": "ai-vuln",
        "allow_theme_switch": False,
        "show_layout_labels": False,
        "badge_text": "Test",
        "footer_left": "テスト用架空教材",
        "material_version": "1.0.0",
        "reference_date": "2026-04-01",
        "license_content": "CC BY 4.0",
        "license_code": "MIT",
        "sources": [
            {"title": "テスト用架空資料", "detail": "表示回帰チェッカーのテスト専用"}
        ],
    }
    src.write_text(
        f'<script type="application/json" id="deck-meta">\n'
        f"{json.dumps(meta, ensure_ascii=False, indent=2)}\n"
        f"</script>\n"
        f"{slides_html}\n",
        encoding="utf-8",
    )
    rc = slide_build.main([str(src), "-o", str(out)])
    assert rc == 0, f"build failed: {rc}"
    if post_html_inject or extra_js:
        html = out.read_text(encoding="utf-8")
        if post_html_inject:
            html = html.replace("</main>", f"{post_html_inject}\n</main>", 1)
        if extra_js:
            html = html.replace("</body>", f"<script>{extra_js}</script>\n</body>", 1)
        out.write_text(html, encoding="utf-8")
    return out


NORMAL_SLIDES = """
<section class="slide layout-hero is-active" id="t01" data-title="表紙">
  <div class="hero-grid">
    <div>
      <span class="hero-eyebrow">TEST DECK</span>
      <h1 class="hero-title">テスト用スライド<span class="accent-line">正常系見本</span></h1>
      <p class="hero-sub">表示回帰チェッカーの正常系テスト用スライドです。</p>
    </div>
  </div>
</section>
<section class="slide" id="t02" data-title="段階表示テスト">
  <header class="slide-head">
    <div class="slide-kicker">STEP TEST</div>
    <h2 class="slide-title">段階表示と十分な本文領域を持つスライド</h2>
  </header>
  <div class="slide-body">
    <div style="display:grid; gap:20px; padding:28px; background:#f8fafc; border-radius:12px;">
      <p data-step="1" style="font-size:24px; margin:0;">第1段階：初期表示される項目です。</p>
      <p data-step="2" style="font-size:24px; margin:0;">第2段階：1回目の次へで表示される項目です。</p>
      <p data-step="3" style="font-size:24px; margin:0;">第3段階：2回目の次へで表示される項目です。</p>
    </div>
  </div>
  <footer class="slide-foot"><span>テスト</span><span class="slide-num">2 / 3</span></footer>
</section>
<section class="slide" id="t03" data-title="SVG正常テスト">
  <header class="slide-head">
    <div class="slide-kicker">SVG TEST</div>
    <h2 class="slide-title">正常なSVG図解を含む最終スライド</h2>
  </header>
  <div class="slide-body">
    <svg viewBox="0 0 800 320" width="800" height="320" role="img" aria-labelledby="t03-svg-title">
      <title id="t03-svg-title">テスト用SVG図解</title>
      <rect x="20" y="20" width="760" height="280" rx="14" fill="#e0f2fe" stroke="#0369a1" stroke-width="2"/>
      <text x="400" y="170" text-anchor="middle" fill="#0b1f3a" font-size="28">正常なSVG</text>
    </svg>
  </div>
  <footer class="slide-foot"><span>テスト</span><span class="slide-num">3 / 3</span></footer>
</section>
"""


class UnitSafetyTests(unittest.TestCase):
    def test_classify_request_url(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "deck.html"
            other = Path(td) / "secret.txt"
            target.write_text("ok", encoding="utf-8")
            other.write_text("secret", encoding="utf-8")

            self.assertEqual(cvr.classify_request_url(target.resolve().as_uri(), target), "allow")
            self.assertEqual(cvr.classify_request_url(target.resolve().as_uri() + "#p02", target), "allow")
            self.assertEqual(cvr.classify_request_url("data:image/png;base64,AA==", target), "allow")
            self.assertEqual(cvr.classify_request_url("about:blank", target), "allow")
            self.assertEqual(cvr.classify_request_url(other.resolve().as_uri(), target), "other_file")
            self.assertEqual(cvr.classify_request_url("https://example.invalid/font.css", target), "external")
            self.assertEqual(cvr.classify_request_url("http://127.0.0.1:9999/ping", target), "external")

    def test_websocket_handshake_verification(self) -> None:
        key = base64.b64encode(b"0123456789abcdef").decode("ascii")
        valid_accept = base64.b64encode(
            hashlib.sha1((key + cvr.WS_GUID).encode("ascii")).digest()
        ).decode("ascii")
        ok_header = (
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {valid_accept}"
        )
        cvr.SimpleCDP._verify_handshake(ok_header, key)

        with self.assertRaises(RuntimeError):
            cvr.SimpleCDP._verify_handshake("HTTP/1.1 403 Forbidden\r\n", key)
        with self.assertRaises(RuntimeError):
            cvr.SimpleCDP._verify_handshake(
                "HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: invalid==",
                key,
            )


class VisualRegressionBrowserTests(unittest.TestCase):
    def _run_one(self, path: Path) -> dict:
        reports = cvr.run_checks([path], allow_no_sandbox=ALLOW_NO_SANDBOX)
        self.assertEqual(len(reports), 1)
        return reports[0]

    def test_01_normal_deck_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            deck = _build_temp_deck(Path(td), "normal", NORMAL_SLIDES)
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "PASS", rep)
            self.assertEqual(rep["errors"], [])
            self.assertEqual(rep["warnings"], [])
            self.assertEqual(rep["step_slides_checked"], 1)
            self.assertEqual(rep["print_scope"], "css_emulation_only")
            self.assertEqual(rep["print_css_visible_slides"], 3)
            self.assertTrue(rep["print_css_rights_visible"])

    def test_02_overflow_fails(self) -> None:
        overflow_slides = NORMAL_SLIDES + """
<section class="slide" id="t04" data-title="はみ出しテスト">
  <header class="slide-head"><h2 class="slide-title">意図的にはみ出すスライド</h2></header>
  <div class="slide-body"><div style="height:1200px; background:#fee2e2;">縦はみ出し要素</div></div>
</section>
"""
        with tempfile.TemporaryDirectory() as td:
            deck = _build_temp_deck(Path(td), "overflow", overflow_slides)
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "FAIL", rep)
            self.assertTrue(any("縦はみ出し" in e for e in rep["errors"]), rep["errors"])

    def test_03_broken_slide_transition_fails(self) -> None:
        sabotage = """
window.addEventListener('load', () => {
  const btns = document.querySelectorAll('#toc-list button');
  if (btns[1]) {
    const clone = btns[1].cloneNode(true);
    btns[1].replaceWith(clone);
  }
});
"""
        with tempfile.TemporaryDirectory() as td:
            deck = _build_temp_deck(Path(td), "broken_nav", NORMAL_SLIDES, extra_js=sabotage)
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "FAIL", rep)
            self.assertTrue(any("スライド遷移に失敗" in e for e in rep["errors"]), rep["errors"])

    def test_04_broken_step_progression_fails(self) -> None:
        sabotage = """
window.addEventListener('load', () => {
  const btn = document.getElementById('btn-next');
  if (btn) {
    const clone = btn.cloneNode(true);
    btn.replaceWith(clone);
  }
});
"""
        with tempfile.TemporaryDirectory() as td:
            deck = _build_temp_deck(Path(td), "broken_step", NORMAL_SLIDES, extra_js=sabotage)
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "FAIL", rep)
            self.assertTrue(any("段階表示" in e for e in rep["errors"]), rep["errors"])

    def test_05_zero_size_svg_fails(self) -> None:
        zero_svg_slides = """
<section class="slide layout-hero is-active" id="z01" data-title="表紙">
  <div class="hero-grid"><div><h1 class="hero-title">SVG異常テスト</h1></div></div>
</section>
<section class="slide" id="z02" data-title="0サイズSVG">
  <header class="slide-head"><h2 class="slide-title">描画サイズ0のSVGを含むスライド</h2></header>
  <div class="slide-body">
    <p style="font-size:24px;">本文テキストと0サイズSVG</p>
    <svg width="0" height="0" role="img" aria-labelledby="z02-t"><title id="z02-t">0サイズ</title><rect width="100" height="100"/></svg>
  </div>
</section>
<section class="slide" id="z03" data-title="内部0サイズSVG">
  <header class="slide-head"><h2 class="slide-title">内部要素が描画サイズ0のSVG</h2></header>
  <div class="slide-body">
    <p style="font-size:24px;">本体は大きいが内部要素が0サイズ</p>
    <svg viewBox="0 0 200 200" width="200" height="200" role="img" aria-labelledby="z03-t"><title id="z03-t">内部0サイズ</title><rect x="0" y="0" width="0" height="0"/></svg>
  </div>
</section>
"""
        with tempfile.TemporaryDirectory() as td:
            deck = _build_temp_deck(Path(td), "zero_svg", zero_svg_slides)
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "FAIL", rep)
            self.assertTrue(any("描画サイズ0のSVG" in e for e in rep["errors"]), rep["errors"])
            self.assertTrue(any("内部要素の描画領域が0のSVG" in e for e in rep["errors"]), rep["errors"])

    def test_06_js_exception_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            deck = _build_temp_deck(
                Path(td),
                "js_error",
                NORMAL_SLIDES,
                extra_js="setTimeout(() => { throw new Error('intentional-regression-error'); }, 0);",
            )
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "FAIL", rep)
            self.assertGreaterEqual(rep["js_errors"], 1)
            self.assertTrue(any("JSエラー" in e for e in rep["errors"]), rep["errors"])

    def test_07_external_request_is_blocked_and_fails(self) -> None:
        hits: list[str] = []

        class ProbeHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                hits.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, format: str, *args) -> None:
                return

        server = http.server.HTTPServer(("127.0.0.1", 0), ProbeHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as td:
                deck = _build_temp_deck(
                    Path(td),
                    "ext_req",
                    NORMAL_SLIDES,
                    post_html_inject=f'<img src="http://127.0.0.1:{port}/leak.png" alt="ext" width="10" height="10">',
                )
                rep = self._run_one(deck)
                self.assertEqual(rep["status"], "FAIL", rep)
                self.assertGreaterEqual(rep["external_requests"], 1)
                self.assertTrue(any("外部ネットワーク通信" in e for e in rep["errors"]), rep["errors"])
                self.assertEqual(hits, [], f"外部通信が遮断されず到達しました: {hits}")
        finally:
            server.shutdown()
            server.server_close()

    def test_08_other_file_uri_access_is_blocked_and_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            secret = Path(td) / "other_local_file.png"
            secret.write_bytes(b"not-an-image")
            deck = _build_temp_deck(
                Path(td),
                "other_file",
                NORMAL_SLIDES,
                post_html_inject=f'<img src="{secret.resolve().as_uri()}" alt="other" width="10" height="10">',
            )
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "FAIL", rep)
            self.assertGreaterEqual(rep["other_file_requests"], 1)
            self.assertTrue(any("対象HTML以外のローカルファイル参照" in e for e in rep["errors"]), rep["errors"])

    def test_09_extreme_whitespace_warns_and_strict_returns_1(self) -> None:
        sparse_slides = """
<section class="slide layout-hero is-active" id="w01" data-title="表紙">
  <div class="hero-grid"><div><h1 class="hero-title">余白警告テスト</h1></div></div>
</section>
<section class="slide" id="w02" data-title="極端な余白">
  <header class="slide-head"><h2 class="slide-title">本文が極端に少ないスライド</h2></header>
  <div class="slide-body"><p style="margin:0; font-size:18px;">一言だけ</p></div>
</section>
"""
        with tempfile.TemporaryDirectory() as td:
            deck = _build_temp_deck(Path(td), "sparse", sparse_slides)
            base_args = ["--allow-no-sandbox"] if ALLOW_NO_SANDBOX else []
            rc_normal = cvr.main([*base_args, str(deck)])
            rc_strict = cvr.main([*base_args, "--strict", str(deck)])
            rep = self._run_one(deck)
            self.assertEqual(rep["status"], "WARN", rep)
            self.assertEqual(rep["errors"], [])
            self.assertTrue(any("本文領域使用率が極端に低い" in w for w in rep["warnings"]), rep["warnings"])
            self.assertEqual(rc_normal, 0)
            self.assertEqual(rc_strict, 1)


if __name__ == "__main__":
    unittest.main()
