# Agentes com MCP — sem LLM (laboratório executável)

> **Objetivo:** aprender a construir, orquestrar, testar e dockerizar agentes determinísticos que usam **Model Context Protocol (MCP)** para invocar ferramentas, **RabbitMQ** para trabalho assíncrono e **Human-in-the-Loop (HITL)** para aprovação de ações sensíveis.
>
> **Data de referência:** dezembro de 2026. **Especificação:** MCP `2026-07-28`; **SDK:** Python `mcp` v2.x. **Não há LLM, embeddings, chave de API ou serviço pago.**

## O que significa "agente" neste curso?

Um agente é uma **unidade de software orientada a um objetivo com estado, decisão e ação**. Aqui, as decisões são `if/else` e tabelas de regras explícitas. Um **MCP server não é automaticamente um agente**: ele expõe ferramentas e dados. O **orquestrador** encadeia `CatalogAgent`, `PolicyAgent` e `ProvisioningAgent`; **os workers** processam eventos; os **clientes MCP** chamam as ferramentas. Esta separação evita confundir MCP com A2A, filas, BPMN ou frameworks de agentes.

**Cenário real simplificado:** acesso a datasets em uma plataforma de dados. O usuário faz uma solicitação; o catálogo identifica a classe do dado; a política decide; o acesso é concedido automaticamente, recusado ou encaminhado para um aprovador humano. O provisionamento é **simulado em SQLite**, sem conectar-se a cloud nem a IAM corporativo.

| Dataset sintético | Classe | Decisão |
|---|---|---|
| `open_sales` | `public` | Aprovação automática |
| `internal_ops` | `internal` | Aprovação automática |
| `restricted_finance` | `restricted` | Aguarda aprovação humana |
| `confidential_hr` | `confidential` | Rejeição automática |
| qualquer outro | desconhecida | Rejeição automática |

## Arquitetura funcional

```mermaid
flowchart LR
  U[Usuário / curl] -->|HTTP POST| API[API de solicitações]
  API --> DB[(SQLite)]
  API -->|evento request.created| MQ[(RabbitMQ)]
  H[Aprovador humano] -->|HTTP POST decision| API
  MQ --> W[Worker / Orquestrador]
  W --> R[Agente de Regras]
  W -->|MCP Client| MC[MCP Server: Catálogo]
  W -->|MCP Client| MA[MCP Server: Acesso]
  MA --> DB
  W --> DB
  API -->|GET status/audit| U
```

### Componentes e responsabilidades

| Componente | Tecnologia | Responsabilidade |
|---|---|---|
| API | FastAPI | Receber solicitações, validar dados e registrar decisões humanas |
| Broker | RabbitMQ | Entregar eventos ao worker com ACK e filas duráveis |
| Worker | Python + Pika | Orquestrar estado, retries e chamadas às tools MCP |
| Regras | Python puro | Decidir automaticamente sem LLM |
| Servidor MCP Catálogo | SDK MCP v2 | Expor `lookup_dataset` e `catalog://datasets` |
| Servidor MCP Acesso | SDK MCP v2 | Expor `grant_access` com validação no servidor |
| Banco de laboratório | SQLite | Estado do workflow, concessões simuladas e auditoria |

## Pré-requisitos

- Docker Engine com plugin Compose (`docker compose version`), com capacidade de baixar imagens.
- `curl` e Python 3 no host para os exemplos de shell (ou utilize o Python do container).
- Opcional: Python 3.11+ e `pytest` para testes fora do Docker.
- Portas livres: `127.0.0.1:8080` (API), `127.0.0.1:15672` (RabbitMQ UI).

## 1. Executar o laboratório

Na pasta raiz do repositório:

```bash
cp .env.example .env
# Use apenas em sua máquina de desenvolvimento.
docker compose up --build -d
docker compose ps
docker compose logs -f worker catalog access
```

Em outro terminal, teste a API e o Swagger:

```bash
curl -sS http://127.0.0.1:8080/health
# Documentação: http://127.0.0.1:8080/docs
# RabbitMQ Management: http://127.0.0.1:15672 (lab / lab-only)
```

O startup da fila é aguardado via healthcheck; os clientes MCP são usados pelo worker quando os servidores estiverem acessíveis. Se a primeira tentativa MCP ocorrer antes de estarem prontos, a política de retry reagendará a mensagem.

## 2. Cenário A — aprovação automática

