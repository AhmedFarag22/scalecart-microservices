"""Retry delay calculation."""


def retry_delay(attempts):
    """Calculate exponential backoff delay capped at 300 seconds."""
    return min(300, 2 ** min(attempts, 8))