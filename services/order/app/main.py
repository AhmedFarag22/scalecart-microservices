import os
from decimal import Decimal
from uuid import UUID,uuid4
from typing import Literal
from fastapi import Depends, HTTPException, Header, Query
from pydantic import BaseModel,Field,model_validator,ConfigDict
from sqlalchemy.exc import IntegrityError
import httpx
from common.db import tx,one,all_rows,scalar,execute
from common.web import make_app,response,customer,admin
from common.logic import order_hash,calculate_total,can_fulfill

app=make_app("Order")
FIELDS="id,user_id,status,total_amount,created_at,fulfillment_status,failure_reason,attempts"

class Item(BaseModel):
    model_config=ConfigDict(extra="forbid")
    product_id:UUID
    quantity:int=Field(gt=0,le=1000)

class Checkout(BaseModel):
    model_config=ConfigDict(extra="forbid")
    items:list[Item]=Field(min_length=1,max_length=20)
    @model_validator(mode="after")
    def unique(self):
        if len({i.product_id for i in self.items})!=len(self.items):
            raise ValueError("Duplicate products")
        return self

class Fulfillment(BaseModel):
    status:Literal["PACKED","SHIPPED","DELIVERED"]

def attach(c,orders):
    result=[dict(o) for o in orders]
    if not result:
        return result
    ids=[o["id"] for o in result]
    rows=all_rows(c,"SELECT order_id,product_id,product_name,quantity,unit_price FROM order_items WHERE order_id=ANY(CAST(:ids AS uuid[])) ORDER BY product_id",ids=ids)
    indexed={x:[] for x in ids}
    for row in rows:
        indexed[row.pop("order_id")].append(row)
    for order in result:
        order["items"]=indexed[order["id"]]
    return result

def existing(c,user_id,key,digest):
    row=one(c,f"SELECT {FIELDS},request_hash FROM orders WHERE user_id=:uid AND idempotency_key=:key",uid=user_id,key=key)
    if row:
        if row["request_hash"]!=digest:
            raise HTTPException(409,"Idempotency key payload mismatch")
        row=dict(row);row.pop("request_hash")
        return attach(c,[row])[0]

@app.post("/api/orders",status_code=202)
def create(data:Checkout,idempotency_key:str=Header(min_length=1,max_length=100),user=Depends(customer)):
    uid=user["sub"]
    digest=order_hash([i.model_dump() for i in data.items])
    with tx() as c:
        order=existing(c,uid,idempotency_key,digest)
        if order:
            return response(order,202)
    # No database transaction/row lock while making network requests.
    snapshots=[]
    try:
        with httpx.Client(timeout=4) as client:
            for item in data.items:
                r=client.get(f"{os.environ['CATALOG_SERVICE_URL']}/api/products/{item.product_id}")
                if r.status_code==404:
                    raise HTTPException(404,"Product not found")
                r.raise_for_status()
                product=r.json()
                snapshots.append({"id":uuid4(),"product_id":item.product_id,"product_name":product["name"],"quantity":item.quantity,"unit_price":Decimal(str(product["price"]))})
    except httpx.HTTPError:
        raise HTTPException(503,"Catalog unavailable")
    total=calculate_total(snapshots)
    try:
        with tx() as c:
            oid=uuid4()
            row=one(c,f"INSERT INTO orders(id,user_id,idempotency_key,request_hash,status,total_amount) VALUES(:id,:uid,:key,:hash,'PENDING',:total) RETURNING {FIELDS}",id=oid,uid=uid,key=idempotency_key,hash=digest,total=total)
            for item in snapshots:
                execute(c,"INSERT INTO order_items(id,order_id,product_id,product_name,quantity,unit_price) VALUES(:id,:oid,:product_id,:product_name,:quantity,:unit_price)",oid=oid,**item)
            return response(attach(c,[row])[0],202)
    except IntegrityError:
        with tx() as c:
            order=existing(c,uid,idempotency_key,digest)
            if order:
                return response(order,202)
        raise

def order_list(page,limit,uid=None,status=None):
    filters=["true"];p={"limit":limit,"offset":(page-1)*limit}
    if uid is not None:
        filters.append("user_id=:uid");p["uid"]=uid
    if status:
        filters.append("status=:status");p["status"]=status
    where=" AND ".join(filters)
    with tx() as c:
        result=attach(c,all_rows(c,f"SELECT {FIELDS} FROM orders WHERE {where} ORDER BY created_at DESC,id LIMIT :limit OFFSET :offset",**p))
        total=scalar(c,f"SELECT count(*) FROM orders WHERE {where}",**p)
    return {"items":result,"total":total,"page":page,"limit":limit}

