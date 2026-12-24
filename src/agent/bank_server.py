"""The bank's tools as one Model Context Protocol (MCP) server, behind the gate.

Any agent that connects here gets the same tools and the same amount check.
"""

import json
from typing import Any, Callable

import mcp_types as types
from mcp import Client
from mcp.server.lowlevel.server import Server

from agent.gate import Gate


def build_server(schemas: Callable[[], list[dict]], gate: Gate) -> Server:
    """schemas() lists tools as {"name", "description", "parameters"}."""

    async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[
            types.Tool(name=s["name"], description=s["description"], input_schema=s["parameters"])
            for s in schemas()])

    async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        answer = gate.call(params.name, dict(params.arguments or {}))
        body = json.dumps({"text": answer.text, "error": answer.error, "held": answer.held})
        return types.CallToolResult(content=[types.TextContent(type="text", text=body)], is_error=answer.error)

    return Server("rho-bank-tools", on_list_tools=list_tools, on_call_tool=call_tool)


async def call_many(server: Server, calls: list[tuple[str, dict]]) -> list[dict]:
    """Run the calls one after another, so each check sees the result of the one before."""
    async with Client(server) as client:
        results = []
        for name, arguments in calls:
            reply = await client.call_tool(name, arguments)
            results.append(json.loads(reply.content[0].text))
        return results
