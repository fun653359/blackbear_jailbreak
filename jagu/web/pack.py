"""Copy the desktop game into this folder so pygbag can bundle it."""

import shutil
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent


def _copy(name):
    src = ROOT / name
    dst = WEB / name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def pack():
    _copy("src")
    _copy("assets")
    print("copied src/ and assets/ into web/")


if __name__ == "__main__":
    pack()
