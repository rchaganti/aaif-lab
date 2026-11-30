"""Tests for the stateless AAIF catalog server.

The HTTP tests send raw JSON-RPC so the wire format is visible: on 2026-07-28
every request carries its own protocol version and client capabilities, and
there is no initialize handshake or Mcp-Session-Id.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from aaif_catalog.server import CATALOG, app, mcp

MODERN = "2026-07-28"
ACCEPT = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
ENVELOPE = {
    "io.modelcontextprotocol/protocolVersion": MODERN,
    "io.modelcontextprotocol/clientCapabilities": {},
    "io.modelcontextprotocol/clientInfo": {"name": "pytest", "version": "1"},
}


def modern_call(tool: str, arguments: dict, request_id: int = 1) -> tuple[dict, dict]:
    headers = {**ACCEPT, "MCP-Protocol-Version": MODERN, "Mcp-Method": "tools/call", "Mcp-Name": tool}
    body = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": tool, "arguments": arguments, "_meta": ENVELOPE},
    }
    return headers, body


@pytest.fixture(scope="module")
def http():
    # Runs the FastAPI lifespan, which starts the session manager. The manager can
    # only be started once per process, so share one client across the module.
    # DNS-rebinding protection is on by default for a localhost server and rejects
    # unknown Host headers (TestClient's default is "testserver"), so use a local one.
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        yield client


def test_catalog_has_ten_projects():
    assert len(CATALOG) == 10


def test_healthz(http):
    assert http.get("/healthz").json() == {"status": "ok"}


def test_modern_call_needs_no_handshake_or_session(http):
    headers, body = modern_call("get_project", {"name": "mcp"})
    r = http.post("/mcp/", headers=headers, json=body)
    assert r.status_code == 200
    assert "mcp-session-id" not in r.headers
    result = r.json()["result"]
    assert result["structuredContent"]["name"] == "MCP"
    assert result["isError"] is False


def test_request_without_envelope_is_rejected(http):
    headers, body = modern_call("list_projects", {})
    del body["params"]["_meta"]
    r = http.post("/mcp/", headers=headers, json=body)
    assert r.status_code == 400
    assert "protocolVersion" in r.json()["error"]["message"]


def test_header_must_match_body(http):
    # Gateways route on Mcp-Name, so the server refuses a header that disagrees with the body.
    headers, body = modern_call("get_project", {"name": "goose"})
    headers["Mcp-Name"] = "list_projects"
    r = http.post("/mcp/", headers=headers, json=body)
    assert r.json()["error"]["code"] == -32020


def test_unknown_project_is_a_tool_error_not_a_protocol_error(http):
    headers, body = modern_call("get_project", {"name": "nope"})
    r = http.post("/mcp/", headers=headers, json=body)
    result = r.json()["result"]
    assert result["isError"] is True


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["auto", MODERN, "legacy"])
async def test_sdk_client_modes(mode):
    # In-process: the SDK client negotiates exactly as it would over HTTP.
    async with Client(mcp, mode=mode) as client:
        result = await client.call_tool("list_projects", {"layer": "govern"})
        names = {p["name"] for p in result.structured_content["result"]}
        assert names == {"agentgateway", "Agent Router"}


@pytest.fixture
def anyio_backend():
    return "asyncio"
