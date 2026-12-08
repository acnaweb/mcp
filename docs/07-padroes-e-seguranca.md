# Módulo 07 — Padrões de engenharia, limites de segurança e evolução

## 1. Padrões presentes no laboratório

| Padrão | Onde aparece | Risco que reduz |
|---|---|---|
| Ports & Adapters (parcial) | `mcp_client.py` / `broker.py` | Acoplamento de domínio ao protocolo |
| Orchestrator | `worker.py` | Fluxos dispersos em serviços |
| State Machine | `requests.status` | Transições de negócio inválidas |
| Idempotent Consumer / Effect | `Idempotency-Key`, `UNIQUE` de grant | Duplicidade em repetição |
| Retry + DLQ (didático) | `worker.py` e filas AMQP | Falhas temporárias sem registro |
| CQRS leve | POST commands e GET queries | Separação de mudança e consulta |
| HITL durable | `WAITING_APPROVAL` + novo evento | Aprovação não bloqueia worker |
| Defense in Depth | `grant_access` checa regra também | Bypass de regra no orquestrador |
| Audit Trail | `audit` SQLite | Falta de rastreabilidade local |

## 2. Um problema intencional: dual-write

Na API ocorre:

```python
item = store.create_request(payload, idempotency_key)  # Transação SQLite
broker.send(event_for("request.created", item["id"]))  # Transação AMQP separada
```

Imagine o banco confirmar e o broker ficar indisponível. O processo foi criado, mas seu evento pode não existir. O problema é **persistir estado e publicar mensagem em dois sistemas sem transação atômica**.

**Evolução esperada: Transactional Outbox.**

```mermaid
sequenceDiagram
    participant API
    participant DB as Banco transacional
    participant P as Outbox Publisher
    participant MQ as RabbitMQ
    API->>DB: BEGIN
    API->>DB: INSERT requests
    API->>DB: INSERT outbox(event_id, payload)
    API->>DB: COMMIT
    API-->>API: 202 Accepted
    P->>DB: SELECT outbox ainda pendente
    P->>MQ: publicar evento
    MQ-->>P: publisher confirm
    P->>DB: marcar como publicado
```

A outbox oferece **publicação eventual recuperável**; ainda admite reentrega e, portanto, exige deduplicação no consumidor. A tabela outbox e o publicador não estão implementados nesta versão inicial: é um desafio avançado com critérios explícitos.

## 3. Idempotência não é exatamente-once

Se um evento for entregue duas vezes, o grant tem uma restrição de unicidade para não gerar duas concessões do mesmo `(principal, dataset_id)`. Mas essa defesa local **não significa** exatamente-once de ponta a ponta, nem garante que eventos e auditoria não se repitam.

Para cenários mais robustos, considere `processed_messages(consumer_id,event_id)`, transição CAS por versão, idempotency keys nas tools externas e transações locais.

## 4. Segurança: o que falta para produção

**Nunca** exponha este projeto como sistema real de acesso. O laboratório utiliza dados sintéticos, token fixo de aprovação e serviços sem OAuth. O MCP de escrita é acessível a outros containers da rede sem autenticação de serviço. A regra de concessão no servidor é uma defesa adicional, **não** substitui autenticação.

Evoluções necessárias:

- **OAuth/identidade de serviço:** cliente autenticado e autorização por tool, não apenas validação de payload.
- **Token audience/resource validation:** não aceitar tokens destinados a outros serviços.
- **Controle de risco:** autorização de acesso a datasets e aprovação não podem depender apenas de strings enviadas pelo usuário.
- **Segregação de funções:** impedir autoaprovação e exigir perfil/escopo específico de aprovador.
- **Inputs não confiáveis:** qualquer conteúdo recebido de tool ou broker precisa ser validado, mesmo em rede interna.
- **Least privilege:** tool somente de leitura no catálogo; tool de escrita separada.
- **Logs e sigilo:** não registrar senhas, tokens ou conteúdo sensível.
- **Transport security:** HTTPS e política de origem/host para acessos externos.
- **Timeout, rate limit e circuit breaker:** proteger contra latências e indisponibilidade.

## 5. MCP, A2A, filas e Tasks não são sinônimos

| Mecanismo | O que padroniza/entrega | Usar quando |
|---|---|---|
| MCP | Cliente acessa tools/resources/prompts | Integração com ferramentas |
| RabbitMQ/AMQP | Eventos assíncronos, entrega e ACK | Processos desacoplados |
| A2A ou contrato próprio | Interações entre agentes independentes | Delegação entre agentes |
| Workflow engine | Estados, timers, retries, compensação | Processos longos e complexos |
| MCP Tasks extension | Handles para tarefas de longa duração no protocolo | Cliente MCP precisa consultar um trabalho remoto |

O projeto implementa **o segundo e o primeiro** mecanismos e uma pequena **máquina de estados própria**. Não implementa um protocolo formal entre agentes, nem um workflow engine completo, nem a extensão Tasks do MCP.

## 6. Observabilidade e qualidade

- Logs: incluir `request_id` e `event_id`, latência e tool chamada (sem dados sensíveis).
- Métricas: taxa de aprovação/rejeição, tempo em `WAITING_APPROVAL`, retries, DLQ, taxa de erro MCP.
- Tracing distribuído: `traceparent` W3C/OpenTelemetry como evolução.
- Testes: regras puras, estados, contratos e integração com MCP, broker e banco.
- Schema evolution: use `schema_version`; considere compatibilidade e transformação de versões antigas.
- Resiliência: backoff com jitter e retry apenas para falhas transitórias.

## 7. Desafio arquitetural

Projete a migração de SQLite para PostgreSQL e inclua Transactional Outbox. Desenhe um sequence diagram para crash em três pontos: (1) após COMMIT, (2) após publicação mas antes de marcar outbox, (3) durante concessão. Explique onde deve haver idempotência.

**Critério de conclusão:** apresentar ao menos três invariantes, três ataques/falhas plausíveis e uma estratégia de mitigação para cada um.
