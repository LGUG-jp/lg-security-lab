"""一時リポジトリでのみ架空データを生成する。外部への送信は行わない。"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CHECK = str(Path(__file__).with_name("check_publication.py").resolve())


class PublicationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        # 乱数の偏りで検出結果が変わらないよう、架空の固定入力から生成する。
        self.fake = 'api_key = "' + hashlib.sha256(b"fixture-only").hexdigest()[:48] + '"'
        self.marker = "FixtureOnly-4826"
        self.sample = f'<add key="Password" value="{self.marker}" />'
        self.git("init", "-q")
        (self.root / "docs").mkdir()
        self.page = self.root / "docs" / "index.html"
        self.save("initial")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        *args], cwd=self.root, env=self.env, check=True, capture_output=True)

    def save(self, content):
        self.page.write_text(content, encoding="utf-8")
        self.git("add", "docs")
        self.git("commit", "-qm", "fixture")

    def check(self, code, *args):
        result = subprocess.run([sys.executable, CHECK, *args], cwd=self.root,
                                env=self.env, capture_output=True)
        output = result.stdout + result.stderr
        self.assertNotIn(self.fake.split('"')[1].encode(), output)
        self.assertNotIn(self.marker.encode(), output)
        self.assertEqual(result.returncode, code)
        self.assertEqual(b"PASS" in output, code == 0)
        return output

    def test_reuse_and_all(self):
        self.save("one")
        self.git("commit", "--allow-empty", "-qm", "same")
        (self.root / "docs" / "extra.txt").write_text("extra", encoding="utf-8")
        self.save("two")
        output = self.check(0, "--base", "HEAD~3")
        self.assertIn(b"scanned=0 reused=1", output)
        self.assertNotIn(b"reused=", self.check(0, "--all"))

    def test_unchanged_outside_docs(self):
        (self.root / "NuGet.Config").write_text(self.sample, encoding="utf-8")
        self.git("add", "NuGet.Config")
        self.save("baseline")
        self.save("next")
        self.check(42, "--base", "HEAD~1")

    def test_merge_side_only(self):
        self.git("branch", "side")
        self.git("checkout", "-qb", "target")
        self.save("target")
        self.git("checkout", "-q", "side")
        (self.root / "NuGet.Config").write_text(self.sample, encoding="utf-8")
        self.git("add", "NuGet.Config")
        self.git("commit", "-qm", "side")
        self.git("checkout", "-q", "target")
        self.git("merge", "-q", "-s", "ours", "side", "-m", "merge")
        self.check(42, "--base", "HEAD^1")

    def test_changed_path_rule(self):
        config = self.root / "NuGet.Config"
        for data in (self.sample, "clean"):
            config.write_text(data, encoding="utf-8")
            self.git("add", "NuGet.Config")
            self.git("commit", "-qm", "update")
        output = self.check(42, "--base", "HEAD~2")
        self.assertIn(b"scanned=1 reused=1", output)

    def test_commit_only(self):
        self.git("commit", "--allow-empty", "-qm", self.fake)
        self.check(42, "--base", "HEAD~1")

    def test_empty_change_fallback(self):
        (self.root / "docs" / "blank").touch()
        self.save("initial")
        self.git("rm", "docs/blank")
        self.save("initial")
        self.check(0, "--base", "HEAD~2")

    def test_unsafe_path_between_commits(self):
        if os.name == "nt":
            self.skipTest("Windows では作成不可")
        bad = self.root / "bad:name"
        bad.write_text("fixture", encoding="utf-8")
        self.git("add", "--", bad.name)
        self.git("commit", "-qm", "add")
        self.git("rm", bad.name)
        self.git("commit", "-qm", "remove")
        self.check(1, "--base", "HEAD~2")

    def test_clean(self):
        self.save("new")
        self.check(0, "--base", "HEAD~1")

    def test_removed(self):
        self.save(self.fake)
        self.save("clean again")
        self.check(42, "--base", "HEAD~2")
        self.check(42, "--all")

    def test_distribution_only(self):
        self.page.write_text(self.fake, encoding="utf-8")
        self.check(42, "--artifacts", "docs")

    def test_unchanged_docs(self):
        self.save(self.fake)
        self.git("commit", "--allow-empty", "-qm", "later")
        self.check(42, "--base", "HEAD~1")

    def test_artifact_names(self):
        folder = self.root / "dist" / "nested"
        folder.mkdir(parents=True)
        plain = folder / "ordinary.txt"
        plain.write_text(self.sample, encoding="utf-8")
        self.check(0, "--artifacts", "dist")
        plain.rename(folder / "NuGet.Config")
        self.check(42, "--artifacts", "dist")
        self.check(42, "--artifacts", "dist/nested/NuGet.Config")

    def test_history_rename_then_delete(self):
        plain = self.root / "ordinary.txt"
        plain.write_text(self.sample, encoding="utf-8")
        self.git("add", "ordinary.txt")
        self.save("baseline")
        self.git("mv", "ordinary.txt", "NuGet.Config")
        self.save("renamed")
        self.git("rm", "NuGet.Config")
        self.save("removed")
        self.check(42, "--base", "HEAD~2")
        self.check(42, "--all")

    def test_docs_names(self):
        (self.root / "docs" / "NuGet.Config").write_text(self.sample, encoding="utf-8")
        self.save("existing")
        self.git("commit", "--allow-empty", "-qm", "later")
        self.check(42, "--base", "HEAD~1")

    def test_empty_range(self):
        self.check(1, "--base", "HEAD")

    def test_empty_artifacts(self):
        (self.root / "empty").mkdir()
        self.check(1, "--artifacts", "empty")

    def test_missing_tool(self):
        self.env["PATH"] = str(self.root)
        self.check(1, "--all")

    def test_binary(self):
        self.page.write_bytes(b"a\0b")
        self.check(1, "--artifacts", "docs")


if __name__ == "__main__":
    unittest.main(verbosity=2)
