"""DotDive's local, demo-only MCP server. No desktop permissions required."""
from secrets import randbelow

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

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


if __name__ == "__main__":
    server.run(transport="streamable-http")
