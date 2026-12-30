"""The same governed tools over the Model Context Protocol, for any MCP client.
The role comes from the server's own configuration, never from the caller's arguments."""
import os
from pathlib import Path

import duckdb
from mcp.server.mcpserver import MCPServer

from . import ROOT
from .retrieval import Search
from .semantic import METRICS, NotAllowed, query_metric as run_metric


def build(warehouse: Path, role: str) -> MCPServer:
    server, search = MCPServer("revenue-truth"), Search()
    con = duckdb.connect(str(warehouse), read_only=True)

    @server.tool(description="Read one approved metric. Call list_metrics first to see names and allowed splits.")
    def query_metric(metric: str, group_by: str | None = None, month: str | None = None) -> dict:
        try:
            return run_metric(con, role, metric, group_by, month)
        except NotAllowed as e:
            return {"refused": str(e)}

    @server.tool(description="List approved metrics, their units and how each can be split.")
    def list_metrics() -> dict:
        return {k: dict(label=m["label"], unit=m["unit"], by=m["by"]) for k, m in METRICS.items()
                if role in m.get("roles", [role])}

    @server.tool(description="Search the approved data documents. Returns up to three sections with ids to cite.")
    def search_documents(question: str) -> dict:
        return {"sections": search.search(question)}

    return server


if __name__ == "__main__":
    build(Path(os.environ.get("WAREHOUSE", ROOT / "data/warehouse.duckdb")), os.environ.get("ROLE", "analyst")).run()
