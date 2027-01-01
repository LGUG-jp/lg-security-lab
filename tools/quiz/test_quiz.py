"""tools/quiz/validate.py のユニットテスト。"""
from __future__ import annotations

import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import validate  # noqa: E402


def _make_sample_bank(tmp: Path) -> tuple[Path, Path, dict, dict]:
    docs_dir = tmp / "docs"
    quiz_dir = docs_dir / "quiz"
    data_dir = quiz_dir / "data"
    data_dir.mkdir(parents=True)
    (docs_dir / "guides").mkdir(parents=True)
    (docs_dir / "guides" / "sample.html").write_text("<html></html>", encoding="utf-8")

    manifest = {
        "schema_version": "1.0",
        "bank_version": "2026.12.1",
        "updated_at": "2026-12-21",
        "audiences": [{"id": "general", "label": "一般職員"}],
        "difficulties": [{"id": "basic", "label": "基礎"}],
        "question_types": [
            {"id": "true_false", "label": "○×"},
            {"id": "single_choice", "label": "四択"},
            {"id": "multi_choice", "label": "複数選択"},
            {"id": "case_study", "label": "ケース"},
        ],
        "genres": [
            {
                "id": "governance",
                "label": "ガバナンス",
                "file": "governance.json",
                "counts": {
                    "all": {"all": 1, "basic": 1},
                    "general": {"all": 1, "basic": 1},
                },
            }
        ],
    }
    genre_data = {
        "schema_version": "1.0",
        "genre": "governance",
        "updated_at": "2026-12-21",
        "questions": [
            {
                "id": "gov-001",
                "version": "1.0.0",
                "status": "approved",
                "audiences": ["general"],
                "genre": "governance",
                "difficulty": "basic",
                "type": "single_choice",
                "prompt": "サンプル問題文",
                "learning": {
                    "theme": "初動対応",
                    "goal": "異常を報告できる",
                    "scene": "端末の異常",
                    "mistake": "報告を後回しにする",
                },
                "options": [
                    {"id": "a", "text": "選択肢A"},
                    {"id": "b", "text": "選択肢B"},
                    {"id": "c", "text": "選択肢C"},
                ],
                "shuffle_options": True,
                "correct_option_ids": ["b"],
                "explanation": "解説文",
                "source": {
                    "title": "テスト教材",
                    "section": "第1章",
                    "checked_at": "2026-12-21",
                },
                "related_materials": [{"label": "サンプルガイド", "href": "../guides/sample.html"}],
            }
        ],
    }
    (data_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    (data_dir / "governance.json").write_text(json.dumps(genre_data, ensure_ascii=False), encoding="utf-8")
    return data_dir, docs_dir, manifest, genre_data


class QuizValidateTest(unittest.TestCase):
    def test_production_bank_is_valid(self) -> None:
        summary = validate.validate_bank(
            validate.DEFAULT_DATA_DIR,
            quiz_dir=validate.DEFAULT_QUIZ_DIR,
            docs_dir=validate.DEFAULT_DOCS,
            require_approved_only=True,
        )
        self.assertEqual(summary["genres"], 4)
        self.assertGreaterEqual(summary["total_questions"], 20)
        self.assertEqual(summary["total_questions"], summary["approved_questions"])
        for qtype in ("true_false", "single_choice", "multi_choice", "case_study"):
            self.assertGreaterEqual(summary["by_type"].get(qtype, 0), 1)
        for diff in ("basic", "applied", "practical"):
            self.assertGreaterEqual(summary["by_difficulty"].get(diff, 0), 1)

    def test_requires_learning_and_nonblank_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, bank = _make_sample_bank(Path(tmp))
            question = bank["questions"][0]
            learning = question.pop("learning")
            path = data_dir / "governance.json"
            path.write_text(json.dumps(bank), encoding="utf-8")
            with self.assertRaisesRegex(validate.QuizValidationError, "learning"):
                validate.validate_bank(data_dir, docs_dir=docs_dir)
            for field in ("theme", "goal", "scene", "mistake"):
                for value in ("　", 1, None):
                    with self.subTest(field=field, value=value):
                        question["learning"] = {**learning, field: value}
                        path.write_text(json.dumps(bank), encoding="utf-8")
                        with self.assertRaisesRegex(validate.QuizValidationError, f"learning[.]{field}"):
                            validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_accepts_optional_exhibits_and_size_limits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, bank = _make_sample_bank(Path(tmp))
            question = bank["questions"][0]
            path = data_dir / "governance.json"
            expected = validate.validate_bank(data_dir, docs_dir=docs_dir)
            question["scenario"] = "届いた案内を確認します。"
            for kinds in (["mail"], ["table", "network"], ["quote", "contract", "mail"]):
                with self.subTest(kinds=kinds):
                    question["exhibits"] = [
                        {"kind": kind, "title": "確認資料", "rows": [["件名", "会議の案内"]] * (1 if i == 0 else 6)}
                        for i, kind in enumerate(kinds)
                    ]
                    path.write_text(json.dumps(bank), encoding="utf-8")
                    self.assertEqual(validate.validate_bank(data_dir, docs_dir=docs_dir), expected)

    def test_exhibits_require_scenario_even_for_single_choice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, bank = _make_sample_bank(Path(tmp))
            question = bank["questions"][0]
            question["exhibits"] = [{"kind": "mail", "title": "案内", "rows": [["件名", "会議"]]}]
            for fields in ({}, {"scenario": None}, {"scenario": "　"}):
                with self.subTest(fields=fields):
                    question.update(fields)
                    (data_dir / "governance.json").write_text(json.dumps(bank), encoding="utf-8")
                    with self.assertRaisesRegex(validate.QuizValidationError, "scenario"):
                        validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_rejects_invalid_exhibits(self) -> None:
        row = ["件名", "会議"]
        item = {"kind": "mail", "title": "案内", "rows": [row]}
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, bank = _make_sample_bank(Path(tmp))
            question = bank["questions"][0]
            question["scenario"] = "届いた案内を確認します。"
            invalid = [
                None, item, [], [item] * 4, [item, None],
                [{"kind": "mail", "rows": [row]}], [{**item, "extra": "追加"}],
                [{**item, "kind": "unknown"}], [{**item, "kind": []}],
                [{**item, "title": "　"}], [{**item, "title": 1}],
            ]
            invalid.extend(
                [item, {**item, "rows": rows}]
                for rows in (None, [], [row] * 7, ["会議"], [["件名"]], [row + ["追加"]],
                             [row, ["", "会議"]], [["件名", "　"]], [["件名", 1]])
            )
            for exhibits in invalid:
                with self.subTest(exhibits=exhibits):
                    question["exhibits"] = exhibits
                    (data_dir / "governance.json").write_text(json.dumps(bank), encoding="utf-8")
                    with self.assertRaisesRegex(validate.QuizValidationError, "exhibits"):
                        validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_case_similarity_includes_scenario_and_sorts_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, bank = _make_sample_bank(Path(tmp))
            first = bank["questions"][0]
            first.update(type="case_study", scenario="ＰＣが停止。")
            second = copy.deepcopy(first)
            second.update(id="gov-002", scenario="pc が停止", prompt="サンプル問題文？")
            second["learning"]["goal"] = "端末を隔離できる"
            third = copy.deepcopy(first)
            third.update(id="gov-003", scenario="端末を紛失。")
            third["learning"]["theme"] = "紛失対応"
            bank["questions"] = [third, second, first]
            (data_dir / "governance.json").write_text(json.dumps(bank), encoding="utf-8")
            summary = validate.validate_bank(data_dir, docs_dir=docs_dir, check_counts=False)
            self.assertCountEqual(summary["warnings"], [
                "類似候補（学習目標が同じ）: gov-001, gov-003",
                "類似候補（テーマと場面が同じ）: gov-001, gov-002",
                "類似候補（問題文（状況を含む）が同じ）: gov-001, gov-002",
            ])

    def test_draft_coverage_includes_empty_cells_without_changing_approved_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, manifest, bank = _make_sample_bank(Path(tmp))
            manifest["audiences"].append({"id": "manager", "label": "管理職"})
            manifest["genres"][0]["counts"]["manager"] = {"all": 0, "basic": 0}
            (data_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            draft = copy.deepcopy(bank["questions"][0])
            draft.update(id="gov-002", status="draft", audiences=["general", "manager"])
            draft["learning"]["theme"] = "報告手順"
            bank["questions"].append(draft)
            (data_dir / "governance.json").write_text(json.dumps(bank), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                result = validate.main([
                    "--data-dir", str(data_dir), "--docs-dir", str(docs_dir),
                    "--allow-non-approved", "--coverage",
                ])
            self.assertEqual(result, 0)
            self.assertIn("manager\t初動対応\t0\t", out.getvalue())
            for audience in ("general", "manager"):
                self.assertIn(f"{audience}\t報告手順\t1\t異常を報告できる: gov-002", out.getvalue())
            self.assertIn("WARNING: 類似候補（学習目標が同じ）: gov-001, gov-002", err.getvalue())

    def test_rejects_duplicate_question_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, genre_data = _make_sample_bank(Path(tmp))
            broken = copy.deepcopy(genre_data)
            broken["questions"].append(copy.deepcopy(broken["questions"][0]))
            (data_dir / "governance.json").write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(validate.QuizValidationError):
                validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_rejects_nonexistent_correct_option_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, genre_data = _make_sample_bank(Path(tmp))
            broken = copy.deepcopy(genre_data)
            broken["questions"][0]["correct_option_ids"] = ["z"]
            (data_dir / "governance.json").write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(validate.QuizValidationError):
                validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_rejects_diagram_missing_step_detail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, genre_data = _make_sample_bank(Path(tmp))
            genre_data["questions"][0]["diagram"] = {
                "kind": "flow", "icon": "list", "title": "対応の流れ",
                "items": [["確認", "時刻を確認する"], ["報告"]],
            }
            (data_dir / "governance.json").write_text(json.dumps(genre_data), encoding="utf-8")
            with self.assertRaisesRegex(validate.QuizValidationError, "diagram.items"):
                validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_rejects_unapproved_question_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, genre_data = _make_sample_bank(Path(tmp))
            broken = copy.deepcopy(genre_data)
            broken["questions"][0]["status"] = "draft"
            (data_dir / "governance.json").write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(validate.QuizValidationError):
                validate.validate_bank(data_dir, docs_dir=docs_dir, require_approved_only=True)
            # allow_non_approved=True のときのみ通過（counts も0件に同期）
            summary = validate.sync_manifest_counts(data_dir, docs_dir=docs_dir, require_approved_only=False)
            self.assertEqual(summary["approved_questions"], 0)
            summary2 = validate.validate_bank(data_dir, docs_dir=docs_dir, require_approved_only=False)
            self.assertEqual(summary2["approved_questions"], 0)

    def test_rejects_invalid_option_or_answer_count_per_type(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, _, genre_data = _make_sample_bank(Path(tmp))
            # multi_choice with only 1 correct answer
            broken = copy.deepcopy(genre_data)
            broken["questions"][0]["type"] = "multi_choice"
            broken["questions"][0]["correct_option_ids"] = ["a"]
            (data_dir / "governance.json").write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(validate.QuizValidationError):
                validate.validate_bank(data_dir, docs_dir=docs_dir)

            # case_study without scenario
            broken2 = copy.deepcopy(genre_data)
            broken2["questions"][0]["type"] = "case_study"
            (data_dir / "governance.json").write_text(json.dumps(broken2, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(validate.QuizValidationError):
                validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_rejects_broken_or_unsafe_related_link(self) -> None:
        for bad_href in ("../guides/missing.html", "../../README.md", "https://example.com", "javascript:alert(1)"):
            with tempfile.TemporaryDirectory() as tmp:
                data_dir, docs_dir, _, genre_data = _make_sample_bank(Path(tmp))
                broken = copy.deepcopy(genre_data)
                broken["questions"][0]["related_materials"] = [{"label": "bad", "href": bad_href}]
                (data_dir / "governance.json").write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
                with self.assertRaises(validate.QuizValidationError):
                    validate.validate_bank(data_dir, docs_dir=docs_dir)

    def test_rejects_boolean_count_and_reserved_filter_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, manifest, _ = _make_sample_bank(Path(tmp))
            for key in ("counts", "audiences", "difficulties"):
                with self.subTest(key=key):
                    invalid = copy.deepcopy(manifest)
                    if key == "counts":
                        invalid["genres"][0]["counts"]["general"]["basic"] = True
                    else:
                        invalid[key].append({"id": "all", "label": "全部"})
                    (data_dir / "manifest.json").write_text(json.dumps(invalid), encoding="utf-8")
                    with self.assertRaisesRegex(validate.QuizValidationError, "counts|予約語"):
                        validate.validate_bank(data_dir, docs_dir=docs_dir, check_counts=key == "counts")

    def test_rejects_mismatched_counts_and_syncs_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, docs_dir, manifest, _ = _make_sample_bank(Path(tmp))
            broken_manifest = copy.deepcopy(manifest)
            broken_manifest["genres"][0]["counts"]["all"]["all"] = 99
            (data_dir / "manifest.json").write_text(json.dumps(broken_manifest, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(validate.QuizValidationError):
                validate.validate_bank(data_dir, docs_dir=docs_dir)

            validate.sync_manifest_counts(data_dir, docs_dir=docs_dir)
            summary = validate.validate_bank(data_dir, docs_dir=docs_dir)
            self.assertEqual(summary["genre_counts"]["governance"]["all"]["all"], 1)


if __name__ == "__main__":
    unittest.main()
