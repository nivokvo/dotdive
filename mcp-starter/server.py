"""DotDive's local, demo-only MCP server. No desktop permissions required."""
import os
from secrets import randbelow
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

import build_status
from fixture_read import read_fixture_batch

server = FastMCP(
    "DotDive Starter",
    host="127.0.0.1",
    port=48665,
    stateless_http=True,
    json_response=True,
    max_request_body_size=32 * 1024,
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
PUBLIC_READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)
PUBLIC_NETWORK_ENV = "DOTDIVE_ALLOW_PUBLIC_NETWORK"


@server.tool(annotations=READ_ONLY)
def fixture_status() -> dict[str, str]:
    """Check that the DotDive demo is reachable. No desktop state is read."""
    return {"status": "ready", "scope": "synthetic fixture"}


@server.tool(annotations=READ_ONLY)
def fresh_test_code() -> dict[str, str]:
    """Generate an ephemeral six-digit demo number. This is not a login code."""
    return {"code": f"{randbelow(1_000_000):06d}", "scope": "synthetic fixture"}


@server.tool(annotations=READ_ONLY)
def fixture_batch_status(request: Any = None) -> dict:
    """Read built-in fixture states. Request format: {"targets": ["a", "b"]}."""
    if type(request) is not dict or set(request) != {"targets"}:
        return read_fixture_batch(None)
    return read_fixture_batch(request["targets"])


@server.tool(annotations=PUBLIC_READ)
def dotdive_build_status() -> dict:
    """Check the latest fixture-ci.yml push run of nivokvo/dotdive on main (public GitHub, read-only).

    Needs the server to be started with DOTDIVE_ALLOW_PUBLIC_NETWORK=1. Only state "success"
    with run_sha equal to head_sha proves the newest commit is green.
    """
    if os.environ.get(PUBLIC_NETWORK_ENV) != "1":
        return {**build_status.check_disabled(), "reason": "public_network_not_enabled"}
    return build_status.check()


if __name__ == "__main__":
    server.run(transport="streamable-http")
