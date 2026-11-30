# Lab 01: Stateless MCP on the 2026-07-28 spec

A small MCP server, mounted in FastAPI, that serves a catalog of the ten AAIF-hosted projects. It uses the MCP Python SDK 2.x and the 2026-07-28 protocol, where every request is self-contained: no `initialize` handshake and no `Mcp-Session-Id`.

The same server still accepts 2025-era clients that do the handshake.

## Run it

```powershell
cd 01-stateless-mcp
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
uvicorn aaif_catalog.server:app --port 8000
```

- Health check: `http://127.0.0.1:8000/healthz`
- MCP endpoint: `http://127.0.0.1:8000/mcp/`

Tools: `list_projects(layer?)` and `get_project(name)`. Resource: `aaif://projects`.

## Call it without a handshake

A 2026-07-28 request carries its protocol version and client capabilities in `params._meta`, and its method and tool name in headers:

```bash
curl -s -X POST http://127.0.0.1:8000/mcp/ \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2026-07-28" \
  -H "Mcp-Method: tools/call" \
  -H "Mcp-Name: get_project" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_project","arguments":{"name":"MCP"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}'
```

Or with the SDK client, which discovers the version itself:

```python
import asyncio
from mcp import Client

async def main():
    async with Client("http://127.0.0.1:8000/mcp/") as client:
        result = await client.call_tool("list_projects", {"layer": "govern"})
        print(client.protocol_version, result.structured_content)

asyncio.run(main())
```

## The two-instance demo

```powershell
python scripts/two_instances.py
```

It starts two copies of the server and sends one client's requests to different instances, as a round-robin load balancer would:

```text
server                    2025-11-25 client (A then B)                  2026-07-28 client
stateful (sticky needed)  404 (session c0f5016f) Session not found      A 200, B 200
stateless_http=True       200 (no session)                              A 200, B 200
```

A 2025-era session lives on one instance, so it needs sticky routing or `stateless_http=True`. A 2026-07-28 request works on any instance.

## Test it

```powershell
pytest
```

## Gotchas found while building this (mcp 2.3.0)

- `FastMCP` is now `MCPServer` (`from mcp.server.mcpserver import MCPServer`). Pass everything after the name by keyword.
- Transport options such as `stateless_http` and `json_response` moved from the constructor to `streamable_http_app()` and `run()`.
- The host app's lifespan must run `mcp.session_manager.run()`, and it can only run once per process.
- DNS-rebinding protection is on by default for a localhost server and rejects unknown `Host` headers. Behind a gateway or on a real hostname, pass `TransportSecuritySettings`.
- A request whose `Mcp-Name` header disagrees with the body is rejected with error `-32020`.
- Raise `ToolError` for failures the model should see; `MCPError` becomes a protocol-level JSON-RPC error.
