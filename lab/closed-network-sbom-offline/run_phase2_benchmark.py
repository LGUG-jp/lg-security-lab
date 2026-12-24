#!/usr/bin/env python3
"""Run Phase 2 offline experiments: C03 2x2 factor isolation & server-scale synthetic SBOM benchmark."""

from __future__ import annotations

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


def clean_offline_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in [
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ]:
        env.pop(key, None)
    return env


def run_with_rss(cmd: list[str], env: dict[str, str]) -> dict:
    """Measure wall time and exact per-process peak RSS (MiB) via os.wait4."""
    t0 = time.perf_counter()
    # Avoid blocking on stderr while reading stdout. Keep wait4 for per-child RSS.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdout=out, stderr=err, env=env)
        _, status, rusage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        out.seek(0)
        err.seek(0)
        stdout = out.read().decode(errors="replace")
        stderr = err.read().decode(errors="replace")
    elapsed = round(time.perf_counter() - t0, 3)
    rc = proc.returncode
    return {
        "returncode": rc,
        "stdout": stdout,
        "stderr": stderr,
        "elapsed_sec": elapsed,
        "peak_rss_mib": round(rusage.ru_maxrss / 1024, 2),
    }


def extract_vuln_summary(vuln_json_path: Path) -> tuple[int, str]:
    data = json.loads(vuln_json_path.read_text(encoding="utf-8"))
    vulns: list[str] = []
    for result in data.get("Results") or []:
        for v in result.get("Vulnerabilities") or []:
            vulns.append(f"{v.get('PkgName', '')}:{v.get('InstalledVersion', '')}:{v.get('VulnerabilityID', '')}")
    vulns.sort()
    digest = hashlib.sha256("\n".join(vulns).encode("utf-8")).hexdigest()
    return len(vulns), digest


def extract_sbom_meta(sbom_json_path: Path) -> tuple[int, str]:
    data = json.loads(sbom_json_path.read_text(encoding="utf-8"))
    comps = data.get("components") or []
    os_name = "none"
    for c in comps:
        if c.get("type") == "operating-system":
            os_name = f"{c.get('name', '')} {c.get('version', '')}".strip()
            break
    return len(comps), os_name


def reproducibility(records: list[dict], field: str) -> bool | None:
    if len(records) < 2 or any(r["rc_sbom"] != 0 or r["rc_vuln"] != 0 for r in records):
        return None
    return len({(r["vuln_count"], r["vuln_sha256"], r[field]) for r in records}) == 1


def run_c03_isolation(trivy_bin: str, cache_dir: str, runs: int, env: dict[str, str]) -> dict:
    """2x2 factorial isolation for C03: (fs vs rootfs) x (without vs with /etc/debian_version)."""
    c03_src = BASE_DIR / "cases" / "C03_os_dpkg_vuln"
    if not c03_src.is_dir():
        raise FileNotFoundError("cases/C03_os_dpkg_vuln not found; run setup_fixtures.py first.")

    matrix = [
        ("A_fs_no_debver", "fs", False),
        ("A_prime_fs_with_debver", "fs", True),
        ("B_prime_rootfs_no_debver", "rootfs", False),
        ("B_rootfs_with_debver", "rootfs", True),
    ]
    results = {}

    for label, subcmd, add_debver in matrix:
        run_records = []
        for run_idx in range(1, runs + 1):
            with tempfile.TemporaryDirectory(prefix=f"c03_{label}_") as tmp:
                tmp_path = Path(tmp)
                target = tmp_path / "target"
                shutil.copytree(c03_src, target)
                if add_debver:
                    (target / "etc" / "debian_version").write_text("11.0\n", encoding="utf-8", newline="\n")
                sbom_path = tmp_path / "c03.cdx.json"
                vuln_path = tmp_path / "c03.vuln.json"

                sbom_cmd = [
                    trivy_bin,
                    subcmd,
                    "--format", "cyclonedx",
                    "--offline-scan",
                    "--skip-version-check",
                    "--disable-telemetry",
                    "--skip-db-update",
                    "--skip-java-db-update",
                    "--cache-dir", cache_dir,
                    "--output", str(sbom_path),
                    str(target),
                ]
                r_sbom = run_with_rss(sbom_cmd, env)

                vuln_cmd = [
                    trivy_bin,
                    "sbom",
                    "--format", "json",
                    "--offline-scan",
                    "--skip-version-check",
                    "--disable-telemetry",
                    "--skip-db-update",
                    "--skip-java-db-update",
                    "--cache-dir", cache_dir,
                    "--output", str(vuln_path),
                    str(sbom_path),
                ]
                r_vuln = (
                    run_with_rss(vuln_cmd, env) if r_sbom["returncode"] == 0
                    else {"returncode": None, "elapsed_sec": None, "peak_rss_mib": None}
                )

                comp_count, os_info = extract_sbom_meta(sbom_path) if r_sbom["returncode"] == 0 else (0, "error")
                vuln_count, vuln_hash = extract_vuln_summary(vuln_path) if r_vuln["returncode"] == 0 else (-1, "error")

                run_records.append({
                    "run": run_idx,
                    "subcmd": subcmd,
                    "debian_version_added": add_debver,
                    "rc_sbom": r_sbom["returncode"],
                    "rc_vuln": r_vuln["returncode"],
                    "os_detected": os_info,
                    "component_count": comp_count,
                    "vuln_count": vuln_count,
                    "vuln_sha256": vuln_hash,
                    "sbom_sec": r_sbom["elapsed_sec"],
                    "vuln_sec": r_vuln["elapsed_sec"],
                })

        reproducible = reproducibility(run_records, "os_detected")
        results[label] = {
            "subcmd": subcmd,
            "debian_version_added": add_debver,
            "reproducible": reproducible,
            "runs": run_records,
        }
    return results


