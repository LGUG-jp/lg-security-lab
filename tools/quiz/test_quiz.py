"""tools/quiz/validate.py のユニットテスト。"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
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
