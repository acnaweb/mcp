#!/usr/bin/env bash
set -euo pipefail
API="${API:-http://127.0.0.1:8080}"
KEY="demo-$(date +%s)"
echo '=== Criando pedido que requer aprovação ==='
curl -sS -i -X POST "$API/requests" \
  -H 'Content-Type: application/json' \
  -H "Idempotency-Key: $KEY" \
  --data-binary @samples/request_hil.json
printf '\nConsulte GET /requests/{id}, decida via POST /requests/{id}/decision.\n'
