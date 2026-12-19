# Optional cloud deployment roadmap (not deployed)

This repository demonstrates containerized services locally. To demonstrate
real cloud hosting for the SDE I application, deploy only after the complete
local stack and its CI pass.

## Proposed AWS topology

- ECR: four service images, gateway image, frontend image.
- VPC: public ALB; private subnets for ECS Fargate API/worker tasks,
  RDS PostgreSQL, ElastiCache Redis and Amazon MQ RabbitMQ.
- ECS: separate service definitions for auth, catalog, inventory, order,
  order worker, catalog consumer, gateway and frontend (or serve the built
  SPA through S3/CloudFront). Use service discovery/internal names for API calls.
- RDS: database ownership and least-privilege users per service. Create the four
  database names explicitly, not via the local Docker init script.
- Secrets Manager: use deployment-specific credentials; inject environment values.
  Adapt broker URLs, PostgreSQL TLS settings and Redis TLS/auth to the provisioned
  services; do not reuse the development compose credentials.
- Migrations: one ECS run-task per service, same image with
  `alembic upgrade head` command. Continue rollout only after zero exit code.
- ALB/TLS, DNS, private service discovery, CloudWatch logs/alarms for health,
  pending work and queue delays; add budget alarms before provisioning.

## Suggested implementation sequence

1. Create network/security group definitions; allow the ALB to access only gateway/frontend.
2. Provision RDS, Redis and RabbitMQ privately, inject secrets.
3. Push version-tagged images from a CI workflow with short-lived OIDC credentials.
4. Run migrations; deploy APIs and health probes, then workers and frontend.
5. Run smoke and integration tests against an isolated demo.
6. Record real load-test measurements and clean up unused billable resources.

Assumptions must be checked against your AWS account, region and service quotas.
The local configuration uses HTTP and shared development credentials; production
deployment also needs TLS, service identity, secret rotation, durable queue
operations, security review, backups, retention and reconciliation.
