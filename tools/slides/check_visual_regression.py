#!/usr/bin/env python3
"""共通スライド基盤（tools/slides/）向け ブラウザ表示回帰チェッカー（Python標準ライブラリ + Headless Chromium）。

使い方:
    python3 tools/slides/check_visual_regression.py <slide_html> [<slide_html> ...]
    python3 tools/slides/check_visual_regression.py --json <slide_html>
    python3 tools/slides/check_visual_regression.py --strict <slide_html>
    python3 tools/slides/check_visual_regression.py --allow-no-sandbox <slide_html>

前提・安全性:
  - 検査対象は信頼済みのローカル教材HTMLを前提とします。
  - Chromium サンドボックスは原則有効のまま起動します（コンテナ等でサンドボックスが
    利用できない環境のみ、明示的に --allow-no-sandbox を指定してください）。
  - 実行ごとに一時的な専用ブラウザプロファイル（--user-data-dir）を作成し終了時に破棄します。
  - CDP Fetch により外部ネットワーク通信および対象HTML以外の file:// アクセスを検出・遮断します。

検査内容:
  1. プレゼン表示（16:9 標準解像度 1280x720 および 1920x1080）:
     - 各スライドが正しくアクティブ化・描画され（is-active / ID一致 / 描画領域>0 / 本文欠落なし）、
       1600x900 ステージからはみ出していないか（overflowY / overflowX）
     - 本文領域の極端な余白（標準スライドで本文使用率が 20% 未満の場合は警告：参考指標）
     - 段階表示（[data-step]）を持つ全スライドの1段階目〜最終段階の遷移、全段階表示後の
       次スライド遷移、および「段階表示」ボタン（#btn-reveal）による表示結果
     - インラインSVG本体および内部グラフィック要素の描画サイズ（0x0 欠落がないか）
  2. 縦スクロール表示（PC手動切替およびスマホ 390x844）:
     - ツールバー切替で [data-view="study"] へ移行し、横はみ出しがなく、スライド表示へ復帰できるか
     - スマホ幅で自動的に縦スクロール表示となり、全スライド表示・横はみ出し 0 であること
  3. 印刷CSS検証（@media print エミュレーションのみ；PDFページ数や改ページ分割は検査対象外）:
     - 全スライドが表示対象となり、ツールバーが非表示になり、印刷専用「出典・権利」シートが
       実際に描画されること
  4. 安全性・オフライン性:
     - JS例外 0件、console.error 0件、外部通信 0件（発生試行は遮断）、対象外 file:// 参照 0件
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlparse

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def find_chromium() -> str:
    env_bin = os.environ.get("CHROMIUM_BIN")
    if env_bin and Path(env_bin).exists():
        return env_bin
    for name in ("chromium", "chromium-browser", "google-chrome", "/usr/bin/chromium", "/usr/bin/google-chrome"):
        found = shutil.which(name) if not name.startswith("/") else (name if Path(name).exists() else None)
        if found:
            return found
    raise FileNotFoundError("Headless Chromium / Chrome が見つかりません（CHROMIUM_BIN でパス指定可）")


def _normalize_file_path(url: str) -> Path | None:
    parsed = urlparse(url)
    if parsed.scheme != "file":
        return None
    raw_path = urllib.request.url2pathname(parsed.path)
    if not raw_path:
        return None
    try:
        return Path(raw_path).resolve()
    except OSError:
        return Path(raw_path)


def classify_request_url(url: str, allowed_html_path: Path) -> str:
    """URLを 'allow' / 'external' / 'other_file' に分類する。"""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme in ("data", "blob", "about"):
        return "allow"
    if scheme == "file":
        req_path = _normalize_file_path(url)
        if req_path is not None and req_path == allowed_html_path.resolve():
            return "allow"
        return "other_file"
    return "external"


class SimpleCDP:
    """外部ライブラリ不要の RFC 6455 WebSocket + CDP クライアント。

    ハンドシェイク応答検証（101 / Sec-WebSocket-Accept）、分割フレーム（Continuation）、
    および Ping/Pong 制御フレームに対応。
    """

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
        header_bytes, self.buf = buf.split(b"\r\n\r\n", 1)
        self._verify_handshake(header_bytes.decode("iso-8859-1"), key)
        self.msg_id = 0
        self._ignored_ids: set[int] = set()
        self.events: list[dict[str, Any]] = []
        self.event_hook: Callable[[dict[str, Any]], None] | None = None

    @staticmethod
    def _verify_handshake(header_text: str, client_key: str) -> None:
        lines = header_text.split("\r\n")
        if not lines or "101" not in lines[0]:
            raise RuntimeError(f"WebSocket handshake rejected: {lines[0] if lines else ''}")
        headers: dict[str, str] = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        expected = base64.b64encode(hashlib.sha1((client_key + WS_GUID).encode("ascii")).digest()).decode("ascii")
        actual = headers.get("sec-websocket-accept", "")
        if actual != expected:
            raise RuntimeError(f"Invalid Sec-WebSocket-Accept: expected {expected!r}, got {actual!r}")

    def _recv_exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("WebSocket closed")
            self.buf += chunk
        res, self.buf = self.buf[:n], self.buf[n:]
        return res

    def _send_frame(self, opcode: int, data: bytes) -> None:
        mask = os.urandom(4)
        header = bytearray([0x80 | (opcode & 0x0F)])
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

    def _read_message(self) -> str:
        fragments: list[bytes] = []
        in_text_msg = False
        while True:
            b1, b2 = self._recv_exact(2)
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask_key = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length)
            if masked:
                payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))

            if opcode == 0x8:  # Close
                raise EOFError("WebSocket close frame")
            if opcode == 0x9:  # Ping -> respond with Pong
                self._send_frame(0xA, payload)
                continue
            if opcode == 0xA:  # Pong
                continue
            if opcode == 0x1:  # Text start
                fragments = [payload]
                in_text_msg = True
                if fin:
                    return payload.decode("utf-8")
            elif opcode == 0x0 and in_text_msg:  # Continuation
                fragments.append(payload)
                if fin:
                    return b"".join(fragments).decode("utf-8")

    def send_async(self, method: str, params: dict[str, Any] | None = None) -> None:
        """応答を待たずにCDPコマンドを送出する（Fetch.requestPaused 応答などイベント内処理用）。"""
        self.msg_id += 1
        cid = self.msg_id
        self._ignored_ids.add(cid)
        payload = json.dumps({"id": cid, "method": method, "params": params or {}}).encode("utf-8")
        self._send_frame(0x1, payload)

    def _handle_event(self, msg: dict[str, Any]) -> None:
        self.events.append(msg)
        if self.event_hook is not None:
            self.event_hook(msg)

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self.msg_id += 1
        cid = self.msg_id
        payload = json.dumps({"id": cid, "method": method, "params": params or {}}).encode("utf-8")
        self._send_frame(0x1, payload)
        while True:
            msg = json.loads(self._read_message())
            mid = msg.get("id")
            if mid is not None:
                if mid in self._ignored_ids:
                    self._ignored_ids.discard(mid)
                    continue
                if mid == cid:
                    if "error" in msg:
                        raise RuntimeError(f"CDP error ({method}): {msg['error']}")
                    return msg.get("result", {})
                continue
            self._handle_event(msg)

    def eval(self, expr: str, await_promise: bool = False) -> Any:
        res = self.call(
            "Runtime.evaluate",
            {"expression": expr, "returnByValue": True, "awaitPromise": await_promise},
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def _wait_for_page_ready(cdp: SimpleCDP, timeout: float = 10.0) -> None:
    """固定sleepの代わりに、load完了・フォント描画完了・1フレーム描画を待機する。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = cdp.eval("document.readyState")
        if state == "complete":
            break
        time.sleep(0.05)
    cdp.eval(
        """(async () => {
            if (document.fonts && document.fonts.ready) {
                try { await document.fonts.ready; } catch (_) {}
            }
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
            return true;
        })()""",
        await_promise=True,
    )


