import os
import logging
from time import monotonic
from uuid import UUID, uuid4
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import json
import secrets

import jwt
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from common.db import tx, scalar

logger = logging.getLogger("scalecart")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
bearer = HTTPBearer(auto_error=False)
secret = os.environ["JWT_SECRET"]
algorithm = "HS256"

def token_for(user_id, role):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub":str(user_id),"role":role,"iat":now,"exp":now+timedelta(minutes=60),"iss":"scalecart","aud":"scalecart-api"}, secret, algorithm=algorithm)

def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    try:
        if not credentials:
            raise ValueError()
        payload = jwt.decode(credentials.credentials,secret,algorithms=[algorithm],issuer="scalecart",audience="scalecart-api",options={"require":["sub","role","iat","exp"]})
        payload["sub"] = UUID(payload["sub"])
        if payload["role"] not in {"admin","customer"}:
            raise ValueError()
        return payload
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise HTTPException(401,"Invalid or expired credentials", headers={"WWW-Authenticate":"Bearer"})

def admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403,"Admin access required")
    return user

def customer(user=Depends(current_user)):
    if user["role"] != "customer":
        raise HTTPException(403,"Customer access required")
    return user

def internal(x_internal_key: str = Header(default="")):
    expected = os.environ.get("INTERNAL_API_KEY","")
    if not expected or not secrets.compare_digest(x_internal_key.encode(), expected.encode()):
        raise HTTPException(403,"Invalid service credentials")

def jsonable(data):
    # Preserve exact decimal money in API/Redis JSON.
    return json.loads(json.dumps(data, default=lambda x: str(x) if isinstance(x,(Decimal,UUID)) else x.isoformat() if isinstance(x,datetime) else dict(x)))

def response(data, status=200):
    return JSONResponse(jsonable(data),status_code=status)

def make_app(name):
    app=FastAPI(title=f"ScaleCart {name}",version="2.0.0")
    @app.middleware("http")
    async def request_log(request: Request, call_next):
        request_id=str(uuid4())
        start=monotonic()
        result=await call_next(request)
        result.headers["X-Request-ID"]=request_id
        logger.info(json.dumps({"service":name,"request_id":request_id,"method":request.method,"path":request.url.path,"status":result.status_code,"ms":round((monotonic()-start)*1000,1)}))
        return result
    @app.exception_handler(SQLAlchemyError)
    async def db_error(_request, exc):
        logger.error("Database error: %s",type(exc).__name__)
        return JSONResponse({"detail":"Database operation failed"},status_code=503)
    @app.get("/health")
    def health():
        return {"status":"healthy","service":name}
    @app.get("/ready")
    def ready():
        try:
            with tx() as conn:
                scalar(conn,"SELECT 1")
        except SQLAlchemyError:
            return JSONResponse({"status":"unavailable"},status_code=503)
        return {"status":"ready"}
    return app
