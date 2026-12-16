"""DotDive's local, demo-only MCP server. No desktop permissions required."""
from secrets import randbelow
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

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


if __name__ == "__main__":
    server.run(transport="streamable-http")
