#!/usr/bin/env python3
"""理解度テスト 配布用単一HTML生成・file://直開き E2E自動検証（Python標準ライブラリ + Headless Chromium）。

使い方:
    python tools/quiz/test_standalone_e2e.py

検証内容:
  1. ローカルHTTPサーバーで docs/quiz/ を開き、設定画面で条件を指定して配布用単一HTMLを生成する。
  2. 生成された単一HTMLを一時ファイルとして保存し、独立プロファイルの Headless Chromium で
     file:// 直開きする（CDP Fetch により外部通信・対象外 file:// アクセスを検出・遮断）。
  3. 単体配布版（file://）で以下を検証する:
     - JS例外 0件、console.error 0件、外部通信 0件、対象外 file:// 参照 0件
     - file-protocol-notice が表示されないこと
     - テストモード完走（回答・未回答なし採点・総合正答率・ジャンル別正答率・解説・関連教材テキスト表示）
     - 誤答がある場合の「誤答のみ再出題」完走
     - 学習モード完走（1問ずつ即時正誤・解説表示）
     - 再読み込み後も同じ問題を出題し、収録された固定順問題の選択肢順を維持すること
     - スマホ幅（390x844）で横はみ出しがないこと
     - @media print エミュレーションでエラーがないこと
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import shutil
import socket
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
SLIDES_TOOLS_DIR = REPO_ROOT / "tools" / "slides"
sys.path.insert(0, str(SLIDES_TOOLS_DIR))

from check_visual_regression import SimpleCDP, classify_request_url  # noqa: E402


def find_browser() -> str:
    env_bin = os.environ.get("CHROMIUM_BIN")
    if env_bin and Path(env_bin).exists():
        return env_bin
    candidates = [
        "chromium",
        "chromium-browser",
        "google-chrome",
        "chrome",
        "msedge",
        "/usr/bin/chromium",
        "/usr/bin/google-chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if os.path.isabs(c):
            if Path(c).exists():
                return c
        else:
            found = shutil.which(c)
            if found:
                return found
    raise FileNotFoundError("Headless Chrome / Chromium / Edge が見つかりません（CHROMIUM_BIN で指定可）")


def start_static_server(directory: Path) -> tuple[http.server.ThreadingHTTPServer, int, list[str]]:
    requested_paths: list[str] = []

    class RecordingHandler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            requested_paths.append(self.path)
            super().do_GET()

        def log_message(self, format: str, *args: Any) -> None:
            pass

    handler = functools.partial(RecordingHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port, requested_paths


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def launch_browser(browser_bin: str, user_data_dir: str, debug_port: int) -> subprocess.Popen[bytes]:
    args = [
        browser_bin,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-networking",
        f"--user-data-dir={user_data_dir}",
        f"--remote-debugging-port={debug_port}",
        "about:blank",
    ]
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_for_cdp_ws(debug_port: int, timeout: float = 15.0) -> str:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{debug_port}/json/list"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as res:
                targets = json.loads(res.read().decode("utf-8"))
                for t in targets:
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                        return t["webSocketDebuggerUrl"]
        except Exception:
            time.sleep(0.2)
    raise RuntimeError("CDP WebSocket endpoint に接続できませんでした")


def eval_js(cdp: SimpleCDP, expr: str, await_promise: bool = True) -> Any:
    return cdp.eval(expr, await_promise=await_promise)


def wait_until(cdp: SimpleCDP, predicate_js: str, timeout: float = 10.0) -> Any:
    deadline = time.time() + timeout
    while time.time() < deadline:
        val = eval_js(cdp, predicate_js, await_promise=False)
        if val:
            return val
        time.sleep(0.1)
    raise TimeoutError(f"条件待機がタイムアウトしました: {predicate_js}")


def verify_genre_radar(cdp: SimpleCDP) -> list[list[str]]:
    """図と表は同じ採点結果。未測定を0点にしたり補間したりしない。"""
    actual = eval_js(cdp, """(() => ({
        rows: [...document.querySelectorAll('#genre-stats-body tr')].map(row => ({
            id: row.dataset.genreId,
            cells: [...row.cells].map(cell => cell.textContent),
            scope: row.cells[0].scope,
        })),
        points: [...document.querySelectorAll('.radar-point')].map(node => [
            node.dataset.genreId, Number(node.dataset.accuracy),
            Number(node.getAttribute('cx')), Number(node.getAttribute('cy'))
        ]),
        values: [...document.querySelectorAll('.radar-axis-value')].map(node =>
            [node.dataset.genreId, node.textContent]),
        area: [...document.querySelectorAll('.radar-score-area')].map(node =>
            node.getAttribute('points')),
        painted: document.querySelector('.genre-radar-svg').getBoundingClientRect().width > 0,
        hiddenFromAT: document.querySelector('.genre-radar-svg').getAttribute('aria-hidden'),
    }))()""")
    assert len(actual["rows"]) == 4 and actual["painted"], actual
    assert actual["hiddenFromAT"] == "true", actual
    expected_points = []
    expected_values = []
    for i, row in enumerate(actual["rows"]):
        _, correct, total, rate = row["cells"]
        assert row["scope"] == "row", row
        expected_values.append([row["id"], rate])
        if total == "0":
            assert correct == "—" and rate == "未測定", row
        else:
            accuracy = int(100 * int(correct) / int(total) + 0.5)
            assert rate == f"{accuracy}%", row
            dx, dy = [(0, -1), (1, 0), (0, 1), (-1, 0)][i]
            expected_points.append([row["id"], accuracy,
                280 + dx * 116 * accuracy / 100,
                210 + dy * 116 * accuracy / 100])
    assert actual["values"] == expected_values, actual
    assert len(actual["points"]) == len(expected_points), actual
    for got, expected in zip(actual["points"], expected_points):
        assert got[:2] == expected[:2], (got, expected)
        assert all(abs(a - b) < 0.001 for a, b in zip(got[2:], expected[2:])), (got, expected)
    assert len(actual["area"]) == (1 if len(expected_points) == 4 else 0), actual
    if actual["area"]:
        coords = [[float(v) for v in point.split(",")] for point in actual["area"][0].split()]
        assert len(coords) == 4
        assert all(abs(a-b) < 0.001 for pt, exp in zip(coords, expected_points)
                   for a,b in zip(pt, exp[2:])), actual
    return [row["cells"] for row in actual["rows"]]


def generate_standalone_from_http(
    browser_bin: str,
    port: int,
    out_dir: Path,
    requested_paths: list[str],
) -> tuple[Path, dict[str, Any]]:
    user_dir = tempfile.mkdtemp(prefix="lg_quiz_http_")
    debug_port = find_free_port()
    proc = launch_browser(browser_bin, user_dir, debug_port)
    try:
        ws_url = wait_for_cdp_ws(debug_port)
        cdp = SimpleCDP(ws_url)
        try:
            cdp.call("Page.enable")
            cdp.call("Runtime.enable")
            cdp.call(
                "Page.setDownloadBehavior",
                {"behavior": "allow", "downloadPath": str(out_dir)},
            )
            cdp.call("Page.navigate", {"url": f"http://127.0.0.1:{port}/quiz/"})
            wait_until(
                cdp,
                "document.getElementById('view-setup') && !document.getElementById('view-setup').hidden",
            )

            # 初期表示では manifest.json のみ取得し、ジャンルJSONを先読みしていないこと
            initial_genre_reqs = [
                p for p in requested_paths if "/quiz/data/" in p and "manifest.json" not in p
            ]
            assert not initial_genre_reqs, f"初期表示でジャンルJSONが先読みされました: {initial_genre_reqs}"

            # 1ジャンル（governance）のみ選択してテスト開始 → governance.json?v=... だけ取得されること
            eval_js(
                cdp,
                """(() => {
                    document.getElementById('clear-all-genres-btn').click();
                    const gov = document.getElementById('genre-governance');
                    gov.click();
                    document.getElementById('mode-test').click();
                    const count5 = document.getElementById('count-5');
                    count5.checked = true;
                    count5.dispatchEvent(new Event('change', { bubbles: true }));
                    document.getElementById('start-quiz-btn').click();
                    document.getElementById('audience-general').click();
                    return true;
                })()""",
                await_promise=False,
            )
            wait_until(cdp, "!document.getElementById('view-runner').hidden")

            after_single_genre_reqs = [
                p for p in requested_paths if "/quiz/data/" in p and "manifest.json" not in p
            ]
            assert len(after_single_genre_reqs) == 1, f"1ジャンル開始時の取得件数が不正: {after_single_genre_reqs}"
            assert after_single_genre_reqs[0].startswith("/quiz/data/governance.json?v="), (
                f"版付きURLで取得されていません: {after_single_genre_reqs[0]}"
            )

            # 取得中の対象者変更は、開始済みの受験とその再出題には反映しない。
            for retry in (False, True):
                if retry:
                    eval_js(cdp, "document.getElementById('retry-wrong-btn').click()")
                eval_js(cdp, "document.getElementById('finish-test-btn').click()")
                eval_js(cdp, "document.getElementById('confirm-dialog-ok').click()")
                wait_until(cdp, "!document.getElementById('view-result').hidden")
                meta = eval_js(cdp, "document.getElementById('result-meta-line').textContent")
                assert "対象：全対象者" in meta, meta
                rows = verify_genre_radar(cdp)
                assert rows[0][1:] == ["0", "5", "0%"], rows
                assert all(row[1:] == ["—", "0", "未測定"] for row in rows[1:]), rows

            eval_js(cdp, "document.getElementById('back-to-setup-btn').click()")
            wait_until(cdp, "!document.getElementById('view-setup').hidden")

            busy = eval_js(
                cdp,
                """(() => {
                    document.getElementById('audience-all').click();
                    document.getElementById('select-all-genres-btn').click();
                    const modeTest = document.getElementById('mode-test');
                    modeTest.checked = true;
                    modeTest.dispatchEvent(new Event('change', { bubbles: true }));
                    const count10 = document.getElementById('count-10');
                    count10.checked = true;
                    count10.dispatchEvent(new Event('change', { bubbles: true }));
                    document.getElementById('export-standalone-btn').click();
                    // 取得中に次の条件を選んでも出力中のファイルには反映しない。
                    document.getElementById('count-5').click();
                    document.getElementById('mode-study').click();
                    return document.getElementById('export-standalone-btn').disabled;
                })()""",
                await_promise=False,
            )

            assert busy, "出力中に再度出力できます"
            wait_until(
                cdp,
                """(() => {
                    const el = document.getElementById('export-status-msg');
                    return el && !el.hidden && el.textContent.includes('を出力しました');
                })()""",
                timeout=15.0,
            )

            # governance.json はキャッシュ再利用され、全4ジャンルが版付きURLで各1回だけ取得されること
            all_genre_reqs = [
                p for p in requested_paths if "/quiz/data/" in p and "manifest.json" not in p
            ]
            assert len(all_genre_reqs) == 4, f"キャッシュ再利用を含めたジャンル取得回数が不正: {all_genre_reqs}"
            assert all("?v=" in p for p in all_genre_reqs), f"版付きURLでない取得が含まれます: {all_genre_reqs}"

            # ダウンロードファイルの生成を待機
            deadline = time.time() + 10.0
            while time.time() < deadline:
                files = list(out_dir.glob("security-quiz-*.html"))
                if files and files[0].stat().st_size > 1000:
                    return files[0], {
                        "initial_genre_fetches": len(initial_genre_reqs),
                        "single_genre_fetches": len(after_single_genre_reqs),
                        "total_genre_fetches": len(all_genre_reqs),
                    }
                time.sleep(0.1)
            raise RuntimeError("配布用単一HTMLのダウンロードファイルが確認できませんでした")
        finally:
            cdp.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(user_dir, ignore_errors=True)


def verify_standalone_file_protocol(browser_bin: str, html_path: Path) -> dict[str, Any]:
    user_dir = tempfile.mkdtemp(prefix="lg_quiz_file_")
    debug_port = find_free_port()
    proc = launch_browser(browser_bin, user_dir, debug_port)
    blocked_external: list[str] = []
    blocked_other_file: list[str] = []
    js_exceptions: list[str] = []
    console_errors: list[str] = []

    try:
        ws_url = wait_for_cdp_ws(debug_port)
        cdp = SimpleCDP(ws_url)
        try:
            cdp.call("Page.enable")
            cdp.call("Runtime.enable")
            cdp.call("Emulation.setDeviceMetricsOverride", {
                "width": 1280, "height": 900, "deviceScaleFactor": 1, "mobile": False
            })
            cdp.call("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})

            def handle_event(msg: dict[str, Any]) -> None:
                method = msg.get("method", "")
                params = msg.get("params", {})
                if method == "Fetch.requestPaused":
                    req_id = params["requestId"]
                    url = params.get("request", {}).get("url", "")
                    kind = classify_request_url(url, html_path)
                    if kind == "allow":
                        cdp.send_async("Fetch.continueRequest", {"requestId": req_id})
                    else:
                        if kind == "external":
                            blocked_external.append(url)
                        else:
                            blocked_other_file.append(url)
                        cdp.send_async("Fetch.failRequest", {"requestId": req_id, "errorReason": "BlockedByClient"})
                elif method == "Runtime.exceptionThrown":
                    desc = params.get("exceptionDetails", {}).get("text", "exception")
                    js_exceptions.append(desc)
                elif method == "Runtime.consoleAPICalled":
                    if params.get("type") == "error":
                        console_errors.append(str(params.get("args", [])))

            cdp.event_hook = handle_event

            file_url = html_path.resolve().as_uri()
            cdp.call("Page.navigate", {"url": file_url})
            wait_until(
                cdp,
                "document.getElementById('view-setup') && !document.getElementById('view-setup').hidden",
            )

            # 1. 初期状態の確認（file-protocol-notice が存在しない、10問収録、テストモード初期選択）
            init_info = eval_js(
                cdp,
                """(() => ({
                    hasFileNotice: Boolean(document.getElementById('file-protocol-notice')),
                    modeTestChecked: document.getElementById('mode-test').checked,
                    badge: document.getElementById('bank-version-badge').textContent,
                    questionCount: window.__LG_QUIZ_STANDALONE__.questions.length,
                    breakdown: Array.from(document.querySelectorAll('.genre-counts li'),
                        li => [li.querySelector('span').textContent, parseInt(li.querySelector('b').textContent, 10)]),
                    genres: window.__LG_QUIZ_STANDALONE__.manifest.genres,
                    questionGenres: window.__LG_QUIZ_STANDALONE__.questions.map(q => q.genre),
                }))()""",
                await_promise=False,
            )
            assert not init_info["hasFileNotice"], "単体配布版に file-protocol-notice が含まれています"
            assert init_info["modeTestChecked"], "出力時に指定したテストモードが初期選択されていません"
            assert init_info["questionCount"] == 10, f"収録問題数が期待と異なります: {init_info['questionCount']}"
            expected_counts = {
                genre["label"]: init_info["questionGenres"].count(genre["id"])
                for genre in init_info["genres"] if genre["id"] in init_info["questionGenres"]
            }
            assert dict(init_info["breakdown"]) == expected_counts, "開始画面のジャンル内訳が収録問題と不一致"

            # 2. テストモードで全10問回答（前半5問は正解、後半5問は意図的に最初の不正解を選択して誤答を作る）
            eval_js(cdp, "document.getElementById('start-quiz-btn').focus()")
            enter = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13}
            cdp.call("Input.dispatchKeyEvent", {**enter, "type": "keyDown", "text": "\r"})
            cdp.call("Input.dispatchKeyEvent", {**enter, "type": "keyUp"})
            wait_until(cdp, "!document.getElementById('view-runner').hidden")

            first_run_order = eval_js(
                cdp,
                """(() => {
                    const order = [];
                    const total = window.__LG_QUIZ_STANDALONE__.questions.length;
                    for (let i = 0; i < total; i += 1) {
                        const prompt = document.getElementById('question-prompt').textContent;
                        const inputs = Array.from(document.querySelectorAll('#options-container input'));
                        const optIds = inputs.map((el) => el.value);
                        order.push({ prompt, optIds });
                        const primary = document.querySelectorAll('#runner-actions .btn-primary');
                        const visible = [...primary].filter(btn => btn.getClientRects().length);
                        const expected = i + 1 < total ? 'next-question-btn' : 'finish-test-btn';
                        if (visible.length !== 1 || visible[0].id !== expected) throw Error('テストの主操作が不正');
                        if (document.getElementById('study-feedback').getClientRects().length) throw Error('採点前に解説が表示された');
                        const q = window.__LG_QUIZ_STANDALONE__.questions.find((item) => item.prompt === prompt);
                        if (i < 5) {
                            for (const inp of inputs) {
                                if (q.correct_option_ids.includes(inp.value)) inp.click();
                            }
                        } else {
                            const wrongInp = inputs.find((inp) => !q.correct_option_ids.includes(inp.value));
                            if (wrongInp) wrongInp.click();
                        }
                        if (i + 1 < total) {
                            document.getElementById('next-question-btn').click();
                        }
                    }
                    document.getElementById('finish-test-btn').click();
                    return order;
                })()""",
                await_promise=False,
            )

            wait_until(cdp, "!document.getElementById('view-result').hidden")
            result_info = eval_js(
                cdp,
                """(() => ({
                    accuracy: document.getElementById('result-accuracy').textContent,
                    fraction: document.getElementById('result-fraction').textContent,
                    genreRows: Array.from(document.querySelectorAll('#genre-stats-body tr'),
                        row => Array.from(row.cells, cell => cell.textContent)),
                    retryVisible: !document.getElementById('retry-wrong-btn').hidden,
                    relatedLinksCount: document.querySelectorAll('#review-list a.related-link').length,
                    relatedTextCount: document.querySelectorAll('#review-list .related-material-text').length,
                }))()""",
                await_promise=False,
            )
            assert result_info["accuracy"] == "50%", f"正答率が期待と異なります: {result_info}"
            assert result_info["fraction"] == "5 / 10 問正解", f"正答数が期待と異なります: {result_info}"
            rows = result_info["genreRows"]
            assert sum(int(row[1]) for row in rows if row[2] != "0") == 5
            assert sum(int(row[2]) for row in rows) == 10
            assert verify_genre_radar(cdp) == rows
            assert result_info["retryVisible"] is True
            assert result_info["relatedLinksCount"] == 0, "単体配布版に相対リンク <a> が残っています"
            assert result_info["relatedTextCount"] >= 1, "関連教材のテキスト表示が確認できません"

            cdp.call("Emulation.setEmulatedMedia", {"media": "print"})
            assert eval_js(cdp, """document.getElementById('result-accuracy').offsetHeight > 0 &&
                document.getElementById('review-list').offsetHeight > 0 &&
                document.querySelector('.genre-radar-svg').getBoundingClientRect().width > 0 &&
                document.getElementById('print-result-btn').offsetHeight === 0""")
            cdp.call("Emulation.setEmulatedMedia", {"media": "screen"})

            # 3. 誤答のみ再出題（5問）
            eval_js(cdp, "document.getElementById('retry-wrong-btn').click(); true", await_promise=False)
            wait_until(cdp, "!document.getElementById('view-runner').hidden")
            retry_heading = eval_js(cdp, "document.getElementById('runner-heading').textContent", await_promise=False)
            assert "全 5 問" in retry_heading, f"誤答再出題の問題数が不正: {retry_heading}"

            def finish_correctly(count: int, study: bool) -> list[str]:
                prompts = eval_js(cdp, """((count, study) => {
                    const prompts = [];
                    const byId = id => document.getElementById(id);
                    for (let i = 0; i < count; i++) {
                        const prompt = byId('question-prompt').textContent;
                        prompts.push(prompt);
                        const q = window.__LG_QUIZ_STANDALONE__.questions.find(item => item.prompt === prompt);
                        for (const input of document.querySelectorAll('#options-container input')) {
                            if (q.correct_option_ids.includes(input.value)) input.click();
                        }
                        if (study) {
                            const actions = () => [...document.querySelectorAll('#runner-actions button')]
                                .filter(btn => btn.getClientRects().length).map(btn => btn.id).join(',');
                            if (actions() !== 'submit-study-btn') throw Error('確定前に別の操作が表示された');
                            byId('submit-study-btn').click();
                            const feedback = byId('study-feedback');
                            if (!feedback.getClientRects().length || !feedback.textContent.trim()) throw Error('解説なし');
                            if (actions() !== 'next-question-btn') throw Error('確定後の操作が不正');
                            if (q.diagram && !feedback.innerText.includes(q.diagram.title)) throw Error('図解なし');
                        }
                        byId(study || i + 1 < count ? 'next-question-btn' : 'finish-test-btn').click();
                    }
                    return prompts;
                })""" + f"({count}, {json.dumps(study)})")
                wait_until(cdp, "!document.getElementById('view-result').hidden")
                assert eval_js(cdp, "document.getElementById('result-fraction').textContent") == f"{count} / {count} 問正解"
                verify_genre_radar(cdp)
                assert not eval_js(cdp, "document.documentElement.scrollWidth > document.documentElement.clientWidth")
                return prompts

            retry = finish_correctly(5, False)
            assert sorted(retry) == sorted(item["prompt"] for item in first_run_order[5:])
            eval_js(cdp, "document.getElementById('back-to-setup-btn').click()")
            wait_until(cdp, "!document.getElementById('view-setup').hidden")

            eval_js(
                cdp,
                """(() => {
                    const modeStudy = document.getElementById('mode-study');
                    modeStudy.checked = true;
                    modeStudy.dispatchEvent(new Event('change', { bubbles: true }));
                    document.getElementById('start-quiz-btn').click();
                    return true;
                })()""",
                await_promise=False,
            )
            wait_until(cdp, "!document.getElementById('view-runner').hidden")

            # 4. スマホ幅（390x844）で横はみ出しがないこと
            cdp.call("Emulation.setDeviceMetricsOverride", {
                "width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True
            })
            mobile_overflow = eval_js(
                cdp,
                "document.documentElement.scrollWidth > document.documentElement.clientWidth",
                await_promise=False,
            )
            assert not mobile_overflow, "スマホ幅（390px）で横はみ出しが発生しました"

            expected = sorted(item["prompt"] for item in first_run_order)
            assert sorted(finish_correctly(10, True)) == expected

            # 5. リロード後も shuffle_options: false は固定順維持
            cdp.call("Page.navigate", {"url": file_url})
            wait_until(
                cdp,
                "document.getElementById('view-setup') && !document.getElementById('view-setup').hidden",
            )
            eval_js(cdp, "document.getElementById('start-quiz-btn').click(); true", await_promise=False)
            wait_until(cdp, "!document.getElementById('view-runner').hidden")
            second_run_order = eval_js(
                cdp,
                """(() => {
                    const order = [];
                    const total = window.__LG_QUIZ_STANDALONE__.questions.length;
                    for (let i = 0; i < total; i += 1) {
                        const prompt = document.getElementById('question-prompt').textContent;
                        const inputs = Array.from(document.querySelectorAll('#options-container input'));
                        order.push({ prompt, optIds: inputs.map((el) => el.value) });
                        if (i + 1 < total) document.getElementById('next-question-btn').click();
                    }
                    return order;
                })()""",
                await_promise=False,
            )

            # shuffle_options: false の問題は両回で選択肢順が固定であること
            fixed_map = eval_js(
                cdp,
                """(() => {
                    const map = {};
                    for (const q of window.__LG_QUIZ_STANDALONE__.questions) {
                        if (q.shuffle_options === false) {
                            map[q.prompt] = q.options.map((o) => o.id);
                        }
                    }
                    return map;
                })()""",
                await_promise=False,
            )
            for run in (first_run_order, second_run_order):
                for item in run:
                    if item["prompt"] in fixed_map:
                        assert item["optIds"] == fixed_map[item["prompt"]], (
                            f"shuffle_options: false の順序が崩れました: {item}"
                        )

            assert sorted(item["prompt"] for item in second_run_order) == expected
            eval_js(cdp, "new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))))")
            assert not blocked_external, f"外部通信を検出しました: {blocked_external}"
            assert not blocked_other_file, f"対象外 file:// アクセスを検出しました: {blocked_other_file}"
            assert not js_exceptions, f"JS例外を検出しました: {js_exceptions}"
            assert not console_errors, f"console.error を検出しました: {console_errors}"

            return {
                "file": html_path.name,
                "size_bytes": html_path.stat().st_size,
                "question_count": init_info["questionCount"],
                "accuracy_check": result_info["accuracy"],
                "retry_checked": True,
                "study_mode_checked": True,
                "mobile_overflow": mobile_overflow,
                "external_requests": len(blocked_external),
                "other_file_requests": len(blocked_other_file),
                "js_exceptions": len(js_exceptions),
                "console_errors": len(console_errors),
            }
        finally:
            cdp.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(user_dir, ignore_errors=True)


def main() -> int:
    browser_bin = find_browser()
    server, port, requested_paths = start_static_server(DOCS_DIR)
    out_dir = Path(tempfile.mkdtemp(prefix="lg_quiz_export_"))
    try:
        html_path, lazy_stats = generate_standalone_from_http(browser_bin, port, out_dir, requested_paths)
        summary = verify_standalone_file_protocol(browser_bin, html_path)
        summary.update(lazy_stats)
        print("OK: standalone E2E passed:", json.dumps(summary, ensure_ascii=False))
        return 0
    finally:
        server.shutdown()
        shutil.rmtree(out_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
