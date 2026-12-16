"""公開前に Git オブジェクトと配布用テキストを Gitleaks で検査する。"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def require(condition):
    if not condition:
        raise ValueError


def git(*args):
    return subprocess.run(["git", "--no-replace-objects", *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def commit(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def scan(label, records):
    # 元のファイル名・除外設定に依存せず、機密値をログに流さない。
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        target = root / "input"
        target.mkdir()
        count = size = 0
        for count, data in enumerate(records, 1):
            require(b"\0" not in data and not data.startswith(b"version https://git-lfs.github.com/spec/"))
            data.decode("utf-8")
            size += len(data)
            (target / f"{count}.txt").write_bytes(data)
        require(size > 0)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GITLEAKS_")}
        result = subprocess.run(
            ["gitleaks", "dir", "input", "--redact=100", "--no-banner", "--no-color",
             "--ignore-gitleaks-allow", "--exit-code=42"],
            cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(f"{label} records={count} bytes={size} exit={result.returncode}")
        if result.returncode == 42:
            raise SystemExit(42)
        require(result.returncode == 0 and b"no leaks found" in result.stdout
                and re.search(rb"scanned ~[1-9]", result.stdout)
                and not re.search(rb"\b(WRN|ERR|FTL)\b", result.stdout))


def objects(revisions):
    # diff だけに依存せず、途中コミットのファイル全文とメッセージも含める。
    ids = git("rev-list", "--objects", "--no-object-names", *revisions).splitlines()
    for oid in dict.fromkeys(ids):
        key = oid.decode()
        kind = git("cat-file", "-t", key).strip()
        if kind == b"tree":
            listing = git("ls-tree", "-z", key)
            require(not any(x.startswith((b"160000 ", b"120000 ")) for x in listing.split(b"\0")))
            yield listing.replace(b"\0", b"\n")
        else:
            require(kind in (b"blob", b"tag", b"commit"))
            yield git("cat-file", "-p", key)


def docs(head):
    paths = git("ls-tree", "-rz", head, "--", "docs/").split(b"\0")
    for row in filter(None, paths):
        info, name = row.split(b"\t", 1)
        mode, kind, oid = info.split()
        require(mode in (b"100644", b"100755") and kind == b"blob")
        yield git("cat-file", "blob", oid.decode())


def files(path):
    require(not path.is_symlink())
    if path.is_dir():
        for item in path.iterdir():
            yield from files(item)
    else:
        require(path.is_file() and path.suffix.lower() not in (".pdf", ".zip", ".gz", ".7z"))
        yield path.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true", help="全ローカル参照と HEAD の docs")
    group.add_argument("--base", help="公開済みの基点から HEAD までと HEAD の docs")
    group.add_argument("--artifacts", type=Path, help="別途配布する UTF-8 ファイルまたはフォルダ")
    args = parser.parse_args()
    version = subprocess.check_output(["gitleaks", "version"], stderr=subprocess.DEVNULL).strip()
    require(version == b"8.30.1")
    print("Gitleaks 8.30.1")
    if args.artifacts is not None:
        scan("artifacts", files(args.artifacts))
    else:
        require(git("rev-parse", "--is-shallow-repository").strip() == b"false")
        head = commit("HEAD")
        if args.all:
            revisions = ["--all", head]
        else:
            base = commit(args.base)
            git("merge-base", "--is-ancestor", base, head)
            revisions = [base + ".." + head]
        total = int(git("rev-list", "--count", *revisions))
        require(total > 0)
        print("range", *revisions, "commits", total)
        scan("history", objects(revisions))
        scan("docs", docs(head))
        require(commit("HEAD") == head)
    print("PASS")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
        sys.exit("STOP: 検査未完了。対象、取得範囲、形式、ツールと版を確認してください。")
