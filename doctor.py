#!/usr/bin/env python3
"""Check this machine and run DotDive's offline checks with one command.

    python3 doctor.py

Nothing is installed, no network is used and no personal data is read. Required
checks need only Python 3.9+. Swift and MCP are optional: when they are missing
the result is SKIP, which is never reported as a pass.
"""
import argparse
import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIN_PYTHON = (3, 9)
PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"


def _run(cmd, root, timeout):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", DOTDIVE_DOCTOR="1")
    try:
        p = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, f"{type(e).__name__}: {e}"
    return p.returncode == 0, (p.stdout + p.stderr).strip()


def check_python():
    have = sys.version_info[:3]
    text = "Python " + ".".join(map(str, have))
    if have < MIN_PYTHON:
        return FAIL, f"{text}; 3.{MIN_PYTHON[1]} or later is required"
    return PASS, text


def check_unittests(root, start, pattern="test_*.py"):
    folder = root / start
    if not folder.is_dir():
        return FAIL, f"{start}/ not found; run from a complete copy of the repository"
    cmd = [sys.executable, "-B", "-m", "unittest", "discover", "-s", start, "-p", pattern]
    ok, out = _run(cmd, root, 300)
    m = re.search(r"^Ran (\d+) tests?", out, re.M)
    count = int(m.group(1)) if m else 0
    if count == 0:
        return FAIL, f"no tests found in {start}/ ({pattern})"
    return (PASS if ok else FAIL), (f"{count} tests in {start}/" if ok else out)


def check_swift(root, which=shutil.which):
    if not which("swiftc"):
        return SKIP, "swiftc not found; install Xcode command line tools to run the Swift fixtures"
    if not (root / "standalone-swift" / "check.sh").is_file():
        return SKIP, "standalone-swift/check.sh not found"
    ok, out = _run(["sh", "standalone-swift/check.sh"], root, 600)
    return (PASS, out.splitlines()[-1] if out else "Swift fixtures passed") if ok else (FAIL, out)


MCP_IMPORT = "from mcp.server.fastmcp import FastMCP"
MCP_ADVICE = ("optional setup in a virtual environment: python3 -m venv .venv && . .venv/bin/activate && "
              "python -m pip install -r mcp-starter/requirements.txt && python doctor.py")


def check_mcp(root=ROOT, find_spec=importlib.util.find_spec):
    """PASS only when the starter's own import works in a clean interpreter. Nothing is installed or started."""
    if sys.version_info < (3, 10):
        return SKIP, "the MCP starter needs Python 3.10 or later"
    try:
        found = find_spec("mcp") is not None
    except (ImportError, ValueError):
        found = False
    if not found:
        return SKIP, "mcp package not installed; " + MCP_ADVICE
    ok, out = _run([sys.executable, "-I", "-B", "-c", MCP_IMPORT], root, 60)
    if not ok:
        why = (out.splitlines() or ["unknown error"])[-1]
        return SKIP, f"mcp package found but not usable ({why}); {MCP_ADVICE}"
    return PASS, "the MCP starter's import works (the server was not started)"


def check_macos():
    if platform.system() != "Darwin":
        return SKIP, f"{platform.system()} is not macOS; the AppKit fixture is not built"
    return PASS, "macOS " + platform.mac_ver()[0]


def collect(root, skip_swift=False):
    """Return (tier, name, status, detail) rows."""
    rows = [("required", "Python", *check_python())]
    if rows[0][2] == PASS:
        rows.append(("required", "Python examples (offline)", *check_unittests(root, "example")))
        rows.append(("required", "MCP starter fixtures (offline, no MCP package)",
                     *check_unittests(root, "mcp-starter")))
    rows.append(("optional", "macOS", *check_macos()))
    if skip_swift:
        rows.append(("optional", "Swift fixtures", SKIP, "--skip-swift given"))
    else:
        rows.append(("optional", "Swift fixtures", *check_swift(root)))
    rows.append(("optional", "MCP package", *check_mcp(root)))
    return rows


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(description="Run DotDive's offline environment checks.")
    ap.add_argument("--skip-swift", action="store_true", help="do not compile or run the Swift fixtures")
    args = ap.parse_args(argv)
    rows = collect(Path(root), args.skip_swift)
    for tier, name, status, detail in rows:
        first, *rest = detail.splitlines() or [""]
        print(f"[{status}] {tier:<8} {name}: {first}" if status != FAIL else f"[{status}] {tier:<8} {name}")
        if status == FAIL:
            for line in ([first] + rest)[-15:]:
                print("       " + line)
    req_bad = sum(1 for t, _, s, _ in rows if t == "required" and s != PASS)
    opt = [s for t, _, s, _ in rows if t == "optional"]
    print(f"Required: {sum(1 for t, _, s, _ in rows if t == 'required' and s == PASS)} passed, {req_bad} failed. "
          f"Optional: {opt.count(PASS)} passed, {opt.count(FAIL)} failed, {opt.count(SKIP)} skipped (not run).")
    failed = req_bad or FAIL in opt
    print("NOT OK: fix the FAIL lines above." if failed else "OK: all required checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
