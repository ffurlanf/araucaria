#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Build script for Araucaria. Thin wrapper around `pyinstaller xrd_pro.spec`:
cleans previous build artifacts, sanity-checks the environment isn't
contaminated with unrelated packages, then runs PyInstaller.

Usage:
    python build.py

Must be run from a Python environment matching requirements.txt. PyInstaller
only excludes what it's told to (see xrd_pro.spec); everything importable in
the build environment is a candidate for bundling. A "kitchen sink" env with
jupyter/sklearn/dask/etc. installed alongside the real dependencies is the
single biggest cause of a bloated build -- much bigger than any spec setting.

Windows executables cannot be cross-compiled from macOS/Linux: this script
must be run natively on Windows to produce Araucaria.exe.
"""

import os
import platform
import shutil
import subprocess
import sys

SPEC_FILE = 'xrd_pro.spec'
MAIN_SCRIPT = 'xrd_pro.py'

# Packages that have no business being importable in a build environment for
# this app. Their presence is exactly what produced a 1.4 GB / 471-package
# macOS build previously -- this check exists to catch that before spending
# 10+ minutes on a build that will need to be thrown away.
SUSPICIOUS_PACKAGES = [
    'jupyter', 'notebook', 'IPython', 'sklearn', 'dask', 'distributed',
    'astropy', 'bokeh', 'panel', 'flask', 'twisted', 'botocore', 'sphinx',
    'black', 'mypy', 'PyQt5',
]


def clean_build():
    print("=" * 60)
    print("CLEANING PREVIOUS BUILD ARTIFACTS")
    print("=" * 60)
    for dir_name in ('build', 'dist', '__pycache__'):
        if os.path.exists(dir_name):
            print(f"Removing: {dir_name}")
            shutil.rmtree(dir_name)
    print()


def check_environment():
    print("=" * 60)
    print("CHECKING BUILD ENVIRONMENT")
    print("=" * 60)
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")

    found = []
    for pkg in SUSPICIOUS_PACKAGES:
        try:
            __import__(pkg)
            found.append(pkg)
        except Exception:
            pass

    if found:
        print()
        print("WARNING: the following unrelated packages are importable in this")
        print("environment and WILL be considered for bundling by PyInstaller,")
        print("even though Araucaria never imports them:")
        for pkg in found:
            print(f"  - {pkg}")
        print()
        print("Strongly recommended: build from a fresh venv with only")
        print("`pip install -r requirements.txt`, nothing else installed.")
        if '--ci' in sys.argv or not sys.stdin.isatty():
            # No one to prompt in CI -- input() would just hang the runner
            # forever. CI installs exactly requirements.txt, so this branch
            # should never actually trigger there; if it somehow does,
            # proceed rather than hang.
            print("Non-interactive run (--ci or no tty): continuing anyway.")
        else:
            reply = input("Continue anyway? [y/N] ").strip().lower()
            if reply != 'y':
                print("Aborted.")
                sys.exit(1)
    else:
        print("No known-suspicious packages detected. Looks like a clean environment.")
    print()


def run_pyinstaller():
    print("=" * 60)
    print(f"BUILDING WITH PyInstaller ({SPEC_FILE})")
    print("=" * 60)
    # Invoke PyInstaller as "python -m PyInstaller" using THIS SAME interpreter
    # (sys.executable), not a bare "pyinstaller" resolved via PATH. A bare
    # command-name lookup can silently resolve to a pyinstaller console script
    # installed in a completely different (e.g. base/system) environment than
    # the one just sanity-checked above, defeating the whole point of running
    # this script from a clean venv -- confirmed by an actual build that
    # silently used base env's PyInstaller/scipy instead of the venv's.
    cmd = [sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm', SPEC_FILE]
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print("ERROR: PyInstaller build failed.")
        sys.exit(1)
    print()


def print_next_steps():
    system = platform.system()
    print("=" * 60)
    print("BUILD COMPLETE")
    print("=" * 60)
    if system == 'Darwin':
        target = 'dist/Araucaria.app'
        size = subprocess.run(['du', '-sh', target], capture_output=True, text=True).stdout.strip()
        print(f"App bundle: {target}  ({size.split()[0] if size else '?'})")
        print(f"Copy starter_db.sqlite next to it, i.e. into dist/ alongside Araucaria.app")
        print(f"(NOT inside the .app bundle) -- the app looks for it there on first launch.")
        print()
        print("Sanity check before distributing:")
        print(f"  open {target}")
        print("  then check ~/Library/Logs/Araucaria/araucaria_error.log if it doesn't open")
        print("  (the app never writes inside its own bundle, which would break its signature).")
    elif system == 'Windows':
        target = os.path.join('dist', 'Araucaria')
        print(f"App folder: {target}\\Araucaria.exe")
        print(f"Copy starter_db.sqlite into {target}\\ (same folder as Araucaria.exe).")
    elif system == 'Linux':
        target = os.path.join('dist', 'Araucaria')
        print(f"App folder: {target}/Araucaria")
        print(f"Copy starter_db.sqlite into {target}/ (same folder as the Araucaria binary).")
        print("Runtime dependencies (Qt's xcb platform plugin): on a minimal install,")
        print("`sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libegl1` (Debian/Ubuntu)")
        print("or the equivalent packages for your distro.")
    else:
        print(f"Unsupported platform for running the built app: {system}")
    print()
    print("Reminder: Windows builds cannot be produced on macOS. Run this same")
    print("script (`python build.py`) on an actual Windows machine, from a venv")
    print("matching requirements.txt, to get Araucaria.exe.")


def main():
    if not os.path.exists(MAIN_SCRIPT):
        print(f"ERROR: {MAIN_SCRIPT} not found in the current directory.")
        sys.exit(1)
    if not os.path.exists(SPEC_FILE):
        print(f"ERROR: {SPEC_FILE} not found in the current directory.")
        sys.exit(1)

    print("=" * 60)
    print("ARAUCARIA BUILD")
    print(f"Platform: {platform.system()} {platform.machine()}")
    print("=" * 60)
    print()

    clean_build()
    check_environment()
    run_pyinstaller()
    print_next_steps()


if __name__ == '__main__':
    main()
