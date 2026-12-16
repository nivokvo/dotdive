import asyncio
import unittest

from advisory_lane import FixtureView, choose_fixture_route


class AdvisoryLane(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.view = FixtureView(5, True, ("a", "b"))
        self.latest = self.view
        self.allowed = True
        self.advisor_calls = 0

    async def advisor(self, count):
        self.advisor_calls += 1
        self.assertEqual(count, 2)
        return "ask_target"

    async def run_case(self, command, *, callback=None, enabled=True, wait_seconds=0.3):
        return await choose_fixture_route(
            command, self.view, lambda: self.latest, lambda: self.allowed,
            advisory_allowed=enabled, ask_fixture_advisor=callback or self.advisor, wait_seconds=wait_seconds,
        )

    async def test_exact_bypasses_advisor(self):
        self.assertEqual(await self.run_case("read fixture b"), ("read_candidate", "b"))
        self.assertEqual(self.advisor_calls, 0)

    async def test_ambiguity_can_only_request_clarification(self):
        self.assertEqual(await self.run_case("which fixture?"), ("ask_target", None))
        self.assertEqual(self.advisor_calls, 1)

    async def test_default_advisory_off(self):
        self.assertEqual(await self.run_case("which fixture?", enabled=False), ("ask_owner", None))
        self.assertEqual(self.advisor_calls, 0)

    async def test_unsupported_never_asks_advisor(self):
        for command in ("send to fixture a", "read fixture c", "read fixture a\n", "READ FIXTURE A"):
            self.assertEqual(await self.run_case(command), ("unconfirmed", None))
        self.assertEqual(self.advisor_calls, 0)

    async def test_stale_before_read_grant(self):
        self.latest = FixtureView(6, True, ("a", "b"))
        self.assertEqual(await self.run_case("read fixture a"), ("unconfirmed", None))

    async def test_bad_reply_cannot_grant_action(self):
        for value in ("read fixture a", "send", {"kind": "ask"}, "ask "):
            async def bad(_):
                return value
            self.assertEqual(await self.run_case("which fixture?", callback=bad), ("unconfirmed", None))

    async def test_change_during_advisory(self):
        async def change(_):
            self.latest = FixtureView(6, True, ("a", "b"))
            return "ask_target"
        self.assertEqual(await self.run_case("which fixture?", callback=change), ("unconfirmed", None))

    async def test_revocation_during_advisory(self):
        async def revoke(_):
            self.allowed = False
            return "ask_target"
        self.assertEqual(await self.run_case("which fixture?", callback=revoke), ("unconfirmed", None))

    async def test_timeout_does_not_retry(self):
        async def slow(_):
            self.advisor_calls += 1
            await asyncio.sleep(.2)
            return "ask_target"
        self.assertEqual(await self.run_case("which fixture?", callback=slow, wait_seconds=.025), ("unconfirmed", None))
        self.assertEqual(self.advisor_calls, 1)

    async def test_advisor_may_only_select_a_clarifying_question(self):
        for reply, route in (("ask_target", "ask_target"), ("ask_intent", "ask_intent"),
                             ("unknown", "unconfirmed"), ("fixture a", "unconfirmed")):
            async def canned(_):
                return reply
            self.assertEqual(await self.run_case("which fixture?", callback=canned), (route, None))

    async def test_invalid_fresh_view_equality_does_not_pass(self):
        self.view = FixtureView(1, True, ("a", "b"))
        self.latest = FixtureView(True, True, ("a", "b"))
        self.assertEqual(await self.run_case("read fixture b"), ("unconfirmed", None))
        self.assertEqual(self.advisor_calls, 0)

    async def test_advisor_ignoring_cancel_does_not_return_advice(self):
        async def late(_):
            self.advisor_calls += 1
            try:
                await asyncio.sleep(.2)
            except asyncio.CancelledError:
                return "ask_target"
        self.assertEqual(await self.run_case("which fixture?", callback=late, wait_seconds=.025),
                         ("unconfirmed", None))
        self.assertEqual(self.advisor_calls, 1)

    async def test_advisory_requires_explicit_true_or_callback(self):
        self.assertEqual(await self.run_case("which fixture?", enabled=1), ("ask_owner", None))
        self.assertEqual(self.advisor_calls, 0)
        self.assertEqual(await choose_fixture_route("which fixture?", self.view, lambda: self.latest,
                                                   lambda: True, advisory_allowed=True),
                         ("ask_owner", None))

    async def test_exact_route_still_needs_permission(self):
        self.allowed = False
        self.assertEqual(await self.run_case("read fixture a"), ("unconfirmed", None))
        self.assertEqual(self.advisor_calls, 0)
