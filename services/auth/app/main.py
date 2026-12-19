from uuid import uuid4, UUID
from fastapi import Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError

from common.db import tx, one, all_rows, scalar, execute
from common.web import make_app, response, token_for, current_user, admin

app = make_app("Auth")
hasher = PasswordHash.recommended()
dummy_hash = hasher.hash("not-a-real-password")
PUBLIC = "id,name,email,role,created_at"

class Register(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2,max_length=100)
    email: EmailStr
    password: str = Field(min_length=8,max_length=128)
    @field_validator("name",mode="before")
    @classmethod
    def strip_name(cls,value):
        return value.strip() if isinstance(value,str) else value

class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1,max_length=128)

@app.post("/api/auth/register",status_code=201)
def register(data: Register):
    try:
        with tx() as conn:
            user = one(conn,f"INSERT INTO users(id,name,email,password_hash,role) VALUES(:id,:name,:email,:pw,'customer') RETURNING {PUBLIC}",id=uuid4(),name=data.name,email=data.email.lower(),pw=hasher.hash(data.password))
            return response(user,201)
    except IntegrityError:
        raise HTTPException(409,"Email already registered")

@app.post("/api/auth/login")
def login(data: Login):
    with tx() as conn:
        user=one(conn,"SELECT id,role,password_hash FROM users WHERE email=:email",email=data.email.lower())
    if not hasher.verify(data.password,user["password_hash"] if user else dummy_hash) or not user:
        raise HTTPException(401,"Invalid credentials")
    return {"access_token":token_for(user["id"],user["role"]),"token_type":"bearer"}

@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    with tx() as conn:
        result=one(conn,f"SELECT {PUBLIC} FROM users WHERE id=:id",id=user["sub"])
    if not result:
        raise HTTPException(401,"User not found")
    return response(result)

@app.get("/api/admin/users/stats",dependencies=[Depends(admin)])
def stats():
    with tx() as conn:
        return response(one(conn,"SELECT count(*) AS total, count(*) FILTER (WHERE role='customer') AS customers, count(*) FILTER (WHERE role='admin') AS admins FROM users"))

@app.get("/api/admin/users",dependencies=[Depends(admin)])
def users(page:int=Query(1,ge=1,le=10000),limit:int=Query(20,ge=1,le=100),search:str=Query("",max_length=200)):
    with tx() as conn:
        params={"search":f"%{search}%","limit":limit,"offset":(page-1)*limit}
        where="WHERE email ILIKE :search OR name ILIKE :search"
        return response({"items":all_rows(conn,f"SELECT {PUBLIC} FROM users {where} ORDER BY created_at DESC,id LIMIT :limit OFFSET :offset",**params),"total":scalar(conn,f"SELECT count(*) FROM users {where}",**params),"page":page,"limit":limit})

@app.get("/api/admin/users/{user_id}",dependencies=[Depends(admin)])
def user_details(user_id:UUID):
    with tx() as conn:
        user=one(conn,f"SELECT {PUBLIC} FROM users WHERE id=:id",id=user_id)
    if not user:
        raise HTTPException(404,"User not found")
    return response(user)
