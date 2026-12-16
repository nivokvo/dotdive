"""Offline demo of separating a fast path from an optional decision model.

The callback is an in-process fixture, not a provider connector. No code in
this module reads the desktop, sends a request, or authorizes an action.
"""
import asyncio
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class FixtureView:
    epoch: int
    current: bool
    visible_aliases: tuple[str, ...]


_ALLOWED = ("a", "b")
_ADVICE = ("ask_target", "ask_intent", "unknown")


def _valid_view(view: object) -> bool:
    return (
        type(view) is FixtureView and type(view.epoch) is int and view.epoch >= 0
        and view.current is True and type(view.visible_aliases) is tuple
        and len(view.visible_aliases) <= 2
        and all(type(alias) is str and alias in _ALLOWED for alias in view.visible_aliases)
        and len(set(view.visible_aliases)) == len(view.visible_aliases)
    )


def _same_view(left: FixtureView, right: object) -> bool:
    return _valid_view(right) and right == left


async def choose_fixture_route(
    command: str,
    view: FixtureView,
    current_view,
    read_allowed,
    *,
    advisory_allowed=False,
    ask_fixture_advisor=None,
    wait_seconds=0.3,
) -> tuple[str, Optional[str]]:
    """Return a route description, never an effect, capability or permission."""
    try:
        if (
            type(command) is not str
            or not _valid_view(view)
            or read_allowed() is not True
            or not _same_view(view, current_view())
        ):
            return "unconfirmed", None
        if command in ("read fixture a", "read fixture b"):
            alias = command[-1]
            return ("read_candidate", alias) if alias in view.visible_aliases else ("unconfirmed", None)
        if command != "which fixture?" or len(view.visible_aliases) != 2:
            return "unconfirmed", None
        if advisory_allowed is not True or ask_fixture_advisor is None:
            return "ask_owner", None
        if type(wait_seconds) not in (int, float) or not 0 < wait_seconds <= 0.3:
            return "unconfirmed", None
        clock = asyncio.get_running_loop().time
        stop_at = clock() + float(wait_seconds)
        # Only the synthetic ambiguity count is sent to the in-process callback.
        reply = await asyncio.wait_for(ask_fixture_advisor(2), timeout=wait_seconds)
        if clock() >= stop_at or read_allowed() is not True or not _same_view(view, current_view()):
            return "unconfirmed", None
        if type(reply) is not str or reply not in _ADVICE:
            return "unconfirmed", None
        return (reply, None) if reply in ("ask_target", "ask_intent") else ("unconfirmed", None)
    except Exception:
        return "unconfirmed", None
