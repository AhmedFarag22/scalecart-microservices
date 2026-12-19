import os,json,time,logging
from uuid import uuid4
import httpx,pika
from common.db import tx,one,all_rows,execute
from common.logic import retry_delay
from common.web import jsonable

log=logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)
BASE=os.environ["INVENTORY_SERVICE_URL"]
HEADERS={"x-internal-key":os.environ["INTERNAL_API_KEY"]}

def claim():
    lease=uuid4()
    with tx() as c:
        row=one(c,"""WITH candidate AS (
        SELECT id FROM orders WHERE status IN ('PENDING','PROCESSING') AND next_attempt<=now()
        AND (lease_until IS NULL OR lease_until<now())
        ORDER BY next_attempt,created_at LIMIT 1 FOR UPDATE SKIP LOCKED
        ) UPDATE orders o SET lease_token=:lease,lease_until=now()+interval '60 seconds',
           attempts=attempts+1 FROM candidate WHERE o.id=candidate.id RETURNING o.*""",lease=lease)
        if not row:
            return None
        result=dict(row)
        result["items"]=all_rows(c,"SELECT product_id,quantity FROM order_items WHERE order_id=:id ORDER BY product_id",id=row["id"])
        return result

def update_order(order,status,reason=None):
    with tx() as c:
        changed=execute(c,"UPDATE orders SET status=:status,failure_reason=:reason,lease_token=NULL,lease_until=NULL,next_attempt=now(),attempts=0 WHERE id=:id AND lease_token=:lease",status=status,reason=reason,id=order["id"],lease=order["lease_token"])
        if changed.rowcount and status in ("CONFIRMED","FAILED"):
            payload=jsonable({"order_id":order["id"],"user_id":order["user_id"],"total_amount":order["total_amount"],"items":order["items"],"reason":reason})
            execute(c,"INSERT INTO outbox_events(id,event_type,payload) VALUES(:id,:type,CAST(:payload AS jsonb))",id=uuid4(),type="order."+status.lower(),payload=json.dumps(payload))

def defer(order,reason):
    with tx() as c:
        execute(c,"UPDATE orders SET lease_token=NULL,lease_until=NULL,next_attempt=now()+(:delay * interval '1 second'),failure_reason=:reason WHERE id=:id AND lease_token=:lease",delay=retry_delay(order["attempts"]),reason=reason,id=order["id"],lease=order["lease_token"])

def process(order):
    # Batch commands are idempotent. A lost HTTP response is retried rather than
    # marking the order failed after an unknown outcome.
    try:
        if order["status"]=="PENDING":
            r=httpx.post(BASE+"/api/inventory/batches/reserve",headers=HEADERS,json=jsonable({"order_id":order["id"],"items":order["items"]}),timeout=8)
            if r.status_code==409 and r.json().get("detail")=="Insufficient stock":
                update_order(order,"FAILED","Insufficient stock")
                return
            r.raise_for_status()
            update_order(order,"PROCESSING")
        else:
            r=httpx.post(BASE+f"/api/inventory/batches/{order['id']}/confirm",headers=HEADERS,timeout=8)
            r.raise_for_status()
            update_order(order,"CONFIRMED")
    except Exception:
        log.exception("Order attempt failed: %s",order["id"])
        defer(order,"Inventory operation not yet completed; retry scheduled")

def publish():
    # Single transaction locks a single event briefly while obtaining publisher confirm.
    # A crash after broker confirm but before DB commit can lead to duplicate delivery.
    with tx() as c:
        event=one(c,"SELECT * FROM outbox_events WHERE NOT published AND next_attempt<=now() ORDER BY next_attempt,created_at LIMIT 1 FOR UPDATE SKIP LOCKED")
        if not event:
            return False
        connection=None
        try:
            params=pika.URLParameters(os.environ["RABBITMQ_URL"])
            params.socket_timeout=5;params.blocked_connection_timeout=10;params.connection_attempts=1
            connection=pika.BlockingConnection(params)
            channel=connection.channel()
            channel.exchange_declare(exchange="scalecart.events",exchange_type="topic",durable=True)
            # Declare the durable consumer binding before the very first publish.
            channel.exchange_declare(exchange="scalecart.dead",exchange_type="fanout",durable=True)
            channel.queue_declare(queue="catalog.dead",durable=True)
            channel.queue_bind(queue="catalog.dead",exchange="scalecart.dead")
            channel.queue_declare(queue="catalog.sales",durable=True,arguments={"x-dead-letter-exchange":"scalecart.dead"})
            channel.queue_bind(queue="catalog.sales",exchange="scalecart.events",routing_key="order.confirmed")
            channel.queue_declare(queue="orders.events",durable=True)
            channel.queue_bind(queue="orders.events",exchange="scalecart.events",routing_key="order.*")
            channel.confirm_delivery()
            channel.basic_publish(exchange="scalecart.events",routing_key=event["event_type"],body=json.dumps(jsonable({"event_id":event["id"],"event_type":event["event_type"],"payload":event["payload"]})),properties=pika.BasicProperties(delivery_mode=2,content_type="application/json",message_id=str(event["id"])),mandatory=True)
            execute(c,"UPDATE outbox_events SET published=true,attempts=attempts+1 WHERE id=:id",id=event["id"])
        except Exception:
            log.exception("Outbox publish failed")
            execute(c,"UPDATE outbox_events SET attempts=attempts+1,next_attempt=now()+(:delay * interval '1 second') WHERE id=:id",delay=retry_delay(event["attempts"]+1),id=event["id"])
        finally:
            if connection and connection.is_open:
                connection.close()
        return True

def main():
    log.info("Order worker started")
    while True:
        try:
            for _ in range(10):
                order=claim()
                if not order:
                    break
                process(order)
            for _ in range(10):
                if not publish():
                    break
        except Exception:
            log.exception("Worker iteration failed")
        time.sleep(1)
if __name__=="__main__":
    main()