def _install_request_blocker(
    cdp: SimpleCDP,
    allowed_html_path: Path,
    blocked_external: list[str],
    blocked_files: list[str],
) -> None:
    """CDP Fetch を使い、対象HTML以外の file:// と外部通信をすべて遮断・記録する。"""

    def on_event(ev: dict[str, Any]) -> None:
        if ev.get("method") != "Fetch.requestPaused":
            return
        params = ev.get("params", {})
        req_id = params.get("requestId")
        url = params.get("request", {}).get("url", "")
        if not req_id:
            return
        kind = classify_request_url(url, allowed_html_path)
        if kind == "allow":
            cdp.send_async("Fetch.continueRequest", {"requestId": req_id})
        else:
            if kind == "external":
                blocked_external.append(url)
            else:
                blocked_files.append(url)
            cdp.send_async("Fetch.failRequest", {"requestId": req_id, "errorReason": "BlockedByClient"})

    cdp.event_hook = on_event


def _inspect_present_mode_js() -> str:
    return """(() => {
        const slides = Array.from(document.querySelectorAll('section.slide'));
        const total = slides.length;
        const btnNext = document.getElementById('btn-next');
        const btnPrev = document.getElementById('btn-prev');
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

        function ensureRevealOff() {
            if (btnReveal && btnReveal.getAttribute('aria-pressed') === 'false') {
                btnReveal.click();
            }
        }

        function goToIndex(idx) {
            if (tocButtons[idx]) {
                tocButtons[idx].click();
                return;
            }
            if (idx === 0) return;
            if (btnNext) {
                for (let guard = 0; guard < 25 && !slides[idx].classList.contains('is-active'); guard++) {
                    btnNext.click();
                }
            }
        }

        function getMaxStep(slide) {
            let max = 0;
            slide.querySelectorAll('[data-step]').forEach(el => {
                const n = Number(el.dataset.step) || 0;
                if (n > max) max = n;
            });
            return max;
        }

        function getInitialStep(slide, maxStep) {
            if (maxStep === 0) return 0;
            if (slide.dataset.stepStart !== undefined) {
                const parsed = Number(slide.dataset.stepStart);
                if (!Number.isNaN(parsed)) return Math.max(0, Math.min(maxStep, parsed));
            }
            return 1;
        }

        const slideReports = [];
        const stepErrors = [];
        let stepSlidesChecked = 0;

        for (let i = 0; i < total; i++) {
            ensureRevealOff();
            goToIndex(i);

            const s = slides[i];
            const label = `P${String(i + 1).padStart(2, '0')} (${s.id || 'slide-' + (i + 1)})`;

            // P2-1: Active state, ID match, non-zero bounding box, non-empty rendered content
            const activeSlides = slides.filter(el => el.classList.contains('is-active'));
            const isActive = s.classList.contains('is-active');
            const activeMatch = activeSlides.length === 1 && activeSlides[0] === s &&
                (!s.id || activeSlides[0].id === s.id);
            const cs = getComputedStyle(s);
            const sRect = s.getBoundingClientRect();
            const isRendered = cs.display !== 'none' && cs.visibility !== 'hidden' &&
                sRect.width >= 100 && sRect.height >= 100;

            // P2-2: Exhaustive data-step inspection on EVERY slide with [data-step]
            const steps = Array.from(s.querySelectorAll('[data-step]'));
            if (steps.length > 0) {
                stepSlidesChecked += 1;
                const maxStep = getMaxStep(s);
                const initStep = getInitialStep(s, maxStep);

                // Verify initial step visibility
                const initMismatch = steps.some(el => {
                    const n = Number(el.dataset.step) || 0;
                    const expectedVis = n <= initStep;
                    return el.classList.contains('is-visible') !== expectedVis;
                });
                if (initMismatch) {
                    stepErrors.push(`${label}: 初期段階表示（step=${initStep}/${maxStep}）の可視状態が不正です`);
                }

                // Step through every single step from initStep+1 .. maxStep
                for (let exp = initStep + 1; exp <= maxStep; exp++) {
                    if (!btnNext) {
                        stepErrors.push(`${label}: 次へボタン（#btn-next）が存在しません`);
                        break;
                    }
                    btnNext.click();
                    if (!s.classList.contains('is-active')) {
                        stepErrors.push(`${label}: 段階表示（step ${exp}/${maxStep}）の途中で別スライドへ遷移しました`);
                        break;
                    }
                    const stepMismatch = steps.some(el => {
                        const n = Number(el.dataset.step) || 0;
                        const expectedVis = n <= exp;
                        return el.classList.contains('is-visible') !== expectedVis;
                    });
                    if (stepMismatch) {
                        stepErrors.push(`${label}: 段階表示（step ${exp}/${maxStep}）の遷移結果が不正です`);
                        break;
                    }
                }

                // Verify advancing to next slide after all steps are shown
                if (i + 1 < total && btnNext && s.classList.contains('is-active')) {
                    btnNext.click();
                    if (!slides[i + 1].classList.contains('is-active')) {
                        stepErrors.push(`${label}: 全段階表示後に次スライドへ遷移できません`);
                    }
                    // Return to slide i for #btn-reveal verification
                    goToIndex(i);
                } else {
                    // Reset to initial step on the last slide before testing #btn-reveal
                    goToIndex(i);
                }

                // Verify #btn-reveal actually reveals all steps
                if (btnReveal) {
                    btnReveal.click();
                    const stepsOff = btnReveal.getAttribute('aria-pressed') === 'false';
                    const allVisibleAfterReveal = steps.every(el => el.classList.contains('is-visible'));
                    if (!stepsOff || !allVisibleAfterReveal) {
                        stepErrors.push(`${label}: 段階表示を OFF にしても全段階が表示されません`);
                    }
                }
            }

            // Ensure all steps are revealed before measuring overflow / SVG / content / whitespace
            if (steps.length > 0 && btnReveal && btnReveal.getAttribute('aria-pressed') === 'true') {
                btnReveal.click();
            }

            const overflowY = Math.round(s.scrollHeight - s.clientHeight);
            const overflowX = Math.round(s.scrollWidth - s.clientWidth);

            // Check visible content (rendered text or visible media/SVG)
            const bodyEl = s.querySelector('.slide-body') || s;
            const visibleTextLen = (bodyEl.innerText || '').trim().length;
            const svgs = Array.from(s.querySelectorAll('svg'));
            let zeroSvgs = 0;
            let emptyInnerSvgs = 0;
            let visibleMediaCount = 0;

            svgs.forEach(svg => {
                const r = svg.getBoundingClientRect();
                if (r.width < 1 || r.height < 1) {
                    zeroSvgs += 1;
                    return;
                }
                visibleMediaCount += 1;
                const innerEls = Array.from(svg.querySelectorAll('path, rect, circle, ellipse, polygon, polyline, line, text'));
                if (innerEls.length > 0) {
                    const anyVisibleInner = innerEls.some(el => {
                        const ir = el.getBoundingClientRect();
                        return ir.width > 0 || ir.height > 0;
                    });
                    if (!anyVisibleInner) {
                        emptyInnerSvgs += 1;
                    }
                }
            });

            Array.from(s.querySelectorAll('img, canvas')).forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.width >= 1 && r.height >= 1) visibleMediaCount += 1;
            });

            const hasContent = visibleTextLen > 0 || visibleMediaCount > 0;

            // Measure body usage ratio for standard slides (exclude hero/divider/statement)
            const isSpecial = s.classList.contains('layout-hero') ||
                s.classList.contains('layout-divider') ||
                s.classList.contains('layout-statement');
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
                isActive,
                activeMatch,
                isRendered,
                hasContent,
                overflowY,
                overflowX,
                zeroSvgs,
                emptyInnerSvgs,
                bodyUsage,
                isSpecial,
            });
        }

        ensureRevealOff();

        // P2-3: Toolbar Prev/Next button position stability across all steps & pages (#101)
        const navStabilityErrors = [];
        if (btnPrev && btnNext) {
            goToIndex(0);
            const initPrev = btnPrev.getBoundingClientRect();
            const initNext = btnNext.getBoundingClientRect();
            const clickX = initNext.left + initNext.width / 2;
            const clickY = initNext.top + initNext.height / 2;
            const rectDiff = (a, b) => Math.max(
                Math.abs(a.left - b.left),
                Math.abs(a.top - b.top),
                Math.abs(a.width - b.width),
                Math.abs(a.height - b.height),
            );
            let clicks = 0;
            const maxClicks = Math.max(total * 12, 200);
            while (!btnNext.disabled && clicks < maxClicks) {
                const hit = document.elementFromPoint(clickX, clickY);
                if (!hit || (hit !== btnNext && !btnNext.contains(hit))) {
                    navStabilityErrors.push(
                        `次へボタンの初期クリック座標(${Math.round(clickX)},${Math.round(clickY)})からボタンが外れました（click #${clicks + 1}）`
                    );
                    break;
                }
                btnNext.click();
                clicks += 1;
                const curPrev = btnPrev.getBoundingClientRect();
                const curNext = btnNext.getBoundingClientRect();
                const dPrev = rectDiff(initPrev, curPrev);
                const dNext = rectDiff(initNext, curNext);
                if (dPrev > 0.5 || dNext > 0.5) {
                    navStabilityErrors.push(
                        `前へ/次へボタンの位置またはサイズが変動しました（click #${clicks}, prevΔ=${dPrev.toFixed(2)}px, nextΔ=${dNext.toFixed(2)}px）`
                    );
                    break;
                }
            }
            if (navStabilityErrors.length === 0 && (!slides[total - 1].classList.contains('is-active') || !btnNext.disabled)) {
                navStabilityErrors.push('次へボタンの連続クリックで最終スライドまで到達できませんでした');
            }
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

        return {
            total,
            isPresent,
            stepSlidesChecked,
            stepErrors,
            navStabilityErrors,
            studyToggleOk,
            studyOverflowDesktop,
            slideReports,
        };
    })()"""


