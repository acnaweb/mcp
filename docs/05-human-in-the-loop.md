# Módulo 05 — Human-in-the-Loop (HITL): suspender e retomar

## O problema

Um dataset financeiro restrito não deve receber acesso apenas porque um algoritmo decidiu. O software deve **solicitar uma aprovação humana**, registrar quem tomou a decisão, permitir rejeição, e retomar a execução em um momento posterior sem manter nenhuma conexão HTTP aberta.

## 1. Workflow persistente

```mermaid
sequenceDiagram
    autonumber
    actor U as Solicitante
    participant API
    participant DB as SQLite
    participant MQ as RabbitMQ
    participant W as Worker
    actor H as Aprovador
    U->>API: POST /requests (restricted_finance)
    API->>DB: RECEIVED
    API->>MQ: request.created
    API-->>U: 202 + request_id
    MQ->>W: request.created
    W->>W: consultar MCP + avaliar regra
    W->>DB: WAITING_APPROVAL
    W->>MQ: ACK
    Note over W,H: Nenhuma requisição HTTP permanece aberta
    H->>API: POST /requests/{id}/decision
    API->>API: validar token do laboratório
    API->>DB: gravar decisão (uma vez)
    API->>MQ: approval.decided
    API-->>H: 202
    MQ->>W: approval.decided
    W->>DB: consultar decisão atual
    alt approve
        W->>W: chamar MCP grant_access
        W->>DB: COMPLETED
    else reject
        W->>DB: REJECTED
    end
    W->>MQ: ACK
```

## 2. O que é diferente de um `input()` do Python?

No `input()` o programa fica esperando o teclado **no mesmo processo**. Neste laboratório, a aprovação é persistida no banco; o worker termina a primeira etapa, confirma a mensagem original e pode até ser reiniciado. Um **novo evento** reinicia o processo a partir do estado salvo. Isso é HITL durável na aplicação.

O protocolo MCP 2026 também oferece solicitação de input via **Multi Round-Trip Requests** (MRTR); **não** é o mecanismo usado aqui. MRTR representa uma interação de cliente/servidor do protocolo; o caso de negócio de aprovação durável pode exigir workflow state e coordenação externos ao MCP.

## 3. Experimento completo

```bash
# A partir do README, crie REQ_HIL. Primeiro, consulte o estado:
curl -sS "http://127.0.0.1:8080/requests/$REQ_HIL" | python3 -m json.tool

# Aprovador humano (credencial estática SOMENTE para aula)
curl -sS -i -X POST "http://127.0.0.1:8080/requests/$REQ_HIL/decision" \
  -H 'Content-Type: application/json' \
  -H 'X-Approval-Token: demo-approval-token' \
  -d '{"decision":"approve","approver":"gestor.lab"}'

# Acompanhe o resultado e trilha de auditoria:
curl -sS "http://127.0.0.1:8080/requests/$REQ_HIL/audit" | python3 -m json.tool
```

**Ponto essencial:** o header `X-Approval-Token` apenas demonstra um controle de acesso; o nome `approver` informado pelo usuário não é identidade verificada! Para produção, substituir por autenticação com identidade forte, RBAC/ABAC, segregação de funções e evidência auditável.

## 4. Três testes de segurança e integridade

1. **Sem token:** omita `X-Approval-Token`; esperado `403`.
2. **Dupla decisão:** aprove e tente rejeitar a mesma solicitação; esperado `409`.
3. **Bypass do orquestrador:** use uma tool MCP de concessão diretamente com `request_id` restrito e sem decisão; esperado `is_error=true`, pois a autorização também é verificada no servidor.

## 5. O que falta para uso corporativo?

- AuthN/AuthZ reais para solicitante e aprovador; não confiar em texto enviado em JSON.
- Separação de funções: solicitante não aprova sua própria solicitação.
- Políticas dependentes de custo, risco, área, classificação e prazo de validade.
- Expiração, revogação e lembretes de aprovação pendente.
- Auditoria imutável e assinada quando exigida pela organização.
- Outbox transacional: uma decisão pode estar gravada mesmo que a publicação de `approval.decided` falhe. Este projeto **não resolve** essa janela de falha; documenta-a.

## 6. Desafio orientado

Implemente `expires_at` em `requests`. Se o gestor não responder até a data-limite, um job periódico deve transicionar `WAITING_APPROVAL -> EXPIRED` sem criar grant. Não bloqueie worker nem use `sleep()` como espera por aprovação. Acrescente auditoria `approval.expired` e teste duas tentativas concorrentes de decisão/expiração.

**Critério de conclusão:** mostrar o mesmo request em `WAITING_APPROVAL`, reiniciar os serviços e, depois, concluir ou rejeitar a solicitação via um novo evento.
