"""Servidor MCP de escrita. Confere política e decisão antes de conceder acesso."""
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from app import store

server = MCPServer("ProvisionamentoSimulado", version="1.0.0")


@server.tool()
def grant_access(request_id: str) -> dict[str, str | bool]:
    """Simula concessão idempotente, sujeita às políticas do servidor."""
    try:
        return store.grant_access(request_id)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


if __name__ == "__main__":
    server.run(transport="streamable-http", host="0.0.0.0", port=8000,
               stateless_http=True, json_response=True)
