"""ScaleCart common utilities - re-exports from submodules for backward compatibility."""

# Database
from common.database import engine, tx, one, all_rows, execute, scalar

# Logic
from common.logic import (
    order_hash,
    calculate_total,
    can_fulfill,
    FULFILLMENT_TRANSITIONS,
    retry_delay,
    heap_top_k,
)

# Web
from common.web import (
    make_app,
    token_for,
    current_user,
    admin,
    customer,
    internal,
    jsonable,
    response,
)

__all__ = [
    # Database
    "engine",
    "tx",
    "one",
    "all_rows",
    "execute",
    "scalar",
    # Logic
    "order_hash",
    "calculate_total",
    "can_fulfill",
    "FULFILLMENT_TRANSITIONS",
    "retry_delay",
    "heap_top_k",
    # Web
    "make_app",
    "token_for",
    "current_user",
    "admin",
    "customer",
    "internal",
    "jsonable",
    "response",
]