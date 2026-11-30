"""A stateless MCP server, mounted in FastAPI, on the MCP 2026-07-28 spec.

The server exposes a small catalog of the ten AAIF-hosted projects so later
labs (goose, agentgateway, Agent Router) have something real to call.

Run it:
    uvicorn aaif_catalog.server:app --port 8000

MCP endpoint: http://127.0.0.1:8000/mcp/
"""

from __future__ import annotations

import contextlib
import json
import os
from collections.abc import AsyncIterator
from importlib import resources
from typing import Literal

from fastapi import FastAPI
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel

Layer = Literal["knowledge", "runtime", "models", "connect", "govern", "run", "learn"]


class Project(BaseModel):
    name: str
    full_name: str
    layer: Layer
    kind: Literal["spec", "software"]
    contributed_by: str
    joined: str
    summary: str
    repo: str


def load_catalog() -> list[Project]:
    raw = resources.files("aaif_catalog").joinpath("catalog.json").read_text(encoding="utf-8")
    return [Project.model_validate(p) for p in json.loads(raw)]


CATALOG = load_catalog()

# Pass everything after the name by keyword: the v2 positional order changed.
mcp = MCPServer(
    "aaif-catalog",
    version="0.1.0",
    instructions="Look up the projects hosted by the Agentic AI Foundation (AAIF).",
)


@mcp.tool()
async def list_projects(layer: Layer | None = None) -> list[Project]:
    """List AAIF-hosted projects, optionally filtered by stack layer."""
    return [p for p in CATALOG if layer is None or p.layer == layer]


@mcp.tool()
async def get_project(name: str) -> Project:
    """Get one AAIF project by name (case-insensitive), e.g. 'MCP' or 'agentgateway'."""
    for p in CATALOG:
        if p.name.lower() == name.lower():
            return p
    # ToolError reaches the model as a tool result with isError set;
    # MCPError would surface as a protocol-level JSON-RPC error instead.
    raise ToolError(f"No AAIF project named {name!r}. Try list_projects().")


@mcp.resource("aaif://projects", mime_type="application/json")
async def projects_resource() -> str:
    """The whole catalog as one JSON document."""
    return json.dumps([p.model_dump() for p in CATALOG], indent=2)


# stateless_http=True: 2025-era clients that still do the initialize handshake
# get a fresh transport per request too, so no request depends on a session.
# Requests that carry MCP-Protocol-Version: 2026-07-28 are stateless anyway.
# AAIF_STATEFUL=1 turns stateless mode off for the legacy path; the
# two-instance demo uses it to show what sticky sessions cost.
STATELESS = os.environ.get("AAIF_STATEFUL") != "1"

mcp_app = mcp.streamable_http_app(
    streamable_http_path="/",
    stateless_http=STATELESS,
    json_response=True,
)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Without this, requests fail with "Task group is not initialized".
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="AAIF catalog", lifespan=lifespan)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


app.mount("/mcp", mcp_app)
