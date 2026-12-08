# Módulo 09 — Respostas orientadoras e critérios de raciocínio

> Esta seção apresenta **direções de solução**, não implementações completas dos dez desafios. O objetivo é permitir autoavaliação sem retirar o trabalho de engenharia.

## Perguntas essenciais

**1. MCP necessita de LLM?** Não. O client pode ser um programa Python comum; `list_tools()` descobre ações e `call_tool()` as executa. O LLM é um possível consumidor de tools, não um pré-requisito do protocolo.

**2. MCP substitui o RabbitMQ?** Não. MCP oferece interoperabilidade de ferramentas e dados. Um broker implementa entrega assíncrona, desacoplamento temporal e acknowledgements. Ambos são complementares.

**3. Quando um agente termina?** Ao cumprir uma transição de responsabilidade. Um agente determinístico não precisa manter um processo aberto enquanto espera um humano; o worker pode encerrar o consumo, salvar `WAITING_APPROVAL` e retomar com outro evento.

**4. `202` significa que o grant existe?** Não; apenas que o pedido foi aceito para processamento. É preciso consultar `GET /requests/{id}` e/ou `/grants`.

**5. `async def` é igual a processo assíncrono distribuído?** Não. `async def` descreve concorrência cooperativa em um runtime; broker + worker + estado persistente oferecem desacoplamento entre processos e no tempo.

**6. Por que precisamos de idempotência?** Mensagens podem ser reentregues por erros e falhas antes do ACK. A mesma tool pode ser chamada novamente; sem unicidade/controle, efeitos de escrita podem duplicar.

**7. Por que o servidor MCP de acesso valida a regra novamente?** O worker não é fronteira de segurança suficiente. Uma tool de escrita deve conferir a autorização no lado que executa a operação, independentemente do fluxo que a chamou.

**8. Qual diferença de erro da tool e erro de transporte?** O SDK pode retornar `is_error=True` em uma resposta MCP válida; uma queda de rede pode lançar exceção Python. O worker trata ambos como falhas, mas classificações de retry devem ser aprimoradas.

**9. Como evitar o dual-write?** Registre domínio + outbox na mesma transação do banco. Depois publique a outbox com confirmação e marque envio. O consumidor continua precisando lidar com reentrega e idempotência.

**10. Como lidar com aprovação humana corporativa?** Autenticação forte, autorização do aprovador, segregação de funções, auditoria, expiração, notificação e política de consentimento. O token de laboratório não atende a esses requisitos.

## Dicas por desafio

| Desafio | Direção de solução |
|---|---|
| 1 | Adicione dataset a `policy.DATASETS` e teste casos `internal` |
| 2 | Declare `class Risk(BaseModel)` e retorne o modelo de uma tool; verifique `output_schema` |
| 3 | Evolua `agents.py`, mantendo a orquestração em `worker.py` |
| 4 | Use modelos discriminados por versão; não reinterprete silenciosamente v1 |
| 5 | Configure filas de retry com TTL e `x-dead-letter-exchange`, evitando bloqueio de consumidor |
| 6 | Restrinja replay a `ERROR`; garanta audit + CAS e nova publicação com novo `event_id` |
| 7 | Guarde deadline e identidade autenticada; rotina de expiração deve competir atomicamente com a decisão |
| 8 | Banco e outbox no mesmo `BEGIN/COMMIT`; publisher recebe confirmação e marca envio; dedup na borda |
| 9 | Propague `correlation_id`; registre durações e riscos de cardinalidade de labels |
| 10 | Reaproveite arquitetura e troque apenas contratos/políticas/tools; teste rejeição de acesso público |

## Resposta arquitetural: quando usar cada mecanismo?

```mermaid
flowchart TB
  START[Preciso automatizar uma etapa?] --> CH{Precisa descobrir ferramentas via contrato comum?}
  CH -->|Sim| MCP[MCP Client + Server]
  CH -->|Nao| API[Função ou API convencional]
  MCP --> Q{Precisa continuar depois / reprocessar?}
  API --> Q
  Q -->|Sim| MQ[Broker + Worker + Estado]
  Q -->|Nao| SYNC[Chamada síncrona suficiente]
  MQ --> H{Precisa de decisão humana?}
  H -->|Sim| HITL[Persistir estado + receber decisão + retomar]
  H -->|Nao| END[Concluir com ação idempotente]
  HITL --> END
```

## Checklist de autoavaliação

- [ ] Sei distinguir MCP transport de broker de eventos.
- [ ] Consigo interpretar um `tools/call` JSON-RPC e um evento AMQP.
- [ ] Sei localizar a regra que aprova/bloqueia cada dataset.
- [ ] Consigo reproduzir e explicar `WAITING_APPROVAL`.
- [ ] Sei mostrar uma mensagem em `access.dlq`.
- [ ] Sei por que grant e publicação não são exatamente-once.
- [ ] Sei construir e rodar o projeto via Docker Compose.
- [ ] Sei explicar os limites de segurança e o próximo passo de produção.
