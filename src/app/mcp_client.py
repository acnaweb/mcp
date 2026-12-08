"""Adapter de comunicação; separa lógica de negócio do SDK MCP."""
import os
from mcp import Client

CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:8001/mcp")
ACCESS_URL = os.getenv("ACCESS_URL", "http://localhost:8002/mcp")


async def call_tool(url: str, tool_name: str, arguments: dict) -> dict:
    async with Client(url) as client:
        response = await client.call_tool(tool_name, arguments)
        if response.is_error:
            raise RuntimeError(f"MCP {tool_name}: {response.content}")
        if not isinstance(response.structured_content, dict):
            raise RuntimeError(f"MCP {tool_name}: resposta estruturada ausente")
        return response.structured_content
