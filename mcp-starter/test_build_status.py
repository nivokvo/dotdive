import http.client
import io
import json
import unittest
from unittest import mock
from urllib.error import HTTPError, URLError

import build_status as bs

H1 = "a" * 40
H2 = "b" * 40


def run(head=H1, status="completed", conclusion="success", number=1, attempt=1, event="push", branch="main"):
    return {"id": number, "run_number": number, "run_attempt": attempt, "head_sha": head, "status": status,
            "conclusion": conclusion, "event": event, "head_branch": branch,
            "html_url": f"https://github.com/nivokvo/dotdive/actions/runs/{number}"}


class Reply:
    def __init__(self, data):
        self.body = data if isinstance(data, bytes) else json.dumps(data).encode()

    def read(self, limit=-1):
        return self.body[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeOpener:
    """Serves queued heads and runs; records each URL. An Exception in a queue is raised."""

    def __init__(self, heads, runs):
        self.heads, self.runs, self.urls = list(heads), list(runs), []

    def open(self, request, timeout):
        self.urls.append(request.full_url)
        queue = self.heads if "/commits/" in request.full_url else self.runs
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        if isinstance(item, bytes):
            return Reply(item)
        return Reply({"sha": item} if "/commits/" in request.full_url else {"workflow_runs": item})


def check(heads, runs):
    opener = FakeOpener(heads, runs)
    with mock.patch.object(bs, "OPENER", opener):
        return bs.check(), opener


class BuildStatusTest(unittest.TestCase):
    def test_success_for_head(self):
        out, opener = check([H1], [[run()]])
        self.assertEqual((out["state"], out["head_sha"], out["run_sha"]), ("success", H1, H1))
        self.assertEqual(out["run_url"], "https://github.com/nivokvo/dotdive/actions/runs/1")
        self.assertTrue(all(u.startswith("https://api.github.com/repos/nivokvo/dotdive/") for u in opener.urls))
        self.assertIn("head_sha=" + H1, opener.urls[1])

    def test_old_green_run_is_not_proof(self):
        out, _ = check([H2], [[run(head=H1)]])
        self.assertEqual((out["state"], out["reason"], out["run_sha"], out["run_url"]),
                         ("not_run", "no_run_for_head", None, None))

    def test_wrong_event_or_branch_ignored(self):
        out, _ = check([H1], [[run(event="workflow_dispatch"), run(branch="other", number=2)]])
        self.assertEqual(out["state"], "not_run")

    def test_states(self):
        for status, conclusion, state in (
            ("queued", None, "in_progress"), ("in_progress", None, "in_progress"), ("waiting", None, "in_progress"),
            ("completed", "cancelled", "cancelled"), ("completed", "failure", "failure"),
            ("completed", "timed_out", "failure"), ("completed", "startup_failure", "failure"),
            ("completed", "skipped", "unknown"), ("completed", "neutral", "unknown"),
            ("completed", None, "unknown"), ("weird", None, "unknown"),
        ):
            with self.subTest(status=status, conclusion=conclusion):
                out, _ = check([H1], [[run(status=status, conclusion=conclusion)]])
                self.assertEqual(out["state"], state)
                self.assertNotEqual(out["state"], "success")

    def test_rerun_uses_newest_attempt(self):
        out, _ = check([H1], [[run(number=3, attempt=1, conclusion="failure"), run(number=3, attempt=2, status="in_progress", conclusion=None)]])
        self.assertEqual((out["state"], out["run_attempt"]), ("in_progress", 2))
        out, _ = check([H1], [[run(number=3, attempt=2, conclusion="success"), run(number=2, attempt=5, conclusion="failure")]])
        self.assertEqual((out["state"], out["run_attempt"]), ("success", 2))

    def test_empty_source_is_not_run_never_success(self):
        for body in (b'{"workflow_runs": []}', b'{"total_count": 0, "workflow_runs": []}'):
            with self.subTest(body=body):
                out, _ = check([H1], [body])
                self.assertEqual((out["state"], out["reason"], out["run_sha"], out["run_url"]),
                                 ("not_run", "no_run_for_head", None, None))
        out, _ = check([H1], [[]])
        self.assertEqual(out["state"], "not_run")

    def test_active_rerun_replaces_an_earlier_success(self):
        for status in ("queued", "in_progress", "waiting"):
            with self.subTest(status=status):
                out, _ = check([H1], [[run(number=3, attempt=1, conclusion="success"),
                                       run(number=3, attempt=2, status=status, conclusion=None)]])
                self.assertEqual((out["state"], out["run_attempt"]), ("in_progress", 2))
                self.assertNotEqual(out["conclusion"], "success")

    def test_new_head_hides_the_old_success_and_cancelled_is_not_success(self):
        out, _ = check([H2], [[run(head=H1, conclusion="success")]])
        self.assertEqual((out["state"], out["head_sha"], out["run_sha"]), ("not_run", H2, None))
        out, _ = check([H1], [[run(number=1, conclusion="success"), run(number=2, status="completed", conclusion="cancelled")]])
        self.assertEqual((out["state"], out["run_attempt"]), ("cancelled", 1))  # the newer run is the answer

    def test_incomplete_page_is_unknown_never_success_or_not_run(self):
        full = json.dumps({"total_count": 3, "workflow_runs": [run(number=1)]}).encode()
        empty = json.dumps({"total_count": 2, "workflow_runs": []}).encode()
        for body in (full, empty, b'{"total_count": "1", "workflow_runs": []}'):
            with self.subTest(body=body):
                out, _ = check([H1], [body])
                self.assertEqual((out["state"], out["reason"]), ("unknown", "incomplete_runs"))
        ok = json.dumps({"total_count": 1, "workflow_runs": [run()]}).encode()
        self.assertEqual(check([H1], [ok])[0]["state"], "success")

    def test_head_change_retries_once(self):
        out, _ = check([H1, H2, H2, H2], [[run(head=H1)], [run(head=H2, number=2)]])
        self.assertEqual((out["state"], out["head_sha"], out["run_sha"]), ("success", H2, H2))

    def test_head_keeps_changing(self):
        out, _ = check([H1, H2, H1, H2], [[run(head=H1)]])
        self.assertEqual((out["state"], out["reason"]), ("unknown", "head_changed"))

    def test_errors_are_unknown(self):
        cases = (
            (URLError("down"), "network_error"), (TimeoutError(), "network_error"),
            (HTTPError("u", 500, "x", {}, io.BytesIO()), "http_500"),
            (HTTPError("u", 404, "x", {}, io.BytesIO()), "http_404"),
            (HTTPError("u", 403, "x", {"X-RateLimit-Remaining": "0"}, io.BytesIO()), "rate_limited"),
            (HTTPError("u", 429, "x", {}, io.BytesIO()), "rate_limited"),
            (b"not json", "bad_json"), (b"[]", "bad_json"), (b"x" * (bs.MAX_BYTES + 1), "reply_too_large"),
        )
        for failure, reason in cases:
            with self.subTest(reason=reason):
                out, _ = check([failure], [[run()]])
                self.assertEqual((out["state"], out["reason"], out["head_sha"]), ("unknown", reason, None))
        out, _ = check([H1], [URLError("down")])
        self.assertEqual((out["state"], out["head_sha"], out["reason"]), ("unknown", H1, "network_error"))

    def test_bad_data_is_unknown(self):
        out, _ = check(["not-a-sha"], [[run()]])
        self.assertEqual(out["reason"], "bad_head")
        bad = dict(run(), html_url="https://evil.example/actions/runs/1")
        out, _ = check([H1], [[bad]])
        self.assertEqual((out["state"], out["reason"]), ("unknown", "bad_run"))
        out, _ = check([H1], [b'{"workflow_runs": 5}'])
        self.assertEqual(out["reason"], "bad_runs")

    def test_malformed_run_fields_are_unknown(self):
        for field, bad in (("status", []), ("status", {}), ("status", 5), ("conclusion", []), ("conclusion", {"a": 1}),
                           ("conclusion", 1), ("run_number", "7"), ("run_number", None), ("run_number", True),
                           ("run_attempt", [1]), ("run_attempt", "1"), ("run_attempt", None)):
            with self.subTest(field=field, bad=bad):
                out, _ = check([H1], [[dict(run(), **{field: bad})]])
                self.assertEqual(out["state"], "unknown")
                self.assertIn("reason", out)
                json.dumps(out)

    def test_malformed_sibling_run_is_unknown(self):
        out, _ = check([H1], [[run(number=2), dict(run(number=3), run_number=[])]])
        self.assertEqual((out["state"], out["reason"]), ("unknown", "bad_run"))

    def test_truncated_http_is_unknown(self):
        for failure in (http.client.IncompleteRead(b"x"), http.client.RemoteDisconnected("cut"), ConnectionResetError()):
            with self.subTest(failure=type(failure).__name__):
                out, _ = check([failure], [[run()]])
                self.assertEqual((out["state"], out["reason"]), ("unknown", "network_error"))

    def test_unexpected_exception_still_yields_json(self):
        with mock.patch.object(bs, "classify", side_effect=RuntimeError("boom")):
            out, _ = check([H1], [[run()]])
        self.assertEqual((out["state"], out["reason"]), ("unknown", "internal_error"))

    def test_deadline(self):
        with mock.patch.object(bs, "DEADLINE", -1):
            out, opener = check([H1], [[run()]])
        self.assertEqual((out["state"], out["reason"], opener.urls), ("unknown", "timeout", []))

    def test_redirect_is_not_followed(self):
        self.assertIsNone(bs.NoRedirect().redirect_request(None, None, 302, "", {}, "http://x"))

    def test_cli_prints_one_json_object(self):
        with mock.patch.object(bs, "check", return_value={"state": "success"}), mock.patch("builtins.print") as out:
            bs.main()
        self.assertEqual(json.loads(out.call_args[0][0]), {"state": "success"})

    def test_disabled_shape_has_same_keys(self):
        out, _ = check([H1], [[run()]])
        self.assertEqual(set(bs.check_disabled()), set(out))


if __name__ == "__main__":
    unittest.main()
