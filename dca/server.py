"""MCP server exposing the catalog tools. Every answer comes back with the citation it is based on.

Run:  python -m dca.server     (stdio transport, for Claude Code or any MCP client)
"""
from __future__ import annotations

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # SDK 1.x
    from mcp.server.fastmcp import FastMCP as _Server

from dca.catalog import Answer, Catalog

catalog = Catalog()
mcp = _Server("data-catalog")


def _out(a: Answer) -> dict:
    return {"answer": a.answer, "citations": a.citations, "matched": a.ids[:3]}


@mcp.tool()
def find_field(question: str) -> dict:
    """Find the canonical field that holds a piece of data, e.g. 'where is the car's reporting mark?'."""
    return _out(catalog.find_field(question))


@mcp.tool()
def describe_table(table: str) -> dict:
    """Describe a canonical table and list its fields. Accepts a table name or a description of it."""
    return _out(catalog.describe_table(table))


@mcp.tool()
def explain_rule(question: str) -> dict:
    """Explain a business rule, by ID (BR-05) or by question ('who pays for repairs on a net lease?')."""
    return _out(catalog.explain_rule(question))


@mcp.tool()
def map_legacy_field(question: str) -> dict:
    """Map a legacy field (e.g. LEASEPRO MTH_RT) to its canonical field and show the transform."""
    return _out(catalog.map_legacy_field(question))


@mcp.tool()
def ask(question: str) -> dict:
    """Route any catalog question to the right tool and answer it with a citation."""
    a = catalog.ask(question)
    return {"tool": a.tool, **_out(a)}


def main():
    mcp.run()


if __name__ == "__main__":
    main()
