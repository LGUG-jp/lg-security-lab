#!/usr/bin/env python3
"""全ページ共通ヘッダーの描画整合性チェック（Headless Chromium / 外部依存なし）。

docs/index.html を基準に、共通ヘッダー（docs/assets/portal-header.css）を採用する
全ページ（理解度テスト・各テーマページ）の計算済みスタイル・座標・寸法・
ナビ項目・モバイルドロワーが PC（1440x900）およびモバイル（390x844）で
完全に一致していることを自動検証する。
"""
from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = REPO_ROOT / "docs"
BASELINE_PAGE = "index.html"


def discover_target_pages(docs_dir: Path = DOCS_DIR) -> tuple[str, ...]:
    """共通ヘッダーを採用する全ページを自動検出する。"""
    pages: list[str] = []
    if (docs_dir / "index.html").is_file():
        pages.append("index.html")
    if (docs_dir / "quiz" / "index.html").is_file():
        pages.append("quiz/index.html")
    topics_dir = docs_dir / "topics"
    if topics_dir.is_dir():
        for topic_html in sorted(topics_dir.glob("*/index.html")):
            pages.append(topic_html.relative_to(docs_dir).as_posix())
    return tuple(pages)


VIEWPORTS = {
    "desktop": {"width": 1440, "height": 900},
    "tablet": {"width": 768, "height": 900},
    "mobile": {"width": 390, "height": 844},
}

NUMERIC_TOLERANCE_PX = 0.6


def find_chromium() -> str | None:
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome", "msedge"):
        path = shutil.which(name)
        if path:
            return path
    for candidate in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return


class _QuietHTTPServer(http.server.ThreadingHTTPServer):
    def handle_error(self, request: Any, client_address: Any) -> None:
        return


def start_local_http_server(docs_dir: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(docs_dir))
    server = _QuietHTTPServer(("127.0.0.1", 0), handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class SimpleCDP:
    """Python 標準ライブラリのみで動作する最小限の CDP WebSocket クライアント。"""

    def __init__(self, ws_url: str) -> None:
        assert ws_url.startswith("ws://")
        rest = ws_url[len("ws://") :]
        host_port, path = rest.split("/", 1)
        host, port_str = host_port.split(":")
        self.sock = socket.create_connection((host, int(port_str)), timeout=15)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET /{path} HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake closed unexpectedly")
            buf += chunk
        accept = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()
        ).decode()
        if accept.encode() not in buf:
            raise RuntimeError("WebSocket handshake failed")
        self._extra = buf.split(b"\r\n\r\n", 1)[1]
        self._id = 0

    def _recv_exact(self, n: int) -> bytes:
        out = self._extra[:n]
        self._extra = self._extra[n:]
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk:
                raise EOFError("WebSocket connection closed")
            out += chunk
        return out

    def _send_text(self, text: str) -> None:
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_frame(self) -> tuple[int, bytes]:
        b1, b2 = self._recv_exact(2)
        opcode = b1 & 0x0F
        masked = (b2 & 0x80) != 0
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._recv_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._recv_exact(8))[0]
        mask = self._recv_exact(4) if masked else b""
        data = self._recv_exact(length)
        if masked:
            data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        return opcode, data

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._id += 1
        req_id = self._id
        self._send_text(json.dumps({"id": req_id, "method": method, "params": params or {}}))
        while True:
            opcode, data = self._recv_frame()
            if opcode == 0x8:
                raise EOFError("WebSocket closed by browser")
            if opcode == 0x9:
                # Ping -> Pong
                continue
            if opcode != 0x1:
                continue
            msg = json.loads(data.decode("utf-8"))
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP error for {method}: {msg['error']}")
                return msg.get("result", {})

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


