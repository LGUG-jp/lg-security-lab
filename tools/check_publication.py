"""公開前に Git オブジェクトと配布用テキストを Gitleaks で検査する。"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


REUSED = object()


def require(condition):
    if not condition:
        raise ValueError


def git(*args):
    return subprocess.run(["git", "--no-replace-objects", *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout


def commit(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def scan(label, records, *, named=False):
    # 検査対象に含まれる設定や除外ファイルを読み込まない。
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        target = root / "input"
        target.mkdir()
        count = size = 0
        placeholders = []
        for count, record in enumerate(records, 1):
            if named:
                name, data = record
                parts = name.split("/")
                require(all(part not in ("", ".", "..") and "\\" not in part
                            and ":" not in part for part in parts))
                dest = target.joinpath(*parts)
                require(dest.resolve().is_relative_to(target.resolve()))
                dest.parent.mkdir(parents=True, exist_ok=True)
                # 差分から外すパスも全件作成し、衝突や再現不能を見逃さない。
                if data is REUSED:
                    dest.touch(exist_ok=False)
                    placeholders.append(dest)
                    continue
            else:
                data = record
                dest = target / f"{count}.txt"
            require(b"\0" not in data and not data.startswith(b"version https://git-lfs.github.com/spec/"))
            data.decode("utf-8")
            size += len(data)
            with dest.open("xb") as out:
                out.write(data)
        for dest in placeholders:
            dest.unlink()
        require(size > 0)
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GITLEAKS_")}
        config = root / "defaults.toml"
        config.write_text("[extend]\nuseDefault = true\n", encoding="utf-8")
        ignore = root / ".gitleaksignore"
        ignore.touch()
        result = subprocess.run(
            ["gitleaks", "dir", ".", "--config", str(config),
             "--gitleaks-ignore-path", str(ignore), "--redact=100", "--no-banner", "--no-color",
             "--ignore-gitleaks-allow", "--exit-code=42"],
            cwd=target, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(f"{label} records={count} bytes={size} exit={result.returncode}")
        if placeholders:
            print(f"  scanned={count - len(placeholders)} reused={len(placeholders)}")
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


def entries(head, *prefix):
    paths = git("ls-tree", "-rz", "--full-tree", head, "--", *prefix).split(b"\0")
    for row in filter(None, paths):
        info, name = row.split(b"\t", 1)
        mode, kind, oid = info.split()
        require(mode in (b"100644", b"100755") and kind == b"blob")
        yield name.decode("utf-8"), mode, oid.decode()


def snapshot(head, *prefix):
    for name, _, oid in entries(head, *prefix):
        yield name, git("cat-file", "blob", oid)


def scan_snapshots(commits, *, incremental):
    # rev-list の隣同士が親子とは限らない。両方の全パス一覧を直接比較する。
    previous = set()
    for key in commits:
        label = "snapshot-" + key[:12]
        if not incremental:
            scan(label, snapshot(key), named=True)
            continue

        current = list(entries(key))
        require(current)
        manifest = set(current)
        require(len(manifest) == len(current))
        if manifest == previous:
            print(f"{label} records={len(current)} scanned=0 reused={len(current)}")
            continue

        changed = [item for item in current if item not in previous]
        # 削除のみ、空ファイルのみの場合は従来の全件検査で有効な入力を確認。
        if previous and not any(int(git("cat-file", "-s", oid)) > 0
                                for _, _, oid in changed):
            previous.clear()
        records = ((name, REUSED if (name, mode, oid) in previous else git("cat-file", "blob", oid))
                   for name, mode, oid in current)
        scan(label, records, named=True)
        # 同一プロセスの同じ版・設定で成功した範囲だけを次に引き継ぐ。
        previous = manifest


def scan_distribution(label, records):
    # 同じ内容を、元のパスとファイル名による除外を受けにくい連番の両方で検査。
    items = list(records)
    scan(label, (data for _, data in items))
    scan(label + "-paths", items, named=True)


def files(path, base):
    require(not path.is_symlink())
    if path.is_dir():
        for item in path.iterdir():
            yield from files(item, base)
    else:
        require(path.is_file() and path.suffix.lower() not in (".pdf", ".zip", ".gz", ".7z"))
        yield path.relative_to(base).as_posix(), path.read_bytes()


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
        path = args.artifacts
        scan_distribution("artifacts", files(path, path if path.is_dir() else path.parent))
    else:
        require(not git("rev-parse", "--show-prefix").strip())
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
        scan_distribution("docs", snapshot(head, "docs/"))
        # 同一内容でも改名で適用ルールが変わる。各コミットを独立したルートで検査する。
        commits = git("rev-list", *revisions).decode().splitlines()
        require(len(commits) == total)
        scan_snapshots(commits, incremental=not args.all)
        require(commit("HEAD") == head)
    print("PASS")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
        sys.exit("STOP: 検査未完了。対象、取得範囲、形式、ツールと版を確認してください。")
