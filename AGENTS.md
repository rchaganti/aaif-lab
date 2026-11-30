# AGENTS.md

Guidance for coding agents working in this repository.

## Layout

- Each lab is a top-level folder named `NN-topic` with its own `README.md`, `pyproject.toml`, `src/` and `tests/`.
- Labs are independent. Do not import code across labs.

## Build and test

For a Python lab:

```bash
cd 01-stateless-mcp
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Run `pytest` in the lab you changed before you finish.

## Conventions

- Target the MCP Python SDK 2.x (`mcp>=2.3,<3`) and protocol 2026-07-28. Do not use v1 names such as `FastMCP` or `get_context()`.
- Declare MCP handlers `async def`.
- Raise `ToolError` for failures the model should see.
- Keep the AAIF project data in `catalog.json`; do not hard-code project details elsewhere.
- Every README command must work on Windows PowerShell and on macOS/Linux.
