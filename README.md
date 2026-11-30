# AAIF Lab

Hands-on labs for the projects hosted by the [Agentic AI Foundation (AAIF)](https://aaif.io/), written from an infrastructure architect's point of view: deployment, governance and running the stack in production.

Each lab is self-contained and pairs with a post in the [AAIF series](https://ravichaganti.com/series/aaif/) on my blog. Start with [The AAIF Ecosystem: 10 Projects, One Agent Stack](https://ravichaganti.com/blog/aaif-eco-system-one-agent-stack/).

| Lab | What it shows | AAIF projects |
| --- | --- | --- |
| [01-stateless-mcp](01-stateless-mcp/) | A stateless MCP server on the 2026-07-28 spec, mounted in FastAPI, and why statelessness matters behind a load balancer | MCP |

Planned next: connecting goose to the catalog server, then fronting it with agentgateway and Agent Router.

## Prerequisites

- Python 3.10 or later
- Git

Each lab's README has its own setup steps.
