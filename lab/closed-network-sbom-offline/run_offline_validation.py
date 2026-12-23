#!/usr/bin/env python3
"""Run 2-pass offline SBOM generation (CycloneDX) and offline vulnerability matching via Trivy."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def run_cmd(cmd: list[str], env: dict[str, str]) -> tuple[int, str, str, float]:
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
    elapsed = round(time.perf_counter() - t0, 3)
    return proc.returncode, proc.stdout, proc.stderr, elapsed


def evaluate_case(expected: str, vuln_count: int, component_count: int) -> str:
    if expected == "不明":
        return "未検証（自動判定不可・人確認要）"
    detected = vuln_count > 0
    if expected == "該当":
        return "TP" if detected else "FN"
    if expected == "非該当":
        return "FP" if detected else "TN"
    return "未検証"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trivy-bin", default=os.path.expanduser("~/.local/bin/trivy"))
    parser.add_argument("--cache-dir", default="/tmp/trivy-offline-cache")
    parser.add_argument("--out-dir", default="/tmp/closed-network-sbom-runs")
    parser.add_argument("--runs", type=int, default=2)
    args = parser.parse_args()

    gt = json.loads((BASE_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Clear proxy env vars and enforce Trivy offline flags
    env = os.environ.copy()
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        env.pop(k, None)

    all_runs = []
    for run_idx in range(1, args.runs + 1):
        run_results = []
        run_dir = out_dir / f"run_{run_idx}"
        run_dir.mkdir(parents=True, exist_ok=True)

        for case in gt["cases"]:
            cid = case["case_id"]
            target = BASE_DIR / case["target_path"]
            sbom_path = run_dir / f"{cid}.cdx.json"
            vuln_path = run_dir / f"{cid}.vuln.json"

            # Step 1: Offline SBOM generation (CycloneDX)
            sbom_cmd = [
                args.trivy_bin,
                "fs",
                "--format",
                "cyclonedx",
                "--offline-scan",
                "--skip-db-update",
                "--skip-java-db-update",
                "--cache-dir",
                args.cache_dir,
                "--output",
                str(sbom_path),
                str(target),
            ]
            rc_sbom, _, err_sbom, sec_sbom = run_cmd(sbom_cmd, env)

            components = []
            if rc_sbom == 0 and sbom_path.exists():
                sbom_data = json.loads(sbom_path.read_text(encoding="utf-8"))
                components = sbom_data.get("components", [])

            # Step 2: Offline vulnerability matching using generated SBOM
            vuln_cmd = [
                args.trivy_bin,
                "sbom",
                "--format",
                "json",
                "--offline-scan",
                "--skip-db-update",
                "--skip-java-db-update",
                "--cache-dir",
                args.cache_dir,
                "--output",
                str(vuln_path),
                str(sbom_path),
            ]
            rc_vuln, _, err_vuln, sec_vuln = run_cmd(vuln_cmd, env)

            vulns = []
            if rc_vuln == 0 and vuln_path.exists():
                vdata = json.loads(vuln_path.read_text(encoding="utf-8"))
                for res in vdata.get("Results") or []:
                    for v in res.get("Vulnerabilities") or []:
                        vulns.append(
                            {
                                "id": v.get("VulnerabilityID"),
                                "pkg": v.get("PkgName"),
                                "installed": v.get("InstalledVersion"),
                                "fixed": v.get("FixedVersion", ""),
                                "severity": v.get("Severity"),
                            }
                        )

            unique_cves = sorted({v["id"] for v in vulns if v.get("id")})
            verdict = evaluate_case(case["expected"], len(unique_cves), len(components))

            run_results.append(
                {
                    "case_id": cid,
                    "expected": case["expected"],
                    "rc_sbom": rc_sbom,
                    "rc_vuln": rc_vuln,
                    "sbom_components": len(components),
                    "unique_cve_count": len(unique_cves),
                    "sample_cves": unique_cves[:5],
                    "verdict": verdict,
                    "sec_sbom": sec_sbom,
                    "sec_vuln": sec_vuln,
                    "err_sbom": err_sbom.strip()[-200:] if rc_sbom != 0 else "",
                    "err_vuln": err_vuln.strip()[-200:] if rc_vuln != 0 else "",
                }
            )

        all_runs.append({"run": run_idx, "results": run_results})

    # Reproducibility check across runs
    repro_matches = 0
    comparable = 0
    for idx in range(len(gt["cases"])):
        verdicts = [r["results"][idx]["verdict"] for r in all_runs]
        cves = [r["results"][idx]["sample_cves"] for r in all_runs]
        comparable += 1
        if len(set(verdicts)) == 1 and all(c == cves[0] for c in cves):
            repro_matches += 1

    summary = {
        "runs": all_runs,
        "reproducibility": {
            "matched": repro_matches,
            "comparable": comparable,
        },
    }
    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
