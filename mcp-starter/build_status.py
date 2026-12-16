"""Read-only check of the latest DotDive CI run on public GitHub.

Usage: python3 mcp-starter/build_status.py   (no arguments, no tokens)

Prints one JSON object and exits 0, even when the answer is "unknown".
Only a "success" whose run_sha equals head_sha is proof of a green build.
"""
import http.client
import json
import os
import re
import ssl
import time
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

API = "https://api.github.com"
REPO = "nivokvo/dotdive"
BRANCH = "main"
WORKFLOW = "fixture-ci.yml"
EVENT = "push"
TIMEOUT = 5          # seconds per HTTP request
DEADLINE = 15        # seconds for the whole check
MAX_BYTES = 512 * 1024
SHA = re.compile(r"[0-9a-f]{40}")
RUN_URL = re.compile(r"https://github\.com/" + REPO + r"/actions/runs/[0-9]+")
PENDING = {"queued", "in_progress", "waiting", "pending", "requested"}
FAILED = {"failure", "timed_out", "startup_failure", "action_required", "stale"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def tls_context():
    context = ssl.create_default_context()
    # python.org builds on macOS may ship no CA bundle; use the system one, keep verification on.
    if not context.cert_store_stats()["x509_ca"] and os.path.exists("/etc/ssl/cert.pem"):
        context.load_verify_locations("/etc/ssl/cert.pem")
    return context


OPENER = build_opener(NoRedirect(), HTTPSHandler(context=tls_context()))


class Unknown(Exception):
    pass


def get(path, query=None, deadline=None):
    left = (deadline or time.monotonic() + DEADLINE) - time.monotonic()
    if left <= 0:
        raise Unknown("timeout")
    url = API + path + ("?" + urlencode(query) if query else "")
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "dotdive-build-status",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with OPENER.open(request, timeout=min(TIMEOUT, left)) as reply:
            body = reply.read(MAX_BYTES + 1)
    except HTTPError as error:
        if error.code in (403, 429) and error.headers.get("X-RateLimit-Remaining") == "0" or error.code == 429:
            raise Unknown("rate_limited")
        raise Unknown(f"http_{error.code}")
    except (OSError, ValueError, http.client.HTTPException):
        raise Unknown("network_error")
    if len(body) > MAX_BYTES:
        raise Unknown("reply_too_large")
    try:
        data = json.loads(body)
    except ValueError:
        raise Unknown("bad_json")
    if not isinstance(data, dict):
        raise Unknown("bad_json")
    return data


def head_sha(deadline):
    sha = get(f"/repos/{REPO}/commits/{BRANCH}", deadline=deadline).get("sha")
    if not isinstance(sha, str) or not SHA.fullmatch(sha):
        raise Unknown("bad_head")
    return sha


def pick_run(runs, head):
    """Newest push run of the workflow for exactly this commit, else None."""
    mine = [r for r in runs if isinstance(r, dict) and r.get("head_sha") == head
            and r.get("event") == EVENT and r.get("head_branch") == BRANCH]
    if not mine:
        return None
    if not all(is_int(r.get("run_number")) and is_int(r.get("run_attempt")) for r in mine):
        raise Unknown("bad_run")
    return max(mine, key=lambda r: (r["run_number"], r["run_attempt"]))


def is_int(value):
    return type(value) is int


def classify(run):
    status, conclusion = run.get("status"), run.get("conclusion")
    if type(status) is not str or not (conclusion is None or type(conclusion) is str):
        return "unknown", "bad_run"
    if status in PENDING:
        return "in_progress", "run_" + status
    if status != "completed":
        return "unknown", "unrecognized_status"
    if conclusion == "success":
        return "success", None
    if conclusion == "cancelled":
        return "cancelled", None
    if conclusion in FAILED:
        return "failure", None
    return "unknown", "unrecognized_conclusion"  # skipped, neutral, null


def check():
    deadline = time.monotonic() + DEADLINE
    out = {"schema": "dotdive.build_status/1", "repo": REPO, "branch": BRANCH, "workflow": WORKFLOW,
           "state": "unknown", "head_sha": None, "run_sha": None, "run_url": None,
           "run_attempt": None, "conclusion": None, "reason": None,
           "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        for _ in range(2):  # a push may land between the two reads: retry once
            head = head_sha(deadline)
            out["head_sha"] = head
            reply = get(f"/repos/{REPO}/actions/workflows/{WORKFLOW}/runs", {
                "branch": BRANCH, "event": EVENT, "head_sha": head, "per_page": 20}, deadline)
            runs = reply.get("workflow_runs")
            if not isinstance(runs, list):
                raise Unknown("bad_runs")
            total = reply.get("total_count")
            if total is not None and (not is_int(total) or total > len(runs)):  # a partial page proves nothing
                raise Unknown("incomplete_runs")
            if head_sha(deadline) == head:
                break
        else:
            raise Unknown("head_changed")
        run = pick_run(runs, head)
        if run is None:
            out.update(state="not_run", reason="no_run_for_head")
            return out
        url, attempt = run.get("html_url"), run.get("run_attempt")
        if type(url) is not str or not RUN_URL.fullmatch(url) or not is_int(attempt):
            raise Unknown("bad_run")
        state, reason = classify(run)
        conclusion = run.get("conclusion")
        out.update(state=state, reason=reason, run_sha=run["head_sha"], run_url=url, run_attempt=attempt,
                   conclusion=conclusion if isinstance(conclusion, str) else None)
    except Unknown as error:
        out.update(state="unknown", reason=str(error))
    except Exception:  # never let a surprise break the one-JSON contract
        out.update(state="unknown", reason="internal_error")
    return out


def check_disabled():
    return {"schema": "dotdive.build_status/1", "repo": REPO, "branch": BRANCH, "workflow": WORKFLOW,
            "state": "unknown", "head_sha": None, "run_sha": None, "run_url": None,
            "run_attempt": None, "conclusion": None, "reason": "disabled", "checked_at": None}


def main():
    print(json.dumps(check(), sort_keys=True))


if __name__ == "__main__":
    main()