```bash
REQ_AUTO=$(curl -fsS -X POST http://127.0.0.1:8080/requests \
  -H 'Content-Type: application/json' \
  -H "Idempotency-Key: auto-$(date +%s)" \
  --data-binary @samples/request_auto.json \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["request_id"])')

echo "Request ID: $REQ_AUTO"
curl -sS "http://127.0.0.1:8080/requests/$REQ_AUTO" | python3 -m json.tool
curl -sS "http://127.0.0.1:8080/requests/$REQ_AUTO/grants" | python3 -m json.tool
curl -sS "http://127.0.0.1:8080/requests/$REQ_AUTO/audit" | python3 -m json.tool
```

**Esperado após o processamento:** `COMPLETED`, com exatamente uma concessão; `POST /requests` retorna imediatamente `202 Accepted`, sem aguardar o worker. Caso ainda mostre `RECEIVED`/`RUNNING`, repita o GET.

## 3. Cenário B — Human-in-the-Loop

```bash
REQ_HIL=$(curl -fsS -X POST http://127.0.0.1:8080/requests \
  -H 'Content-Type: application/json' \
  -H "Idempotency-Key: hil-$(date +%s)" \
  --data-binary @samples/request_hil.json \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["request_id"])')

echo "Request ID: $REQ_HIL"
curl -sS "http://127.0.0.1:8080/requests/$REQ_HIL" | python3 -m json.tool
# Aguarde a transição para WAITING_APPROVAL antes de decidir.

curl -sS -X POST "http://127.0.0.1:8080/requests/$REQ_HIL/decision" \
  -H 'Content-Type: application/json' \
  -H 'X-Approval-Token: demo-approval-token' \
  -d '{"decision":"approve","approver":"gestor.lab"}' | python3 -m json.tool

curl -sS "http://127.0.0.1:8080/requests/$REQ_HIL" | python3 -m json.tool
curl -sS "http://127.0.0.1:8080/requests/$REQ_HIL/grants" | python3 -m json.tool
```

**Esperado:** `WAITING_APPROVAL` antes da decisão e `COMPLETED` após a mensagem `approval.decided`. A API **não retoma o workflow diretamente**: publica um novo evento e o worker faz a retomada. Para testar rejeição, faça outro pedido e mande `"decision":"reject"`; o resultado será `REJECTED` sem concessão.

## 4. Cenário C — bloqueio por política

```bash
REQ_DENIED=$(curl -fsS -X POST http://127.0.0.1:8080/requests \
  -H 'Content-Type: application/json' \
  -H "Idempotency-Key: denied-$(date +%s)" \
  --data-binary @samples/request_denied.json \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["request_id"])')

curl -sS "http://127.0.0.1:8080/requests/$REQ_DENIED" | python3 -m json.tool
```

**Esperado:** `REJECTED`. Não existe bypass via aprovação humana para o dataset confidencial no fluxo normal.

## 5. Explorar MCP sem LLM

O client no worker chama diretamente os MCP servers. Veja os schemas das ferramentas por `tools/list`:

```bash
docker compose exec worker python /app/scripts/inspect_tools.py
```

A implementação dos servidores usa `MCPServer` e a dos clientes usa `Client`, ambos do **SDK Python oficial v2**. `result.structured_content` é consumido como JSON estruturado; falhas de tools exigem verificar `result.is_error`. Consulte [03 — MCP na prática](docs/03-mcp-na-pratica.md).

## 6. Experimentar assíncrono e falhas

```bash
# Acompanhe entrega e logs de worker
docker compose logs --tail 100 -f worker

# Para o worker; a API continua aceitando pedidos.
docker compose stop worker
# Envie um pedido novo e observe que permanece RECEIVED.
# Reinicie e observe que os pedidos são retomados.
docker compose start worker

# Reinicie o servidor MCP de catálogo durante o consumo.
docker compose restart catalog
# Observe retries, política de erro e fila de dead letters.
```

**Atenção:** A fila é durável e usa mensagens persistentes, mas isso não torna o banco e a publicação atômicos. O projeto apresenta deliberadamente o problema de **dual-write** para evoluir para o padrão Transactional Outbox (desafio avançado). Não use como serviço de autorização real.

## 7. Testar e inspecionar

```bash
# Não requer broker nem servidores MCP; testes rápidos de domínio.
docker compose run --rm --no-deps --entrypoint sh worker -c 'cd /app && PYTHONPATH=src pytest -q'
# OU no host, se as dependências de teste estiverem instaladas:
PYTHONPATH=src python3 -m pytest -q

# Serviços e saída
docker compose ps
docker compose logs --tail 80 worker

# Abrir gerenciamento da fila no navegador: http://127.0.0.1:15672
# Login: lab / lab-only
```

## 8. Desligar e limpar

```bash
docker compose down        # preserva o estado do volume
# Destrói dados de solicitação, histórico e concessões simuladas:
docker compose down -v
```

## Estrutura do repositório

