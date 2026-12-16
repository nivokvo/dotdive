"""Check the synthetic tools on the running loopback starter."""
import json
import re
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

URL = "http://127.0.0.1:48665/mcp"
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = build_opener(ProxyHandler({}), NoRedirect())
MAX_REPLY_BYTES = 16 * 1024
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def rpc(method, params, request_id):
    message = {"jsonrpc": "2.0", "method": method, "params": params}
    if request_id is not None:
        message["id"] = request_id
    request = Request(URL, data=json.dumps(message).encode(), headers=HEADERS)
    with OPENER.open(request, timeout=3) as reply:
        if reply.status != (202 if request_id is None else 200):
            raise RuntimeError("Unexpected status from the loopback MCP starter.")
        body = reply.read(MAX_REPLY_BYTES + 1)
        if len(body) > MAX_REPLY_BYTES:
            raise RuntimeError("Fixture reply exceeded the smoke-test limit.")
        return json.loads(body) if body else None


def value(reply):
    result = reply["result"]
    if result.get("isError"):
        raise RuntimeError("The starter returned a tool error.")
    return result.get("structuredContent") or json.loads(result["content"][0]["text"])


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def check():
    initialized = rpc("initialize", {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "DotDive smoke test", "version": "1"},
    }, 1)
    require(initialized["result"]["serverInfo"]["name"] == "DotDive Starter", "Wrong server name.")
    HEADERS["MCP-Protocol-Version"] = initialized["result"]["protocolVersion"]
    rpc("notifications/initialized", {}, None)
    tools = rpc("tools/list", {}, 2)["result"]["tools"]
    require({tool["name"] for tool in tools} == {"fixture_status", "fresh_test_code", "fixture_batch_status", "dotdive_build_status"}, "Unexpected tool list.")
    require(all(tool["annotations"]["readOnlyHint"] is True for tool in tools), "Expected read-only tool annotations.")
    build = next(tool for tool in tools if tool["name"] == "dotdive_build_status")
    require(build["annotations"]["openWorldHint"] is True and build["annotations"]["destructiveHint"] is False
            and not build["inputSchema"].get("properties"), "Unexpected build status tool contract.")
    status = value(rpc("tools/call", {"name": "fixture_status", "arguments": {}}, 3))
    number = value(rpc("tools/call", {"name": "fresh_test_code", "arguments": {}}, 4))
    require(status == {"status": "ready", "scope": "synthetic fixture"}, "Fixture status did not match.")
    require(number["scope"] == "synthetic fixture" and re.fullmatch(r"[0-9]{6}", number["code"]), "Expected a six-digit fixture number.")
    batch = value(rpc("tools/call", {"name": "fixture_batch_status", "arguments": {"request": {"targets": ["b", "a"]}}}, 5))
    canary = "synthetic-unknown-alias-canary"
    denied_reply = rpc("tools/call", {"name": "fixture_batch_status", "arguments": {"request": {"targets": ["a", canary]}}}, 6)
    if canary in json.dumps(denied_reply):
        raise RuntimeError("A rejected fixture alias was echoed.")
    denied = value(denied_reply)
    if batch != {"status": "verified_fixture_read", "scope": "synthetic fixture", "results": [
        {"target": "b", "displayed_status": "waiting"}, {"target": "a", "displayed_status": "ready"},
    ]} or denied != {"status": "unconfirmed", "scope": "synthetic fixture", "results": []}:
        raise RuntimeError("The starter did not enforce the exact, bounded fixture batch.")
    for idx, request in enumerate((
        {"request": canary}, {"request": {"targets": canary}},
        {"request": {"targets": [{"unexpected": canary}]}},
        {"request": {"targets": ["a"], "unexpected": canary}}, {},
    ), 7):
        raw = rpc("tools/call", {"name": "fixture_batch_status", "arguments": request}, idx)
        if canary in json.dumps(raw) or value(raw) != denied:
            raise RuntimeError("The starter echoed or accepted malformed fixture data.")
    build_reply = value(rpc("tools/call", {"name": "dotdive_build_status", "arguments": {}}, 12))
    # The server, not this client, decides whether public network is allowed: read its reply.
    if build_reply.get("reason") == "public_network_not_enabled":
        require(build_reply["state"] == "unknown", "An offline build status must be unknown.")
    else:
        require(build_reply.get("repo") == "nivokvo/dotdive" and build_reply.get("state") in {
            "success", "failure", "in_progress", "cancelled", "not_run", "unknown"}, "Unexpected build status.")
    print("MCP initialize, tool list, fixture status, fresh code, and exact fixture batch passed.")


if __name__ == "__main__":
    check()
