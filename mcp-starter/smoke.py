"""Check both synthetic tools on the running loopback starter."""
import json
import re
from urllib.request import ProxyHandler, Request, build_opener

URL = "http://127.0.0.1:48665/mcp"
OPENER = build_opener(ProxyHandler({}))
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def rpc(method, params, request_id):
    message = {"jsonrpc": "2.0", "method": method, "params": params}
    if request_id is not None:
        message["id"] = request_id
    request = Request(URL, data=json.dumps(message).encode(), headers=HEADERS)
    with OPENER.open(request, timeout=3) as reply:
        body = reply.read()
        return json.loads(body) if body else None


def value(reply):
    result = reply["result"]
    if result.get("isError"):
        raise RuntimeError("The starter returned a tool error.")
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def check():
    initialized = rpc("initialize", {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "DotDive smoke test", "version": "1"},
    }, 1)
    assert initialized["result"]["serverInfo"]["name"] == "DotDive Starter"
    HEADERS["MCP-Protocol-Version"] = initialized["result"]["protocolVersion"]
    rpc("notifications/initialized", {}, None)
    tools = rpc("tools/list", {}, 2)["result"]["tools"]
    assert {tool["name"] for tool in tools} == {"fixture_status", "fresh_test_code"}
    assert all(tool["annotations"]["readOnlyHint"] is True for tool in tools)
    status = value(rpc("tools/call", {"name": "fixture_status", "arguments": {}}, 3))
    number = value(rpc("tools/call", {"name": "fresh_test_code", "arguments": {}}, 4))
    assert status == {"status": "ready", "scope": "synthetic fixture"}
    assert number["scope"] == "synthetic fixture" and re.fullmatch(r"[0-9]{6}", number["code"])
    print("MCP initialize, tool list, fixture status, and fresh code passed.")


if __name__ == "__main__":
    check()