```text
mcp-agentes-sem-llm/
├── README.md                      # laboratório e roteiro
├── compose.yaml                   # 5 serviços Docker (API, worker, 2 MCP, RabbitMQ)
├── Dockerfile                     # imagem Python compartilhada
├── requirements.txt               # SDK MCP v2 + stack
├── .env.example
├── src/app/
│   ├── api.py                     # API REST + decisão humana
│   ├── worker.py                  # orquestração, estados e retries
│   ├── mcp_catalog.py             # MCP server de consulta
│   ├── mcp_access.py              # MCP server de ação
│   ├── mcp_client.py              # adapter MCP v2
│   ├── agents.py                  # 3 agentes determinísticos
│   ├── policy.py                  # decisão determinística
│   ├── broker.py                  # AMQP + payload de eventos
│   ├── contracts.py               # schemas Pydantic
│   └── store.py                   # estado, grants e trilha de auditoria
├── samples/                       # payloads reais simplificados
├── scripts/                       # inspeção de tools e demo
├── tests/                         # 13 testes de domínio
└── docs/
    ├── 01-fundamentos.md
    ├── 02-arquitetura.md
    ├── 03-mcp-na-pratica.md
    ├── 04-mensagens-assincronismo.md
    ├── 05-human-in-the-loop.md
    ├── 06-docker-e-operacao.md
    ├── 07-padroes-e-seguranca.md
    ├── 08-desafios.md
    └── 09-respostas-orientadoras.md
```

## Trilha didática — 9 módulos / sugestão de 24 horas

| Módulo | Horas | Produto esperado |
|---|---:|---|
| [01. Conceitos e MCP](docs/01-fundamentos.md) | 2 | Compreender contrato e participantes |
| [02. Arquitetura e agentes](docs/02-arquitetura.md) | 3 | Diagramar responsabilidades e estados |
| [03. MCP em Python](docs/03-mcp-na-pratica.md) | 4 | Criar tool, conectar client e validar schemas |
| [04. Mensagens e processos assíncronos](docs/04-mensagens-assincronismo.md) | 4 | Publicar, consumir, confirmar e reprocessar |
| [05. Human-in-the-Loop](docs/05-human-in-the-loop.md) | 3 | Suspender, decidir e retomar workflow |
| [06. Docker e troubleshooting](docs/06-docker-e-operacao.md) | 2 | Subir serviços, observar e quebrar fluxos |
| [07. Padrões, segurança e qualidade](docs/07-padroes-e-seguranca.md) | 2 | Identificar limites e melhorias de produção |
| [08. Desafios integradores](docs/08-desafios.md) | 3 | Evoluir o código e provar critérios |
| [09. Respostas orientadoras](docs/09-respostas-orientadoras.md) | 1 | Conferir decisões e trade-offs |

**Padrão de cada módulo:** conceito → criar → inspecionar → testar → quebrar → diagnosticar → corrigir → desafios → critérios de conclusão. O projeto é intencionalmente menor que uma plataforma de produção: foco em relações entre componentes, não em infraestrutura complexa.

## Versões, escopo e limitações declaradas

- MCP 2026-07-28 aposentou o handshake obrigatório `initialize` e o cabeçalho `Mcp-Session-Id` do núcleo do protocolo. Chamadas têm metadata de versão e capacidades. Use exemplos atuais do SDK v2, não tutoriais antigos v1.
- Este projeto **não usa** a extensão MCP Tasks para execução durável: as tarefas duráveis são **eventos de aplicação no RabbitMQ + estado em SQLite**; são mecanismos distintos.
- SQLite em volume compartilhado, RabbitMQ com senha de laboratório, token estático e ausência de RBAC/OAuth são escolhas **didáticas, não configurações de produção**.
- `mcp>=2,<3` segue a linha oficial atual. Para reproduzibilidade estrita em equipes, gere e comite lockfile após validar sua versão (`uv lock` ou processo equivalente).
- Testes de domínio executam offline; a integração de containers requer Docker e download das imagens/dependências. Em ambientes sem Docker, **não** é possível afirmar que o teste end-to-end passou.

## Fontes oficiais

1. [MCP Specification 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28)
2. [MCP — Architecture](https://modelcontextprotocol.io/docs/learn/architecture)
3. [MCP Python SDK oficial](https://github.com/modelcontextprotocol/python-sdk)
4. [MCP Python SDK — Client](https://py.sdk.modelcontextprotocol.io/client/)
5. [MCP Python SDK — Structured Output](https://py.sdk.modelcontextprotocol.io/servers/structured-output/)
6. [MCP Security Best Practices](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices)
7. [RabbitMQ tutorials — Python](https://www.rabbitmq.com/tutorials/tutorial-two-python)
8. [OWASP MCP Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet)