INSPECT_JS = """
(() => {
  const num = (v) => Math.round(v * 10) / 10;
  const pick = (el) => {
    if (!el) return null;
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return {
      isCurrent: el.getAttribute('aria-current') === 'page',
      display: cs.display,
      fontFamily: cs.fontFamily,
      fontSize: cs.fontSize,
      fontWeight: cs.fontWeight,
      lineHeight: cs.lineHeight,
      letterSpacing: cs.letterSpacing,
      color: cs.color,
      backgroundColor: cs.backgroundColor,
      borderBottomWidth: cs.borderBottomWidth,
      borderBottomColor: cs.borderBottomColor,
      paddingTop: cs.paddingTop,
      paddingRight: cs.paddingRight,
      paddingBottom: cs.paddingBottom,
      paddingLeft: cs.paddingLeft,
      width: num(r.width),
      height: num(r.height),
      left: num(r.left),
      top: num(r.top),
    };
  };

  const navBtns = [...document.querySelectorAll('.main-nav .nav-btn')];
  const result = {
    overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
    header: pick(document.querySelector('.site-header')),
    inner: pick(document.querySelector('.header-inner')),
    brandBtn: pick(document.querySelector('.brand-btn')),
    brandMark: pick(document.querySelector('.brand-mark')),
    mainNavDisplay: document.querySelector('.main-nav') ? getComputedStyle(document.querySelector('.main-nav')).display : null,
    navLabels: navBtns.map((el) => el.textContent.trim()),
    navBtns: navBtns.map((el) => pick(el)),
    githubLink: pick(document.querySelector('.github-link')),
    menuToggle: pick(document.querySelector('.menu-toggle')),
    mobileDrawer: null,
    mobileNavLabels: [],
    mobileNavBtns: [],
  };

  const toggle = document.querySelector('.menu-toggle');
  if (toggle && getComputedStyle(toggle).display !== 'none') {
    toggle.click();
    const drawer = document.querySelector('.mobile-drawer');
    const mobileBtns = [...document.querySelectorAll('.mobile-nav-list .nav-btn')];
    result.mobileDrawer = pick(drawer);
    result.mobileNavLabels = mobileBtns.map((el) => el.textContent.trim());
    result.mobileNavBtns = mobileBtns.map((el) => pick(el));
    toggle.click();
  }
  return result;
})()
"""


