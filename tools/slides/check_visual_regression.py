#!/usr/bin/env python3
"""共通スライド基盤（tools/slides/）向け ブラウザ表示回帰チェッカー（Python標準ライブラリ + Headless Chromium）。

使い方:
    python3 tools/slides/check_visual_regression.py <slide_html> [<slide_html> ...]
    python3 tools/slides/check_visual_regression.py --json <slide_html>
    python3 tools/slides/check_visual_regression.py --strict <slide_html>

検査内容:
  1. プレゼン表示（16:9 / 1440x900）:
     - 各スライドの欠落・はみ出し（scrollHeight / scrollWidth が 1600x900 ステージを超過していないか）
     - 本文領域の極端な余白（標準スライドで本文使用率が 20% 未満の場合は警告）
     - 段階表示（[data-step]）があるスライドでのステップ進行と次スライド遷移
     - インラインSVGの描画サイズ（0x0 欠落がないか）
  2. 縦スクロール表示（スマホ 390x844 および PC 手動切替）:
     - ツールバー切替で [data-view="study"] へ移行し、横はみ出しがないか
     - 再度切替でスライド表示へ復帰できるか
  3. 印刷整合（@media print エミュレーション）:
     - 全スライドが表示され、ツールバーが非表示になり、印刷専用「出典・権利」シートが存在するか
  4. 安全性・オフライン性:
     - JS例外 0件、console.error 0件、外部ネットワーク通信 0件
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


def find_chromium() -> str:
    env_bin = os.environ.get("CHROMIUM_BIN")
    if env_bin and Path(env_bin).exists():
        return env_bin
    for name in ("chromium", "chromium-browser", "google-chrome", "/usr/bin/chromium", "/usr/bin/google-chrome"):
        found = shutil.which(name) if not name.startswith("/") else (name if Path(name).exists() else None)
        if found:
            return found
    raise FileNotFoundError("Headless Chromium / Chrome が見つかりません（CHROMIUM_BIN でパス指定可）")


class SimpleCDP:
    """外部ライブラリ不要の最小 RFC 6455 WebSocket + CDP クライアント。"""

    def __init__(self, ws_url: str, timeout: float = 20.0) -> None:
        parsed = urlparse(ws_url)
        self.sock = socket.create_connection((parsed.hostname, parsed.port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {parsed.path} HTTP/1.1\r\n"
            f"Host: {parsed.hostname}:{parsed.port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise EOFError("WebSocket handshake failed")
            buf += chunk
        self.buf = buf.split(b"\r\n\r\n", 1)[1]
        self.msg_id = 0
        self.events: list[dict[str, Any]] = []

    def _recv_exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("WebSocket closed")
            self.buf += chunk
        res, self.buf = self.buf[:n], self.buf[n:]
        return res

    def _read_frame(self) -> str:
        while True:
            b1, b2 = self._recv_exact(2)
            opcode = b1 & 0x0F
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            payload = self._recv_exact(length)
            if opcode == 0x1:
                return payload.decode("utf-8")
            if opcode == 0x8:
                raise EOFError("WebSocket close frame")

    def _send_text(self, text: str) -> None:
        data = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.msg_id += 1
        cid = self.msg_id
        self._send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self._read_frame())
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error ({method}): {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def eval(self, expr: str) -> Any:
        res = self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def check_slide_deck(cdp: SimpleCDP, html_path: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    cdp.events.clear()
    cdp.call("Emulation.setDeviceMetricsOverride", {
        "width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False
    })
    cdp.call("Emulation.setEmulatedMedia", {"media": "screen"})
    cdp.call("Page.navigate", {"url": html_path.resolve().as_uri()})
    time.sleep(0.7)

    # 1. Presentation mode inspection across all slides
    pres = cdp.eval("""(() => {
        const slides = Array.from(document.querySelectorAll('section.slide'));
        const total = slides.length;
        const btnNext = document.getElementById('btn-next');
        const btnReveal = document.getElementById('btn-reveal');
        const btnMode = document.getElementById('btn-mode');
        const btnToc = document.getElementById('btn-toc');
        const isPresent = document.documentElement.getAttribute('data-view') === 'present';

        // Populate TOC buttons once if needed
        if (btnToc && document.querySelectorAll('#toc-list button').length === 0) {
            btnToc.click();
            const tocDlg = document.getElementById('toc-dialog');
            if (tocDlg && tocDlg.open) tocDlg.close();
        }
        const tocButtons = Array.from(document.querySelectorAll('#toc-list button'));

        const slideReports = [];
        let stepChecked = false;
        let stepWorked = true;

        for (let i = 0; i < total; i++) {
            if (tocButtons[i]) {
                tocButtons[i].click();
            } else if (i > 0 && btnNext) {
                // Step forward until slide i becomes active
                for (let guard = 0; guard < 20 && !slides[i].classList.contains('is-active'); guard++) {
                    btnNext.click();
                }
            }
            const s = slides[i];
            const steps = Array.from(s.querySelectorAll('[data-step]'));
            if (steps.length > 1 && !stepChecked) {
                stepChecked = true;
                const beforeHidden = steps.filter(el => !el.classList.contains('is-visible')).length;
                if (btnNext) btnNext.click();
                const afterHidden = steps.filter(el => !el.classList.contains('is-visible')).length;
                if (beforeHidden > 0 && afterHidden >= beforeHidden) {
                    stepWorked = false;
                }
            }
            // Ensure all steps on current slide are revealed before measuring overflow / whitespace
            if (steps.length > 0 && btnReveal && btnReveal.getAttribute('aria-pressed') !== 'true') {
                btnReveal.click();
            }

            const overflowY = Math.round(s.scrollHeight - s.clientHeight);
            const overflowX = Math.round(s.scrollWidth - s.clientWidth);

            // Check SVG boxes
            const svgs = Array.from(s.querySelectorAll('svg'));
            const zeroSvgs = svgs.filter(svg => {
                const r = svg.getBoundingClientRect();
                return r.width < 1 || r.height < 1;
            }).length;

            // Measure body usage ratio for standard slides (exclude hero/divider/statement)
            const isSpecial = s.classList.contains('layout-hero') || s.classList.contains('layout-divider') || s.classList.contains('layout-statement');
            let bodyUsage = null;
            if (!isSpecial) {
                const body = s.querySelector('.slide-body');
                if (body) {
                    const br = body.getBoundingClientRect();
                    if (br.height > 0) {
                        let minY = Infinity, maxY = -Infinity;
                        Array.from(body.children).forEach(ch => {
                            const cr = ch.getBoundingClientRect();
                            if (cr.height > 0) {
                                minY = Math.min(minY, cr.top);
                                maxY = Math.max(maxY, cr.bottom);
                            }
                        });
                        if (maxY > minY) {
                            bodyUsage = Math.round(((maxY - minY) / br.height) * 100);
                        }
                    }
                }
            }

            slideReports.push({
                index: i + 1,
                id: s.id || `slide-${i + 1}`,
                title: s.getAttribute('data-title') || '',
                overflowY,
                overflowX,
                zeroSvgs,
                bodyUsage,
                isSpecial,
            });
        }

        // Toggle to study mode on desktop and back to present
        let studyToggleOk = false;
        let studyOverflowDesktop = false;
        if (btnMode) {
            btnMode.click();
            const isStudy = document.documentElement.getAttribute('data-view') === 'study';
            studyOverflowDesktop = document.documentElement.scrollWidth > document.documentElement.clientWidth + 1;
            btnMode.click();
            const backPresent = document.documentElement.getAttribute('data-view') === 'present';
            studyToggleOk = isStudy && backPresent;
        }

        return { total, isPresent, stepChecked, stepWorked, studyToggleOk, studyOverflowDesktop, slideReports };
    })()""")

    if pres["total"] == 0:
        errors.append("スライド（section.slide）が0枚です")
    if not pres["isPresent"]:
        errors.append("PC幅（1440x900）で初期モードがプレゼン表示（data-view='present'）になっていません")
    if pres["stepChecked"] and not pres["stepWorked"]:
        errors.append("段階表示（data-step）の次へ進行が機能していません")
    if not pres["studyToggleOk"]:
        errors.append("ツールバーのスライド／縦スクロール表示切替が往復できません")
    if pres["studyOverflowDesktop"]:
        errors.append("PC縦スクロール表示で横はみ出しが発生しています")

    for r in pres["slideReports"]:
        label = f"P{r['index']:02d} ({r['id']})"
        if r["overflowY"] > 4:
            errors.append(f"{label}: 16:9ステージ縦はみ出し (+{r['overflowY']}px)")
        if r["overflowX"] > 4:
            errors.append(f"{label}: 16:9ステージ横はみ出し (+{r['overflowX']}px)")
        if r["zeroSvgs"] > 0:
            errors.append(f"{label}: 描画サイズ0のSVGが {r['zeroSvgs']} 件あります")
        if r["bodyUsage"] is not None and r["bodyUsage"] < 20:
            warnings.append(f"{label}: 本文領域使用率が極端に低い可能性があります（{r['bodyUsage']}%）")

    # 2. Mobile study mode (390x844)
    cdp.call("Emulation.setDeviceMetricsOverride", {
        "width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True
    })
    cdp.call("Page.navigate", {"url": html_path.resolve().as_uri()})
    time.sleep(0.5)
    mobile = cdp.eval("""(() => ({
        view: document.documentElement.getAttribute('data-view'),
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        visibleSlides: Array.from(document.querySelectorAll('section.slide')).filter(s => getComputedStyle(s).display !== 'none').length,
        totalSlides: document.querySelectorAll('section.slide').length,
    }))()""")
    if mobile["view"] != "study":
        errors.append(f"スマホ幅（390px）で自動縦スクロール表示になっていません（data-view={mobile['view']!r}）")
    if mobile["scrollWidth"] > mobile["clientWidth"] + 1:
        errors.append(f"スマホ縦スクロール表示で横はみ出し（scrollWidth={mobile['scrollWidth']} > clientWidth={mobile['clientWidth']}）")
    if mobile["visibleSlides"] != mobile["totalSlides"]:
        errors.append(f"スマホ縦スクロール表示で非表示スライドがあります（{mobile['visibleSlides']}/{mobile['totalSlides']}）")

    # 3. Print media emulation
    cdp.call("Emulation.setDeviceMetricsOverride", {
        "width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False
    })
    cdp.call("Emulation.setEmulatedMedia", {"media": "print"})
    time.sleep(0.3)
    print_res = cdp.eval("""(() => {
        const slides = Array.from(document.querySelectorAll('section.slide'));
        const visibleSlides = slides.filter(s => getComputedStyle(s).display !== 'none').length;
        const toolbar = document.querySelector('.deck-toolbar, .toolbar, #toolbar');
        const toolbarHidden = toolbar ? getComputedStyle(toolbar).display === 'none' : true;
        const hasPrintRights = Boolean(document.querySelector('.print-rights-sheet, .print-credit, .credit-sheet'));
        return { totalSlides: slides.length, visibleSlides, toolbarHidden, hasPrintRights };
    })()""")
    cdp.call("Emulation.setEmulatedMedia", {"media": "screen"})

    if print_res["visibleSlides"] != print_res["totalSlides"]:
        errors.append(f"印刷モードで表示されないスライドがあります（{print_res['visibleSlides']}/{print_res['totalSlides']}）")
    if not print_res["toolbarHidden"]:
        errors.append("印刷モードでツールバーが非表示になっていません")
    if not print_res["hasPrintRights"]:
        warnings.append("印刷専用の出典・権利シート（.print-rights-sheet）が見つかりません")

    # 4. Network & runtime safety
    ext_reqs: list[str] = []
    js_errs: list[str] = []
    for ev in cdp.events:
        m = ev.get("method")
        p = ev.get("params", {})
        if m == "Network.requestWillBeSent":
            url = p.get("request", {}).get("url", "")
            if not url.startswith(("file://", "data:", "about:", "blob:")):
                ext_reqs.append(url)
        elif m == "Runtime.exceptionThrown":
            js_errs.append(str(p.get("exceptionDetails", {}).get("text", "JS exception")))
        elif m == "Runtime.consoleAPICalled" and p.get("type") == "error":
            js_errs.append(f"console.error: {p.get('args', [])}")

    if ext_reqs:
        errors.append(f"外部ネットワーク通信が発生しました: {ext_reqs}")
    if js_errs:
        errors.append(f"JSエラーが発生しました: {js_errs}")

    return {
        "file": str(html_path),
        "slides": pres["total"],
        "status": "FAIL" if errors else ("WARN" if warnings else "PASS"),
        "errors": errors,
        "warnings": warnings,
        "mobile_view": mobile["view"],
        "print_visible_slides": print_res["visibleSlides"],
        "external_requests": len(ext_reqs),
        "js_errors": len(js_errs),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="共通スライド基盤 ブラウザ表示回帰チェッカー")
    parser.add_argument("files", nargs="+", type=Path, help="検査対象のビルド済みスライドHTML")
    parser.add_argument("--json", action="store_true", help="結果をJSON形式で出力")
    parser.add_argument("--strict", action="store_true", help="警告（WARN）も終了コード1として扱う")
    args = parser.parse_args(argv)

    missing = [str(f) for f in args.files if not f.is_file()]
    if missing:
        print(f"ERROR: ファイルが見つかりません: {', '.join(missing)}", file=sys.stderr)
        return 2

    chromium_bin = find_chromium()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    proc = subprocess.Popen(
        [
            chromium_bin,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            f"--remote-debugging-port={port}",
            "--window-size=1440,900",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    ws_url = None
    try:
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as resp:
                    for target in json.loads(resp.read().decode("utf-8")):
                        if target.get("type") == "page" and "webSocketDebuggerUrl" in target:
                            ws_url = target["webSocketDebuggerUrl"]
                            break
                if ws_url:
                    break
            except Exception:
                time.sleep(0.2)
        if not ws_url:
            print("ERROR: Headless Chromium の CDP 接続に失敗しました", file=sys.stderr)
            return 2

        cdp = SimpleCDP(ws_url)
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Network.enable")

        reports = [check_slide_deck(cdp, path) for path in args.files]
        cdp.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        for rep in reports:
            print(f"[{rep['status']}] {rep['file']} ({rep['slides']}枚, print={rep['print_visible_slides']}枚, ext={rep['external_requests']}, js_err={rep['js_errors']})")
            for err in rep["errors"]:
                print(f"  ERROR: {err}")
            for warn in rep["warnings"]:
                print(f"  WARN : {warn}")

    has_fail = any(r["errors"] for r in reports)
    has_warn = any(r["warnings"] for r in reports)
    return 1 if (has_fail or (args.strict and has_warn)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
