"""Offline tests for claim_once.py. Threads only; run with: python3 -m unittest -v"""
import threading
import time
import unittest
from unittest.mock import patch

from claim_once import Broker


class Background:
    def __init__(self, broker, payload, timeout_s):
        self.out = None
        self.thread = threading.Thread(target=self._run, args=(broker, payload, timeout_s), daemon=True)
        self.thread.start()

    def _run(self, broker, payload, timeout_s):
        self.out = broker.submit(payload, timeout_s)

    def join(self):
        self.thread.join(5)
        return self.out


class ClaimOnce(unittest.TestCase):
    def setUp(self):
        self.b = Broker()

    def test_result_before_deadline(self):
        job = Background(self.b, {"task": "read"}, 2.0)
        w = self.b.next(1.0)
        self.assertTrue(self.b.answer(w["id"], w["claim"], "ok"))
        self.assertEqual(job.join(), {"state": "result", "answer": "ok"})

    def test_second_worker_never_gets_the_same_job(self):
        job = Background(self.b, {"task": "read"}, 1.0)
        first = self.b.next(1.0)
        self.assertIsNone(self.b.next(0.2))
        self.b.answer(first["id"], first["claim"], "ok")
        self.assertEqual(job.join()["state"], "result")

    def test_nobody_claims_means_expired(self):
        self.assertEqual(self.b.submit({"task": "read"}, 0.1), {"state": "expired"})
        self.assertIsNone(self.b.next(0.05))

    def test_claimed_without_answer_is_unknown_and_not_retried(self):
        job = Background(self.b, {"task": "press"}, 0.2)
        w = self.b.next(1.0)
        self.assertEqual(job.join(), {"state": "unknown"})
        self.assertFalse(self.b.answer(w["id"], w["claim"], "late"))
        self.assertIsNone(self.b.next(0.05))

    def test_wrong_claim_and_repeated_answer(self):
        job = Background(self.b, {"task": "read"}, 2.0)
        w = self.b.next(1.0)
        self.assertFalse(self.b.answer(w["id"], "0" * 32, "forged"))
        self.assertTrue(self.b.answer(w["id"], w["claim"], "first"))
        self.assertFalse(self.b.answer(w["id"], w["claim"], "second"))
        self.assertEqual(job.join()["answer"], "first")

    def test_other_job_not_blocked_by_a_held_one(self):
        a = Background(self.b, {"task": "slow"}, 2.0)
        wa = self.b.next(1.0)
        b = Background(self.b, {"task": "stop"}, 1.0)
        wb = self.b.next(1.0)
        t0 = time.monotonic()
        self.b.answer(wb["id"], wb["claim"], "stopped")
        self.assertEqual(b.join()["state"], "result")
        self.assertLess(time.monotonic() - t0, 0.5)
        self.b.answer(wa["id"], wa["claim"], "done")
        self.assertEqual(a.join()["state"], "result")

    def test_invalid_claim_shape_and_wait(self):
        job = Background(self.b, {"task": "read"}, 2.0)
        w = self.b.next(1.0)
        for bad in ("not-a-claim", "é" * 32, 0, "0" * 33):
            self.assertFalse(self.b.answer(w["id"], bad, "invalid"))
        for bad in (float("nan"), float("inf"), 1e20, -1):
            with self.assertRaises(ValueError):
                self.b.next(bad)
        self.assertTrue(self.b.answer(w["id"], w["claim"], "ok"))
        self.assertEqual(job.join()["state"], "result")

    def test_capacity_includes_an_already_claimed_job(self):
        with patch("claim_once.MAX_OUTSTANDING", 1):
            a = Background(self.b, {"task": "read"}, 2.0)
            w = self.b.next(1.0)
            self.assertEqual(self.b.submit({}, 0.3), {"state": "refused"})
            self.assertTrue(self.b.answer(w["id"], w["claim"], "ok"))
            self.assertEqual(a.join()["state"], "result")
            self.assertEqual(self.b.submit({}, 0.1), {"state": "expired"})

    def test_bad_timeout(self):
        for bad in (0, -1, True, "1", float("nan"), float("inf"), 1e20):
            with self.assertRaises(ValueError):
                self.b.submit({}, bad)


if __name__ == "__main__":
    unittest.main()
