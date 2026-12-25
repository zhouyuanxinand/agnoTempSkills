"""Generate or verify the catalog without executing package contents."""

import argparse
import subprocess
from pathlib import Path

from contract import LIMIT, catalog, encode, immutable, parse, require


def collect(root):
    packages = {}
    require(root.is_dir() and not root.is_symlink(), "skills must be a directory")
    for file in root.rglob("*"):
        require(not file.is_symlink(), f"remove symlink {file}")
        if file.is_dir():
            continue
        require(
            file.is_file() and not file.stat().st_mode & 0o111 and file.stat().st_size <= LIMIT,
            f"check mode/size {file}",
        )
        parts = file.relative_to(root).parts
        require(len(parts) >= 3, f"check path {file}")
        sid = "/".join(parts[:2])
        packages.setdefault(sid, {})["/".join(parts[2:])] = file.read_bytes().decode()
    return catalog(packages)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    target = Path("catalog.json")
    rows = collect(Path("skills"))
    if target.exists():
        immutable(parse(target.read_bytes()), rows)
    for rev in subprocess.check_output(
        ["git", "log", "--all", "--format=%H", "--", "catalog.json"], text=True
    ).splitlines():
        immutable(parse(subprocess.check_output(["git", "show", f"{rev}:catalog.json"])), rows)
    data = encode(rows) + b"\n"
    if args.write:
        target.write_bytes(data)
    require(target.read_bytes() == data, "catalog drift: run python index.py --write")
    print("catalog OK", len(rows))
