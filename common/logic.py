from decimal import Decimal
import hashlib
import json

def order_hash(items):
    canonical = sorted([{"product_id":str(i["product_id"]),"quantity":i["quantity"]} for i in items],key=lambda x:x["product_id"])
    return hashlib.sha256(json.dumps(canonical,sort_keys=True).encode()).hexdigest()

def calculate_total(items):
    return sum((Decimal(str(i["unit_price"]))*i["quantity"] for i in items), Decimal("0.00"))

def retry_delay(attempts):
    return min(300,2**min(attempts,8))

FULFILLMENT_TRANSITIONS={"UNFULFILLED":{"PACKED"},"PACKED":{"SHIPPED"},"SHIPPED":{"DELIVERED"},"DELIVERED":set()}

def can_fulfill(current, target):
    return target == current or target in FULFILLMENT_TRANSITIONS.get(current,set())

def heap_top_k(rows,k,key):
    """Algorithm exercise: streaming Top-K, O(n log k), O(k) space."""
    from heapq import nlargest
    return nlargest(k,rows,key=key)
