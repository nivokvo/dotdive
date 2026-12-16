# Quickstart

Goal: check your machine and run every offline check with one command. Nothing is installed, nothing touches the network, and no personal files are read.

## 1. Get the code

```sh
git clone https://github.com/nivokvo/dotdive.git
cd dotdive
```

## 2. Run the doctor

```sh
python3 doctor.py
```

It works from any folder (`python3 /path/to/dotdive/doctor.py`). Python 3.9 or later is the only requirement.

## 3. Read the result

Each line starts with a status:

| Status | Meaning |
| --- | --- |
| `PASS` | The check ran and succeeded. |
| `FAIL` | The check ran and failed, or could not run. The lines below it show why. |
| `SKIP` | The check was not run, usually because an optional tool is missing. A skip is **not** a pass. |

Checks are split in two groups:

- **Required**: Python version, the offline tests in `example/`, and the offline tests in `mcp-starter/`. The MCP package is not needed for these.
- **Optional**: macOS, the Swift fixtures (needs `swiftc`, part of the Xcode command line tools), and whether the MCP starter's own import (`from mcp.server.fastmcp import FastMCP`) works in this Python. A package that is installed but broken (for example a missing dependency) is `SKIP` with the reason, never `PASS`. Nothing is installed and the server is not started.

The last line says `OK` only when every required check passed. The exit code is 0 for OK and 1 otherwise. Optional skips do not change it, but the summary counts them, so you can see what was not run.

Example on a machine without Swift:

```text
[PASS] required Python: Python 3.12.4
[PASS] required Python examples (offline): 37 tests in example/
[PASS] required MCP starter fixtures (offline, no MCP package): 24 tests in mcp-starter/
[SKIP] optional macOS: Linux is not macOS; the AppKit fixture is not built
[SKIP] optional Swift fixtures: swiftc not found; install Xcode command line tools to run the Swift fixtures
[SKIP] optional MCP package: mcp package not installed; optional setup in a virtual environment: python3 -m venv .venv && . .venv/bin/activate && python -m pip install -r mcp-starter/requirements.txt && python doctor.py
Required: 3 passed, 0 failed. Optional: 0 passed, 0 failed, 3 skipped (not run).
OK: all required checks passed.
```

## Options

- `python3 doctor.py --skip-swift` does not compile or run the Swift fixtures.

## If something fails

- `Python ... 3.9 or later is required`: use a newer `python3`.
- A test failure: the traceback is printed under the `FAIL` line. Run the same suite on its own, for example `python3 -m unittest discover -s example -v`, and open an issue with the output. Use synthetic data only.
- `SKIP` on MCP: not a failure. Create the virtual environment from the hint, install `mcp-starter/requirements.txt` there and run `python doctor.py` with that Python (Python 3.10 or later).
- `SKIP` on Swift: expected off macOS or without the command line tools. Run `xcode-select --install` if you want it.

## Next steps

- Optional MCP demo: [README](../README.md#optional-try-it-through-mcp), then [connect a client](connect-mcp.md).
- The doctor does not start the MCP server and does not need Accessibility permission.
