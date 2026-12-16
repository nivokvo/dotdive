"""One local invocation versus three for an owned, synthetic draft."""
import argparse
import json
import os
from pathlib import Path
import secrets
import statistics
import subprocess
import sys
import tempfile
import time

SCRIPT = Path(__file__).resolve()
EMPTY = {"target": "draft", "revision": 1, "text": "", "writes": 0}
DECOY = {"target": "other", "revision": 1, "text": "unchanged", "writes": 0}
CASES = ("ok", "stale-source", "wrong-target", "ack-only")


def read(name):
    return json.loads(Path(name).read_text(encoding="utf-8"))


def put(name, value):
    tmp = Path(name + ".new")
    tmp.write_text(json.dumps(value), encoding="utf-8")
    tmp.replace(name)


def prepare():
    source = {"revision": 1, "code": f"{secrets.randbelow(1000):03d}"}
    for path, state in (("source.json", source), ("snapshot.json", source),
                        ("draft.json", EMPTY), ("decoy.json", DECOY)):
        put(path, state)


def expected(source):
    return {**EMPTY, "text": "Fixture note: " + source["code"], "writes": 1}


def write_once(case):
    source = read("snapshot.json")
    if case == "stale-source":
        put("source.json", {**source, "revision": 2})
    if case == "wrong-target":
        put("draft.json", {**EMPTY, "target": "other"})
    if case == "ack-only":
        return
    if read("source.json") == source and read("draft.json") == EMPTY:
        put("draft.json", expected(source))


def verify():
    target = read("draft.json")
    decoy_ok = read("decoy.json") == DECOY
    source = read("snapshot.json")
    verified = decoy_ok and read("source.json") == source and target == expected(source)
    return {"verified": verified, "writes": target["writes"], "decoy_unchanged": decoy_ok}


def worker(stage, case):
    if stage in ("batch", "prepare"):
        prepare()
    if stage in ("batch", "write"):
        write_once(case)
    if stage in ("batch", "verify"):
        print(json.dumps(verify()))


def trial(route, case):
    stages = ("batch",) if route == "batch" else ("prepare", "write", "verify")
    with tempfile.TemporaryDirectory(prefix="dotdive-fixture-") as directory:
        token = secrets.token_hex(16)
        (Path(directory) / ".dotdive-owned").write_text(token, encoding="ascii")
        start = time.monotonic_ns()
        for stage in stages:
            result = subprocess.run(
                [sys.executable, "-I", "-O", str(SCRIPT), "--worker", stage, case],
                cwd=directory, env={"DOTDIVE_FIXTURE_TOKEN": token},
                check=True, capture_output=True, text=True, timeout=5,
            )
        elapsed = (time.monotonic_ns() - start) / 1e6
        return json.loads(result.stdout), elapsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=6)
    parser.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        token = os.environ.get("DOTDIVE_FIXTURE_TOKEN")
        marker = Path(".dotdive-owned")
        if not token or not marker.is_file() or marker.read_text(encoding="ascii") != token:
            parser.error("worker requires a benchmark-created temporary directory")
        stage, case = args.worker
        if stage not in ("batch", "prepare", "write", "verify") or case not in CASES:
            parser.error("unknown synthetic fixture stage")
        worker(stage, case)
        return
    if not 1 <= args.pairs <= 20:
        parser.error("--pairs must be between 1 and 20")
    pairs = []
    for i in range(args.pairs):
        pair = {}
        for route in (("batch", "split") if i % 2 == 0 else ("split", "batch")):
            receipt, elapsed = trial(route, "ok")
            if receipt != {"verified": True, "writes": 1, "decoy_unchanged": True}:
                raise RuntimeError("unverified fixture result")
            pair[route] = elapsed
        pairs.append(pair)
    for case in CASES[1:]:
        receipt, _ = trial("batch", case)
        if receipt != {"verified": False, "writes": 0, "decoy_unchanged": True}:
            raise RuntimeError("the fixture did not fail closed")
    print(json.dumps({
        "scope": "owned local draft only", "pairs": len(pairs),
        "verified_runs": 2 * len(pairs), "verified_refusals": len(CASES) - 1,
        "batch_median_ms": statistics.median(p["batch"] for p in pairs),
        "split_median_ms": statistics.median(p["split"] for p in pairs),
        "paired_gain_median_ms": statistics.median(p["split"] - p["batch"] for p in pairs),
    }))


if __name__ == "__main__":
    main()
