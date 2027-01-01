"""LG-Security-Lab 理解度テスト問題バンクの自動検証ツール（標準ライブラリのみ）。"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_DOCS = ROOT / "docs"
DEFAULT_QUIZ_DIR = DEFAULT_DOCS / "quiz"
DEFAULT_DATA_DIR = DEFAULT_QUIZ_DIR / "data"

SUPPORTED_SCHEMA_VERSION = "1.0"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
ALLOWED_STATUSES = {"approved", "draft", "review", "archived"}
ALLOWED_TYPES = {"true_false", "single_choice", "multi_choice", "case_study"}


class QuizValidationError(ValueError):
    """問題バンクのスキーマまたは参照整合性エラー。"""


def _load_json(path: Path) -> Any:
    if not path.is_file():
        raise QuizValidationError(f"ファイルが存在しません: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise QuizValidationError(f"JSONの解析に失敗しました ({path}): {exc}") from exc


def _require_str(obj: dict[str, Any], key: str, ctx: str) -> str:
    val = obj.get(key)
    if not isinstance(val, str) or not val.strip():
        raise QuizValidationError(f"{ctx}.{key} は空でない文字列である必要があります")
    return val


def _validate_date(value: Any, ctx: str) -> None:
    if not isinstance(value, str) or not DATE_RE.fullmatch(value):
        raise QuizValidationError(f"{ctx} は YYYY-MM-DD 形式で指定してください: {value!r}")


def _validate_exhibits(exhibits: Any, ctx: str) -> None:
    if not isinstance(exhibits, list) or not 1 <= len(exhibits) <= 3:
        raise QuizValidationError(f"{ctx} は1〜3件の配列である必要があります")
    for idx, exhibit in enumerate(exhibits):
        item_ctx = f"{ctx}[{idx}]"
        if not isinstance(exhibit, dict) or set(exhibit) != {"kind", "title", "rows"}:
            raise QuizValidationError(f"{item_ctx} は kind、title、rows の3項目で指定してください")
        if exhibit["kind"] not in ("mail", "table", "network", "quote", "contract"):
            raise QuizValidationError(f"{item_ctx}.kind が不正です")
        _require_str(exhibit, "title", item_ctx)
        rows = exhibit["rows"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 6:
            raise QuizValidationError(f"{item_ctx}.rows は1〜6行の配列である必要があります")
        for row_idx, row in enumerate(rows):
            if not isinstance(row, list) or len(row) != 2 or not all(
                isinstance(cell, str) and cell.strip() for cell in row
            ):
                raise QuizValidationError(f"{item_ctx}.rows[{row_idx}] は空でない文字列を2列指定してください")


def _validate_related_href(href: Any, quiz_dir: Path, docs_dir: Path, ctx: str) -> None:
    if not isinstance(href, str) or not href.strip():
        raise QuizValidationError(f"{ctx} が空です")
    lower = href.lower()
    if "://" in href or href.startswith(("/", "\\", "#")) or lower.startswith("javascript:"):
        raise QuizValidationError(f"{ctx} に未許可のリンク形式が含まれています: {href}")
    path_only = href.split("#", 1)[0].split("?", 1)[0]
    target = (quiz_dir / path_only).resolve()
    docs_root = docs_dir.resolve()
    try:
        target.relative_to(docs_root)
    except ValueError as exc:
        raise QuizValidationError(f"{ctx} が docs 外を参照しています: {href}") from exc
    if not target.is_file():
        raise QuizValidationError(f"{ctx} の参照先ファイルが存在しません: {href}")


def _validate_id_list(entries: Any, name: str) -> list[str]:
    if not isinstance(entries, list) or not entries:
        raise QuizValidationError(f"manifest.{name} は1件以上の配列である必要があります")
    seen: set[str] = set()
    ordered: list[str] = []
    for idx, entry in enumerate(entries):
        ctx = f"manifest.{name}[{idx}]"
        if not isinstance(entry, dict):
            raise QuizValidationError(f"{ctx} はオブジェクトである必要があります")
        entry_id = _require_str(entry, "id", ctx)
        if not ID_RE.fullmatch(entry_id):
            raise QuizValidationError(f"{ctx}.id の形式が不正です: {entry_id}")
        if entry_id in seen:
            raise QuizValidationError(f"manifest.{name} の id が重複しています: {entry_id}")
        seen.add(entry_id)
        ordered.append(entry_id)
        _require_str(entry, "label", ctx)
    return ordered


def compute_genre_counts(
    questions: list[dict[str, Any]],
    audience_ids: list[str],
    difficulty_ids: list[str],
) -> dict[str, dict[str, int]]:
    """approved 問題の audience × difficulty 別件数マトリクスを生成する。"""
    aud_keys = ["all", *audience_ids]
    diff_keys = ["all", *difficulty_ids]
    matrix: dict[str, dict[str, int]] = {
        aud: {diff: 0 for diff in diff_keys} for aud in aud_keys
    }
    for q in questions:
        if q.get("status") != "approved":
            continue
        diff = q.get("difficulty")
        matrix["all"]["all"] += 1
        if diff in matrix["all"]:
            matrix["all"][diff] += 1
        for aud in q.get("audiences", []):
            if aud in matrix:
                matrix[aud]["all"] += 1
                if diff in matrix[aud]:
                    matrix[aud][diff] += 1
    return matrix


def _normalize_text(text: str) -> str:
    return re.sub(r"[\s、。,.!?]+", "", unicodedata.normalize("NFKC", text).casefold())


def _print_coverage(summary: dict[str, Any]) -> None:
    print("対象者\tテーマ\t問題数\t学習目標: 問題ID（検証対象の全問）")
    for audience, themes in summary["coverage"].items():
        for theme in summary["themes"]:
            goals = themes.get(theme, {})
            count = sum(map(len, goals.values()))
            details = " / ".join(
                f"{goal}: {', '.join(sorted(ids))}" for goal, ids in sorted(goals.items())
            )
            print(f"{audience}\t{theme}\t{count}\t{details}")


def validate_bank(
    data_dir: Path,
    *,
    quiz_dir: Path | None = None,
    docs_dir: Path | None = None,
    require_approved_only: bool = True,
    check_counts: bool = True,
) -> dict[str, Any]:
    """問題バンク全体（manifest.json および全ジャンルJSON）を検証し、集計結果を返す。"""
    resolved_quiz_dir = quiz_dir or data_dir.parent
    resolved_docs_dir = docs_dir or resolved_quiz_dir.parent

    manifest = _load_json(data_dir / "manifest.json")
    if not isinstance(manifest, dict):
        raise QuizValidationError("manifest.json のルートはJSONオブジェクトである必要があります")
    if manifest.get("schema_version") != SUPPORTED_SCHEMA_VERSION:
        raise QuizValidationError(
            f"manifest.schema_version は {SUPPORTED_SCHEMA_VERSION!r} である必要があります"
        )
    _require_str(manifest, "bank_version", "manifest")
    _validate_date(manifest.get("updated_at"), "manifest.updated_at")

    audience_id_list = _validate_id_list(manifest.get("audiences"), "audiences")
    difficulty_id_list = _validate_id_list(manifest.get("difficulties"), "difficulties")
    if "all" in audience_id_list or "all" in difficulty_id_list:
        raise QuizValidationError("対象者・難易度のIDに集計用の予約語 all は使用できません")
    type_id_list = _validate_id_list(manifest.get("question_types"), "question_types")
    audience_ids = set(audience_id_list)
    difficulty_ids = set(difficulty_id_list)
    type_ids = set(type_id_list)
    if not type_ids.issubset(ALLOWED_TYPES):
        raise QuizValidationError(f"manifest.question_types に未対応の形式があります: {type_ids - ALLOWED_TYPES}")

    genres = manifest.get("genres")
    if not isinstance(genres, list) or not genres:
        raise QuizValidationError("manifest.genres は1件以上の配列である必要があります")

    seen_genre_ids: set[str] = set()
    seen_question_ids: set[str] = set()
    by_genre: dict[str, int] = {}
    by_type: dict[str, int] = {}
    by_difficulty: dict[str, int] = {}
    genre_counts: dict[str, dict[str, dict[str, int]]] = {}
    total_questions = 0
    approved_questions = 0
    themes: set[str] = set()
    coverage: dict[str, dict[str, dict[str, list[str]]]] = {aud: {} for aud in audience_id_list}
    candidates: dict[tuple[str, ...], list[str]] = defaultdict(list)

    for g_idx, g_entry in enumerate(genres):
        g_ctx = f"manifest.genres[{g_idx}]"
        if not isinstance(g_entry, dict):
            raise QuizValidationError(f"{g_ctx} はオブジェクトである必要があります")
        genre_id = _require_str(g_entry, "id", g_ctx)
        if not ID_RE.fullmatch(genre_id):
            raise QuizValidationError(f"{g_ctx}.id の形式が不正です: {genre_id}")
        if genre_id in seen_genre_ids:
            raise QuizValidationError(f"manifest.genres の id が重複しています: {genre_id}")
        seen_genre_ids.add(genre_id)
        _require_str(g_entry, "label", g_ctx)
        filename = _require_str(g_entry, "file", g_ctx)
        if "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".json"):
            raise QuizValidationError(f"{g_ctx}.file は同一ディレクトリ内のJSONファイル名である必要があります: {filename}")

        genre_data = _load_json(data_dir / filename)
        if not isinstance(genre_data, dict):
            raise QuizValidationError(f"{filename} のルートはJSONオブジェクトである必要があります")
        if genre_data.get("schema_version") != SUPPORTED_SCHEMA_VERSION:
            raise QuizValidationError(
                f"{filename}.schema_version は {SUPPORTED_SCHEMA_VERSION!r} である必要があります"
            )
        if genre_data.get("genre") != genre_id:
            raise QuizValidationError(
                f"{filename}.genre ({genre_data.get('genre')!r}) が manifest.genres[{g_idx}].id ({genre_id!r}) と一致しません"
            )
        _validate_date(genre_data.get("updated_at"), f"{filename}.updated_at")

        questions = genre_data.get("questions")
        if not isinstance(questions, list) or not questions:
            raise QuizValidationError(f"{filename}.questions は1件以上の配列である必要があります")

        by_genre[genre_id] = 0
        for q_idx, q in enumerate(questions):
            q_ctx = f"{filename}.questions[{q_idx}]"
            if not isinstance(q, dict):
                raise QuizValidationError(f"{q_ctx} はオブジェクトである必要があります")

            qid = _require_str(q, "id", q_ctx)
            if not ID_RE.fullmatch(qid):
                raise QuizValidationError(f"{q_ctx}.id の形式が不正です: {qid}")
            if qid in seen_question_ids:
                raise QuizValidationError(f"問題IDが重複しています: {qid}")
            seen_question_ids.add(qid)

            version = _require_str(q, "version", q_ctx)
            if not SEMVER_RE.fullmatch(version):
                raise QuizValidationError(f"{q_ctx}.version は X.Y.Z 形式で指定してください: {version!r}")

            status = _require_str(q, "status", q_ctx)
            if status not in ALLOWED_STATUSES:
                raise QuizValidationError(f"{q_ctx}.status が不正です: {status!r}")
            if require_approved_only and status != "approved":
                raise QuizValidationError(
                    f"{q_ctx} ({qid}) の status が 'approved' ではありません: {status!r}"
                )

            if q.get("genre") != genre_id:
                raise QuizValidationError(
                    f"{q_ctx}.genre ({q.get('genre')!r}) がファイルのジャンル ({genre_id!r}) と一致しません"
                )

            audiences = q.get("audiences")
            if not isinstance(audiences, list) or not audiences:
                raise QuizValidationError(f"{q_ctx}.audiences は1件以上の配列である必要があります")
            if len(set(audiences)) != len(audiences):
                raise QuizValidationError(f"{q_ctx}.audiences に重複があります: {audiences}")
            for aud in audiences:
                if aud not in audience_ids:
                    raise QuizValidationError(f"{q_ctx}.audiences に未定義のIDがあります: {aud!r}")

            difficulty = _require_str(q, "difficulty", q_ctx)
            if difficulty not in difficulty_ids:
                raise QuizValidationError(f"{q_ctx}.difficulty が未定義です: {difficulty!r}")

            q_type = _require_str(q, "type", q_ctx)
            if q_type not in type_ids:
                raise QuizValidationError(f"{q_ctx}.type が未定義です: {q_type!r}")

            learning = q.get("learning")
            if not isinstance(learning, dict):
                raise QuizValidationError(f"{q_ctx}.learning はオブジェクトである必要があります")
            learning_ctx = f"{q_ctx}.learning"
            theme = _require_str(learning, "theme", learning_ctx)
            goal = _require_str(learning, "goal", learning_ctx)
            scene = _require_str(learning, "scene", learning_ctx)
            _require_str(learning, "mistake", learning_ctx)

            prompt = _require_str(q, "prompt", q_ctx)
            if q_type == "case_study" or "exhibits" in q or q.get("scenario") is not None:
                _require_str(q, "scenario", q_ctx)
            if "exhibits" in q:
                _validate_exhibits(q["exhibits"], f"{q_ctx}.exhibits")

            if not isinstance(q.get("shuffle_options"), bool):
                raise QuizValidationError(f"{q_ctx}.shuffle_options は真偽値である必要があります")

            options = q.get("options")
            if not isinstance(options, list) or len(options) < 2:
                raise QuizValidationError(f"{q_ctx}.options は2件以上の配列である必要があります")
            option_ids: set[str] = set()
            for o_idx, opt in enumerate(options):
                o_ctx = f"{q_ctx}.options[{o_idx}]"
                if not isinstance(opt, dict):
                    raise QuizValidationError(f"{o_ctx} はオブジェクトである必要があります")
                oid = _require_str(opt, "id", o_ctx)
                if not ID_RE.fullmatch(oid):
                    raise QuizValidationError(f"{o_ctx}.id の形式が不正です: {oid}")
                if oid in option_ids:
                    raise QuizValidationError(f"{q_ctx}.options の id が重複しています: {oid}")
                option_ids.add(oid)
                _require_str(opt, "text", o_ctx)
                if "rationale" in opt and opt["rationale"] is not None:
                    _require_str(opt, "rationale", o_ctx)

            correct_ids = q.get("correct_option_ids")
            if not isinstance(correct_ids, list) or not correct_ids:
                raise QuizValidationError(f"{q_ctx}.correct_option_ids は1件以上の配列である必要があります")
            if len(set(correct_ids)) != len(correct_ids):
                raise QuizValidationError(f"{q_ctx}.correct_option_ids に重複があります: {correct_ids}")
            for cid in correct_ids:
                if cid not in option_ids:
                    raise QuizValidationError(
                        f"{q_ctx}.correct_option_ids に存在しない選択肢IDがあります: {cid!r}"
                    )

            if q_type == "true_false":
                if len(options) != 2 or len(correct_ids) != 1:
                    raise QuizValidationError(
                        f"{q_ctx} (true_false) は選択肢2件・正解1件である必要があります"
                    )
            elif q_type == "single_choice":
                if len(options) < 3 or len(correct_ids) != 1:
                    raise QuizValidationError(
                        f"{q_ctx} (single_choice) は選択肢3件以上・正解1件である必要があります"
                    )
            elif q_type == "multi_choice":
                if len(options) < 3 or len(correct_ids) < 2:
                    raise QuizValidationError(
                        f"{q_ctx} (multi_choice) は選択肢3件以上・正解2件以上である必要があります"
                    )
            elif q_type == "case_study":
                if len(options) < 2 or len(correct_ids) < 1:
                    raise QuizValidationError(
                        f"{q_ctx} (case_study) は選択肢2件以上・正解1件以上である必要があります"
                    )

            _require_str(q, "explanation", q_ctx)
            if "diagram" in q:
                diagram = q["diagram"]
                if not isinstance(diagram, dict) or diagram.get("kind") not in (
                    "flow", "timeline", "compare", "roles", "checklist", "branch", "sum", "report", "zones",
                ):
                    raise QuizValidationError(f"{q_ctx}.diagram.kind が不正です")
                _require_str(diagram, "title", f"{q_ctx}.diagram")
                if diagram.get("icon") not in ("list", "folder", "key", "alert", "mail", "phone", "redaction"):
                    raise QuizValidationError(f"{q_ctx}.diagram.icon が不正です")
                items = diagram.get("items")
                if not isinstance(items, list) or not 2 <= len(items) <= 3 or not all(
                    isinstance(pair, list) and len(pair) == 2
                    and all(isinstance(text, str) and text.strip() for text in pair)
                    for pair in items
                ):
                    raise QuizValidationError(f"{q_ctx}.diagram.items は見出しと説明の組を2〜3件指定してください")

            source = q.get("source")
            if not isinstance(source, dict):
                raise QuizValidationError(f"{q_ctx}.source はオブジェクトである必要があります")
            _require_str(source, "title", f"{q_ctx}.source")
            _require_str(source, "section", f"{q_ctx}.source")
            _validate_date(source.get("checked_at"), f"{q_ctx}.source.checked_at")

            related = q.get("related_materials", [])
            if not isinstance(related, list):
                raise QuizValidationError(f"{q_ctx}.related_materials は配列である必要があります")
            for r_idx, rel in enumerate(related):
                r_ctx = f"{q_ctx}.related_materials[{r_idx}]"
                if not isinstance(rel, dict):
                    raise QuizValidationError(f"{r_ctx} はオブジェクトである必要があります")
                _require_str(rel, "label", r_ctx)
                _validate_related_href(rel.get("href"), resolved_quiz_dir, resolved_docs_dir, f"{r_ctx}.href")

            themes.add(theme)
            for aud in audiences:
                goals = coverage[aud].setdefault(theme, {})
                goals.setdefault(goal, []).append(qid)

            candidates["学習目標が同じ", goal].append(qid)
            candidates["テーマと場面が同じ", theme, scene].append(qid)
            scenario = _normalize_text(q.get("scenario") or "")
            candidates["問題文（状況を含む）が同じ", scenario, _normalize_text(prompt)].append(qid)

            total_questions += 1
            if status == "approved":
                approved_questions += 1
            by_genre[genre_id] += 1
            by_type[q_type] = by_type.get(q_type, 0) + 1
            by_difficulty[difficulty] = by_difficulty.get(difficulty, 0) + 1

        expected_counts = compute_genre_counts(questions, audience_id_list, difficulty_id_list)
        genre_counts[genre_id] = expected_counts
        if check_counts:
            actual_counts = g_entry.get("counts")
            # Python では True == 1、False == 0 だが、ブラウザは真偽値を件数として扱わない。
            if actual_counts != expected_counts or any(
                type(value) is not int for row in actual_counts.values() for value in row.values()
            ):
                raise QuizValidationError(
                    f"{g_ctx}.counts が実問題数と一致しません（`python tools/quiz/validate.py --sync-counts` で同期してください）"
                )

    return {
        "genres": len(seen_genre_ids),
        "total_questions": total_questions,
        "approved_questions": approved_questions,
        "by_genre": by_genre,
        "by_type": by_type,
        "by_difficulty": by_difficulty,
        "genre_counts": genre_counts,
        "themes": sorted(themes),
        "coverage": coverage,
        "warnings": sorted(
            f"類似候補（{key[0]}）: {', '.join(sorted(ids))}"
            for key, ids in candidates.items() if len(ids) > 1
        ),
    }


def sync_manifest_counts(
    data_dir: Path,
    *,
    quiz_dir: Path | None = None,
    docs_dir: Path | None = None,
    require_approved_only: bool = True,
) -> dict[str, Any]:
    """全ジャンルJSONを検証したうえで manifest.json の counts を最新値に同期する。"""
    summary = validate_bank(
        data_dir,
        quiz_dir=quiz_dir,
        docs_dir=docs_dir,
        require_approved_only=require_approved_only,
        check_counts=False,
    )
    manifest_path = data_dir / "manifest.json"
    manifest = _load_json(manifest_path)
    for g_entry in manifest["genres"]:
        g_entry["counts"] = summary["genre_counts"][g_entry["id"]]
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="理解度テスト問題バンクの検証を実行します。")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="問題バンクディレクトリ")
    parser.add_argument("--docs-dir", type=Path, default=DEFAULT_DOCS, help="docs ディレクトリ")
    parser.add_argument(
        "--allow-non-approved",
        action="store_true",
        help="approved 以外のステータスを許容する（下書き検証用）",
    )
    parser.add_argument(
        "--sync-counts",
        action="store_true",
        help="manifest.json の各ジャンル counts を実問題データから自動同期する",
    )
    parser.add_argument(
        "--coverage", action="store_true", help="対象者・テーマ別の件数と学習目標、問題IDを表示する",
    )
    args = parser.parse_args(argv)
    try:
        validate = sync_manifest_counts if args.sync_counts else validate_bank
        summary = validate(
            args.data_dir,
            quiz_dir=args.data_dir.parent,
            docs_dir=args.docs_dir,
            require_approved_only=not args.allow_non_approved,
        )
    except QuizValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for warning in summary["warnings"]:
        print(f"WARNING: {warning}", file=sys.stderr)
    if args.coverage:
        _print_coverage(summary)
    result = "SYNCED" if args.sync_counts else "OK"
    print(
        f"{result}: {summary['genres']} genres, {summary['total_questions']} questions "
        f"(approved={summary['approved_questions']}, by_genre={summary['by_genre']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