def measure_page(cdp: SimpleCDP, base_url: str, page_rel: str, width: int, height: int) -> dict[str, Any]:
    cdp.call(
        "Emulation.setDeviceMetricsOverride",
        {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": width < 768},
    )
    url = f"{base_url}/{page_rel}"
    cdp.call("Page.navigate", {"url": url})
    deadline = time.time() + 5.0
    while time.time() < deadline:
        ready = cdp.call(
            "Runtime.evaluate",
            {
                "expression": (
                    "document.readyState === 'complete' "
                    "&& Boolean(document.querySelector('.site-header .header-inner')) "
                    "&& (!window.__LGPortal || window.__LGPortal.isInitialized())"
                ),
                "returnByValue": True,
            },
        )
        if ready.get("result", {}).get("value") is True:
            break
        time.sleep(0.1)
    time.sleep(0.15)
    res = cdp.call("Runtime.evaluate", {"expression": INSPECT_JS, "returnByValue": True})
    return res["result"]["value"]


def compare_dicts(
    prefix: str,
    base: Any,
    target: Any,
    diffs: list[str],
    ignore_keys: set[str] | None = None,
) -> None:
    ignore = ignore_keys or set()
    if isinstance(base, dict) and isinstance(target, dict):
        state_diff = base.get("isCurrent") != target.get("isCurrent")
        local_ignore = set(ignore) | {"isCurrent"}
        if state_diff:
            # aria-current="page" によるアクティブ配色差のみ許容し、フォント・寸法・座標は厳密比較する
            local_ignore |= {"color", "backgroundColor", "borderBottomColor"}
        keys = sorted(set(base.keys()) | set(target.keys()))
        for k in keys:
            if k in local_ignore:
                continue
            compare_dicts(f"{prefix}.{k}", base.get(k), target.get(k), diffs, ignore)
        return
    if isinstance(base, list) and isinstance(target, list):
        if len(base) != len(target):
            diffs.append(f"{prefix}: length {target!r} != baseline {base!r}")
            return
        for i, (b_item, t_item) in enumerate(zip(base, target)):
            compare_dicts(f"{prefix}[{i}]", b_item, t_item, diffs, ignore)
        return
    if isinstance(base, (int, float)) and isinstance(target, (int, float)):
        if abs(base - target) > NUMERIC_TOLERANCE_PX:
            diffs.append(f"{prefix}: {target} != baseline {base} (diff={target - base:+.1f}px)")
        return
    if base != target:
        diffs.append(f"{prefix}: {target!r} != baseline {base!r}")


def run_audit(pages: tuple[str, ...] | None = None) -> tuple[list[str], tuple[str, ...]]:
    target_pages = pages if pages is not None else discover_target_pages(DOCS_DIR)
    chromium = find_chromium()
    if not chromium:
        raise RuntimeError("Chromium binary not found in PATH")

    server, http_port = start_local_http_server(DOCS_DIR)
    base_url = f"http://127.0.0.1:{http_port}"
    port = find_free_port()
    try:
        with tempfile.TemporaryDirectory(prefix="portal_header_audit_", ignore_cleanup_errors=True) as profile_dir:
            proc = subprocess.Popen(
                [
                    chromium,
                    "--headless=new",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    f"--remote-debugging-port={port}",
                    f"--user-data-dir={profile_dir}",
                    "about:blank",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                ws_url = None
                deadline = time.time() + 10.0
                while time.time() < deadline:
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as resp:
                            targets = json.loads(resp.read().decode("utf-8"))
                        page_targets = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
                        if page_targets:
                            ws_url = page_targets[0]["webSocketDebuggerUrl"]
                            break
                    except Exception:
                        time.sleep(0.15)
                if not ws_url:
                    raise RuntimeError("Failed to connect to Headless Chromium CDP")

                cdp = SimpleCDP(ws_url)
                try:
                    cdp.call("Page.enable")
                    cdp.call("Runtime.enable")
                    failures: list[str] = []

                    for vp_name, vp in VIEWPORTS.items():
                        measurements: dict[str, dict[str, Any]] = {}
                        for page_rel in target_pages:
                            measurements[page_rel] = measure_page(cdp, base_url, page_rel, vp["width"], vp["height"])

                        base = measurements[BASELINE_PAGE]
                        if base["overflowX"]:
                            failures.append(f"[{vp_name}] {BASELINE_PAGE}: horizontal overflow detected")

                        for page_rel in target_pages:
                            if page_rel == BASELINE_PAGE:
                                continue
                            cur = measurements[page_rel]
                            if cur["overflowX"]:
                                failures.append(f"[{vp_name}] {page_rel}: horizontal overflow detected")
                            page_diffs: list[str] = []
                            compare_dicts("header", base, cur, page_diffs, ignore_keys={"overflowX"})
                            for d in page_diffs:
                                failures.append(f"[{vp_name}] {page_rel} -> {d}")
                    return failures, target_pages
                finally:
                    cdp.close()
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
    finally:
        server.shutdown()
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="全ページ共通ヘッダーの描画整合性チェック")
    parser.parse_args()
    try:
        failures, checked_pages = run_audit()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if failures:
        print(f"HEADER_CONSISTENCY_FAIL ({len(failures)} discrepancies):", file=sys.stderr)
        for line in failures:
            print(f"  - {line}", file=sys.stderr)
        return 1

    print(
        f"HEADER_CONSISTENCY_PASS: {len(checked_pages)} pages x {len(VIEWPORTS)} viewports "
        f"(desktop 1440x900, tablet 768x900, mobile 390x844) matched docs/{BASELINE_PAGE} over HTTP with 0 discrepancies."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
