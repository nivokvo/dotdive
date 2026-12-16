![A white dot falls toward a blue ring on a navy background.](assets/dotdive-cover.jpg)

# DotDive

**A Skydive-inspired Mac control experiment for your Dot.**

I wanted to ask my Dot to do one thing on my Mac and know whether it happened. DotDive explores the steps in between: find the right control, try once, and check what changed before saying “done.”

You can run the local examples or connect a small MCP demo today. The full Mac control and voice integration used in the experiments is not included. NVKV is not required for any example in this repository.

## Run it locally

```sh
git clone https://github.com/nivokvo/dotdive.git
cd dotdive
python3 -m unittest discover -s example -v
```

The Python example models what happens when two workers try to claim one action, or when an action might have happened but its receipt never arrives. It's in-memory and uses only the standard library.

[The advisory example](example/advisory_lane.py) shows a second pattern. An exact fixture command skips the model. An ambiguous fixture command can ask an opt-in, in-process callback to choose a clarifying question, but that callback cannot select a target or authorize an action. The example uses no provider, API key, app, or network. Run its tests with `python3 -m unittest discover -s example -p test_advisory_lane.py` (Python 3.9 or later). It is not connected to the public MCP starter or to a Dot call. Callbacks in this example are trusted fixtures, not a sandbox for third-party code. The deadline is cooperative: it is not a network watchdog. Design inspiration: [Freefall's decision layer](https://github.com/walidboulanouar/freefall#how-it-works) ([MIT](https://github.com/walidboulanouar/freefall/blob/main/LICENSE)); this implementation is independently written.

Run an exact synthetic draft through one local invocation and then three separately. Use `python3 example/batch_draft.py` and see [how to reproduce the comparison](docs/local-batch-benchmark.md). It neither opens apps nor measures calls.

On macOS, with Swift command-line tools and Python 3 installed:

```sh
(cd standalone-swift && sh ./check.sh)
```

The [Swift examples](standalone-swift/README.md) include a JSON command-line fixture and a small AppKit check against its own controls. Neither needs Accessibility access.

## Optional: try it through MCP

Start at the repository root with Python 3.10 or later:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r mcp-starter/requirements.txt
python mcp-starter/server.py
```

The starter listens at `http://127.0.0.1:48665/mcp`. Its read-only tools check the connection, generate a throwaway number, or read the displayed states of the synthetic fixtures `a` and `b` in one call. The batch accepts only exact, distinct fixture aliases; it does not search for a similar target. These tools do not open apps, read personal files, or run shell commands.

[Test the starter with a local MCP client](docs/connect-mcp.md).

## What happened on a real Mac

These experiments used a private integration that does not ship with this repository.

| Task | Earlier call | Follow-up call |
| --- | ---: | ---: |
| Read a fresh test code | ~10 s to heard code | ~9 s to heard code |
| Increment a test counter from 0 to 1 | 13.65 s to heard result | ~7 s to heard result |
| Open a video and switch to fullscreen | — | ~41 s to visible fullscreen |
| Attempt to start a browser game | — | ~18 s to a visible Play click; ~28 s to heard status. The site required verification and game start was not confirmed. |

These are participant stopwatch readings from individual runs, with different endpoints. They're useful for deciding what to measure next. They don't establish a general speedup or a two-second voice response.

## Contributing

Issues and focused pull requests are welcome. Start in `example/` for the action protocol, or `standalone-swift/` for the Mac fixtures. Good places to start: fixture adapters, tests that catch repeated actions after a timeout, or clearer ways to tell a click from a verified outcome. Use synthetic data in examples and bug reports.

DotDive is an independent project. Skydive inspired the interaction; it is not part of this repository. DotDive does not currently stream a Mac screen into a Dot call.
