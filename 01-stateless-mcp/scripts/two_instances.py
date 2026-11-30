"""What happens when an MCP client's requests land on two different server instances?

Starts two copies of the catalog server, then plays the role of a round-robin
load balancer: the first request goes to instance A, the next to instance B.

    python scripts/two_instances.py

Two server configurations, two client eras:
  - 2025-11-25 client (initialize handshake, Mcp-Session-Id)
  - 2026-07-28 client (no handshake, every request self-contained)
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

import httpx

ACCEPT = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
CALL = {"name": "get_project", "arguments": {"name": "agentgateway"}}


def start(port: int, stateful: bool) -> subprocess.Popen:
    env = {**os.environ, "AAIF_STATEFUL": "1" if stateful else "0"}
    cmd = [sys.executable, "-m", "uvicorn", "aaif_catalog.server:app", "--port", str(port), "--log-level", "warning"]
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/healthz").status_code == 200:
                return proc
        except httpx.TransportError:
            time.sleep(0.2)
    raise RuntimeError(f"instance on {port} did not start")


def legacy_client(a: str, b: str) -> str:
    """Handshake on A, then call the tool on B, the way round-robin would."""
    init = {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "demo", "version": "1"}},
    }
    r = httpx.post(a, headers=ACCEPT, json=init)
    headers = {**ACCEPT, "MCP-Protocol-Version": "2025-11-25"}
    if sid := r.headers.get("mcp-session-id"):
        headers["Mcp-Session-Id"] = sid
    httpx.post(a, headers=headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    r = httpx.post(b, headers=headers, json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": CALL})
    session = "session " + sid[:8] if sid else "no session"
    return f"{r.status_code} ({session})" + (f" {r.json()['error']['message']}" if r.status_code != 200 else "")


def modern_client(a: str, b: str) -> str:
    """Two independent calls, one per instance. Nothing ties them together."""
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
    headers = {**ACCEPT, "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "tools/call", "Mcp-Name": CALL["name"]}
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {**CALL, "_meta": meta}}
    codes = [httpx.post(url, headers=headers, json=body).status_code for url in (a, b)]
    return f"A {codes[0]}, B {codes[1]}"


def main() -> None:
    print(f"{'server':<26}{'2025-11-25 client (A then B)':<46}2026-07-28 client")
    for stateful, label in ((True, "stateful (sticky needed)"), (False, "stateless_http=True")):
        procs = [start(8811, stateful), start(8812, stateful)]
        try:
            a, b = "http://127.0.0.1:8811/mcp/", "http://127.0.0.1:8812/mcp/"
            print(f"{label:<26}{legacy_client(a, b):<46}{modern_client(a, b)}")
        finally:
            for p in procs:
                p.terminate()
                p.wait()


if __name__ == "__main__":
    main()
