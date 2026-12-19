"""Algorithmic utilities."""


def heap_top_k(rows, k, key):
    """Streaming Top-K using a heap: O(n log k) time, O(k) space."""
    from heapq import nlargest
    return nlargest(k, rows, key=key)