def check_slide_deck(cdp: SimpleCDP, html_path: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    blocked_external: list[str] = []
    blocked_files: list[str] = []

    resolved_path = html_path.resolve()
    file_uri = resolved_path.as_uri()

    cdp.events.clear()
    _install_request_blocker(cdp, resolved_path, blocked_external, blocked_files)

    # 1. Presentation mode inspection at true 16:9 (1280x720)
    cdp.call("Emulation.setDeviceMetricsOverride", {
        "width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False
    })
    cdp.call("Emulation.setEmulatedMedia", {"media": "screen"})
    cdp.call("Page.navigate", {"url": file_uri})
    _wait_for_page_ready(cdp)

    pres = cdp.eval(_inspect_present_mode_js())

    if pres["total"] == 0:
        errors.append("スライド（section.slide）が0枚です")
    if not pres["isPresent"]:
        errors.append("PC幅（1280x720）で初期モードがプレゼン表示（data-view='present'）になっていません")
    for serr in pres["stepErrors"]:
        errors.append(serr)
    for nerr in pres.get("navStabilityErrors", []):
        errors.append(nerr)
    if not pres["studyToggleOk"]:
        errors.append("ツールバーのスライド／縦スクロール表示切替が往復できません")
    if pres["studyOverflowDesktop"]:
        errors.append("PC縦スクロール表示で横はみ出しが発生しています")

    for r in pres["slideReports"]:
        label = f"P{r['index']:02d} ({r['id']})"
        if not r["isActive"] or not r["activeMatch"]:
            errors.append(f"{label}: スライド遷移に失敗しました（is-active不一致または対象ID不一致）")
        if not r["isRendered"]:
            errors.append(f"{label}: スライドが非表示または描画領域が0です")
        if not r["hasContent"]:
            errors.append(f"{label}: 表示すべき本文または図解が欠落しています")
        if r["overflowY"] > 4:
            errors.append(f"{label}: 16:9ステージ縦はみ出し (+{r['overflowY']}px)")
        if r["overflowX"] > 4:
            errors.append(f"{label}: 16:9ステージ横はみ出し (+{r['overflowX']}px)")
        if r["zeroSvgs"] > 0:
            errors.append(f"{label}: 描画サイズ0のSVGが {r['zeroSvgs']} 件あります")
        if r["emptyInnerSvgs"] > 0:
            errors.append(f"{label}: 内部要素の描画領域が0のSVGが {r['emptyInnerSvgs']} 件あります")
        if r["bodyUsage"] is not None and r["bodyUsage"] < 20:
            warnings.append(f"{label}: 本文領域使用率が極端に低い可能性があります（{r['bodyUsage']}%）")

    # 1b. Secondary true 16:9 Full HD viewport sanity check (1920x1080)
    cdp.call("Emulation.setDeviceMetricsOverride", {
        "width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False
    })
    cdp.eval("window.dispatchEvent(new Event('resize'));")
    fhd = cdp.eval("""(() => {
        const view = document.documentElement.getAttribute('data-view');
        const active = document.querySelector('section.slide.is-active');
        const rect = active ? active.getBoundingClientRect() : { width: 0, height: 0 };
        const docOverflowX = document.documentElement.scrollWidth > document.documentElement.clientWidth + 1;
        return { view, width: Math.round(rect.width), height: Math.round(rect.height), docOverflowX };
    })()""")
    if fhd["view"] != "present":
        errors.append(f"Full HD（1920x1080）でプレゼン表示を維持できていません（data-view={fhd['view']!r}）")
    if fhd["width"] < 100 or fhd["height"] < 100:
        errors.append("Full HD（1920x1080）でアクティブスライドが描画されていません")
    if fhd["docOverflowX"]:
        errors.append("Full HD（1920x1080）でドキュメント横はみ出しが発生しています")

    # 2. Mobile study mode (390x844)
    cdp.call("Emulation.setDeviceMetricsOverride", {
        "width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True
    })
    cdp.call("Page.navigate", {"url": file_uri})
    _wait_for_page_ready(cdp)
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

    # 3. Print CSS emulation (CSS visibility check only; PDF pagination is out of scope)
    cdp.call("Emulation.setDeviceMetricsOverride", {
        "width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False
    })
    cdp.call("Emulation.setEmulatedMedia", {"media": "print"})
    cdp.eval("""new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))""", await_promise=True)
    print_res = cdp.eval("""(() => {
        const slides = Array.from(document.querySelectorAll('section.slide'));
        const visibleSlides = slides.filter(s => {
            const cs = getComputedStyle(s);
            const r = s.getBoundingClientRect();
            return cs.display !== 'none' && cs.visibility !== 'hidden' && r.height > 0;
        }).length;
        const toolbars = Array.from(document.querySelectorAll('.deck-toolbar, .toolbar, #toolbar'));
        const toolbarHidden = toolbars.every(tb => getComputedStyle(tb).display === 'none');
        const rights = document.querySelector('.print-rights-sheet, .print-credit, .credit-sheet');
        let rightsVisible = false;
        if (rights) {
            const rcs = getComputedStyle(rights);
            const rr = rights.getBoundingClientRect();
            rightsVisible = rcs.display !== 'none' && rcs.visibility !== 'hidden' && rr.height > 0;
        }
        return {
            totalSlides: slides.length,
            visibleSlides,
            toolbarHidden,
            hasPrintRights: Boolean(rights),
            rightsVisible,
        };
    })()""")
    cdp.call("Emulation.setEmulatedMedia", {"media": "screen"})

    if print_res["visibleSlides"] != print_res["totalSlides"]:
        errors.append(f"印刷CSSエミュレーションで表示されないスライドがあります（{print_res['visibleSlides']}/{print_res['totalSlides']}）")
    if not print_res["toolbarHidden"]:
        errors.append("印刷CSSエミュレーションでツールバーが非表示になっていません")
    if not print_res["hasPrintRights"]:
        warnings.append("印刷専用の出典・権利シート（.print-rights-sheet）が見つかりません")
    elif not print_res["rightsVisible"]:
        errors.append("印刷CSSエミュレーションで出典・権利シート（.print-rights-sheet）が非表示になっています")

    # 4. Network & runtime safety (Fetch-blocked + Network fallback + JS exceptions)
    ext_reqs = list(dict.fromkeys(blocked_external))
    other_file_reqs = list(dict.fromkeys(blocked_files))
    js_errs: list[str] = []
    for ev in cdp.events:
        m = ev.get("method")
        p = ev.get("params", {})
        if m == "Network.requestWillBeSent":
            url = p.get("request", {}).get("url", "")
            kind = classify_request_url(url, resolved_path)
            if kind == "external" and url not in ext_reqs:
                ext_reqs.append(url)
            elif kind == "other_file" and url not in other_file_reqs:
                other_file_reqs.append(url)
        elif m == "Runtime.exceptionThrown":
            details = p.get("exceptionDetails", {})
            desc = details.get("exception", {}).get("description") or details.get("text") or "JS exception"
            js_errs.append(str(desc))
        elif m == "Runtime.consoleAPICalled" and p.get("type") == "error":
            # Ignore Chromium's own ERR_BLOCKED_BY_CLIENT console log caused by our Fetch blocker
            args_text = " ".join(str(a.get("value") or a.get("description") or "") for a in p.get("args", []))
            if "ERR_BLOCKED_BY_CLIENT" not in args_text:
                js_errs.append(f"console.error: {args_text}")

    if ext_reqs:
        errors.append(f"外部ネットワーク通信の試行を検出・遮断しました: {ext_reqs}")
    if other_file_reqs:
        errors.append(f"対象HTML以外のローカルファイル参照を検出・遮断しました: {other_file_reqs}")
    if js_errs:
        errors.append(f"JSエラーが発生しました: {js_errs}")

    cdp.event_hook = None

    return {
        "file": str(html_path),
        "slides": pres["total"],
        "status": "FAIL" if errors else ("WARN" if warnings else "PASS"),
        "errors": errors,
        "warnings": warnings,
        "step_slides_checked": pres["stepSlidesChecked"],
        "mobile_view": mobile["view"],
        "print_scope": "css_emulation_only",
        "print_css_visible_slides": print_res["visibleSlides"],
        "print_css_rights_visible": print_res["rightsVisible"],
        "external_requests": len(ext_reqs),
        "other_file_requests": len(other_file_reqs),
        "js_errors": len(js_errs),
    }


def run_checks(files: list[Path], allow_no_sandbox: bool = False) -> list[dict[str, Any]]:
    with _browser_session(allow_no_sandbox) as cdp:
        return [check_slide_deck(cdp, path) for path in files]


@contextmanager
def _browser_session(allow_no_sandbox: bool = False) -> Iterator[SimpleCDP]:
    chromium_bin = find_chromium()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    with tempfile.TemporaryDirectory(prefix="slides-vr-profile-", ignore_cleanup_errors=True) as profile_dir:
        cmd = [
            chromium_bin,
            "--headless=new",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-background-networking",
            "--disable-extensions",
            "--disable-sync",
            f"--user-data-dir={profile_dir}",
            f"--remote-debugging-port={port}",
            "--window-size=1280,720",
            "about:blank",
        ]
        if allow_no_sandbox:
            cmd.insert(2, "--no-sandbox")

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        ws_url = None
        try:
            for _ in range(50):
                if proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as resp:
                        for target in json.loads(resp.read().decode("utf-8")):
                            if target.get("type") == "page" and "webSocketDebuggerUrl" in target:
                                ws_url = target["webSocketDebuggerUrl"]
                                break
                    if ws_url:
                        break
                except Exception:
                    time.sleep(0.15)
            if not ws_url:
                hint = ""
                if not allow_no_sandbox:
                    hint = "（コンテナ等でサンドボックスが利用できない環境では --allow-no-sandbox を指定してください）"
                raise RuntimeError(f"Headless Chromium の CDP 接続に失敗しました{hint}")

            cdp = SimpleCDP(ws_url)
            try:
                cdp.call("Page.enable")
                cdp.call("Runtime.enable")
                cdp.call("Network.enable")
                cdp.call("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})
                yield cdp
            finally:
                cdp.close()
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="共通スライド基盤 ブラウザ表示回帰チェッカー")
    parser.add_argument("files", nargs="+", type=Path, help="検査対象のビルド済みスライドHTML（信頼済みローカルHTMLのみ）")
    parser.add_argument("--json", action="store_true", help="結果をJSON形式で出力")
    parser.add_argument("--strict", action="store_true", help="警告（WARN）も終了コード1として扱う")
    parser.add_argument(
        "--allow-no-sandbox",
        action="store_true",
        help="Chromiumサンドボックスが利用できないコンテナ環境等で明示的に --no-sandbox を許可する",
    )
    args = parser.parse_args(argv)

    missing = [str(f) for f in args.files if not f.is_file()]
    if missing:
        print(f"ERROR: ファイルが見つかりません: {', '.join(missing)}", file=sys.stderr)
        return 2

    try:
        reports = run_checks(args.files, allow_no_sandbox=args.allow_no_sandbox)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        for rep in reports:
            print(
                f"[{rep['status']}] {rep['file']} "
                f"({rep['slides']}枚, print_css={rep['print_css_visible_slides']}/{rep['slides']}, "
                f"steps={rep['step_slides_checked']}枚, ext={rep['external_requests']}, "
                f"file_ref={rep['other_file_requests']}, js_err={rep['js_errors']})"
            )
            for err in rep["errors"]:
                print(f"  ERROR: {err}")
            for warn in rep["warnings"]:
                print(f"  WARN : {warn}")

    has_fail = any(r["errors"] for r in reports)
    has_warn = any(r["warnings"] for r in reports)
    return 1 if (has_fail or (args.strict and has_warn)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
