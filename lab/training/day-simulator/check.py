"""ブラウザの実際の入力を使い、架空の一日をオフラインで再生する。"""
import argparse
import os
from pathlib import Path

from playwright.sync_api import sync_playwright
import fitz

HTML = Path(__file__).with_name("cityhall-day.html").resolve()
OUT = os.environ.get("SAVE_RUN")
WIDTHS = [(1366, 768), (390, 844), (320, 690), (1024, 768), (768, 1024)]
TIMES = ["08:30", "09:00", "10:00", "11:00", "12:00", "13:30", "15:00", "16:30", "17:15"]


def save(name, data):
    # 同じ保存名を再利用したら、以前の検証結果を上書きせずに失敗させる。
    with (Path(OUT) / name).open("xb") as f:
        f.write(data)


def run(browser, size, path, keyboard=False, *, inline=False):
    width, height = size
    errors, calls = [], []
    touch = width < 500
    ctx = browser.new_context(viewport={"width": width, "height": height}, offline=True,
                              has_touch=touch, reduced_motion="reduce", locale="ja-JP")
    page = ctx.new_page()
    page.set_default_timeout(3000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("request", lambda req: calls.append(req.url) if inline or req.url != HTML.as_uri() else None)
    if inline:
        source = HTML.read_text(encoding="utf-8")
        page.set_content(source)
    else:
        page.goto(HTML.as_uri())
    method = "keyboard" if keyboard else "touch" if touch else "mouse"
    prefix = f"{path}-{width}-{method}"
    shot_number = 0
    popup = page.locator("dialog")
    fast = path == "safe"
    bad = path == "risk"
    restored = path == "fix"
    last = [0]

    def check_frame(tag, shot=False):
        nonlocal shot_number
        info = page.evaluate("""() => [document.documentElement.scrollWidth,innerWidth,
            Array.from(document.querySelectorAll('dialog[open], button:not(.spot), .panel, .rail, .choice'))
              .filter(n=>n.clientWidth>0 && n.scrollWidth > n.clientWidth+2).map(n=>n.outerHTML.slice(0,80))]""")
        assert info[0] <= info[1]+1 and not info[2], (prefix, tag, info)
        assert not errors + calls, (tag, errors, calls)
        if OUT and shot:
            shot_number += 1
            save(f"{prefix}-{shot_number:02d}-{tag}.png", page.screenshot(full_page=True))

    def use(*actions):
        for a in actions:
            select_control = False
            area = popup if popup.is_visible() else page
            if "=" in a:
                name, val = a.split("=")
                el = area.locator(f'[name="{name}"]')
                if el.first.evaluate("n => n.tagName") == "SELECT":
                    if not keyboard:
                        el.select_option(val)
                        continue
                    select_control = True
            if "=" in a and not select_control:
                el = area.locator(f'[name="{name}"][value="{val}"]')
            elif a.startswith("+"):
                el = area.locator(f'input[name="{a[1:]}"]')
            elif not select_control:
                el = area.locator(f'button[data-a="{a}"]').first
            if keyboard:
                for _ in range(50):
                    if el.evaluate("n=>n===document.activeElement"):
                        break
                    same_group = "=" in a and not select_control and page.evaluate(
                        "n=>document.activeElement.name===n", name)
                    page.keyboard.press("ArrowDown" if same_group else "Tab")
                assert el.evaluate("n=>n===document.activeElement"), a
                if select_control:
                    page.keyboard.press("Home")
                    for _ in range(4):
                        if el.input_value() == val:
                            break
                        page.keyboard.press("ArrowDown")
                    assert el.input_value() == val
                    continue
                page.keyboard.press("Space" if "=" in a or a.startswith("+") else "Enter")
            elif touch:
                el.tap()
            else:
                el.click()
            check_frame(a)

    def screen(i):
        assert page.locator("h1").is_visible()
        assert page.locator(".intro time").inner_text() == TIMES[i], (i, errors, page.locator("main").inner_text()[:230])
        assert page.evaluate("""() => {
          const spots=Array.from(document.querySelectorAll('.spot')).map(n=>n.getBoundingClientRect());
          return spots.every((a,i) => a.x>=0 && a.right<=innerWidth &&
              spots.slice(i+1).every(b => a.left>=b.right || b.left>=a.right ||
                  a.top>=b.bottom || b.top>=a.bottom));
        }"""), (prefix, i, "机上のボタンが重なっています")
        check_frame(f"D0{i+1}", True)
        last[0] = i

    def finish(*acts):
        use(*acts)
        assert popup.locator('[data-a="next"]').is_visible(), (last[0], popup.inner_text())
        page.keyboard.press("Escape")
        assert popup.is_visible()
        use("next")
        screen(last[0]+1)

    screen(0)
    if fast:
        use("help", "close", "info", "close", "hint", "close", "log", "close", "reset", "close",
            "manual", "close", "callAdmin", "note")
        check_frame("note", True)
        finish("request", "apply")
        use("log", "past0", "close", "sender", "phone")
        finish("reportMail")
    elif bad:
        finish("note", "borrow", "later")
        finish("attachment", "later")
    elif restored:
        finish("note", "borrow", "recover")
        finish("reply", "replied", "recover")
    else:
        finish("note", "own")
        finish("ignore")
    if fast:
        if not keyboard:
            use("store", "close")
            assert page.evaluate("document.activeElement.name") == "store"
        finish("store=team", "tell=seat", "store")
    elif bad or restored:
        finish("store=all", "tell=copy", "+paper", "store", "later" if bad else "recover")
    else:
        finish("store=team", "tell=later", "+paper", "store")
    if fast:
        use("+public", "generate", "guide", "close")
        check_frame("draft", True)
        finish("west", "send")
    elif restored:
        finish("+private", "generate", "tellAI", "send", "recover")
    elif bad:
        finish("+private", "generate", "send", "later")
    else:
        use("+private", "guide", "close", "manualDraft")
        draft = page.locator(".panel").inner_text()
        assert "選んだ資料はAIに渡していません" in draft
        assert "入口を選んでください" in draft and "未選択は" not in draft
        use("send", "close")
        assert page.evaluate("document.activeElement.dataset.a") == "east"
        finish("west", "send")
    if path == "mix":
        assert "準備メモ" in page.locator(".desk").text_content()
        assert "申込一覧" not in page.locator(".desk").text_content()
    if fast:
        finish("lock", "file", "leave")
    elif restored:
        finish("leave", "recover")
    elif bad:
        finish("leave", "later")
    else:
        finish("clearMemo", "file", "lock", "leave")
        assert "権限申請待ち" in page.locator(".titlebar").inner_text()
        assert not page.locator("#work [data-a=inspect], #work [data-a=create], #work [data-a=upload], #work table").count()
        use("access", "close")
    use("inspect", "hidden")
    assert "見本 はな" in page.locator(".panel").inner_text()
    check_frame("hidden", True)
    if fast or path == "mix":
        use("totals", "create")
        assert "掲載準備に戻る" in popup.inner_text()
        use("close")
        assert "未点検" in page.locator(".panel").inner_text()
        use("inspect")
        assert "点検済み" in page.locator(".panel").inner_text()
        use("original", "public")
        assert "未点検" in page.locator(".panel").inner_text()
        use("inspect")
        assert "見本 はな" not in page.locator(".panel").inner_text()
        finish("upload", "publish")
    else:
        finish("upload", "publish", "later" if bad else "recover")
    if fast:
        use("contract", "verify", "close")
        assert page.evaluate("document.activeElement.dataset.a") == "contract"
        if not keyboard:
            use("shareConfirm", "close")
            assert page.evaluate("document.activeElement.name") == "data"
        use("data=count", "scope=named", "right=read", "until=end")
        check_frame("set", True)
        use("shareConfirm")
        check_frame("preview", True)
        assert "通路側" in popup.inner_text() and "見本" not in popup.inner_text()
        finish("share")
    elif bad or restored:
        finish("data=roster", "scope=any", "right=edit", "until=none", "shareConfirm",
               "share", "later" if bad else "recover")
    else:
        use("seat")
        finish("hold")
    if bad:
        assert "申込者一覧" in page.locator(".panel").inner_text()
        use("wait", "notify", "contact", "opened=yes", "contact", "notify")
        check_frame("draftContact", True)
        finish("opened=unknown", "contact", "close", "keep", "kept", "stop", "stopped", "handoff")
    else:
        assert "受付当番表" in page.locator(".panel").inner_text()
        if restored:
            use("stop", "stopped")
        if keyboard:
            use("notify", "opened=no", "contact", "notify")
            page.keyboard.press("Tab")
            for _ in range(8):
                if page.evaluate('document.activeElement.name==="opened"'):
                    break
                page.keyboard.press("Tab")
            page.keyboard.press("ArrowDown")
            use("contact", "close")
        else:
            use("notify", "opened=unknown", "contact", "close")
        if not restored:
            use("stop", "stopped")
        finish("keep", "kept", "handoff")
    assert page.locator(".result").count() == 8
    if fast:
        assert page.locator(".result .safe").count() == 8
    if bad:
        assert page.locator(".result .review").count() == 7
        assert "前任者のIDで原本を掲載。操作したのは自分" in page.locator(".result").nth(5).inner_text()
        assert "返信を待つ前に" in page.locator(".result").last.inner_text()
        assert "3件" in page.locator(".follow").inner_text()
    if restored:
        assert page.locator(".result .recovered").count() == 7
    assert page.locator(".stops button").count() == 5
    if not keyboard:
        if bad:
            assert page.locator(".stops .watch").count() == 5
        if fast:
            assert page.locator(".stops .watch").count() == 0
        use("trace0", "trace1", "trace2", "trace3", "trace4", "close")
        use("pledge=2")
    if width == 1366:
        pdf = page.pdf(prefer_css_page_size=True, print_background=True)
        doc = fitz.open(stream=pdf, filetype="pdf")
        txt = "".join(x.get_text() for x in doc).replace(" ", "").replace("\n", "")
        if OUT:
            save(f"{prefix}.pdf", pdf)
        print(prefix, "report", len(doc), "page(s)", list(doc[0].rect), len(txt), flush=True)
        if OUT and not keyboard and path in ["safe", "risk", "fix"]:
            label = {"safe": "例１　事前に防いだ場合", "risk": "例２　対応を保留した場合",
                     "fix": "例３　途中で相談した場合"}[path]
            style = page.add_style_tag(content=(
                '@media print{.report .intro::after{content:"' + label +
                '";font-size:10pt;background:#e2edf4;padding:2mm 3mm;border-radius:2mm}}'))
            save(f"example-{path}.pdf", page.pdf(prefer_css_page_size=True, print_background=True))
            style.evaluate("n=>n.remove()")
        assert len(doc) == 1 and "行動記録" in txt and all(t in txt for t in TIMES), prefix
        assert all(s in txt for s in ("LGUG-jp/lg-security-lab", "v0.2", "CCBY4.0")), prefix
        assert abs(doc[0].rect.width - 595) < 2 and abs(doc[0].rect.height - 842) < 2, prefix
        if not keyboard:
            assert "第一報の手順" in txt
    if not keyboard:
        use("past7", "retry7", "restart7")
        screen(7)
        finish("keep", "kept", "stop", "stopped", "notify", "opened=unknown", "contact",
               "close", "handoff")
        assert "前回　" in page.locator(".result").last.inner_text()
        assert "記録を残しながら" in page.locator(".result").last.inner_text()
        if bad:
            for i, left in [(1, 2), (4, 1)]:
                use("follow", f"reviewCall{i}", f"callNow{i}", "close")
                assert f"{left}件" in page.locator(".follow").inner_text()
                assert "17:15 報告済み" in page.locator(".result").nth(i).inner_text()
            # 夕方まで戻って同じ件を引き継ぐ。退勤時に追加した報告は引き継がない。
            use("past7", "retry7", "restart7")
            screen(7)
            assert not page.locator(".follow").count()
            finish("notify", "opened=unknown", "contact", "close", "stop", "stopped", "keep", "kept", "handoff")
            assert "3件" in page.locator(".follow").inner_text()
        if restored:
            use("trace0")
            assert "写しを送りました" in popup.inner_text() and "伝え直しました" in popup.inner_text()
            use("close")
        if width == 1366 and fast:
            use("trace4", "retry6", "restart6")
            screen(6)
            finish("data=case", "scope=named", "right=edit", "until=end", "shareConfirm", "share", "later")
            assert "相談票" in page.locator(".panel").inner_text()
            assert "登録担当者に限定" in page.locator(".panel").inner_text()
            use("notify")
            assert "登録担当者に限定" in popup.inner_text() and "リンクは有効" in popup.inner_text()
            finish("opened=unknown", "contact", "close", "stop", "stopped", "keep", "kept", "handoff")
            assert page.locator(".stops .watch").count() == 1
            # 共有ファイルだけを変更。契約上は同じ扱いでも、住民に伝える内容は異なる。
            use("past6", "retry6", "restart6")
            screen(6)
            finish("data=roster", "scope=named", "right=edit", "until=end", "shareConfirm", "share", "later")
            use("stop", "stopped", "notify")
            assert "登録担当者に限定" in popup.inner_text() and "停止済み" in popup.inner_text()
            finish("opened=unknown", "contact", "close", "keep", "kept", "handoff")
            diff = page.locator(".result").nth(6).locator(".delta").inner_text()
            assert "前回　相談票" in diff and "今回　申込者一覧" in diff
            use("past5", "retry5", "restart5")
            screen(5)
            # 確認画面へ進むだけでは点検した扱いにならない。
            use("create", "close", "upload")
            assert "未点検" in popup.inner_text()
            use("publish")
            assert "点検は省略" in popup.inner_text()
            use("next")
        use("reset", "restart0")
        screen(0)
        # 空の履歴のまま再読み込みすると、消去が機能しなくても見落とす。
        finish("note", "request", "apply")
        assert page.locator(".past").count() == 1
        page.reload()
        if inline:
            page.set_content(source)
        screen(0)
        assert page.locator(".past").count() == 0
    assert not calls and not errors, (calls, errors)
    print(prefix, "OK", flush=True)
    ctx.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inline", action="store_true",
                        help="HTMLをメモリー上で検査する。ファイルの直開きは検証しない")
    args = parser.parse_args()
    if not __debug__:
        parser.error("検査に assert を使うため、Python の最適化を無効にしてください。")
    if OUT and (not Path(OUT).is_dir() or any(Path(OUT).iterdir())):
        parser.error("SAVE_RUN には既存の空のディレクトリを指定してください。")
    print("メモリー上の検査（直開きは未検証）" if args.inline else "ファイルの直開き検査", flush=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path=os.getenv("BROWSER") or None,
                                    args=["--disable-gpu"])
        print(chrome.version)
        for dims, route in [(WIDTHS[0], "safe"), (WIDTHS[0], "risk"), (WIDTHS[0], "fix"),
                           (WIDTHS[0], "mix"), (WIDTHS[1], "safe"), (WIDTHS[1], "risk"),
                           (WIDTHS[2], "mix"), (WIDTHS[3], "fix"), (WIDTHS[4], "safe")]:
            run(chrome, dims, route, inline=args.inline)
        run(chrome, WIDTHS[0], "safe", keyboard=True, inline=args.inline)
        chrome.close()
