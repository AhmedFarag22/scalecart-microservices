from uuid import UUID,uuid4
from fastapi import Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator, ConfigDict
import os,httpx
from common.db import tx,one,all_rows,execute,scalar
from common.web import make_app,response,admin,internal
from common.logic import order_hash

app=make_app("Inventory")
STOCK="product_id,available_quantity,reserved_quantity,sold_quantity,updated_at"

class StockAdd(BaseModel):
    product_id:UUID
    quantity:int=Field(gt=0,le=1000000)

class Item(BaseModel):
    product_id:UUID
    quantity:int=Field(gt=0,le=1000)

class Batch(BaseModel):
    model_config=ConfigDict(extra="forbid")
    order_id:UUID
    items:list[Item]=Field(min_length=1,max_length=20)
    @model_validator(mode="after")
    def unique(self):
        if len({i.product_id for i in self.items})!=len(self.items):
            raise ValueError("Duplicate products")
        return self

@app.get("/api/inventory/stock/batch")
def batch_stock(ids:str=Query(min_length=1,max_length=4000)):
    try:
        ids_list=list(dict.fromkeys(UUID(v) for v in ids.split(",")))
    except ValueError:
        raise HTTPException(422,"Invalid product ID")
    if len(ids_list)>100:
        raise HTTPException(422,"Maximum 100 products")
    with tx() as c:
        rows=all_rows(c,"SELECT product_id,available_quantity FROM inventory WHERE product_id=ANY(CAST(:ids AS uuid[]))",ids=ids_list)
    quantities={str(pid):0 for pid in ids_list}
    quantities.update({str(row["product_id"]):row["available_quantity"] for row in rows})
    return quantities

@app.get("/api/inventory/stock/{product_id}")
def stock(product_id:UUID):
    with tx() as c:
        row=one(c,f"SELECT {STOCK} FROM inventory WHERE product_id=:id",id=product_id)
    if not row:
        raise HTTPException(404,"Inventory not found")
    return response(row)

@app.post("/api/inventory/stock",dependencies=[Depends(admin)])
def add_stock(data:StockAdd):
    try:
        result=httpx.get(f"{os.environ['CATALOG_SERVICE_URL']}/api/products/{data.product_id}",timeout=5)
        if result.status_code==404:
            raise HTTPException(404,"Active product not found")
        result.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(503,"Catalog unavailable")
    with tx() as c:
        row=one(c,f"INSERT INTO inventory(product_id,available_quantity) VALUES(:id,:qty) ON CONFLICT(product_id) DO UPDATE SET available_quantity=inventory.available_quantity+excluded.available_quantity,updated_at=now() RETURNING {STOCK}",id=data.product_id,qty=data.quantity)
    return response(row)

@app.get("/api/admin/inventory/stats",dependencies=[Depends(admin)])
def stats():
    with tx() as c:
        return response(one(c,"SELECT count(*) AS products,coalesce(sum(available_quantity),0) AS available,coalesce(sum(reserved_quantity),0) AS reserved,coalesce(sum(sold_quantity),0) AS sold,count(*) FILTER (WHERE available_quantity<=10) AS low_stock FROM inventory"))

@app.get("/api/admin/inventory",dependencies=[Depends(admin)])
def list_stock(page:int=Query(1,ge=1,le=10000),limit:int=Query(20,ge=1,le=100),max_stock:int|None=Query(None,ge=0)):
    where="true" if max_stock is None else "available_quantity<=:max"
    params={"max":max_stock,"limit":limit,"offset":(page-1)*limit}
    with tx() as c:
        return response({"items":all_rows(c,f"SELECT {STOCK} FROM inventory WHERE {where} ORDER BY available_quantity,product_id LIMIT :limit OFFSET :offset",**params),"total":scalar(c,f"SELECT count(*) FROM inventory WHERE {where}",**params),"page":page,"limit":limit})

@app.get("/api/admin/inventory/low-stock",dependencies=[Depends(admin)])
def low_stock(page:int=Query(1,ge=1,le=10000),limit:int=Query(20,ge=1,le=100),max_stock:int=Query(10,ge=0)):
    return list_stock(page,limit,max_stock)

# All products are reserved in one local transaction. A stable order ID and payload
# hash make retries safe even if the response was lost after commit.
@app.post("/api/inventory/batches/reserve",dependencies=[Depends(internal)])
def reserve(data:Batch):
    items=[i.model_dump() for i in data.items]
    digest=order_hash(items)
    with tx() as c:
        execute(c,"INSERT INTO stock_batches(order_id,request_hash,status) VALUES(:id,:hash,'RESERVED') ON CONFLICT DO NOTHING",id=data.order_id,hash=digest)
        batch=one(c,"SELECT * FROM stock_batches WHERE order_id=:id FOR UPDATE",id=data.order_id)
        if batch["request_hash"]!=digest or batch["status"]=="RELEASED":
            raise HTTPException(409,"Reservation payload or state conflict")
        existing=scalar(c,"SELECT count(*) FROM stock_reservations WHERE order_id=:id",id=data.order_id)
        if existing:
            return {"status":batch["status"]}
        for item in sorted(data.items,key=lambda i:str(i.product_id)):
            updated=execute(c,"UPDATE inventory SET available_quantity=available_quantity-:qty,reserved_quantity=reserved_quantity+:qty,updated_at=now() WHERE product_id=:id AND available_quantity>=:qty",id=item.product_id,qty=item.quantity)
            if not updated.rowcount:
                raise HTTPException(409,"Insufficient stock")
            execute(c,"INSERT INTO stock_reservations(id,order_id,product_id,quantity,status) VALUES(:id,:order_id,:product,:qty,'RESERVED')",id=uuid4(),order_id=data.order_id,product=item.product_id,qty=item.quantity)
        return {"status":"RESERVED"}

def finish(order_id, target):
    with tx() as c:
        batch=one(c,"SELECT * FROM stock_batches WHERE order_id=:id FOR UPDATE",id=order_id)
        if not batch:
            raise HTTPException(404,"Batch not found")
        if batch["status"]==target:
            return {"status":target}
        if batch["status"]!="RESERVED":
            raise HTTPException(409,"Invalid reservation state")
        rows=all_rows(c,"SELECT product_id,quantity FROM stock_reservations WHERE order_id=:id ORDER BY product_id",id=order_id)
        if not rows:
            raise HTTPException(409,"Empty reservation")
        col="sold_quantity" if target=="CONFIRMED" else "available_quantity"
        for item in rows:
            changed=execute(c,f"UPDATE inventory SET reserved_quantity=reserved_quantity-:qty,{col}={col}+:qty,updated_at=now() WHERE product_id=:id AND reserved_quantity>=:qty",id=item["product_id"],qty=item["quantity"])
            if not changed.rowcount:
                raise HTTPException(409,"Inventory state conflict")
        execute(c,"UPDATE stock_reservations SET status=:status WHERE order_id=:id",status=target,id=order_id)
        execute(c,"UPDATE stock_batches SET status=:status WHERE order_id=:id",status=target,id=order_id)
        return {"status":target}

@app.post("/api/inventory/batches/{order_id}/confirm",dependencies=[Depends(internal)])
def confirm(order_id:UUID):
    return finish(order_id,"CONFIRMED")

@app.post("/api/inventory/batches/{order_id}/release",dependencies=[Depends(internal)])
def release(order_id:UUID):
    return finish(order_id,"RELEASED")
