#!/usr/bin/env python3
"""Unit tests for the AI-generated code static guardrails validation kit."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import run_guardrails_validation as runner
import setup_fixtures


class TestGuardrailsValidation(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.cases_dir = self.tmp_dir / "cases"
        setup_fixtures.setup_fixtures(self.cases_dir)
        gt_src = Path(__file__).resolve().parent / "ground_truth.json"
        self.gt_path = self.tmp_dir / "ground_truth.json"
        self.gt_path.write_text(gt_src.read_text(encoding="utf-8"), encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assert_incomplete_input_rejected(self, case_id: str) -> None:
        out = self.tmp_dir / "incomplete"
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as stopped:
            runner.main(["--ground-truth", str(self.gt_path), "--out-dir", str(out)])
        self.assertEqual(stopped.exception.code, 2)
        self.assertIn(case_id, err.getvalue())
        self.assertFalse((out / "validation_summary.json").exists())

    def test_missing_dataset(self) -> None:
        self.cases_dir.rename(self.tmp_dir / "unavailable")
        self.assert_incomplete_input_rejected("C01")

    def test_incomplete_case(self) -> None:
        (self.cases_dir / "C04_injection_xss" / "viewer.html").unlink()
        self.assert_incomplete_input_rejected("C04")

    def test_empty_file(self) -> None:
        (self.cases_dir / "C08_indirect_evasion_limit" / "config.json").write_bytes(b"")
        self.assert_incomplete_input_rejected("C08")

    def test_fixture_count_matches_ground_truth(self) -> None:
        gt = json.loads(self.gt_path.read_text(encoding="utf-8"))
        self.assertEqual(len(gt["cases"]), 12)
        for case in gt["cases"]:
            self.assertTrue((self.tmp_dir / case["target_path"]).is_dir(), case["case_id"])

    def test_condition_a_and_b_metrics_and_reproducibility(self) -> None:
        out_dir = self.tmp_dir / "out"
        rc = runner.main(
            [
                "--condition",
                "both",
                "--runs",
                "2",
                "--ground-truth",
                str(self.gt_path),
                "--out-dir",
                str(out_dir),
            ]
        )
        self.assertEqual(rc, 0)
        summary = json.loads((out_dir / "validation_summary.json").read_text(encoding="utf-8"))

        cond_a = summary["conditions"]["condition_a"]
        cond_b = summary["conditions"]["condition_b"]

        # Accounting invariant and expected discrimination
        a_counts = cond_a["runs"][0]["counts"]
        b_counts = cond_b["runs"][0]["counts"]
        self.assertEqual(sum(a_counts.values()), 12)
        self.assertEqual(sum(b_counts.values()), 12)

        # Condition A suffers FNs (C05-C08) and FPs (C09-C10)
        self.assertEqual(a_counts, {"TP": 4, "FP": 2, "FN": 4, "TN": 1, "未検証": 1})
        # Condition B catches C01-C07 with 0 FP, while C08 remains FN (static limit) and C12 unverified
        self.assertEqual(b_counts, {"TP": 7, "FP": 0, "FN": 1, "TN": 3, "未検証": 1})

        # Reproducibility across 2 runs
        self.assertEqual(cond_a["reproducibility"]["matched"], 12)
        self.assertEqual(cond_b["reproducibility"]["matched"], 12)


if __name__ == "__main__":
    unittest.main()
