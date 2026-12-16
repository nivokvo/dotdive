# Check the latest DotDive build

Read-only recipe for the question "Check the latest DotDive build". It asks public GitHub about one fixed target and needs no token:

- repository `nivokvo/dotdive`, branch `main`, workflow `fixture-ci.yml`, event `push`.

## CLI

```sh
python3 mcp-starter/build_status.py
```

It prints one JSON object and exits 0, even when the answer is `unknown`. It makes a few HTTPS GET requests to `api.github.com` (5 s each, 15 s total, no redirects, replies capped at 512 KiB).

| Field | Meaning |
| --- | --- |
| `state` | `success`, `failure`, `in_progress`, `cancelled`, `not_run` or `unknown` |
| `head_sha` | Current `main` commit (40 hex), or `null` |
| `run_sha` | Commit the chosen run was for, or `null` |
| `run_url` | Link to that run, or `null` |
| `run_attempt` | Attempt number of the chosen run |
| `conclusion` | GitHub's conclusion string, or `null` |
| `reason` | Why the state is not a plain result, e.g. `no_run_for_head`, `run_queued`, `head_changed`, `rate_limited`, `network_error`, `timeout`, `http_NNN` |
| `schema`, `repo`, `branch`, `workflow`, `checked_at` | Context |

How to read it:

- Only `state == "success"` with `run_sha == head_sha` proves the newest commit is green. An older green run never counts: runs are matched to `head_sha` exactly, and no run for the newest commit gives `not_run`.
- `not_run`: no push run exists for this commit yet (or the workflow did not trigger).
- `in_progress`: queued, waiting or running.
- `failure`: failed, timed out, or failed to start. `cancelled` is separate.
- `unknown`: no usable data (network error, timeout, rate limit, bad reply, skipped or neutral conclusion). Not a failure and not a pass.
- Incomplete page: if GitHub reports more runs (`total_count`) than it returned, the answer is `unknown` with `incomplete_runs`, never `not_run` or `success`.
- Rerun: the newest attempt of the newest run for that commit wins.
- Rate limit: without a token GitHub allows 60 requests per hour per IP address (a check makes about three). At the limit the answer is `unknown` with `rate_limited`.
- Race: HEAD is read before and after the runs request. If it moved, the check retries once, then reports `head_changed`.

## MCP tool

`dotdive_build_status()` takes no arguments and returns the same object. Annotations: `readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`, `openWorldHint: true` (it talks to a public service).

Public network access is opt-in. Start the starter with it enabled:

```sh
DOTDIVE_ALLOW_PUBLIC_NETWORK=1 python mcp-starter/server.py
```

Without the variable the tool makes no request and returns `state: "unknown"`, `reason: "public_network_not_enabled"`. The other starter tools stay offline either way.

## Tests

```sh
python3 -m unittest discover -s mcp-starter -p 'test_*.py' -v   # fake HTTP, no network
python3 mcp-starter/smoke.py                                      # with the starter running
```
