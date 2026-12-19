# Verification performed during creation

Date: 2026-12-19

| Check | Result |
|---|---|
| Python syntax compilation | PASS |
| 5 algorithm/state/precision unit tests | PASS |
| TypeScript type checking and Vite production build | PASS |
| Four independent Alembic migrations on a fresh real PostgreSQL 17.12 server | PASS, all at head |
| 6 HTTP integration tests with four FastAPI processes and real PostgreSQL | PASS |
| Concurrent checkout, eight orders competing for one unit | PASS: one CONFIRMED, seven FAILED |
| Direct simultaneous batch reserve calls, eight competing for one unit | PASS: one successful reservation, seven 409s |
| Multi-product order with unavailable stock | PASS: other product stock unchanged |
| Duplicate key and owner-based access validation | PASS |
| Stock batch lookup, including a missing product | PASS |
| Seed script run twice | PASS: stable 60 demo products, five customers, twenty demo orders |
| All 11 queried admin read endpoints | HTTP 200 |
| Catalog event application and deduplication | PASS: replayed each of 24 confirmed outbox events twice; projection counted 77 units once |
| Redis unavailable | Tested API fallback and event handler against DB |
| Actual Docker Compose + Nginx + RabbitMQ transport | NOT RUN: executables/broker unavailable in verification environment |
| k6 performance measurements, AWS deployment, remote GitHub Actions | NOT RUN |

The integration run used an isolated PostgreSQL process, four FastAPI servers,
a small local routing test proxy, and the order worker's actual claim/process
functions. The production Nginx configuration, RabbitMQ publish/consume network
transport, and real Redis cache hits therefore still need the Compose smoke
test and CI included in this repository. The catalog consumer handler was
invoked directly using real persisted outbox event payloads, not over RabbitMQ.

No fabricated performance benchmark or deployment claim is made.
