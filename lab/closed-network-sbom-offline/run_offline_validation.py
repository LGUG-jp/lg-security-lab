#!/usr/bin/env python3
"""Run offline SBOM generation (CycloneDX) and offline vulnerability matching via Trivy."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DEBIAN_VERSION_MAP = {
    "C03": "11.0\n",
    "C07": "12.8\n",
}


def run_cmd(cmd: list[str], env: dict[str, str]) -> tuple[int, str, str, float]:
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
    elapsed = round(time.perf_counter() - t0, 3)
    return proc.returncode, proc.stdout, proc.stderr, elapsed


def evaluate_case(expected: str, rc_sbom: int, rc_vuln: int | None, vuln_count: int) -> str:
    if rc_sbom != 0 or rc_vuln != 0:
        return "未検証（処理失敗）"
    if expected == "不明":
        return "未検証（自動判定不可・人確認要）"
    detected = vuln_count > 0
    if expected == "該当":
        return "TP" if detected else "FN"
    if expected == "非該当":
        return "FP" if detected else "TN"
    return "未検証"


def run_condition(
    condition: str,
    gt: dict,
    trivy_bin: str,
    cache_dir: str,
    out_dir: Path,
    runs: int,
    env: dict[str, str],
) -> dict:
    all_runs = []
    cond_dir = out_dir / f"condition_{condition}"
    cond_dir.mkdir(parents=True, exist_ok=True)

    for run_idx in range(1, runs + 1):
        run_results = []
        run_dir = cond_dir / f"run_{run_idx}"
        run_dir.mkdir(parents=True, exist_ok=True)

        for case in gt["cases"]:
            cid = case["case_id"]
            src_target = BASE_DIR / case["target_path"]
            sbom_path = run_dir / f"{cid}.cdx.json"
            vuln_path = run_dir / f"{cid}.vuln.json"

            use_rootfs = condition == "B" and cid in DEBIAN_VERSION_MAP
            tmp_ctx = tempfile.TemporaryDirectory() if use_rootfs else None
            try:
                if use_rootfs:
                    target = Path(tmp_ctx.name) / cid
                    shutil.copytree(src_target, target)
                    (target / "etc" / "debian_version").write_text(
                        DEBIAN_VERSION_MAP[cid], encoding="utf-8", newline="\n"
                    )
                    subcmd = "rootfs"
                else:
                    target = src_target
                    subcmd = "fs"

                # Step 1: Offline SBOM generation (CycloneDX)
                sbom_cmd = [
                    trivy_bin,
                    subcmd,
                    "--format",
                    "cyclonedx",
                    "--offline-scan",
                    "--skip-version-check",
                    "--disable-telemetry",
                    "--skip-db-update",
                    "--skip-java-db-update",
                    "--cache-dir",
                    cache_dir,
                    "--output",
                    str(sbom_path),
                    str(target),
                ]
                rc_sbom, _, err_sbom, sec_sbom = run_cmd(sbom_cmd, env)
            finally:
                if tmp_ctx is not None:
                    tmp_ctx.cleanup()

            components = []
            if rc_sbom == 0 and sbom_path.exists():
                sbom_data = json.loads(sbom_path.read_text(encoding="utf-8"))
                components = sbom_data.get("components", [])

            # Step 2: Offline vulnerability matching using generated SBOM
            if rc_sbom != 0:
                rc_vuln, err_vuln, sec_vuln = None, "", 0.0
                vulns = []
            else:
                vuln_cmd = [
                    trivy_bin,
                    "sbom",
                    "--format",
                    "json",
                    "--offline-scan",
                    "--skip-version-check",
                    "--disable-telemetry",
                    "--skip-db-update",
                    "--skip-java-db-update",
                    "--cache-dir",
                    cache_dir,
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
            cve_list_sha256 = hashlib.sha256(
                json.dumps(unique_cves, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            verdict = evaluate_case(case["expected"], rc_sbom, rc_vuln, len(unique_cves))

            run_results.append(
                {
                    "case_id": cid,
                    "expected": case["expected"],
                    "scan_mode": subcmd,
                    "rc_sbom": rc_sbom,
                    "rc_vuln": rc_vuln,
                    "sbom_components": len(components),
                    "unique_cve_count": len(unique_cves),
                    "cve_list_sha256": cve_list_sha256,
                    "sample_cves": unique_cves[:5],
                    "verdict": verdict,
                    "sec_sbom": sec_sbom,
                    "sec_vuln": sec_vuln,
                    "err_sbom": err_sbom.strip()[-200:] if rc_sbom != 0 else "",
                    "err_vuln": err_vuln.strip()[-200:] if rc_vuln not in (0, None) else "",
                }
            )

        all_runs.append({"run": run_idx, "results": run_results})

    if runs < 2:
        reproducibility = {
            "status": "未確認（実行回数1回）",
            "matched": None,
            "comparable": 0,
            "excluded": len(gt["cases"]),
        }
    else:
        repro_matches = 0
        comparable = 0
        excluded = 0
        for idx in range(len(gt["cases"])):
            verdicts = [r["results"][idx]["verdict"] for r in all_runs]
            hashes = [r["results"][idx]["cve_list_sha256"] for r in all_runs]
            if any(v == "未検証（処理失敗）" for v in verdicts):
                excluded += 1
                continue
            comparable += 1
            if len(set(verdicts)) == 1 and len(set(hashes)) == 1:
                repro_matches += 1
        reproducibility = {
            "status": "確認済み",
            "matched": repro_matches,
            "comparable": comparable,
            "excluded": excluded,
        }

    return {
        "condition": condition,
        "runs": all_runs,
        "reproducibility": reproducibility,
    }


def main() -> None:
    default_trivy = shutil.which("trivy") or os.path.expanduser("~/.local/bin/trivy")
    parser = argparse.ArgumentParser()
    parser.add_argument("--trivy-bin", default=default_trivy)
    parser.add_argument("--cache-dir", default="/tmp/trivy-offline-cache")
    parser.add_argument("--out-dir", default="/tmp/closed-network-sbom-runs")
    parser.add_argument("--condition", choices=["A", "B", "both"], default="both")
    parser.add_argument("--runs", type=int, default=2)
    args = parser.parse_args()

    gt = json.loads((BASE_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Clear proxy env vars and enforce Trivy offline flags
    env = os.environ.copy()
    for k in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    ):
        env.pop(k, None)

    conditions = ["A", "B"] if args.condition == "both" else [args.condition]
    results = {}
    for cond in conditions:
        results[cond] = run_condition(
            cond, gt, args.trivy_bin, args.cache_dir, out_dir, args.runs, env
        )

    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
