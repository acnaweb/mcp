# Módulo 01 — O que são agentes, MCP e ferramentas?

## Situação-problema

Uma equipe quer automatizar solicitações de acesso a datasets. Existem APIs, regras e gestores, mas não existe uma maneira padronizada de **descobrir** ações oferecidas por diferentes serviços. Queremos permitir que um coordenador de processos chame ferramentas por contratos conhecidos, sem introduzir LLMs.

## 1. Conceitos fundamentais

- **Agente determinístico:** software orientado a uma meta, com decisão explícita, estado e ações. Não é equivalente a um chatbot e não precisa de LLM.
- **MCP Host:** aplicação que coordena a interação MCP. Neste laboratório, o orquestrador cumpre papel análogo ao host, mantendo clients para serviços diferentes.
- **MCP Client:** implementação cliente do protocolo, dedicada a alcançar um servidor; `from mcp import Client`.
- **MCP Server:** expõe tools, resources e opcionalmente prompts.
- **Tool:** uma operação executável (ação ou consulta). Ex.: `lookup_dataset(dataset_id)`.
- **Resource:** conteúdo identificado por uma URI. Ex.: `catalog://datasets`.
- **Prompt:** modelo reutilizável de interação, não usado aqui porque não temos LLM.
- **JSON-RPC:** envelope de requisições/respostas em transporte MCP.
- **Broker:** transfere mensagens de negócio entre produtores e consumidores; não é MCP.

```mermaid
flowchart TB
  subgraph Host[Orquestrador determinístico - Host]
    POL[Regras if/else]
    C1[MCP Client Catálogo]
    C2[MCP Client Acesso]
  end
  C1 -->|Streamable HTTP / JSON-RPC| S1[MCP Server Catálogo]
  C2 -->|Streamable HTTP / JSON-RPC| S2[MCP Server Acesso]
  POL --> C1
  POL --> C2
  BROKER[(RabbitMQ)] --> Host
```

### Qual papel cabe a cada tecnologia?

| Necessidade | Solução aqui | O que não resolve |
|---|---|---|
| Descobrir tools e seus schemas | MCP | Não orquestra workflow |
| Chamar uma operação tipada | MCP | Não garante transação entre serviços |
| Persistir estado do processo | SQLite | Não entrega mensagens |
| Desacoplar chamadas no tempo | RabbitMQ | Não define contratos MCP |
| Decidir ações | Regras Python | Não aprende sozinho |
| Pedir consentimento humano | API + máquina de estados | Não é autorização corporativa robusta |

## 2. MCP 2026-07-28: atenção a materiais desatualizados

A versão 2026-07-28 tornou o núcleo **stateless** e passou a usar metadata por requisição. O `server/discover` pode ser usado para explorar capacidades; o handshake `initialize` de versões anteriores não é o fluxo exigido nessa versão. Streamable HTTP usa POST e cabeçalhos de roteamento para método/tool. O SDK oficial implementa estes detalhes automaticamente.

### Exemplo conceitual do payload JSON-RPC atual

```http
POST /mcp HTTP/1.1
Content-Type: application/json
MCP-Protocol-Version: 2026-07-28
Mcp-Method: tools/call
Mcp-Name: lookup_dataset
```

```json
{
  "jsonrpc": "2.0",
  "id": "req-014",
  "method": "tools/call",
  "params": {
    "name": "lookup_dataset",
    "arguments": {"dataset_id": "restricted_finance"},
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {
        "name": "lab-worker", "version": "1.0.0"
      },
      "io.modelcontextprotocol/clientCapabilities": {}
    }
  }
}
```

> Este JSON é **ilustrativo**, para inspecionar os conceitos. Use o SDK, que cuida de metadata, headers e negociação. Não envie manualmente um `curl` com apenas este exemplo em um servidor real sem validar os requisitos adicionais da versão usada.

### O que observar em uma resposta de tool?

- `result.content`: blocos textuais/mídia, úteis para modelos e interfaces.
- `result.structured_content`: objeto JSON para aplicação convencional.
- `result.is_error`: indica falha de tool; uma chamada pode retornar sem lançar exceção Python.

## 3. Laboratório de inspeção

```bash
docker compose up --build -d
docker compose exec worker python /app/scripts/inspect_tools.py
```

Inspecione os nomes, descrições e `input_schema`. Depois, abra `src/app/mcp_catalog.py` e correlacione a função Python com a descrição da ferramenta descoberta no MCP.

## 4. Quebrar, investigar e corrigir

1. Troque o nome `lookup_dataset` por `lookup_data` somente no worker.
2. Rode o cenário automático; o resultado deverá falhar e sofrer retries até `ERROR`.
3. Veja `docker compose logs worker`; identifique a causa: **contrato do nome da tool**.
4. Corrija o nome ou introduza um adapter de compatibilidade e reconstrua os containers.

**Perguntas:** MCP é sinônimo de LLM? É possível usar STDIO em vez de HTTP? Quem decide a ordem das tools? Quais diferenças entre `tools/list` e `tools/call`?

**Critério de conclusão:** você consegue descrever cada participante, chamar duas tools distintas e explicar por que o broker não é uma tool MCP.
