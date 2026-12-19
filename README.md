# ScaleCart — Event-Driven E-Commerce Microservices

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-FF6600?logo=rabbitmq&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

## Overview

ScaleCart is an event-driven, microservices-based e-commerce platform designed to demonstrate scalable backend engineering, distributed system reliability, database optimization, and concurrency control.

The platform addresses real-world e-commerce challenges, including inventory overselling, duplicate orders, cross-service consistency, asynchronous order processing, and reliable event delivery.

## Key Engineering Highlights

- Four independently containerized FastAPI microservices.
- Database-per-Service architecture using PostgreSQL.
- Atomic inventory reservations that prevent overselling.
- Idempotent checkout with request fingerprinting.
- Saga-style distributed order processing.
- Transactional Outbox Pattern for reliable event publishing.
- Idempotent RabbitMQ consumers for event deduplication.
- Exponential backoff and asynchronous retry mechanisms.
- Redis cache-aside strategy and cache invalidation.
- SQL indexing, pagination, and query optimization.
- JWT authentication and Role-Based Access Control.
- Automated database migrations using Alembic.
- Separate React storefront and administration dashboard.

## System Architecture

```mermaid
flowchart TD
    Client[React Customer Storefront]
    Admin[React Admin Dashboard]

    Client --> Gateway[Nginx API Gateway]
    Admin --> Gateway

    Gateway --> Auth[Auth Service]
    Gateway --> Catalog[Catalog Service]
    Gateway --> Inventory[Inventory Service]
    Gateway --> Order[Order Service]

    Auth --> AuthDB[(Auth DB)]
    Catalog --> CatalogDB[(Catalog DB)]
    Inventory --> InventoryDB[(Inventory DB)]
    Order --> OrderDB[(Order DB)]

    Catalog --> Redis[(Redis Cache)]

    Order --> Catalog

    Worker[Order Worker] --> OrderDB
    Worker --> Inventory
    Worker --> RabbitMQ[RabbitMQ]

    RabbitMQ --> Consumer[Catalog Event Consumer]
    Consumer --> CatalogDB
    Consumer --> Redis
```

## Microservices

| Service | Responsibilities |
| --- | --- |
| Auth Service | Authentication, authorization, JWT, user management |
| Catalog Service | Product management, search, filtering, caching |
| Inventory Service | Atomic stock reservations, availability, concurrency control |
| Order Service | Checkout, order lifecycle, financial snapshots, idempotency |
| Order Worker | Asynchronous processing, retries, event publishing |
| Catalog Consumer | Event processing, deduplication, sales projection |
| API Gateway | Request routing, rate limiting, reverse proxy |

## Order Processing Workflow

1. The customer submits an order with an idempotency key.
2. The Order Service retrieves authoritative product prices.
3. The order is persisted with a PENDING status.
4. A background worker reserves inventory atomically.
5. Inventory reservations are confirmed.
6. The order and its domain event are committed in one database transaction.
7. The outbox worker publishes the event to RabbitMQ.
8. The catalog consumer updates the sales projection idempotently.

## Concurrency Control

ScaleCart uses conditional atomic PostgreSQL updates and database transactions to prevent inventory overselling.

A tested scenario with eight concurrent orders competing for one available item resulted in exactly one confirmed order and seven failed orders.

| Test | Result |
| --- | --- |
| Concurrent orders | 8 |
| Successful orders | 1 |
| Failed orders | 7 |
| Overselling | 0 |

## Reliability Patterns

- Transactional Outbox
- Idempotent Consumers
- Idempotency Keys
- Saga-style Processing
- Atomic Transactions
- Database Constraints
- Exponential Backoff
- Worker Leasing
- Dead-Letter Queue
- Eventual Consistency

## Customer Features

- Registration and authentication
- Product discovery and search
- Category and price filtering
- Product availability
- Shopping cart
- Server-validated checkout
- Order history
- Order tracking

## Admin Dashboard

- Marketplace analytics
- Product management
- Inventory management
- Low-stock monitoring
- Customer management
- Order management
- Fulfillment tracking
- Best-selling products
- Confirmed order value analytics

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Backend | Python, FastAPI |
| Database | PostgreSQL, SQLAlchemy |
| Migrations | Alembic |
| Messaging | RabbitMQ |
| Caching | Redis |
| Frontend | React, TypeScript, Tailwind CSS |
| State Management | Zustand, TanStack Query |
| API Gateway | Nginx |
| Authentication | JWT, Argon2, RBAC |
| Testing | Automated Unit & Integration Tests, k6 |
| DevOps | Docker, Docker Compose, GitHub Actions |

## Testing and Verification

- 5 automated unit tests passed.
- 6 PostgreSQL-backed integration tests passed.
- 4 independent database migrations verified.
- 11 administrative read endpoints verified.
- TypeScript type checking and production build passed.
- Concurrent inventory reservation verified.
- Duplicate checkout prevention verified.
- Event deduplication verified.
- Database seeding verified through repeated execution.

The complete Docker networking, RabbitMQ transport,
Redis cache-hit behavior, and load-test targets require
verification in the full deployed environment.

## Getting Started

### Prerequisites

- Docker
- Docker Compose
- Git

### Installation

```bash
git clone https://github.com/AhmedFarag22/scalecart-microservices.git
cd scalecart-microservices
```

Create the environment configuration:

```bash
cp .env.example .env
```

Build and start the application:

```bash
docker compose up -d --build
```

Initialize demo data:

```bash
docker compose run --rm seed-admin
docker compose run --rm seed
```

### Access the Application

| Application | URL |
| --- | --- |
| Storefront | http://localhost:3000 |
| API Gateway | http://localhost:8080 |
| RabbitMQ Dashboard | http://localhost:15672 |

### Demo Accounts

| Role | Email | Password |
| --- | --- | --- |
| Admin | admin@scalecart.com | ScaleCart@123 |
| Customer | customer1@scalecart.com | ScaleCart@123 |

These credentials are intended for local development only.

## Demo Dataset

The database seeder provisions:

- 60 products
- 6 product categories
- 5 customers
- 1 administrator
- 20 sample orders

## Performance Engineering

- PostgreSQL composite and partial indexes.
- Trigram-based product search indexing.
- Database-level filtering and pagination.
- Redis cache-aside strategy.
- Batch inventory availability requests.
- Connection pooling.
- Indexed SQL Top-K queries.
- k6 performance testing scenarios.

## Project Status

ScaleCart is a portfolio engineering project demonstrating
production-oriented architecture and reliability patterns.

Real payment processing, courier integration, production
security hardening, cloud deployment and measured production-scale
benchmarks are outside the current implementation.

## Author

Ahmed Mohamed Farag

- GitHub: https://github.com/AhmedFarag22
