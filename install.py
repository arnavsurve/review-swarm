#!/usr/bin/env python3
"""Install review-swarm globally.

Tries `uv tool install`, then `pipx install`, then falls back to
`pip install --user`. Works on macOS, Linux, and Windows wherever
a supported Python is on PATH.

Usage:
    python3 install.py              # install from this checkout
    python3 install.py <source>     # install from a path or git URL
    python3 install.py --uninstall  # remove a previously installed copy
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

PACKAGE = "review-swarm"
MIN_PYTHON = (3, 10)
REPO_ROOT = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description=f"Install {PACKAGE} globally.")
    parser.add_argument(
        "source",
        nargs="?",
        default=str(REPO_ROOT),
        help="path or git URL to install from (default: this checkout)",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help=f"uninstall {PACKAGE} instead of installing",
    )
    parser.add_argument(
        "--installer",
        choices=("uv", "pipx", "pip"),
        help="force a specific installer instead of autodetecting",
    )
    args = parser.parse_args()

    if sys.version_info < MIN_PYTHON:
        sys.exit(
            f"{PACKAGE} requires Python {'.'.join(map(str, MIN_PYTHON))}+; "
            f"this interpreter is {sys.version.split()[0]} at {sys.executable}"
        )

    installer = args.installer or detect_installer()
    if installer is None:
        sys.exit(
            "No installer found. Install one of:\n"
            "  uv    https://docs.astral.sh/uv/\n"
            "  pipx  https://pipx.pypa.io/\n"
            "Or rerun with --installer pip to use the current interpreter's pip."
        )

    action = uninstall if args.uninstall else install
    cmd = action(installer, args.source)
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.call(cmd)


def detect_installer() -> str | None:
    for tool in ("uv", "pipx"):
        if shutil.which(tool):
            return tool
    return None


def install(installer: str, source: str) -> list[str]:
    if installer == "uv":
        return ["uv", "tool", "install", "--force", source]
    if installer == "pipx":
        return ["pipx", "install", "--force", source]
    return [sys.executable, "-m", "pip", "install", "--user", "--upgrade", source]


def uninstall(installer: str, _source: str) -> list[str]:
    if installer == "uv":
        return ["uv", "tool", "uninstall", PACKAGE]
    if installer == "pipx":
        return ["pipx", "uninstall", PACKAGE]
    return [sys.executable, "-m", "pip", "uninstall", "-y", PACKAGE]


if __name__ == "__main__":
    sys.exit(main())
