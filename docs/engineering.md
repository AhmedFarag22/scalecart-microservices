# Engineering walkthrough

## Key interview decisions

| Concern | Implementation | Trade-off |
|---|---|---|
| Concurrent purchases | Conditional atomic update, transaction for entire cart | Serializes edits to popular stock rows |
| Duplicate checkout | Unique user/key pair plus canonical SHA-256 hash | Client must reuse its key for the same intent |
| Money | NUMERIC and Decimal snapshots | Client totals are only estimates |
| Cross-service consistency | Saga-like asynchronous workflow and retry-safe batch commands | Not a distributed ACID transaction |
| Unknown HTTP outcome | Reissue the same idempotent command after retry | Availability may remain reserved until recovery |
| Outbox | Order status and event in one transaction | Duplicate delivery possible |
| Catalog projection | Process event ID and increment sold count in one transaction | Eventually consistent |
| Caching | Filter+page keys, short TTL, generation invalidation | Failed invalidation can expose stale data until TTL |
| Auth | JWT validation, admin role, ownership check | Shared signing secret in MVP |
| Query efficiency | Partial indexes, trigrams, page caps, batched item query | OFFSET is less effective for very deep pages |
| DB lifecycle | Separate Alembic migration jobs before startup | In production a singleton migration deployment job |
| Algorithms | Heap-based streaming top-K exercise in tests; indexed SQL top-K for real endpoint | SQL is preferred for DB-resident data |

## Order flow

1. Client submits product IDs and quantities only with a stable idempotency key.
2. Order API checks the authenticated customer and snapshots price/name via Catalog.
3. It commits a PENDING order and returns 202.
4. Worker claims a due row using FOR UPDATE SKIP LOCKED, commits a 60-second lease.
5. Outside that DB transaction, it reserves the entire stock batch in Inventory.
6. A definitive insufficient-stock error rolls back all reservations and leads to FAILED.
7. Otherwise, worker writes PROCESSING, then sends the idempotent batch confirm.
8. CONFIRMED and the domain event are committed in one Order DB transaction.
9. Worker publishes the event to a durable queue with publisher confirms; catalog consumer deduplicates by event ID and updates sold_count.

The order lease limits duplicate work, not duplicate delivery. Lease tokens prevent a
stale worker from finalizing another worker's claim. Atomic batch reservations
avoid per-line compensation on insufficient stock. The release endpoint supports
an explicit reversal of a RESERVED batch but is not exposed as customer cancellation.
Eventual recovery is needed for partial cross-service outages; do not blindly
cancel after an uncertain confirm.

## PostgreSQL analysis example

Run after seeding:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id,name,price FROM products
WHERE active AND category = 'Electronics'
ORDER BY price,id LIMIT 20;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id,name FROM products WHERE active AND name ILIKE '%phone%';
```

For tiny tables PostgreSQL may correctly choose a sequential scan. Generate a larger
isolated dataset before benchmarking indexes. Compare EXPLAIN plans, execution
time and buffers; report measured p95 and throughput instead of claiming a target.

## How this maps to the noon SDE I posting

- Python + API design: FastAPI, per-service endpoints, validation, structured errors.
- SQL and data modeling: keys, constraints, indexes, transactional writes,
  financial snapshots, aggregate queries.
- Algorithms: deterministic hash, streaming top-k exercise, efficient indexed query.
- Reliability: idempotent batch commands, retry, lease, outbox, consumer dedup.
- Cloud-oriented development: containers, health checks, private topology, CI.
- Software development lifecycle: migrations, seed script, tests, docs, load test.

Project alone cannot demonstrate degree, teamwork or English communication;
prepare to explain trade-offs and solutions in your technical interviews.

Suggested CV entry (use only claims you verified locally):
"Built a Python/FastAPI e-commerce platform with 4 microservices and React customer/admin portals; implemented PostgreSQL atomic stock reservations, idempotent checkout, transactional outbox and RabbitMQ event processing. Added Redis caching, Alembic migrations, automated tests and Docker Compose."

Cloud deployment plan (not performed): publish images, provision private networking,
PostgreSQL, Redis, broker, secrets/TLS, run migrations, deploy APIs/workers and
frontend, add observability, monitor real data and costs. Local Compose is not AWS.
