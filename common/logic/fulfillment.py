"""Fulfillment state machine logic."""

FULFILLMENT_TRANSITIONS = {
    "UNFULFILLED": {"PACKED"},
    "PACKED": {"SHIPPED"},
    "SHIPPED": {"DELIVERED"},
    "DELIVERED": set(),
}


def can_fulfill(current, target):
    """Check if a fulfillment transition is valid."""
    return target == current or target in FULFILLMENT_TRANSITIONS.get(current, set())