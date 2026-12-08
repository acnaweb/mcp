# Módulo 02 — Projeto de arquitetura, responsabilidades e workflow

## Problema

Criar uma solicitação de acesso não pode depender de uma chamada HTTP que fica aberta até todas as verificações terminarem. Algumas solicitações precisam aguardar um gestor por minutos ou dias. A arquitetura deve permitir **estado persistente** e **retomada após a resposta humana**.

## 1. C4 simplificado de containers

```mermaid
flowchart TB
  USER[Solicitante] --> API[FastAPI - Comandos e Consultas]
  APPROVER[Aprovador] --> API
  API --> DB[(SQLite - Lab)]
  API --> MQ[(RabbitMQ)]
  MQ --> WORKER[Worker - Orquestrador]
  WORKER --> RULES[Motor de regras Python]
  WORKER --> CAT[MCP Catálogo]
  WORKER --> ACCESS[MCP Acesso]
  ACCESS --> DB
  WORKER --> DB
```

O catálogo é **um servidor MCP**, não outro agente deliberativo. O código `agents.py` contém três agentes determinísticos: `CatalogAgent` (consulta MCP), `PolicyAgent` (aplica regras) e `ProvisioningAgent` (executa via MCP). O worker é o **orquestrador** e também atua como consumidor de eventos.

## 2. Diagrama de sequência: caminho automático

```mermaid
sequenceDiagram
    autonumber
    actor User as Usuário
    participant API
    participant DB as SQLite
    participant Q as RabbitMQ
    participant W as Worker
    participant C as MCP Catálogo
    participant A as MCP Acesso
    User->>API: POST /requests + Idempotency-Key
    API->>DB: INSERT RECEIVED
    API->>Q: request.created
    API-->>User: 202 + request_id
    Q-->>W: Entrega request.created
    W->>DB: RECEIVED -> RUNNING
    W->>C: tools/call lookup_dataset
    C-->>W: classe public
    W->>W: evaluate(public) = automatico
    W->>A: tools/call grant_access
    A->>DB: validar politica + UPSERT grant
    A-->>W: granted true
    W->>DB: RUNNING -> COMPLETED
    W-->>Q: ACK
    User->>API: GET /requests/{id}
    API-->>User: COMPLETED
```

## 3. Máquina de estados

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> RUNNING: worker consumiu
    RUNNING --> COMPLETED: concessão confirmada
    RUNNING --> WAITING_APPROVAL: política restrita
    RUNNING --> REJECTED: política bloqueada
    WAITING_APPROVAL --> COMPLETED: gestor aprova + concessão
    WAITING_APPROVAL --> REJECTED: gestor rejeita
    RECEIVED --> ERROR: falha de publicação
    RUNNING --> ERROR: retry esgotado
    WAITING_APPROVAL --> ERROR: retry esgotado
    COMPLETED --> [*]
    REJECTED --> [*]
    ERROR --> [*]
```

**Invariantes de negócio:** `REJECTED` não pode gerar grant; uma solicitação `WAITING_APPROVAL` não pode ser aprovada duas vezes; acesso restrito só pode ser concedido após aprovação humana; a mesma pessoa/dataset não recebe grants duplicados.

## 4. Identificação: IDs diferentes resolvem problemas diferentes

- `request_id`: identidade do processo/instância do workflow.
- `event_id`: identidade de uma ocorrência de evento; diferente de `request_id`.
- `correlation_id`: campo de tracing, aqui igual a `request_id` para simplificação.
- `Idempotency-Key`: fornecida pelo cliente HTTP para evitar solicitações duplicadas.
- `grant_id`: identidade da concessão; pode ser reutilizada após uma chamada idempotente.

## 5. Exercício guiado

Inspecione:

```bash
sed -n '1,220p' src/app/api.py
sed -n '1,260p' src/app/worker.py
sed -n '1,240p' src/app/agents.py
sed -n '1,260p' src/app/store.py
```

Faça as seguintes análises:

1. Marque quais trechos são **command**, **query**, **event**, **state transition** e **tool invocation**.
2. Identifique onde o acesso é simulado e onde a decisão é validada novamente no servidor MCP de escrita.
3. Explique por que, depois de receber `202`, a API pode responder `RECEIVED` durante algum tempo.
4. Desenhe uma variante em que o catálogo está indisponível por 10 segundos.

## 6. Falha proposital

Pare o worker antes de enviar uma solicitação. Verifique que a API recebeu o comando, mas **não executou a concessão**. Suba o worker e confirme a transição no `GET` e na trilha de auditoria.

**Critério de conclusão:** identificar todos os estados possíveis e explicar por que a máquina de estados não mora dentro da conexão MCP.
