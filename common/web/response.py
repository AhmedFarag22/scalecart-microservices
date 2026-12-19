"""JSON response utilities with decimal/UUID/datetime serialization."""

import json
from decimal import Decimal
from uuid import UUID
from datetime import datetime

from fastapi.responses import JSONResponse


def jsonable(data):
    """Convert data to JSON-serializable format, preserving exact decimals."""
    return json.loads(
        json.dumps(
            data,
            default=lambda x: (
                str(x) if isinstance(x, (Decimal, UUID))
                else x.isoformat() if isinstance(x, datetime)
                else dict(x)
            ),
        )
    )


def response(data, status=200):
    """Create a JSONResponse with proper serialization."""
    return JSONResponse(jsonable(data), status_code=status)