"""Envelopes e publicação de eventos AMQP com filas duráveis."""
import os
import pika
from app.contracts import Event

AMQP_URL = os.getenv("AMQP_URL", "amqp://guest:guest@localhost:5672/%2F")
WORK_QUEUE = "access.work"
DLQ = "access.dlq"


def connect():
    params = pika.URLParameters(AMQP_URL)
    params.socket_timeout = 10
    return pika.BlockingConnection(params)


def setup(channel):
    channel.queue_declare(queue=WORK_QUEUE, durable=True)
    channel.queue_declare(queue=DLQ, durable=True)


def send(event: Event, queue: str = WORK_QUEUE):
    connection = connect()
    try:
        ch = connection.channel()
        setup(ch)
        ch.confirm_delivery()
        ch.basic_publish(exchange="", routing_key=queue,
                         body=event.model_dump_json().encode(), mandatory=True,
                         properties=pika.BasicProperties(delivery_mode=2,
                             content_type="application/json", message_id=event.event_id,
                             correlation_id=event.correlation_id,
                             type=event.event_type))
    finally:
        connection.close()
