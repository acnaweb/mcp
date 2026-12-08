"""API de comandos/consultas; nunca espera a execução do workflow."""
import os
import secrets
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, HTTPException
from app import broker, store
from app.contracts import NewRequest, Approval, event_for


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init_db()
    yield


app = FastAPI(title="Laboratório MCP sem LLM", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/requests", status_code=202)
def new_request(payload: NewRequest, idempotency_key: str | None = Header(default=None)):
    if not idempotency_key:
        raise HTTPException(400, "Informe o header Idempotency-Key")
    if len(idempotency_key) > 100:
        raise HTTPException(400, "Idempotency-Key muito longo")
    item, created = store.create_request(payload, idempotency_key)
    if not created and any(item[field] != getattr(payload, field)
                           for field in ("principal", "dataset_id", "justification")):
        raise HTTPException(409, "Idempotency-Key já usada com outro payload")
    if created:
        try:
            broker.send(event_for("request.created", item["id"]))
        except Exception as exc:
            store.set_status(item["id"], "ERROR", ("RECEIVED",), "Falha na publicação; requer intervenção")
            raise HTTPException(503, "Não foi possível publicar; consulte o histórico pela chave") from exc
    return {"request_id": item["id"], "status": item["status"], "created": created,
            "status_url": f"/requests/{item['id']}"}


@app.get("/requests/{request_id}")
def read_request(request_id: str):
    item = store.get_request(request_id)
    if item is None:
        raise HTTPException(404, "Solicitação não encontrada")
    return item


@app.get("/requests/{request_id}/audit")
def audit(request_id: str):
    if store.get_request(request_id) is None:
        raise HTTPException(404, "Solicitação não encontrada")
    return {"events": store.get_audit(request_id)}


@app.get("/requests/{request_id}/grants")
def grants(request_id: str):
    if store.get_request(request_id) is None:
        raise HTTPException(404, "Solicitação não encontrada")
    return {"grants": store.get_grants(request_id)}


@app.post("/requests/{request_id}/decision", status_code=202)
def decide(request_id: str, body: Approval, x_approval_token: str | None = Header(default=None)):
    expected = os.getenv("APPROVAL_TOKEN", "")
    if not expected or not secrets.compare_digest(x_approval_token or "", expected):
        raise HTTPException(403, "Token do aprovador inválido")
    if not store.record_decision(request_id, body.decision.value, body.approver):
        raise HTTPException(409, "Solicitação não aguardando aprovação ou já decidida")
    try:
        broker.send(event_for("approval.decided", request_id))
    except Exception as exc:
        # Exemplo deliberado do problema de dual-write: decisão persistiu, evento falhou.
        raise HTTPException(503, "Decisão gravada, mas publicação falhou: exige reconciliação") from exc
    return {"request_id": request_id, "decision": body.decision.value,
            "status": "WAITING_APPROVAL", "message": "Decisão aceita; execução assíncrona"}
