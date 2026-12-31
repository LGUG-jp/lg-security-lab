"""Generate standard PDFs from a trusted public checkout. Never deploy or edit docs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

from playwright.sync_api import sync_playwright
from pypdf import PdfReader

TARGETS = {
    "training-general-2026": "general/2026",
    "training-management-2026": "management/2026",
    **{f"training-newcomer-{v}-2026": f"newcomer/2026/{v}"
       for v in ("full", "short", "essentials")},
}


LABELS = dict(zip(TARGETS, ("general", "management", "newcomer-120min",
                            "newcomer-60min", "newcomer-30min"), strict=True))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compact(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def validate(path, count, version, headings):
    fonts = subprocess.check_output(["pdffonts", str(path)], timeout=60).decode()
    if "NotoSansCJKjp" not in fonts or "WenQuanYi" in fonts:
        raise ValueError("unexpected Japanese font")
    pages = PdfReader(path).pages
    if len(pages) != count + 1 or len(headings) != count:
        raise ValueError("slide or appendix count mismatch")
    for i, page in enumerate(pages, 1):
        box = page.cropbox
        if page.rotation or abs(float(box.width) - 960) > 1 or abs(float(box.height) - 540) > 1:
            raise ValueError(f"unexpected 16:9 page size on page {i}")
    raw = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", str(path), "-"],
                         check=True, capture_output=True, timeout=60).stdout.decode()
    texts = [compact(t) for t in raw.rstrip("\f").split("\f")]
    if len(texts) != len(pages):
        raise ValueError("text page count mismatch")
    for i, text in enumerate(texts, 1):
        if len(text) < 20 or "\ufffd" in text:
            raise ValueError(f"blank or unreadable page {i}")
    for i, heading in enumerate(headings, 1):
        # PDF text extraction may separate Latin runs from Japanese text.
        key = re.sub(r"[^一-龯ぁ-んァ-ヶ]", "", heading)
        body = re.sub(r"[^一-龯ぁ-んァ-ヶ]", "", texts[i - 1])
        if len(key) >= 4 and key not in body:
            raise ValueError(f"heading mismatch on page {i}")
    if not all(key in texts[-1] for key in ("出典", "権利", "CCBY4.0", "MIT", "LG-Security-Lab")):
        raise ValueError("missing attribution")
    if not re.search(r"全国(?:自治体)?共通版" + re.escape(version) + r"(?![.0-9])", texts[0]):
        raise ValueError("catalog and cover versions differ")
    if not re.search(re.escape(version) + r"(?![.0-9])", texts[-1][:120]):
        raise ValueError("catalog and appendix versions differ")


def render(browser, source, target, item):
    errors = []
    context = browser.new_context(locale="ja-JP", offline=True, service_workers="block",
                                  viewport={"width": 1280, "height": 720})
    try:
        page = context.new_page()
        page.set_default_timeout(15000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.add_init_script("window.print = () => { window.printRequested = true }")
        page.goto(source.as_uri())
        # Limit the override to the disposable print context. Linux system-ui
        # can choose a non-Japanese CJK fallback even with Noto installed.
        page.evaluate("""() => {
          document.documentElement.style.setProperty('--font-sans',
            '"Noto Sans", "Noto Sans CJK JP", sans-serif');
          document.documentElement.style.setProperty('--font-mono',
            '"DejaVu Sans Mono", "Noto Sans CJK JP", monospace');
        }""")
        page.locator("#btn-print").click()
        page.locator('input[name="print-format"][value="16-9"]').check()
        page.locator("#btn-print-exec").click()
        page.emulate_media(media="print")
        page.evaluate("""async () => {
          await document.fonts.ready;
          await Promise.all(Array.from(document.images, img => img.decode()));
          await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
          if (!window.printRequested) throw Error('print not requested');
        }""")
        headings = page.locator(".slide:visible").evaluate_all("""slides => slides.map((s,i) => {
          if (s.scrollHeight > s.clientHeight+1 || s.scrollWidth > s.clientWidth+1)
            throw Error('slide overflow: '+(i+1));
          return s.querySelector('.slide-title')?.innerText || '';
        })""")
        page.pdf(path=str(target), print_background=True, prefer_css_page_size=True,
                 display_header_footer=False)
        if errors:
            raise ValueError("page script error")
    finally:
        context.close()
    validate(target, item["meta"]["slides"], item["version"], headings)


def build(docs, out, browser):
    # A new directory prevents old PDFs being mistaken for current output.
    out.mkdir(parents=True, exist_ok=False)
    catalog = (docs / "data/catalog.json").read_bytes()
    items = json.loads(catalog)["items"]
    result = {"catalog_sha256": digest(catalog), "verified": {}, "failed": [], "reasons": {}}
    for key, folder in TARGETS.items():
        tmp = out / (key + ".part")
        try:
            item, = [row for row in items if row["id"] == key]
            href = item["primary_action"]["href"]
            source = (docs / href).resolve()
            if source.parent != docs / "training" / folder or not source.name.endswith("_view.html"):
                raise ValueError("unexpected viewer path")
            original = digest(source.read_bytes())
            render(browser, source, tmp, item)
            if original != digest(source.read_bytes()):
                raise ValueError("source changed during generation")
            pdf_hash = digest(tmp.read_bytes())
            version = item["version"]
            if not re.fullmatch(r"v[0-9]+(?:[.][0-9]+)+", version):
                raise ValueError("invalid version")
            name = f"FY2026-{LABELS[key]}-{version}-{pdf_hash[:16]}.pdf"
            tmp.rename(out / name)
            result["verified"][key] = dict(file=name, pdf_sha256=pdf_hash, source=href,
                                           html_sha256=original, version=item["version"],
                                           pages=item["meta"]["slides"] + 1)
            print(key, name, flush=True)
        except Exception as exc:
            result["failed"].append(key)
            # Do not expose browser logs, file contents or paths in public CI.
            reason = str(exc) if type(exc) is ValueError else type(exc).__name__
            if not re.fullmatch(r"[a-zA-Z0-9 :.-]{1,85}", reason):
                reason = type(exc).__name__
            result["reasons"][key] = reason
            print(key, reason, file=sys.stderr)
        finally:
            tmp.unlink(missing_ok=True)
    manifest = out / "manifest.tmp"
    manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    manifest.rename(out / "manifest.json")
    return 2 if result["failed"] else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("docs", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        try:
            code = build(args.docs.resolve(), args.out, browser)
        finally:
            browser.close()
    sys.exit(code)
