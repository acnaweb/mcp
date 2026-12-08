# Módulo 06 — Docker Compose, inspeção e troubleshooting

## 1. O problema de deploy

Os mesmos componentes precisam rodar isolados e trocar mensagens. Processos locais têm dependências, portas e versões distintas. Docker Compose define como inicializá-los e como se descobrem por nomes DNS internos (`catalog`, `access`, `rabbitmq`).

```mermaid
flowchart TB
  subgraph Network[Docker Compose - rede padrão interna]
    API[api:8080]
    W[worker]
    C[catalog:8000 MCP]
    A[access:8000 MCP]
    MQ[rabbitmq:5672]
    VOL[(volume app-data)]
    API --> MQ
    MQ --> W
    W --> C
    W --> A
    API --> VOL
    W --> VOL
    A --> VOL
  end
  HOST[Host local] -->|127.0.0.1:8080| API
  HOST -->|127.0.0.1:15672| MQ
```

Os servidores MCP **não expõem portas ao host**. Só são chamados dentro da rede Docker. O volume `app-data` mantém o SQLite. O RabbitMQ tem filas duráveis e um volume próprio (`rabbit-data`) para manter mensagens persistidas entre recriações comuns; `docker compose down -v` remove também esse volume.

## 2. Comandos essenciais

```bash
# Construir e subir todos os serviços
docker compose up --build -d

# Verificar funcionamento
docker compose ps
docker compose logs --tail 80 api worker catalog access

# Inspecionar a rede e descoberta do DNS
docker compose exec worker python -c 'import socket; print(socket.gethostbyname("catalog"))'

# Ver tools realmente expostas pelo catálogo e servidor de acesso
docker compose exec worker python /app/scripts/inspect_tools.py

# Acompanhar worker e evento
docker compose logs -f worker

# Recriar apenas o catálogo após alteração do código
docker compose up -d --build catalog

# Finalizar preservando dados
docker compose down

# Finalizar e apagar estado do laboratório
docker compose down -v
```

## 3. Experimentos de falha controlada

| Falha simulada | Como produzir | Efeito esperado | O que investigar |
|---|---|---|---|
| Worker parado | `docker compose stop worker` | API recebe; pedido não avança | fila `access.work`, status `RECEIVED` |
| Catálogo parado | `docker compose stop catalog` | MCP falha, retry e possivelmente DLQ | logs worker, `attempt` |
| Acesso parado | `docker compose stop access` | sem concessão confirmada | status e DLQ |
| Aprovação sem token | omitir header | HTTP `403` | validação na API |
| Aprovação duplicada | repetir POST | HTTP `409` | comparação de estado |
| Dataset inexistente | `dataset_id: ghost_data` | `REJECTED` | política fail-closed |

## 4. Checklist de diagnóstico

1. `docker compose ps`: os containers estão executando?
2. `docker compose logs worker`: houve erro de rede, de contrato ou de política?
3. RabbitMQ UI: `access.work` tem mensagens prontas ou não confirmadas? Há mensagens em `access.dlq`?
4. `GET /requests/{id}`: qual estado persistido?
5. `GET /requests/{id}/audit`: qual foi a última transição?
6. Tool MCP responde ao `tools/list`? O schema mudou?
7. Ambiente do worker tem URLs `http://catalog:8000/mcp` e `http://access:8000/mcp`?
8. Qual alteração mínima resolve? Reexecute o cenário com uma nova `Idempotency-Key`.

## 5. Equívocos frequentes

- Dentro da rede Compose, `localhost` refere-se **ao próprio container**, não ao serviço vizinho.
- `depends_on` não garante que o MCP já aceite chamadas; healthchecks e retries são necessários.
- `docker compose down` não equivale a `docker compose down -v`.
- `docker compose up --build` não substitui testes automatizados.
- `Dockerfile` controla a imagem; `compose.yaml` controla o conjunto dos serviços e volumes.

## 6. Desafio

Adicione um healthcheck real aos servidores MCP e troque `service_started` por `service_healthy`, sem fazer chamada de tool com efeito colateral. Compare tempos de inicialização e tolerância a falhas.

**Critério de conclusão:** ser capaz de localizar uma falha de conexão e distinguir erro de infraestrutura de erro de contrato ou regra de negócio.
