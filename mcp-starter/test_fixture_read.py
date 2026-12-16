import unittest

from fixture_read import read_fixture_batch


class BatchFixtures(unittest.TestCase):
    def test_exact_pair_in_request_order(self):
        self.assertEqual(read_fixture_batch(["b", "a"]), {
            "status": "verified_fixture_read",
            "scope": "synthetic fixture",
            "results": [
                {"target": "b", "displayed_status": "waiting"},
                {"target": "a", "displayed_status": "ready"},
            ],
        })

    def test_only_requested_alias(self):
        self.assertEqual(read_fixture_batch(["a"])["results"], [
            {"target": "a", "displayed_status": "ready"},
        ])

    def test_unknown_stale_duplicate_or_mixed_inputs_are_not_echoed(self):
        denied = {"status": "unconfirmed", "scope": "synthetic fixture", "results": []}
        for targets in ([], ["a", "a"], ["a", "b", "a"], ["A"], ["a\n"], ["a", "secret"],
                        ["не читать"], [1], [True], [["a"]], ("a",), {"target": "a"}, "a", None):
            with self.subTest(targets=targets):
                self.assertEqual(read_fixture_batch(targets), denied)

    def test_mutable_reply_cannot_corrupt_later_fixtures(self):
        result = read_fixture_batch(["a"])
        result["results"][0]["displayed_status"] = "tainted"
        self.assertEqual(read_fixture_batch(["a"])["results"][0]["displayed_status"], "ready")
        failed = read_fixture_batch([])
        failed["status"] = "tainted"
        self.assertEqual(read_fixture_batch([])["status"], "unconfirmed")


class SmokeTransport(unittest.TestCase):
    def exercise(self, mode):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from unittest.mock import patch
        from urllib.error import HTTPError

        import smoke

        calls = []

        class Fake(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                calls.append(self.path)
                if self.path == "/mcp" and mode == "redirect":
                    self.send_response(307)
                    self.send_header("Location", "/different")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"x" * (smoke.MAX_REPLY_BYTES + 1))

        with ThreadingHTTPServer(("127.0.0.1", 0), Fake) as httpd:
            thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
            thread.start()
            try:
                with patch.object(smoke, "URL", f"http://127.0.0.1:{httpd.server_port}/mcp"):
                    if mode == "redirect":
                        with self.assertRaises(HTTPError) as error:
                            smoke.rpc("tools/list", {}, 1)
                        try:
                            self.assertEqual(error.exception.code, 307)
                        finally:
                            error.exception.close()
                    else:
                        with self.assertRaisesRegex(RuntimeError, "exceeded"):
                            smoke.rpc("tools/list", {}, 1)
            finally:
                httpd.shutdown()
                thread.join(1)
        self.assertEqual(calls, ["/mcp"])

    def test_smoke_does_not_follow_redirect(self):
        self.exercise("redirect")

    def test_smoke_bounds_response(self):
        self.exercise("oversize")

    def test_fixture_batch_is_in_memory_only(self):
        from unittest.mock import patch

        with patch("socket.socket", side_effect=AssertionError("network")), \
             patch("subprocess.Popen", side_effect=AssertionError("subprocess")), \
             patch("builtins.open", side_effect=AssertionError("disk")), \
             patch("os.getenv", side_effect=AssertionError("environment")):
            self.assertEqual(read_fixture_batch(["b"])["status"], "verified_fixture_read")
            self.assertEqual(read_fixture_batch(["outside"])["status"], "unconfirmed")
