# Verified Action Bridge

**A runnable, standalone Python example of a guarded action handoff. No NVKV installation, Mac, account, or network access required.**

I built this prototype to find out how far a phone conversation can drive my Mac. The hard part was not clicking a button. It was knowing that the right button was clicked and that the requested change actually happened.

```mermaid
flowchart LR
    A[Voice request] --> B[Resolve the intended target]
    B --> C[Run a scoped read or action on the Mac]
    C --> D[Verify the outcome on the same target]
    D --> E[Report confirmed, blocked, or unknown]
```

The prototype distinguishes an action attempt, an observed effect, and a result the person actually heard. It does not automatically retry an action when the outcome is uncertain. We tested a bounded same-step response path separately in the development environment; that is not a guarantee about the live voice channel.

## Live observations

| Task | Earlier call | Follow-up call |
| --- | ---: | ---: |
| Read a fresh test code | ~10 s to heard code | ~9 s to heard code |
| Increment a test counter from 0 to 1 | 13.65 s to heard result | ~7 s to heard result |
| Open a video and switch to fullscreen | — | ~41 s to visible fullscreen |
| Play a browser game | — | ~18 s to visible Play click; ~28 s to heard status. The site required verification; game start was not confirmed. |

These are participant stopwatch readings from individual runs, not a controlled benchmark. The earlier and follow-up attempts were in separate calls. The table deliberately distinguishes visible effects from heard results. The difference between the Play click and the spoken status does not isolate page verification, assistant processing, or audio delivery.

## What the prototype showed

- A phone voice request reached the Mac and returned an independently checked result in the same conversation.
- A successful click is not the same as a successful task: when a browser requested verification, the result was reported as blocked rather than complete.
- Preparing a fixed result in the same execution step avoided an extra handoff in controlled fixture tests. No equivalent voice latency gain is claimed.

I set the requirements, drove the live tests and timed the outcomes. AI assistants helped develop prototypes, review the workflow, and write fixture tests. The live demonstrations were not independently replicated benchmarks.

## Run the standalone example

Requires Python 3.9 or later and uses only the standard library.

```sh
python3 -m unittest discover -s example -v
```

The example is an in-memory claim broker: within one broker process, one worker can claim each submitted job, and an expired or uncertain claim is not reissued. A worker's answer is not independent proof of an external effect. This sample provides no restart durability, desktop driver, voice integration, or external connector.

Issues and focused pull requests are welcome: especially deterministic race tests and adapters that can be demonstrated entirely with synthetic data. Please don't submit credentials, logs, or screenshots from a real environment. The full working setup remains private; a software license has not yet been selected for this repository.

An optional [standalone Swift fixture](standalone-swift/README.md) can be built locally without NVKV. It exercises only its own controls.

## What remains experimental

Unfamiliar apps and pages still take longer than prepared tasks. Continuous Mac video in the same phone call and a two-second verified spoken result have not been established. This is a case study, not a production release or a claim of parity with another product. Working configuration, credentials, personal content and private logs are not included.
