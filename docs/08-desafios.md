# Módulo 08 — Desafios progressivos baseados em situações reais

> Não use serviços externos pagos. Cada desafio exige: **problema → desenho Mermaid → código → teste feliz → teste de falha → evidência de logs/status → cleanup**. Pontuação sugerida: 100 pontos. O escopo usa dados sintéticos.

## Desafio 1 — Novo dataset e regra de negócio (5 pontos)

**Contexto:** o time criou `product_analytics` de classe `internal`. **Tarefa:** adicionar ao catálogo e testar o fluxo automático.

**Aceite:** `lookup_dataset` descobre o item; `GET /requests/{id}` termina `COMPLETED`; o grant é único; `pytest` passa.

## Desafio 2 — Contrato MCP versionado (10 pontos)

**Contexto:** uma nova equipe precisa consultar o risco de acesso sem conhecer a implementação interna. **Tarefa:** criar tool `get_dataset_risk(dataset_id)` com retorno Pydantic estruturado contendo `classification`, `allowed`, `requires_approval`, `reason`.

**Aceite:** `tools/list` exibe input/output schema, cliente Python usa `structured_content`, teste com dataset desconhecido falha de forma segura.

## Desafio 3 — Múltiplos agentes de decisão (10 pontos)

**Contexto:** segurança introduziu uma regra adicional: um dataset restrito requer justificativa de ao menos 30 caracteres. **Tarefa:** evoluir as classes existentes `CatalogAgent`, `PolicyAgent` e `ProvisioningAgent` para aplicar a nova regra e registrar decisões; manter a orquestração sem LLM.

**Aceite:** contrato de cada agente definido; diagrama de sequência; justificativas curtas produzem `REJECTED`; não há código de concessão no agente de regras.

## Desafio 4 — Evento v2 e contrato retrocompatível (10 pontos)

**Contexto:** governança exige `tenant_id` em todas as solicitações futuras. **Tarefa:** criar `schema_version=2` com `tenant_id`, manter compatibilidade de eventos v1 e rejeitar versões desconhecidas.

**Aceite:** testes para v1/v2; consumidor não muda sem autorização a semântica dos eventos antigos; documentar versionamento.

## Desafio 5 — Retry com backoff em RabbitMQ (10 pontos)

**Contexto:** o catálogo fica indisponível intermitentemente. **Tarefa:** retirar `time.sleep` do worker e adotar retry com TTL/DLX ou filas atrasadas configuradas por filas/exchanges, mantendo ACK correto.

**Aceite:** `attempt` cresce, não existe busy-loop, falhas repetidas vão para DLQ, erro transitório pode se recuperar.

## Desafio 6 — Replay controlado da DLQ (10 pontos)

**Contexto:** operações restabeleceu um serviço; alguns requests estão `ERROR`. **Tarefa:** construir comando administrativo `replay(request_id)` protegido e auditado.

**Aceite:** reset explícito de estado com CAS; nova identidade de evento; repetição não gera grants duplicados; autorização exigida; logs com motivo.

## Desafio 7 — Aprovação com expiração e segregação (10 pontos)

**Contexto:** risco exige que toda aprovação expire em 24 horas e não seja feita pelo próprio solicitante. **Tarefa:** adicionar `expires_at`, `EXPIRED`, expiração agendada e validação da identidade autenticada do gestor.

**Aceite:** 24h sem decisão implica `EXPIRED`; resposta após expiração resulta `409`; sem autoaprovação; log de auditoria.

## Desafio 8 — Transactional Outbox (15 pontos)

**Contexto:** há falha entre `INSERT requests` e `broker.send`. **Tarefa:** criar `outbox` no mesmo banco, publicar em processo separado com confirmação, marcar envio e deduplicar no consumidor.

**Aceite:** teste de crash após COMMIT recupera mensagem; teste de crash após publish tolera duplicidade sem dupla concessão; documentação de limites.

## Desafio 9 — Observabilidade com OpenTelemetry (10 pontos)

**Contexto:** o suporte não sabe qual etapa atrasou. **Tarefa:** rastrear tempo entre `request.created`, consulta MCP, aprovação e grant, com `correlation_id`.

**Aceite:** logs estruturados, histogramas/counters e pelo menos um trace de ponta a ponta em ferramenta local ou exportável.

## Desafio 10 — Nova aplicação: requisição de criação de bucket (10 pontos)

**Contexto:** a plataforma cloud recebeu solicitações para criar buckets. **Tarefa:** reutilizar arquitetura e trocar tools por `validate_bucket_request` e `simulate_create_bucket`.

**Regras:** nomes únicos; `public_access=false`; bucket de produção requer aprovação humana; criação não executa em cloud real.

**Aceite:** novo diagrama, JSON de solicitação, pelo menos três testes de política, fila funcionando, rejeição de bucket inseguro e concessão idempotente.

## Desafio bônus — Debate de arquitetura

Compare esta solução com um workflow engine (Temporal/Argo Workflows) e com um protocolo agente-a-agente. Em que momento a máquina de estados local se torna complexa demais? O que MCP oferece que uma REST API convencional não oferece diretamente (descoberta e contratos padronizados de tools/resources) e o que MCP **não** oferece?

## Rubrica para correção didática

| Eixo | Peso |
|---|---:|
| Diagramas e explicação de responsabilidades | 20% |
| Código correto e contratos | 30% |
| Teste de fluxo feliz e falhas | 20% |
| Assincronismo, retry e idempotência | 20% |
| README de execução, logs e cleanup | 10% |