def build_synthetic_server(target: Path, total_packages: int) -> dict:
    """Create a deterministic synthetic Debian 12 + Python + Node server fixture with total_packages."""
    (target / "etc").mkdir(parents=True, exist_ok=True)
    (target / "var" / "lib" / "dpkg").mkdir(parents=True, exist_ok=True)
    (target / "opt" / "app").mkdir(parents=True, exist_ok=True)

    (target / "etc" / "os-release").write_text(
        'PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\n'
        'NAME="Debian GNU/Linux"\n'
        'VERSION_ID="12"\n'
        'VERSION="12 (bookworm)"\n'
        'ID=debian\n',
        encoding="utf-8",
        newline="\n",
    )
    (target / "etc" / "debian_version").write_text("12.8\n", encoding="utf-8", newline="\n")

    # Allocate ~80% dpkg packages, ~10% Python packages, ~10% Node packages
    n_py = max(10, total_packages // 10)
    n_node = max(10, total_packages // 10)
    n_dpkg = total_packages - n_py - n_node

    # Include known anchor packages + deterministic synthetic packages
    dpkg_blocks = [
        "Package: base-files\nStatus: install ok installed\nPriority: required\nSection: admin\nInstalled-Size: 300\nMaintainer: Synthetic Lab <lab@example.invalid>\nArchitecture: amd64\nVersion: 12.4+deb12u8\nDescription: Debian base system miscellaneous files\n",
        "Package: openssl\nStatus: install ok installed\nPriority: optional\nSection: utils\nInstalled-Size: 1200\nMaintainer: Synthetic Lab <lab@example.invalid>\nArchitecture: amd64\nVersion: 3.0.9-1\nDescription: Secure Sockets Layer toolkit (intentionally older bookworm build)\n",
        "Package: curl\nStatus: install ok installed\nPriority: optional\nSection: web\nInstalled-Size: 500\nMaintainer: Synthetic Lab <lab@example.invalid>\nArchitecture: amd64\nVersion: 7.88.1-10\nDescription: command line tool for transferring data (intentionally older bookworm build)\n",
    ]
    for i in range(len(dpkg_blocks), n_dpkg):
        dpkg_blocks.append(
            f"Package: synth-pkg-{i:04d}\n"
            f"Status: install ok installed\n"
            f"Priority: optional\n"
            f"Section: misc\n"
            f"Installed-Size: 128\n"
            f"Maintainer: Synthetic Lab <lab@example.invalid>\n"
            f"Architecture: amd64\n"
            f"Version: 1.{i % 20}.{i % 10}-1+deb12u1\n"
            f"Description: Synthetic Debian package {i:04d} for scale benchmark\n"
        )
    (target / "var" / "lib" / "dpkg" / "status").write_text(
        "\n".join(dpkg_blocks) + "\n", encoding="utf-8", newline="\n"
    )

    # Python requirements.txt
    py_lines = ["requests==2.25.0", "urllib3==1.26.4"]
    for i in range(len(py_lines), n_py):
        py_lines.append(f"synth-pylib-{i:04d}==1.{i % 15}.{i % 7}")
    (target / "opt" / "app" / "requirements.txt").write_text(
        "\n".join(py_lines) + "\n", encoding="utf-8", newline="\n"
    )

    # Node package-lock.json (v3)
    node_pkgs: dict[str, dict] = {
        "": {"name": "synth-server-app", "version": "1.0.0"},
        "node_modules/lodash": {"version": "4.17.15"},
        "node_modules/minimist": {"version": "1.2.5"},
    }
    for i in range(2, n_node):
        node_pkgs[f"node_modules/synth-jslib-{i:04d}"] = {"version": f"2.{i % 12}.{i % 9}"}
    lock = {
        "name": "synth-server-app",
        "version": "1.0.0",
        "lockfileVersion": 3,
        "requires": True,
        "packages": node_pkgs,
    }
    (target / "opt" / "app" / "package-lock.json").write_text(
        json.dumps(lock, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return {"dpkg": n_dpkg, "python": n_py, "node": n_node, "total": total_packages}


def run_scale_benchmark(
    trivy_bin: str, cache_dir: str, scales: list[int], runs: int, env: dict[str, str]
) -> dict:
    results = {}
    for scale in scales:
        run_records = []
        for run_idx in range(1, runs + 1):
            with tempfile.TemporaryDirectory(prefix=f"scale_{scale}_") as tmp:
                tmp_path = Path(tmp)
                target = tmp_path / "rootfs"
                counts = build_synthetic_server(target, scale)
                sbom_path = tmp_path / f"server_{scale}.cdx.json"
                vuln_path = tmp_path / f"server_{scale}.vuln.json"

                sbom_cmd = [
                    trivy_bin,
                    "fs",
                    "--format", "cyclonedx",
                    "--offline-scan",
                    "--skip-version-check",
                    "--disable-telemetry",
                    "--skip-db-update",
                    "--skip-java-db-update",
                    "--cache-dir", cache_dir,
                    "--output", str(sbom_path),
                    str(target),
                ]
                r_sbom = run_with_rss(sbom_cmd, env)

                vuln_cmd = [
                    trivy_bin,
                    "sbom",
                    "--format", "json",
                    "--offline-scan",
                    "--skip-version-check",
                    "--disable-telemetry",
                    "--skip-db-update",
                    "--skip-java-db-update",
                    "--cache-dir", cache_dir,
                    "--output", str(vuln_path),
                    str(sbom_path),
                ]
                r_vuln = (
                    run_with_rss(vuln_cmd, env) if r_sbom["returncode"] == 0
                    else {"returncode": None, "elapsed_sec": None, "peak_rss_mib": None}
                )

                comp_count, os_info = extract_sbom_meta(sbom_path) if r_sbom["returncode"] == 0 else (0, "error")
                vuln_count, vuln_hash = extract_vuln_summary(vuln_path) if r_vuln["returncode"] == 0 else (-1, "error")
                sbom_kib = round(sbom_path.stat().st_size / 1024, 1) if sbom_path.is_file() else 0.0
                vuln_kib = round(vuln_path.stat().st_size / 1024, 1) if vuln_path.is_file() else 0.0

                run_records.append({
                    "run": run_idx,
                    "fixture_counts": counts,
                    "rc_sbom": r_sbom["returncode"],
                    "rc_vuln": r_vuln["returncode"],
                    "os_detected": os_info,
                    "sbom_components": comp_count,
                    "sbom_size_kib": sbom_kib,
                    "vuln_json_size_kib": vuln_kib,
                    "vuln_count": vuln_count,
                    "vuln_sha256": vuln_hash,
                    "sbom_sec": r_sbom["elapsed_sec"],
                    "sbom_peak_rss_mib": r_sbom["peak_rss_mib"],
                    "vuln_sec": r_vuln["elapsed_sec"],
                    "vuln_peak_rss_mib": r_vuln["peak_rss_mib"],
                })

        reproducible = reproducibility(run_records, "sbom_components")
        results[str(scale)] = {
            "reproducible": reproducible,
            "runs": run_records,
        }
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Phase 2 C03 isolation & server-scale offline SBOM benchmark.")
    parser.add_argument("--trivy-bin", default=shutil.which("trivy") or str(Path.home() / ".local/bin/trivy"))
    parser.add_argument("--cache-dir", required=True, help="Directory containing pre-downloaded Trivy DB.")
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--scales", default="500,1500,3000", help="Comma-separated package counts.")
    parser.add_argument("--output", default="", help="Optional path to write summary JSON.")
    args = parser.parse_args()

    env = clean_offline_env()
    scales = [int(x.strip()) for x in args.scales.split(",") if x.strip()]

    if args.runs < 1 or not scales or any(s < 1 for s in scales):
        parser.error("Provide at least one run and positive scale values.")

    summary = {
        "c03_isolation": run_c03_isolation(args.trivy_bin, args.cache_dir, args.runs, env),
        "scale_benchmark": run_scale_benchmark(args.trivy_bin, args.cache_dir, scales, args.runs, env),
    }
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    failed = any(
        r["rc_sbom"] != 0 or r["rc_vuln"] != 0
        for group in summary.values() for case in group.values() for r in case["runs"]
    )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