@app.get("/api/orders")
def my_orders(page:int=Query(1,ge=1,le=10000),limit:int=Query(20,ge=1,le=100),user=Depends(customer)):
    # Keep the v1 list response shape for the customer API.
    return response(order_list(page,limit,user["sub"])["items"])

def get_order(oid,uid=None):
    where="id=:id"+(" AND user_id=:uid" if uid else "")
    with tx() as c:
        row=one(c,f"SELECT {FIELDS} FROM orders WHERE {where}",id=oid,uid=uid)
        if not row:
            raise HTTPException(404,"Order not found")
        return attach(c,[row])[0]

@app.get("/api/orders/{order_id}")
def my_order(order_id:UUID,user=Depends(customer)):
    return response(get_order(order_id,user["sub"]))

@app.get("/api/admin/orders",dependencies=[Depends(admin)])
def admin_orders(page:int=Query(1,ge=1,le=10000),limit:int=Query(20,ge=1,le=100),status:Literal["PENDING","PROCESSING","CONFIRMED","FAILED"]|None=None):
    return response(order_list(page,limit,status=status))

@app.get("/api/admin/orders/stats",dependencies=[Depends(admin)])
def stats():
    with tx() as c:
        return response(one(c,"""SELECT count(*) AS total,
        count(*) FILTER (WHERE status='CONFIRMED') AS confirmed,
        count(*) FILTER (WHERE status='FAILED') AS failed,
        count(*) FILTER (WHERE status IN ('PENDING','PROCESSING')) AS pending,
        coalesce(sum(total_amount) FILTER (WHERE status='CONFIRMED'),0) AS confirmed_order_value
        FROM orders"""))

@app.get("/api/admin/orders/revenue",dependencies=[Depends(admin)])
def revenue(days:int=Query(14,ge=1,le=90)):
    with tx() as c:
        # UTC calendar days, value of confirmed orders, not collected revenue.
        return response(all_rows(c,"""WITH days AS (
        SELECT generate_series((now() AT TIME ZONE 'UTC')::date - (:days - 1),
          (now() AT TIME ZONE 'UTC')::date,interval '1 day')::date AS day
        ) SELECT days.day::text AS day,coalesce(sum(o.total_amount),0) AS value,count(o.id) AS orders
        FROM days LEFT JOIN orders o ON o.status='CONFIRMED'
          AND o.created_at>=days.day::timestamp AT TIME ZONE 'UTC'
          AND o.created_at<(days.day+1)::timestamp AT TIME ZONE 'UTC'
        GROUP BY days.day ORDER BY days.day""",days=days))

@app.get("/api/admin/orders/top-products",dependencies=[Depends(admin)])
def top_products(k:int=Query(10,ge=1,le=100)):
    with tx() as c:
        return response(all_rows(c,"""SELECT i.product_id,max(i.product_name) AS product_name,sum(i.quantity) AS units,
        sum(i.quantity*i.unit_price) AS value FROM order_items i JOIN orders o ON o.id=i.order_id
        WHERE o.status='CONFIRMED' GROUP BY i.product_id ORDER BY units DESC,i.product_id LIMIT :k""",k=k))

@app.get("/api/admin/orders/{order_id}",dependencies=[Depends(admin)])
def admin_order(order_id:UUID):
    return response(get_order(order_id))

@app.patch("/api/admin/orders/{order_id}/fulfillment",dependencies=[Depends(admin)])
def fulfillment(order_id:UUID,data:Fulfillment):
    with tx() as c:
        o=one(c,"SELECT status,fulfillment_status FROM orders WHERE id=:id FOR UPDATE",id=order_id)
        if not o:
            raise HTTPException(404,"Order not found")
        if o["status"]!="CONFIRMED" or not can_fulfill(o["fulfillment_status"],data.status):
            raise HTTPException(409,"Invalid fulfillment transition")
        execute(c,"UPDATE orders SET fulfillment_status=:status WHERE id=:id",id=order_id,status=data.status)
    return response(get_order(order_id))

@app.post("/api/admin/orders/{order_id}/retry",dependencies=[Depends(admin)])
def retry(order_id:UUID):
    with tx() as c:
        changed=execute(c,"UPDATE orders SET next_attempt=now(), attempts=0 WHERE id=:id AND status IN ('PENDING','PROCESSING') AND (lease_until IS NULL OR lease_until<now())",id=order_id)
        if not changed.rowcount:
            raise HTTPException(409,"Order is final or actively processing")
    return response(get_order(order_id))
