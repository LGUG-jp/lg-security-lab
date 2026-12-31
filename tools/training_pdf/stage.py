"""Construct a clean Pages directory. All mandatory checks fail closed."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from build import TARGETS, PdfReader, build, digest, sync_playwright


def require(ok, message):
    if not ok:
        raise ValueError(message)


def scan(path):
    subprocess.run([sys.executable, "tools/check_publication.py", "--artifacts", str(path)],
                   check=True)


def inspect_pdf(pdf, report):
    # Images and embedded fonts come from the scanned single HTML and local fonts.
    # Fail on attachments or active content. Scan generated text and metadata too.
    reader = PdfReader(pdf)
    require(not reader.is_encrypted and not reader.attachments, "unexpected attachment")
    root = reader.root_object
    require(not any(k in root for k in ("/OpenAction", "/AA", "/AcroForm", "/Names")),
            "unexpected PDF catalog entry")
    details = [str(reader.metadata)]
    if "/Metadata" in root:
        details.append(root["/Metadata"].get_data().decode())
    for page in reader.pages:
        require("/AA" not in page, "unexpected page action")
        for ref in page.get("/Annots", []):
            obj = ref.get_object()
            action = obj.get("/A", {})
            require(obj.get("/Subtype") == "/Link" and "/AA" not in obj and
                    (not action or (action.get("/S") == "/URI" and
                                    str(action.get("/URI")).startswith("https://"))),
                    "unexpected annotation")
            details.append(str(obj))
    text = subprocess.check_output(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], timeout=60)
    report.write_bytes(text + "\n".join(details).encode())


def prepare(docs, site, generated, reports):
    data = json.loads((generated / "manifest.json").read_bytes())
    ok, failed = data["verified"], set(data["failed"])
    require(set(ok) | failed == set(TARGETS) and not failed.intersection(ok), "incomplete batch")
    require(ok, "no verified training PDFs; deployment stopped")
    catalog = site / "data/catalog.json"
    require(digest(catalog.read_bytes()) == data["catalog_sha256"], "catalog changed")
    content = json.loads(catalog.read_bytes())
    items = {i["id"]: i for i in content["items"]}
    output = site / "training/pdf"
    output.mkdir()
    reports.mkdir()
    for key, record in ok.items():
        item = items[key]
        href = item["primary_action"]["href"]
        require(href == record["source"] and item["version"] == record["version"] and
                record["pages"] == item["meta"]["slides"] + 1 and
                digest((site / href).read_bytes()) == record["html_sha256"], "source mismatch")
        name = record["file"]
        require(Path(name).name == name and name.endswith(".pdf"), "invalid path")
        pdf = generated / name
        require(digest(pdf.read_bytes()) == record["pdf_sha256"], "PDF changed")
        inspect_pdf(pdf, reports / (name + ".txt"))
        item["secondary_actions"].insert(0, {
            "label": "PDFをダウンロード",
            "sub": f"標準版（16:9）・{record['pages']}ページ・{pdf.stat().st_size / 1e6:.1f} MB",
            "href": "training/pdf/" + name, "download": name,
        })
    catalog.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    scan(site)
    scan(reports)
    for record in ok.values():
        name = record["file"]
        shutil.copyfile(generated / name, output / name)
        require(digest((output / name).read_bytes()) == record["pdf_sha256"], "copy mismatch")
    subprocess.run([sys.executable, "tools/portal/build.py", "--check",
                    "--docs", str(site), "--catalog", str(catalog)], check=True)
    for src in docs.rglob("*"):
        if src.is_file() and src.relative_to(docs).as_posix() != "data/catalog.json":
            require((site / src.relative_to(docs)).read_bytes() == src.read_bytes(), "URL changed")


def stage(site, chromium):
    start = time.monotonic()
    docs = Path("docs").resolve()
    require(not site.exists() and not site.is_relative_to(docs), "use a fresh output path")
    require(not any(p.is_symlink() or p.suffix.lower() == ".pdf" for p in docs.rglob("*")),
            "unexpected symlink or PDF in docs")
    scan(docs)
    site.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=site.parent) as folder:
        work = Path(folder)
        generated = work / "generated"
        shutil.copytree(docs, work / "site")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chromium)
            build(docs, generated, browser)
            browser.close()
        data = json.loads((generated / "manifest.json").read_bytes())
        lines = ["## 研修PDF（生成・紙面検証）", ""]
        for key in TARGETS:
            if key in data["verified"]:
                lines.append(f"- {key}　{data['verified'][key]['pages']}ページ")
            else:
                lines.append(f"- {key}　除外　{data['reasons'][key]}")
                print(f"::warning::{key} excluded")
        if not data["verified"]:
            lines.append("\n**全版のPDF生成・検証に失敗したため、配備を停止します。直前の公開版を維持します。**")
        try:
            prepare(docs, work / "site", generated, work / "reports")
        finally:
            lines.append(f"\n検査を含む処理時間 {time.monotonic() - start:.1f} 秒\n")
            print("\n".join(lines))
            if os.getenv("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                    f.write("\n".join(lines))
        (work / "site").rename(site)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("site", type=Path)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    stage(args.site.resolve(), args.chromium)
