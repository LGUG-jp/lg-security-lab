"""Run with PUBLIC_DOCS and optionally CHROMIUM for the integration test."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import build


class TestBatch(unittest.TestCase):
    @unittest.skipUnless(os.getenv("PUBLIC_DOCS"), "set PUBLIC_DOCS to the public docs directory")
    def test_real_and_partial(self):
        root = Path(os.environ["PUBLIC_DOCS"]).resolve()
        with tempfile.TemporaryDirectory() as folder, build.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
            work = Path(folder)
            good = work / "good"
            self.assertEqual(build.build(root, good, browser), 0)
            verified = json.loads((good / "manifest.json").read_text())["verified"]
            self.assertEqual(set(verified), set(build.TARGETS))
            for record in verified.values():
                self.assertEqual(record["pdf_sha256"], build.digest((good / record["file"]).read_bytes()))
            with self.assertRaises(FileExistsError):
                build.build(root, good, browser)

            docs = work / "docs"
            (docs / "data").mkdir(parents=True)
            catalog = json.loads((root / "data/catalog.json").read_bytes())
            items = {item["id"]: item for item in catalog["items"]}
            general, management, full, short, essentials = build.TARGETS
            for key in (general, management, essentials):
                href = verified[key]["source"]
                (docs / href).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / href, docs / href)
            items[general]["version"] = "v99.99"
            items[management]["meta"]["slides"] += 1
            items[short]["primary_action"]["href"] = "../invalid_view.html"
            (docs / "data/catalog.json").write_text(json.dumps(catalog))
            partial = work / "partial"
            self.assertEqual(build.build(docs, partial, browser), 2)
            result = json.loads((partial / "manifest.json").read_text())
            self.assertEqual(set(result["failed"]), {general, management, full, short})
            self.assertEqual(set(result["verified"]), {essentials})
            self.assertEqual({p.name for p in partial.iterdir()},
                             {"manifest.json", result["verified"][essentials]["file"]})
            browser.close()

    def test_required_check_cannot_be_skipped(self):
        from unittest.mock import patch
        import stage
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder) / "site"
            with patch.object(stage, "scan", side_effect=SystemExit(42)):
                with self.assertRaises(SystemExit):
                    stage.stage(site, None)
            self.assertFalse(site.exists())

    def test_partial_site(self):
        from unittest.mock import patch
        import stage
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            site = work / "site"
            docs = Path("docs")
            shutil.copytree(docs, site)
            raw = (docs / "data/catalog.json").read_bytes()
            items = {i["id"]: i for i in json.loads(raw)["items"]}
            key, *failed = build.TARGETS
            item = items[key]
            href = item["primary_action"]["href"]
            pdf = work / "test.pdf"
            pdf.write_bytes(b"test fixture")
            record = dict(file=pdf.name, pdf_sha256=build.digest(pdf.read_bytes()), source=href,
                          html_sha256=build.digest((docs / href).read_bytes()),
                          version=item["version"], pages=item["meta"]["slides"] + 1)
            (work / "manifest.json").write_text(json.dumps(dict(
                catalog_sha256=build.digest(raw), verified={key: record}, failed=failed)))
            with patch.object(stage, "scan") as scan, patch.object(stage, "inspect_pdf"):
                stage.prepare(docs, site, work, work / "reports")
                self.assertEqual(scan.call_count, 2)
            self.assertEqual(list(site.rglob("*.pdf")), [site / "training/pdf/test.pdf"])
            rows = json.loads((site / "data/catalog.json").read_bytes())["items"]
            for row in rows:
                actions = row.get("secondary_actions", [])
                links = [a for a in actions if a["href"].endswith(".pdf")]
                self.assertEqual(len(links), int(row["id"] == key))
