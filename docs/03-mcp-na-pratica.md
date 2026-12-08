# Módulo 03 — MCP em Python: criar, descobrir, executar e validar

## 1. Comece com uma função Python comum

A operação a ser compartilhada é simples:

```python
from app.policy import DATASETS

def lookup_dataset(dataset_id: str) -> dict:
    return DATASETS.get(dataset_id, {"classification": "unknown"})
```

É uma função local; outro processo não consegue descobri-la sem contrato de comunicação. Agora exponha como tool MCP.

## 2. Criar um servidor MCP

Arquivo real: `src/app/mcp_catalog.py`.

```python
from mcp.server import MCPServer

server = MCPServer("CatalogoSintetico", version="1.0.0")

@server.tool()
def lookup_dataset(dataset_id: str) -> dict[str, str | bool]:
    """Retorna metadados e classificação de segurança de um dataset."""
    # Veja a implementação completa no arquivo do projeto.
    return {"found": True, "dataset_id": dataset_id, "classification": "public"}

if __name__ == "__main__":
    server.run(transport="streamable-http", host="0.0.0.0", port=8000,
               stateless_http=True, json_response=True)
```

**Entenda:** o decorator `@server.tool()` registra um contrato. A assinatura Python fornece o schema de entrada. Docstrings ajudam os consumidores a conhecer a semântica. O transporte HTTP é configurado no `run()`.

Não copie essa função parcial sobre o arquivo real; ela apenas ilustra o decorator. O projeto possui a versão completa com tratamento de dataset desconhecido.

## 3. Criar o cliente MCP sem LLM

```python
import asyncio
from mcp import Client

async def main():
    async with Client("http://catalog:8000/mcp") as client:
        listing = await client.list_tools()
        for tool in listing.tools:
            print(tool.name, tool.input_schema)
        result = await client.call_tool(
            "lookup_dataset", {"dataset_id": "open_sales"}
        )
        if result.is_error:
            raise RuntimeError("Falha na ferramenta")
        print(result.structured_content)

asyncio.run(main())
```

O código acima deve rodar dentro da rede Docker Compose, por exemplo, via `docker compose exec worker python ...`. O exemplo pronto para inspecionar está em `/app/scripts/inspect_tools.py`.

### Diferença entre resposta MCP e JSON de evento de negócio

**Payload de ferramenta:** `{"dataset_id":"open_sales"}` dentro de uma requisição JSON-RPC `tools/call`.

**Resultado estruturado da tool:** `{"found":true,"dataset_id":"open_sales","classification":"public","description":"..."}`. O cliente lê `structured_content` e verifica `is_error` antes.

**Evento RabbitMQ:** um JSON com `event_id`, `event_type`, `correlation_id`, `schema_version` e `data`. **Não é mensagem MCP**, mesmo que as duas mensagens sejam JSON.

## 4. A ferramenta de escrita

`src/app/mcp_access.py` expõe `grant_access(request_id)` e **não aceita** diretamente `principal` + `dataset_id` + `approved` como confiança do cliente. O servidor MCP resolve o `request_id` no banco e reaplica a política, incluindo a checagem de aprovação. É uma defesa contra desvio da orquestração.

```mermaid
sequenceDiagram
    participant W as Worker MCP Client
    participant A as Servidor MCP de Acesso
    participant DB as Banco
    W->>A: grant_access(request_id)
    A->>DB: Ler request + decisão
    A->>A: Revalidar política e estado
    alt autorizado
        A->>DB: INSERT grant se ainda não existe
        A-->>W: granted true / already_exists
    else negado
        A-->>W: is_error true
    end
```

## 5. Resources, Tools e Prompts

| Primitiva | Aplicação | Neste projeto |
|---|---|---|
| Tool | Executar operação | `lookup_dataset`, `grant_access` |
| Resource | Expor leitura por URI | `catalog://datasets` |
| Prompt | Template para aplicações com modelos | Intencionalmente não utilizado |

## 6. Laboratório de mudança de contrato

1. Execute `docker compose exec worker python /app/scripts/inspect_tools.py`.
2. Altere a anotação de `dataset_id: str` para `dataset_id: int` na tool do catálogo.
3. Recrie o serviço: `docker compose up -d --build catalog`.
4. Inspecione o schema novamente. Faça uma solicitação; observe o erro causado por tipo incompatível.
5. Reverta para `str`, reinicie e compare.

**Desafio:** crie a ferramenta `get_dataset_risk(dataset_id)` que retorna um `BaseModel` estruturado com `classification`, `requires_approval` e `reason`. Faça o worker descobrir a tool por `list_tools()` e usá-la.

**Critério de conclusão:** criar, descobrir, chamar, validar resultado e reproduzir um erro de contrato MCP, sem uma única chamada a LLM.
