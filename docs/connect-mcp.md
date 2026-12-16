# Connect the DotDive MCP starter

The starter is for checking the connection. Three of its four tools use synthetic data; the fourth, `dotdive_build_status`, reads public GitHub when you opt in. Start it using the [local commands](../README.md#optional-try-it-through-mcp), then choose the path your client supports.

## Test locally first

With the starter running, you can run `python3 mcp-starter/smoke.py` from the repository root in another terminal. Or point an MCP client that supports Streamable HTTP at `http://127.0.0.1:48665/mcp`. The [MCP Inspector](https://developers.openai.com/plugins/build/mcp-server#test-the-server) is one option. List the tools and call `fixture_status`. It should return `ready` with scope `synthetic fixture`. Then call `fresh_test_code`; expect six digits from the demo, not a login code. For a single verified fixture batch, call `fixture_batch_status` with `{"request":{"targets":["a","b"]}}`. Unknown or duplicate fixture aliases return an unconfirmed batch with no results. These are built-in display states, not application or chat status. The fourth tool, `dotdive_build_status`, takes no arguments and answers `unknown` with `public_network_not_enabled` unless the server was started with `DOTDIVE_ALLOW_PUBLIC_NETWORK=1` (see [build status](build-status.md)). `smoke.py` checks all four tools, with and without that variable.

This endpoint is loopback-only and has no built-in authentication. Other local processes may be able to reach it. Keep personal files, shell access, and real desktop actions out of this starter.

## Before connecting a remote client

**Do not tunnel or publicly expose this unauthenticated starter.** Keep it on loopback. A remote deployment needs a separate authenticated server or trusted gateway that enforces the intended token audience. A tunnel alone is not that authentication layer.

The official [ChatGPT custom MCP guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) and [Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) describe eligible workspaces and authenticated deployments. This repository is a local fixture, not a remote deployment guide. A successful text test does not show that the same tool is available during a personal Dot call. The [Dot computer connection](https://learn.chatgpt.com/docs/dots/computers-and-apps) is separate; it does not install DotDive or stream a Mac screen to this starter.

If you installed an earlier revision, reinstall the pinned dependency from `mcp-starter/requirements.txt` and restart the starter to apply its request-size limit. To disconnect, stop the starter with Ctrl+C and disable the plugin and tunnel connection if you added them. The demo never needs Accessibility permission or access to a real account. With the opt-in variable the starter makes anonymous read-only HTTPS requests to `api.github.com`; without it, it makes no outbound request. If `python3 doctor.py` prints `SKIP` for MCP, the package is missing or does not import in that Python; use a virtual environment as in the README.
