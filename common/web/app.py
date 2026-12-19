"""FastAPI application factory with common middleware and error handling."""

import os
import logging
import json
from time import monotonic
from uuid import uuid4
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from common.database import tx, scalar


logger = logging.getLogger("scalecart")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def make_app(name):
    """Create a FastAPI app with common middleware, health checks, and error handling."""
    app = FastAPI(title=f"ScaleCart {name}", version="2.0.0")

    @app.middleware("http")
    async def request_log(request: Request, call_next):
        request_id = str(uuid4())
        start = monotonic()
        result = await call_next(request)
        result.headers["X-Request-ID"] = request_id
        logger.info(
            json.dumps({
                "service": name,
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": result.status_code,
                "ms": round((monotonic() - start) * 1000, 1)
            })
        )
        return result

    @app.exception_handler(SQLAlchemyError)
    async def db_error(_request, exc):
        logger.error("Database error: %s", type(exc).__name__)
        return JSONResponse({"detail": "Database operation failed"}, status_code=503)

    @app.get("/health")
    def health():
        return {"status": "healthy", "service": name}

    @app.get("/ready")
    def ready():
        try:
            with tx() as conn:
                scalar(conn, "SELECT 1")
        except SQLAlchemyError:
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return {"status": "ready"}

    return app