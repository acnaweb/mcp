"""Servidor MCP de leitura. Serve ferramentas independentes do orquestrador."""
from mcp.server import MCPServer
from app.policy import DATASETS

server = MCPServer("CatalogoSintetico", version="1.0.0")


@server.tool()
def lookup_dataset(dataset_id: str) -> dict[str, str | bool]:
    """Retorna metadados e classificação de segurança de um dataset."""
    found = DATASETS.get(dataset_id)
    if found is None:
        return {"found": False, "dataset_id": dataset_id, "classification": "unknown"}
    return {"found": True, "dataset_id": dataset_id, **found}


@server.resource("catalog://datasets")
def list_datasets() -> str:
    """Lista os identificadores do catálogo de demonstração."""
    return ", ".join(sorted(DATASETS))


if __name__ == "__main__":
    server.run(transport="streamable-http", host="0.0.0.0", port=8000,
               stateless_http=True, json_response=True)
