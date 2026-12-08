"""Orquestrador: state machine + agentes determinísticos + MCP + fila."""
import asyncio
import logging
import time
import pika
from app import broker, store
from app.contracts import Event
from app.agents import CatalogAgent, PolicyAgent, ProvisioningAgent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOG = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


async def provision(req: dict):
    await ProvisioningAgent().grant(req["id"])
    store.set_status(req["id"], "COMPLETED", ("RUNNING", "WAITING_APPROVAL"))


async def process(event: Event):
    req_id = event.data["request_id"]
    req = store.get_request(req_id)
    if req is None:
        raise ValueError(f"Solicitação {req_id} não encontrada")
    LOG.info("event=%s req=%s state=%s attempt=%d", event.event_type, req_id, req["status"], event.attempt)

    if event.event_type == "request.created":
        if req["status"] == "RECEIVED":
            store.set_status(req_id, "RUNNING", ("RECEIVED",))
        elif req["status"] != "RUNNING":
            return  # Evento duplicado/tardio: não reexecuta uma solicitação concluída.
        # Agente de Catálogo via MCP
        catalog = await CatalogAgent().lookup(req["dataset_id"])
        # Agente de políticas é determinístico e não precisa de um servidor MCP.
        rule = PolicyAgent().decide(catalog)
        if not rule.allowed:
            store.set_status(req_id, "REJECTED", ("RUNNING",))
            return
        if rule.requires_approval:
            store.set_status(req_id, "WAITING_APPROVAL", ("RUNNING",))
            return
        await provision(req)
        return

    if event.event_type == "approval.decided":
        if req["status"] != "WAITING_APPROVAL" or req["decision"] is None:
            return
        if req["decision"] == "reject":
            store.set_status(req_id, "REJECTED", ("WAITING_APPROVAL",))
            return
        await provision(req)
        return

    raise ValueError("Tipo de evento desconhecido")


def main():
    store.init_db()
    conn = broker.connect()
    channel = conn.channel()
    broker.setup(channel)
    channel.basic_qos(prefetch_count=1)

    def handle(ch, method, properties, body):
        event = None
        try:
            event = Event.model_validate_json(body)
            asyncio.run(process(event))
        except Exception as exc:
            LOG.exception("Falha ao processar mensagem")
            if event is None:
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
                return
            event.attempt += 1
            if event.attempt >= MAX_ATTEMPTS:
                current = store.get_request(event.correlation_id)
                if current and current["status"] not in {"COMPLETED", "REJECTED"}:
                    store.set_status(event.correlation_id, "ERROR",
                                     ("RECEIVED", "RUNNING", "WAITING_APPROVAL"),
                                     str(exc)[:200])
                target = broker.DLQ
            else:
                target = broker.WORK_QUEUE
                time.sleep(min(2 ** event.attempt, 4))  # Didático; usar TTL/DLX em produção.
            try:
                broker.send(event, queue=target)
            except Exception:
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                return
        ch.basic_ack(delivery_tag=method.delivery_tag)

    LOG.info("Worker pronto; fila=%s", broker.WORK_QUEUE)
    channel.basic_consume(queue=broker.WORK_QUEUE, on_message_callback=handle,
                          auto_ack=False)
    channel.start_consuming()


if __name__ == "__main__":
    main()
