# Módulo 04 — Payloads, filas, processos assíncronos e retries

## Caso: processo precisa continuar mesmo com API encerrada

Uma solicitação pode levar tempo e depender de pessoas. A API precisa responder `202 Accepted` rapidamente; um worker consumirá o comando de forma desacoplada. **Async** neste laboratório é uma propriedade arquitetural de filas e workers, não apenas o uso da palavra-chave `async` do Python.

## 1. Envelope de evento de negócio (AMQP)

```json
{
  "event_id": "52e722af-b8aa-499d-9b76-8728d96841c0",
  "event_type": "request.created",
  "schema_version": 1,
  "correlation_id": "a3b38886-b6ce-488e-beb6-4c0dfdb04b9d",
  "occurred_at": "2026-12-08T16:50:00+00:00",
  "attempt": 0,
  "data": {
    "request_id": "a3b38886-b6ce-488e-beb6-4c0dfdb04b9d"
  }
}
```

Os UUIDs e a hora são **exemplos**. No código, são gerados automaticamente. Enviamos um `request_id`, não uma cópia integral da solicitação, evitando carregar dados desnecessários e permitindo que o worker consulte estado atualizado.

| Campo | Finalidade |
|---|---|
| `event_id` | Rastrear uma entrega de evento |
| `event_type` | Roteamento para o comportamento |
| `schema_version` | Evolução de contratos |
| `correlation_id` | Unir logs de vários serviços |
| `occurred_at` | Registrar quando o evento nasceu |
| `attempt` | Número de tentativas já realizadas |
| `data.request_id` | Apontar para o estado persistido |

## 2. ACK, reentrega e idempotência

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant W as Worker
    participant MCP as MCP Server
    Q->>W: entrega evento
    W->>MCP: invoke tool
    alt sucesso
        MCP-->>W: resposta
        W->>Q: ACK
    else falha temporária
        MCP--xW: exceção / is_error
        W->>Q: republicar com attempt+1
        W->>Q: ACK original
    else falha terminal (3 tentativas)
        W->>Q: publicar em access.dlq
        W->>Q: ACK original
    end
```

**Semântica praticada:** aproximação de **at-least-once** na fila de trabalho. Uma execução pode ser repetida. A operação de concessão usa `UNIQUE(principal, dataset_id)` para tornar o efeito idempotente. O consumer só envia ACK após a execução ou após republicação confirmada.

**Limite didático importante:** há janelas de falha entre persistir/confirmar operações. O código não oferece exatamente-once de ponta a ponta. A publicação de eventos e a persistência SQLite ainda não formam uma transação única. O SDK MCP também não substitui um broker.

## 3. Inspecionar mensagens

Acesse RabbitMQ Management em `http://127.0.0.1:15672` com usuário `lab` e senha `lab-only`. Procure pelas filas:

- `access.work`: solicitações a consumir.
- `access.dlq`: mensagens após falhas repetidas.

No worker, `basic_qos(prefetch_count=1)` limita a uma entrega não confirmada em andamento, por consumidor. `delivery_mode=2` publica mensagens persistentes em filas declaradas `durable=True`.

## 4. Experimento: falha temporária

```bash
# Pare o catálogo; pedidos serão tentados e podem ir para a DLQ.
docker compose stop catalog
# Envie uma solicitação nova a partir do README.
docker compose logs --tail=100 -f worker
# Suba novamente.
docker compose start catalog
```

**Observar:** a indisponibilidade não deve causar concessão silenciosa. Se as três tentativas forem esgotadas, a solicitação vai para `ERROR` e a mensagem para `access.dlq`. **O laboratório não redirige automaticamente a DLQ para consumo**; crie o replay como desafio com validação de estado.

## 5. Quebrar e corrigir

**Experimento A:** remova temporariamente `delivery_mode=2` de `broker.py`. Explique o que muda em um reinício do broker (não dependa de uma perda real de dados para compreender).

**Experimento B:** desative `UNIQUE(principal, dataset_id)` em ambiente de teste e imagine a queda após `INSERT grant`, antes do ACK. Quais efeitos aparecem ao repetir a mensagem?

**Experimento C:** marque `attempt` por consumidor e implemente `backoff` via TTL + dead-letter exchange em vez de `time.sleep`, que hoje bloqueia o worker temporariamente.

## 6. Perguntas de fixação

1. `async def` é suficiente para criar um processo assíncrono distribuído?
2. `202 Accepted` garante que o processamento terminou?
3. ACK confirma qual garantia: processamento do negócio, recebimento ou apenas tratamento pelo consumidor?
4. Qual diferença entre `event_id`, `request_id` e `correlation_id`?
5. Qual problema o padrão **Outbox** resolve?

**Critério de conclusão:** demonstrar um evento durável, um replay conceitual, um retry com tentativas, e uma ação idempotente.
