"""Pack the game into a single HTML file (pygbag --html)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from pack import pack

WEB = Path(__file__).resolve().parent


def main():
    pack()
    cmd = [
        sys.executable,
        "-m",
        "pygbag",
        "--build",
        "--html",
        "--title",
        "jagu",
        "--app_name",
        "jagu",
        str(WEB),
    ]
    print(" ".join(cmd))
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    code = subprocess.call(cmd, cwd=WEB, env=env)
    if code != 0:
        raise SystemExit(code)

    built = WEB / "build" / "web" / "web.html"
    if not built.exists():
        matches = list((WEB / "build").rglob("*.html"))
        raise SystemExit(f"html not found, saw: {matches}")

    dest = WEB / "jagu.html"
    shutil.copy2(built, dest)
    print(f"single file: {dest}")


if __name__ == "__main__":
    main()
