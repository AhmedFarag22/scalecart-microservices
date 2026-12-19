import os,json,time,logging
from uuid import UUID
import pika
from common.db import tx,execute
from catalog_app.cache import invalidate
log=logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def apply_event(event):
    if event["event_type"]!="order.confirmed":
        return
    event_id=UUID(event["event_id"])
    with tx() as conn:
        claimed=execute(conn,"INSERT INTO processed_events(id) VALUES(:id) ON CONFLICT DO NOTHING",id=event_id).rowcount
        if claimed:
            for item in event["payload"]["items"]:
                execute(conn,"UPDATE products SET sold_count=sold_count+:quantity WHERE id=:id",quantity=int(item["quantity"]),id=UUID(item["product_id"]))
    # Always invalidate after replay too, in case the first process crashed after commit.
    invalidate()

def main():
    while True:
        connection=None
        try:
            params=pika.URLParameters(os.environ["RABBITMQ_URL"])
            params.blocked_connection_timeout=10
            connection=pika.BlockingConnection(params)
            channel=connection.channel()
            channel.exchange_declare(exchange="scalecart.events",exchange_type="topic",durable=True)
            channel.exchange_declare(exchange="scalecart.dead",exchange_type="fanout",durable=True)
            channel.queue_declare(queue="catalog.dead",durable=True)
            channel.queue_bind(queue="catalog.dead",exchange="scalecart.dead")
            channel.queue_declare(queue="catalog.sales",durable=True,arguments={"x-dead-letter-exchange":"scalecart.dead"})
            channel.queue_bind(queue="catalog.sales",exchange="scalecart.events",routing_key="order.confirmed")
            channel.basic_qos(prefetch_count=10)
            def callback(ch,method,properties,body):
                try:
                    apply_event(json.loads(body))
                    ch.basic_ack(method.delivery_tag)
                except (ValueError,KeyError,TypeError):
                    log.exception("Malformed message sent to dead-letter queue")
                    ch.basic_nack(method.delivery_tag,requeue=False)
                except Exception:
                    log.exception("Transient consumer error; retry after delay")
                    time.sleep(2)
                    ch.basic_nack(method.delivery_tag,requeue=True)
            channel.basic_consume(queue="catalog.sales",on_message_callback=callback)
            channel.start_consuming()
        except Exception:
            log.exception("Consumer disconnected; reconnecting")
            time.sleep(5)
        finally:
            if connection and connection.is_open:
                connection.close()
if __name__=="__main__":
    main()
