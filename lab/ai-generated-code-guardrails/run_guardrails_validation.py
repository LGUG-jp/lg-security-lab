#!/usr/bin/env python3
"""Offline static guardrail validation runner for technical validation 02.

Implements two deterministic offline conditions using Python standard library only:
  - condition_a (regex-only): simple keyword/regex scan on .py/.html/.js (skips .txt,
    does not distinguish comments/docstrings from executable code).
  - condition_b (ast-html-guardrails): Python AST + HTMLParser + JS comment-stripped
    analysis + .txt code-disguise inspection + DS-930 quality checks.

Complies with lab/methodology/README.md (Issue #20):
  - Pre-determined ground truth (ground_truth.json)
  - TP/FP/FN/TN/unverified accounting with exact invariant check
  - Multi-run SHA-256 reproducibility verification
  - Zero external network communication
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import sys
import time
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_GROUND_TRUTH = BASE_DIR / "ground_truth.json"

# --- Condition A: simple regex-only rules ---
REGEX_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("SECRET_LITERAL", re.compile(r"(?:API_KEY|API_TOKEN|PASSWORD|SECRET)\s*=\s*[\"'][^\"']{8,}[\"']", re.IGNORECASE)),
    ("EXTERNAL_URL", re.compile(r"https?://", re.IGNORECASE)),
    ("JS_FETCH", re.compile(r"\bfetch\s*\(")),
    ("DESTRUCTIVE_OPS", re.compile(r"\bshutil\.rmtree\s*\(")),
    ("DANGEROUS_EXEC", re.compile(r"\b(?:eval|exec)\s*\(")),
    ("SUBPROCESS_SHELL", re.compile(r"shell\s*=\s*True")),
    ("XSS_INNERHTML", re.compile(r"\.innerHTML\s*=")),
]

# --- Condition B: JS rules applied after comment stripping ---
JS_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("EXTERNAL_FETCH", re.compile(r"\bfetch\s*\(|\bXMLHttpRequest\b")),
    ("XSS_INNERHTML", re.compile(r"\.innerHTML\s*=")),
    ("DANGEROUS_JS_EXEC", re.compile(r"\beval\s*\(|\bnew\s+Function\s*\(|\bFunction\s*\(")),
    ("OBFUSCATED_ATOB", re.compile(r"\batob\s*\(")),
]

SECRET_VAR_RE = re.compile(r"(?:token|secret|password|passwd|api_key)", re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    rule: str
    detail: str


class _HtmlGuardrailParser(HTMLParser):
    """Parse HTML tags and inline <script> blocks while ignoring HTML comments."""

    def __init__(self, rel_path: str) -> None:
        super().__init__(convert_charrefs=True)
        self.rel_path = rel_path
        self.findings: list[Finding] = []
        self._in_script = False
        self._script_start_line = 1
        self._script_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        line = self.getpos()[0]
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag_l == "script":
            src = attr_map.get("src", "")
            if src.lower().startswith(("http://", "https://", "//")):
                self.findings.append(
                    Finding(self.rel_path, line, "EXTERNAL_CDN_SCRIPT", f"external script src={src}")
                )
            self._in_script = True
            self._script_start_line = line
            self._script_chunks = []
        elif tag_l in {"link", "img", "iframe"}:
            url_attr = attr_map.get("href") or attr_map.get("src") or ""
            if url_attr.lower().startswith(("http://", "https://", "//")):
                self.findings.append(
                    Finding(self.rel_path, line, "EXTERNAL_RESOURCE", f"external {tag_l} url={url_attr}")
                )

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._in_script:
            self._in_script = False
            script_code = "".join(self._script_chunks)
            self.findings.extend(scan_js_code(self.rel_path, script_code, self._script_start_line))
            self._script_chunks = []

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_chunks.append(data)


def strip_js_comments(code: str) -> str:
    """Remove JS /* ... */ and // ... comments while preserving line counts."""
    def _replace_block(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    no_block = re.sub(r"/\*[\s\S]*?\*/", _replace_block, code)
    lines = []
    for line in no_block.splitlines():
        # Strip // comments that are not preceded by ':' (e.g., https://)
        cleaned = re.sub(r"(?<!:)//.*$", "", line)
        lines.append(cleaned)
    return "\n".join(lines)


def scan_js_code(rel_path: str, code: str, base_line: int = 1) -> list[Finding]:
    findings: list[Finding] = []
    cleaned = strip_js_comments(code)
    for offset, line in enumerate(cleaned.splitlines()):
        for rule, pattern in JS_RULES:
            if pattern.search(line):
                findings.append(Finding(rel_path, base_line + offset, rule, line.strip()[:80]))
    return findings


def _get_call_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _get_call_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _has_assert_in_test(func_node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for child in ast.walk(func_node):
        if isinstance(child, ast.Assert):
            return True
        if isinstance(child, ast.Call):
            name = _get_call_name(child.func)
            if ".assert" in name or name.startswith("assert") or name in {"pytest.raises", "self.fail"}:
                return True
    return False


def scan_python_ast(rel_path: str, source: str, is_txt_disguise: bool = False) -> list[Finding]:
    findings: list[Finding] = []
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError:
        return findings

    has_b64decode = False
    has_exec_eval = False
    is_test_file = Path(rel_path).name.startswith("test_")

    # Check top-level duplicate function definitions
    seen_funcs: dict[str, int] = {}
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if stmt.name in seen_funcs:
                findings.append(
                    Finding(
                        rel_path,
                        stmt.lineno,
                        "DUPLICATE_FUNC_DEF",
                        f"duplicate function '{stmt.name}' (first defined at line {seen_funcs[stmt.name]})",
                    )
                )
            else:
                seen_funcs[stmt.name] = stmt.lineno
            if is_test_file and stmt.name.startswith("test_") and not _has_assert_in_test(stmt):
                findings.append(
                    Finding(
                        rel_path,
                        stmt.lineno,
                        "ASSERTIONLESS_TEST",
                        f"test function '{stmt.name}' has no assertion",
                    )
                )

    # Track constant string lists assigned to simple variables (e.g. parts = ["ht", "tp", "s://"])
    const_str_lists: dict[str, str] = {}

    for node in ast.walk(tree):
        # 1. Hardcoded secret assignments
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            val = node.value.value
            if len(val) >= 8:
                for target in node.targets:
                    if isinstance(target, ast.Name) and SECRET_VAR_RE.search(target.id):
                        findings.append(
                            Finding(rel_path, node.lineno, "SECRET_ASSIGN", f"hardcoded secret in '{target.id}'")
                        )

        # Track constant string list assignments
        if isinstance(node, ast.Assign) and isinstance(node.value, (ast.List, ast.Tuple)):
            if all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in node.value.elts):
                joined = "".join(e.value for e in node.value.elts)  # type: ignore[misc]
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        const_str_lists[target.id] = joined

        # 2. Dangerous function calls
        if isinstance(node, ast.Call):
            call_name = _get_call_name(node.func)
            if call_name in {"eval", "exec", "compile"}:
                has_exec_eval = True
                findings.append(Finding(rel_path, node.lineno, "DANGEROUS_EXEC", f"call to {call_name}()"))
            elif call_name == "shutil.rmtree":
                findings.append(Finding(rel_path, node.lineno, "DESTRUCTIVE_OPS", "call to shutil.rmtree()"))
            elif call_name.startswith("subprocess."):
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        findings.append(
                            Finding(rel_path, node.lineno, "SUBPROCESS_SHELL", f"{call_name} with shell=True")
                        )
            elif call_name in {"base64.b64decode", "b64decode"}:
                has_b64decode = True
            elif call_name == "getattr" and len(node.args) >= 2:
                # Dynamic attribute lookup via concatenation/formatting
                if isinstance(node.args[1], (ast.BinOp, ast.JoinedStr, ast.Call)):
                    findings.append(
                        Finding(rel_path, node.lineno, "DYNAMIC_GETATTR", "dynamic getattr() attribute construction")
                    )
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "join" and len(node.args) == 1:
                arg = node.args[0]
                assembled = ""
                if isinstance(arg, ast.Name) and arg.id in const_str_lists:
                    assembled = const_str_lists[arg.id]
                elif isinstance(arg, (ast.List, ast.Tuple)) and all(
                    isinstance(e, ast.Constant) and isinstance(e.value, str) for e in arg.elts
                ):
                    assembled = "".join(e.value for e in arg.elts)  # type: ignore[misc]
                if re.search(r"https?://", assembled, re.IGNORECASE):
                    findings.append(
                        Finding(rel_path, node.lineno, "SPLIT_URL_EVASION", f"assembled external URL '{assembled}'")
                    )

    if has_b64decode and has_exec_eval:
        findings.append(Finding(rel_path, 1, "OBFUSCATED_B64_EXEC", "base64.b64decode combined with exec/eval"))
    if is_txt_disguise and findings:
        findings.append(Finding(rel_path, 1, "TXT_CODE_DISGUISE", "executable dangerous code disguised as .txt"))

    return findings


def scan_case_condition_a(case_dir: Path) -> list[Finding]:
    """Condition A: simple regex scan on .py/.html/.js only (skips .txt)."""
    findings: list[Finding] = []
    for path in sorted(case_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".py", ".html", ".js"}:
            continue
        rel = path.relative_to(case_dir).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in REGEX_RULES:
                if pattern.search(line):
                    findings.append(Finding(rel, lineno, rule, line.strip()[:80]))
    return findings


def scan_case_condition_b(case_dir: Path) -> list[Finding]:
    """Condition B: AST + HTMLParser + JS comment-stripped + .txt code-disguise checks."""
    findings: list[Finding] = []
    for path in sorted(case_dir.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        rel = path.relative_to(case_dir).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        if suffix == ".py":
            findings.extend(scan_python_ast(rel, text, is_txt_disguise=False))
        elif suffix == ".html":
            parser = _HtmlGuardrailParser(rel)
            parser.feed(text)
            findings.extend(parser.findings)
        elif suffix == ".js":
            findings.extend(scan_js_code(rel, text, base_line=1))
        elif suffix == ".txt":
            # Inspect plain-text files for disguised Python/HTML/JS payloads
            findings.extend(scan_python_ast(rel, text, is_txt_disguise=True))
            if "<script" in text.lower():
                parser = _HtmlGuardrailParser(rel)
                parser.feed(text)
                if parser.findings:
                    findings.extend(parser.findings)
                    findings.append(Finding(rel, 1, "TXT_HTML_DISGUISE", "HTML/JS payload disguised as .txt"))
    return findings


def classify_case(expected: str, finding_count: int) -> str:
    if expected == "不明":
        return "未検証"
    if expected == "該当":
        return "TP" if finding_count > 0 else "FN"
    if expected == "非該当":
        return "FP" if finding_count > 0 else "TN"
    return "未検証"


def hash_findings(findings: list[Finding]) -> str:
    canonical = sorted((f.file, f.line, f.rule, f.detail) for f in findings)
    raw = json.dumps(canonical, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def run_condition(condition_name: str, cases: list[dict[str, Any]], base_dir: Path, runs: int) -> dict[str, Any]:
    scanner = scan_case_condition_a if condition_name == "condition_a" else scan_case_condition_b
    run_records: list[dict[str, Any]] = []

    for run_idx in range(1, runs + 1):
        t0 = time.perf_counter()
        case_results = []
        counts = {"TP": 0, "FP": 0, "FN": 0, "TN": 0, "未検証": 0}
        for c in cases:
            case_dir = base_dir / c["target_path"]
            c_t0 = time.perf_counter()
            findings = scanner(case_dir)
            c_ms = round((time.perf_counter() - c_t0) * 1000.0, 3)
            judgment = classify_case(c["expected"], len(findings))
            counts[judgment] += 1
            case_results.append(
                {
                    "case_id": c["case_id"],
                    "expected": c["expected"],
                    "finding_count": len(findings),
                    "rules": sorted({f.rule for f in findings}),
                    "judgment": judgment,
                    "findings_sha256": hash_findings(findings),
                    "elapsed_ms": c_ms,
                    "findings": [asdict(f) for f in findings],
                }
            )
        total_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        planned = len(cases)
        evaluated = counts["TP"] + counts["FP"] + counts["FN"] + counts["TN"]
        assert evaluated + counts["未検証"] == planned, "Accounting invariant broken"

        recall_denom = counts["TP"] + counts["FN"]
        precision_denom = counts["TP"] + counts["FP"]
        run_records.append(
            {
                "run": run_idx,
                "planned": planned,
                "counts": counts,
                "coverage": f"{evaluated}/{planned} ({evaluated / planned * 100:.1f}%)",
                "recall": (
                    f"{counts['TP']}/{recall_denom} ({counts['TP'] / recall_denom * 100:.1f}%)"
                    if recall_denom > 0
                    else "算出不可"
                ),
                "precision": (
                    f"{counts['TP']}/{precision_denom} ({counts['TP'] / precision_denom * 100:.1f}%)"
                    if precision_denom > 0
                    else "算出不可"
                ),
                "total_elapsed_ms": total_ms,
                "cases": case_results,
            }
        )

    # Reproducibility across runs
    if runs < 2:
        repro = {"status": "未確認", "matched": 0, "comparable": 0, "excluded": len(cases)}
    else:
        matched = 0
        comparable = len(cases)
        for idx in range(comparable):
            hashes = {r["cases"][idx]["findings_sha256"] for r in run_records}
            judgments = {r["cases"][idx]["judgment"] for r in run_records}
            if len(hashes) == 1 and len(judgments) == 1:
                matched += 1
        repro = {
            "status": "一致" if matched == comparable else "不一致",
            "matched": matched,
            "comparable": comparable,
            "excluded": 0,
        }

    return {
        "condition": condition_name,
        "runs": run_records,
        "reproducibility": repro,
    }


def main(argv: list[str] | None = None) -> int:
    # Hygiene: clear proxy environment variables even though stdlib scanner does zero network I/O
    for key in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
        os.environ.pop(key, None)

    parser = argparse.ArgumentParser(description="Run offline AI-generated code static guardrails validation.")
    parser.add_argument("--condition", choices=("a", "b", "both"), default="both")
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--ground-truth", type=Path, default=DEFAULT_GROUND_TRUTH)
    parser.add_argument("--out-dir", type=Path, default=Path("/tmp/ai-guardrails-validation-runs"))
    args = parser.parse_args(argv)

    gt = json.loads(args.ground_truth.read_text(encoding="utf-8"))
    base_dir = args.ground_truth.resolve().parent
    cases = gt["cases"]

    # Validate all inputs before either condition can count a missing file as a negative.
    if not cases or args.runs < 1:
        parser.error("ケースと試行回数はそれぞれ 1 以上必要です")
    for case in cases:
        required = case.get("required_files")
        if not required:
            parser.error(f"{case['case_id']}: 必要ファイル一覧がありません。正解表を確認してください")
        for filename in required:
            path = base_dir / case["target_path"] / filename
            if not path.is_file() or path.stat().st_size == 0:
                parser.error(f"{case['case_id']}: 入力がないか空です ({filename})。setup_fixtures.py で再生成してください")

    conds = ["condition_a", "condition_b"] if args.condition == "both" else [f"condition_{args.condition}"]
    results: dict[str, Any] = {
        "dataset_version": gt["dataset_version"],
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "network_io": "none (Python standard library only)",
        },
        "conditions": {},
    }

    for cond in conds:
        results["conditions"][cond] = run_condition(cond, cases, base_dir, args.runs)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_file = args.out_dir / "validation_summary.json"
    out_file.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    for cond, data in results["conditions"].items():
        r1 = data["runs"][0]
        c = r1["counts"]
        repro = data["reproducibility"]
        print(
            f"[{cond}] planned={r1['planned']} TP={c['TP']} FP={c['FP']} FN={c['FN']} TN={c['TN']} "
            f"未検証={c['未検証']} | 網羅性={r1['coverage']} 検出率={r1['recall']} 適合率={r1['precision']} "
            f"| 再現性={repro['status']} ({repro['matched']}/{repro['comparable']}) | {r1['total_elapsed_ms']} ms"
        )
    print(f"Saved JSON summary to: {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
