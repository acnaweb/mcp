"""Executar na rede Compose: docker compose exec worker python /app/scripts/inspect_tools.py
Ou em máquina com mcp instalado e os MCP endpoints expostos."""
import asyncio
from mcp import Client


async def main():
    for name, url in [("Catálogo", "http://catalog:8000/mcp"),
                      ("Provisionamento", "http://access:8000/mcp")]:
        async with Client(url) as client:
            result = await client.list_tools()
            print(f"\n{name} — MCP {client.protocol_version}")
            for tool in result.tools:
                print(f" - {tool.name}: {tool.description}\n   {tool.input_schema}")
            resources = await client.list_resources()
            for resource in resources.resources:
                print(f" - RESOURCE {resource.uri}: {resource.name}")
            if name == "Catálogo":
                data = await client.read_resource("catalog://datasets")
                print("Conteúdo do resource:", data.contents)


asyncio.run(main())
