"""Run with PUBLIC_DOCS and optionally CHROMIUM for the integration test."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import build
import stage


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


class TestStaging(unittest.TestCase):
    def test_required_check_cannot_be_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder) / "site"
            with patch.object(stage, "scan", side_effect=SystemExit(42)):
                with self.assertRaises(SystemExit):
                    stage.stage(site, None)
            self.assertFalse(site.exists())

    def check_site(self, count):
        keys = list(build.TARGETS)
        verified = set(keys[:count])

        def render(browser, source, target, item):
            if item["id"] not in verified:
                raise ValueError("fixture failure")
            target.write_bytes(item["id"].encode())

        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder) / "site"
            summary = Path(folder) / "summary"
            with (patch.dict(os.environ, GITHUB_STEP_SUMMARY=str(summary)),
                  patch.object(stage, "sync_playwright"),
                  patch.object(build, "render", side_effect=render),
                  patch.object(stage, "scan") as scan,
                  patch.object(stage, "inspect_pdf") as inspect):
                if count:
                    stage.stage(site, None)
                else:
                    with self.assertRaisesRegex(ValueError, "no verified training PDFs"):
                        stage.stage(site, None)
            report = summary.read_text(encoding="utf-8")
            for key in keys[count:]:
                self.assertIn(f"{key}　除外　fixture failure", report)
            self.assertEqual(inspect.call_count, count)
            if not count:
                self.assertIn("配備を停止", report)
                self.assertFalse(site.exists())
                return
            self.assertNotIn("配備を停止", report)
            self.assertEqual(scan.call_count, 3)
            rows = json.loads((site / "data/catalog.json").read_bytes())["items"]
            linked = set()
            for row in rows:
                actions = row.get("secondary_actions", [])
                links = [a for a in actions if a["href"].endswith(".pdf")]
                self.assertEqual(len(links), int(row["id"] in verified))
                for link in links:
                    pdf = site / link["href"]
                    self.assertEqual(pdf.read_bytes(), row["id"].encode())
                    linked.add(pdf)
            self.assertEqual(len(linked), count)
            self.assertEqual(set(site.rglob("*.pdf")), linked)

    def test_no_success(self):
        self.check_site(0)

    def test_partial_success(self):
        self.check_site(2)

    def test_all_success(self):
        self.check_site(len(build.TARGETS))
