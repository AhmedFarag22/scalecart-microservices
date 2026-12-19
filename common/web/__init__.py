"""Web module for ScaleCart: FastAPI app factory, auth, responses, middleware."""

from common.web.app import make_app
from common.web.auth import token_for, current_user, admin, customer, internal
from common.web.response import jsonable, response

__all__ = [
    "make_app",
    "token_for",
    "current_user",
    "admin",
    "customer",
    "internal",
    "jsonable",
    "response",
]