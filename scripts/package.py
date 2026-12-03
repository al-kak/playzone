"""Build a clean, portable zip of the project.

Excludes the virtualenv, local database, caches and any real .env file.
Usage: python scripts/package.py [output.zip]
"""

import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = Path.home() / "Downloads" / "playzone-upgraded.zip"
OUT = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path(
    os.environ.get("PZ_ZIP", DEFAULT)
)

EXCLUDE_DIRS = {".venv", "instance", "__pycache__", ".pytest_cache", ".git", "node_modules"}
EXCLUDE_FILES = {".env"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ROOT.rglob("*")):
            rel = path.relative_to(ROOT)
            if any(part in EXCLUDE_DIRS for part in rel.parts):
                continue
            if not path.is_file():
                continue
            if path.name in EXCLUDE_FILES or path.suffix in EXCLUDE_SUFFIXES:
                continue
            if path.resolve() == OUT.resolve():
                continue
            zf.write(path, "playzone/" + rel.as_posix())
            count += 1
    size = OUT.stat().st_size / (1024 * 1024)
    print(f"{OUT} ({count} files, {size:.2f} MB)")


if __name__ == "__main__":
    main()
