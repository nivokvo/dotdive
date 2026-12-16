# Connect the DotDive MCP starter

The starter is for checking the connection with synthetic data. Start it using the [local commands](../README.md#try-it-through-mcp), then choose the path your client supports.

## Test locally first

With the starter running, you can run `python3 mcp-starter/smoke.py` from the repository root in another terminal. Or point an MCP client that supports Streamable HTTP at `http://127.0.0.1:48665/mcp`. The [MCP Inspector](https://developers.openai.com/plugins/build/mcp-server#test-the-server) is one option. List the tools and call `fixture_status`. It should return `ready` with scope `synthetic fixture`. Then call `fresh_test_code`; expect six digits from the demo, not a login code.

This endpoint is loopback-only and has no built-in authentication. Other local processes may be able to reach it. Keep personal files, shell access, and real desktop actions out of this starter.

## Connect from ChatGPT if your account supports it

1. Keep the starter on loopback. Follow OpenAI’s [Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) to configure a private transport to the local endpoint. Do not publish port 48665 or use an unauthenticated public proxy.
2. Use an account that can add custom MCP servers. The official guide currently lists Business and Enterprise/Edu on web, subject to workspace permissions. In web ChatGPT, open **Plugins → + → Add custom MCP server**. Name it **DotDive**, choose **Tunnel**, and select your configured tunnel or enter its ID. Configure and verify separate app authentication before exposing any tool; the local starter does not include that layer. Review that only the two fixture tools are available. The [ChatGPT setup guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) explains eligibility and workspace controls.
3. In a normal ChatGPT text chat, enable DotDive and ask it to call `fixture_status`. Confirm that the tool was called and returned the expected synthetic scope.

Tunnel access, custom plugins, and use from a personal Dot depend on your account and workspace. A successful text test does not show that the same tool is available during a Dot call. Test that separately where supported. The [Dot computer connection](https://learn.chatgpt.com/docs/dots/computers-and-apps) is a separate feature and does not install DotDive or stream a Mac screen to this starter.

A tunnel and ChatGPT's authentication setting do not add authentication to the starter. The server or a trusted gateway must reject unauthorized requests and enforce the intended token audience. If you have not verified that layer, keep the example local.

If you installed an earlier revision, reinstall the pinned dependency from `mcp-starter/requirements.txt` and restart the starter to apply its request-size limit. To disconnect, stop the starter with Ctrl+C and disable the plugin and tunnel connection if you added them. The demo never needs Accessibility permission or access to a real account.
