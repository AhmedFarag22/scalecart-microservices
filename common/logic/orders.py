"""Order-related logic: hashing and total calculation."""

from decimal import Decimal
import hashlib
import json


def order_hash(items):
    """Generate a deterministic hash for an order's items (order-independent)."""
    canonical = sorted(
        [{"product_id": str(i["product_id"]), "quantity": i["quantity"]} for i in items],
        key=lambda x: x["product_id"]
    )
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()


def calculate_total(items):
    """Calculate order total with precise decimal arithmetic."""
    return sum(
        (Decimal(str(i["unit_price"])) * i["quantity"] for i in items),
        Decimal("0.00")
    )