![A white dot falls toward a blue ring on a navy background.](assets/dotdive-cover.jpg)

# DotDive

**A Skydive-inspired Mac control experiment for your Dot.**

I wanted to ask my Dot to do one thing on my Mac and know whether it happened. DotDive explores the steps in between: find the right control, try once, and check what changed before saying “done.”

This repository holds the parts that can be tested without private data: Python and Swift fixtures, a small MCP server, a read-only “latest build” check, and one verified Mac recipe. The full Mac control and voice integration used in the experiments is not included. NVKV is not required for anything here.

DotDive is independent. [Skydive](https://openai.com/index/meet-skydive/) inspired the interaction and is not part of this repository. DotDive does not stream a Mac screen into a Dot call, and it is not a replacement for Skydive.

## Run it locally

```sh
git clone https://github.com/nivokvo/dotdive.git
cd dotdive
python3 doctor.py
```

The doctor checks your setup and runs the offline Python checks (the examples and the MCP starter's fixture tests). It installs nothing, uses no network and needs Python 3.9 or later. Swift and the MCP package are optional: when one is missing or does not work, the doctor prints `SKIP` with a hint, and a `SKIP` is not a pass. See the [quickstart](docs/quickstart.md) for how to read the output.

## What is here

| Part | Try it | Needs |
| --- | --- | --- |
| Action protocol example: two workers claim one action; a lost receipt means “unknown”, not “repeat” | `python3 -m unittest discover -s example -v` | Python 3.9+ |
| [Advisory lane](example/advisory_lane.py): an exact command skips the model; an ambiguous one can only ask a clarifying question | `python3 -m unittest discover -s example -p test_advisory_lane.py` | Python 3.9+ |
| [Local batch draft](docs/local-batch-benchmark.md): one invocation against three, on synthetic files | `python3 example/batch_draft.py --pairs 6` | Python 3.9+ |
| [Swift fixtures](standalone-swift/README.md): a bounded JSON command and a small AppKit check on its own controls | `(cd standalone-swift && sh ./check.sh)` | macOS, `swiftc` |
| [MCP starter](docs/connect-mcp.md): loopback server with four read-only tools | see [Optional: try it through MCP](#optional-try-it-through-mcp) | Python 3.10+, `mcp==1.30.0` |
| [Latest build check](docs/build-status.md): is the newest commit of this repository green? | `python3 mcp-starter/build_status.py` | Python 3.9+, public internet |
| [Verified TextEdit recipe](mac-recipe/README.md): open a sample file, then check through Accessibility that it is there | `sh mac-recipe/check.sh` (offline tests), `sh mac-recipe/live-check.sh` (opens TextEdit) | macOS 26, `swiftc`, Accessibility for the live run |

The advisory example is not connected to the MCP starter or to a Dot call. Its callbacks are trusted fixtures, not a sandbox, and its deadline is cooperative. Design inspiration: [Freefall's decision layer](https://github.com/walidboulanouar/freefall#how-it-works) ([MIT](https://github.com/walidboulanouar/freefall/blob/main/LICENSE)); this implementation is independently written.

## Optional: try it through MCP

Start at the repository root with Python 3.10 or later:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r mcp-starter/requirements.txt
python mcp-starter/server.py
```

The starter listens at `http://127.0.0.1:48665/mcp`. Three tools are offline and synthetic: a connection check, a throwaway number, and the displayed states of fixtures `a` and `b`. The fourth, `dotdive_build_status`, reads public GitHub and stays off unless you start the server with `DOTDIVE_ALLOW_PUBLIC_NETWORK=1`; without it the tool makes no request and answers `unknown`. No tool opens apps, reads personal files, or runs shell commands.

With the server running, `python3 mcp-starter/smoke.py` in another terminal checks the tools and their annotations. [Test the starter with a local MCP client](docs/connect-mcp.md).

On a system Python the optional MCP package can be installed but broken (for example, a missing `cryptography`). In that case `doctor.py` reports `SKIP` for MCP and points to the venv steps above; it does not report a pass.

## Check the latest build

```sh
python3 mcp-starter/build_status.py
```

It prints one JSON object. Green means `state` is `success` **and** `run_sha` equals `head_sha`. A green run for an older commit, no run yet, a cancelled run, a rerun in progress, an empty reply or any error never reads as success. See [the reference](docs/build-status.md).

## Permissions, stopping, storage and limits

| Component | Permissions | Stop | What it keeps | Cost and limits |
| --- | --- | --- | --- | --- |
| Python examples, doctor | None | Ctrl+C | Nothing on disk: the examples are in-memory, the batch draft uses temporary synthetic files | None. Doctor timeouts: 5 min per Python suite, 10 min for Swift |
| Swift fixtures | None (no Accessibility, no network); the AppKit check opens a window of its own | Ctrl+C, or close its window | Build output in a temporary folder, removed on exit | None |
| MCP starter | None. Listens on `127.0.0.1:48665` only; **no authentication**, so other local processes can reach it. Do not tunnel it | Ctrl+C | Nothing (stateless) | Requests over 32 KiB are rejected. No fees |
| Latest build check (CLI and `dotdive_build_status`) | Outbound HTTPS to `api.github.com`, no token, no redirects | Ctrl+C, or just wait: at most 15 s | Nothing | About three anonymous GitHub calls per check against GitHub's anonymous hourly limit (then the answer is `unknown`, `rate_limited`); replies over 512 KiB are refused. No fees |
| Verified TextEdit recipe | Accessibility for the terminal that runs it (never requested by the recipe); starts TextEdit without activating it | Ctrl+C; it sends no keys or clicks and never closes anything | Two small files in `$TMPDIR/dotdive-mac-recipe/`, left to the OS | One open per id; no network, no fees |

## What happened on a real Mac

These experiments used a private integration that does not ship with this repository.

| Task | Earlier call | Follow-up call |
| --- | ---: | ---: |
| Read a fresh test code | ~10 s to heard code | ~9 s to heard code |
| Increment a test counter from 0 to 1 | 13.65 s to heard result | ~7 s to heard result |
| Open a video and switch to fullscreen | — | ~41 s to visible fullscreen |
| Attempt to start a browser game | — | ~18 s to a visible Play click; ~28 s to heard status. The site required verification and game start was not confirmed. |

These are participant stopwatch readings from individual runs, with different endpoints. They're useful for deciding what to measure next. They don't establish a general speedup or a two-second voice response.

## Limits you should know about

- The numbers above come from a private engine that is not published. Nothing in this repository reproduces them, and the examples here measure fixtures, not real apps or phone calls.
- The Mac recipe was tested on macOS 26 with Swift 6.3, TextEdit only. It needs Accessibility permission to say `verified`; without it the answer is `unverified`. A locked screen, another Space, an iCloud or rich-text TextEdit setup, and other macOS versions are untested.
- Without a token GitHub allows 60 requests per hour per IP address. At the limit the build check answers `unknown` with `rate_limited`; it does not guess or work around the limit.
- The latest-build check watches one fixed workflow of this repository. It has only been tested against a fake HTTP server plus live runs on a success; failing and cancelled runs on GitHub were not seen live.
- The MCP starter is a loopback fixture. It is not a remote deployment guide, and a working text test does not show the tool is available during a Dot call.
- CI runs the Python checks on Ubuntu (Python 3.10 and 3.14). The Swift and macOS parts are not covered by CI.

## Contributing

Issues and focused pull requests are welcome. Start in `example/` for the action protocol, `standalone-swift/` for the Mac fixtures, or `mac-recipe/` for the verified recipe. Good places to start: fixture adapters, tests that catch repeated actions after a timeout, or clearer ways to tell a click from a verified outcome. Use synthetic data in examples and bug reports.
