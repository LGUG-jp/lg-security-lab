"""Reporting checks with synthetic results, no scanner or database required."""
import unittest

from run_phase2_benchmark import reproducibility


class ReportingTest(unittest.TestCase):
    def test_repeated_failure_is_not_success(self):
        for field in ("os_detected", "sbom_components"):
            for sbom, match in ((1, None), (0, 1)):
                row = dict(rc_sbom=sbom, rc_vuln=match)
                self.assertIsNone(reproducibility([row, row], field))

    def test_comparison_needs_two_successes(self):
        row = dict(rc_sbom=0, rc_vuln=0, vuln_count=0, vuln_sha256="a",
                   os_detected="none", sbom_components=0)
        for field in ("os_detected", "sbom_components"):
            self.assertIsNone(reproducibility([row], field))
            self.assertTrue(reproducibility([row, row], field))
            for key in (field, "vuln_sha256", "vuln_count"):
                self.assertFalse(reproducibility([row, {**row, key: "changed"}], field))
