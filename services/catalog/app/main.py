from decimal import Decimal
from math import ceil
from uuid import UUID, uuid4
from typing import Literal
from fastapi import Query, Depends, HTTPException, Response
from pydantic import BaseModel, Field, ConfigDict, HttpUrl
from common.db import tx, one, all_rows, scalar, execute
from common.web import make_app, response, admin
from catalog_app import cache

app=make_app("Catalog")
FIELDS="id,name,description,category,price,image_url,sold_count,created_at,active"
SORTS={"newest":"created_at DESC,id","price_asc":"price ASC,id","price_desc":"price DESC,id","popular":"sold_count DESC,id"}

class Product(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True,extra="forbid")
    name:str=Field(min_length=2,max_length=200)
    description:str=Field(min_length=2,max_length=5000)
    category:str=Field(min_length=2,max_length=100)
    price:Decimal=Field(gt=0,max_digits=12,decimal_places=2)
    image_url:HttpUrl|None=None

def list_products(page,limit,search,category,min_price,max_price,sort,include_inactive=False):
    if min_price is not None and max_price is not None and min_price>max_price:
        raise HTTPException(400,"Invalid price range")
    params={"limit":limit,"offset":(page-1)*limit}
    filters=["true" if include_inactive else "active"]
    if search:
        filters.append("name ILIKE :search")
        params["search"]="%"+search+"%"
    if category:
        filters.append("category=:category");params["category"]=category
    if min_price is not None:
        filters.append("price>=:min_price");params["min_price"]=min_price
    if max_price is not None:
        filters.append("price<=:max_price");params["max_price"]=max_price
    where=" AND ".join(filters)
    cache_key=None if include_inactive else cache.key({**params,"sort":sort})
    cached=cache.get(cache_key)
    if cached is not None:
        return cached
    with tx() as conn:
        total=scalar(conn,f"SELECT count(*) FROM products WHERE {where}",**params)
        rows=all_rows(conn,f"SELECT {FIELDS} FROM products WHERE {where} ORDER BY {SORTS[sort]} LIMIT :limit OFFSET :offset",**params)
    result={"items":rows,"total":total,"page":page,"limit":limit,"total_pages":ceil(total/limit)}
    cache.put(cache_key,result)
    return result

@app.get("/api/products")
def products(page:int=Query(1,ge=1,le=10000),limit:int=Query(20,ge=1,le=100),search:str=Query("",max_length=200),category:str=Query("",max_length=100),min_price:Decimal|None=Query(None,ge=0),max_price:Decimal|None=Query(None,ge=0),sort:Literal["newest","price_asc","price_desc","popular"]="newest"):
    return response(list_products(page,limit,search,category,min_price,max_price,sort))

@app.get("/api/products/categories")
def categories():
    with tx() as conn:
        return [r["category"] for r in all_rows(conn,"SELECT DISTINCT category FROM products WHERE active ORDER BY category")]

@app.get("/api/products/top")
def top(k:int=Query(10,ge=1,le=100)):
    # Use the indexed production-friendly SQL Top-K.
    with tx() as conn:
        return response(all_rows(conn,f"SELECT {FIELDS} FROM products WHERE active ORDER BY sold_count DESC,id LIMIT :k",k=k))

@app.get("/api/products/{product_id}")
def get_product(product_id:UUID):
    with tx() as conn:
        row=one(conn,f"SELECT {FIELDS} FROM products WHERE id=:id AND active",id=product_id)
    if not row:
        raise HTTPException(404,"Product not found")
    return response(row)

def fields(data):
    values=data.model_dump()
    values["image_url"]=str(data.image_url) if data.image_url else None
    return values

@app.post("/api/products",status_code=201,dependencies=[Depends(admin)])
def create_product(data:Product):
    with tx() as conn:
        row=one(conn,f"INSERT INTO products(id,name,description,category,price,image_url) VALUES(:id,:name,:description,:category,:price,:image_url) RETURNING {FIELDS}",id=uuid4(),**fields(data))
    cache.invalidate()
    return response(row,201)

@app.put("/api/products/{product_id}",dependencies=[Depends(admin)])
def update_product(product_id:UUID,data:Product):
    with tx() as conn:
        row=one(conn,f"UPDATE products SET name=:name,description=:description,category=:category,price=:price,image_url=:image_url WHERE id=:id AND active RETURNING {FIELDS}",id=product_id,**fields(data))
    if not row:
        raise HTTPException(404,"Product not found")
    cache.invalidate()
    return response(row)

@app.delete("/api/products/{product_id}",status_code=204,dependencies=[Depends(admin)])
def archive_product(product_id:UUID):
    with tx() as conn:
        if not execute(conn,"UPDATE products SET active=false WHERE id=:id AND active",id=product_id).rowcount:
            raise HTTPException(404,"Product not found")
    cache.invalidate()
    return Response(status_code=204)

@app.post("/api/admin/products/{product_id}/restore",dependencies=[Depends(admin)])
def restore(product_id:UUID):
    with tx() as conn:
        row=one(conn,f"UPDATE products SET active=true WHERE id=:id RETURNING {FIELDS}",id=product_id)
    if not row:
        raise HTTPException(404,"Product not found")
    cache.invalidate()
    return response(row)

@app.get("/api/admin/products",dependencies=[Depends(admin)])
def admin_products(page:int=Query(1,ge=1,le=10000),limit:int=Query(20,ge=1,le=100),search:str=Query("",max_length=200)):
    return response(list_products(page,limit,search,"",None,None,"newest",True))

@app.get("/api/admin/products/stats",dependencies=[Depends(admin)])
def product_stats():
    with tx() as conn:
        return response(one(conn,"SELECT count(*) AS total,count(*) FILTER (WHERE active) AS active,count(DISTINCT category) FILTER (WHERE active) AS categories,coalesce(sum(sold_count),0) AS units_sold FROM products"))
