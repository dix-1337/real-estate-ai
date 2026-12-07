# Changelog

## [Unreleased]

### Added

- Root project specifications, a contributor workflow, and a repository README.
- Repository defaults for line endings, editor behavior, and exclusion of local
  configuration, credentials, and generated artifacts.
- FastAPI backend foundation with typed settings, health endpoints, safe problem responses, structured request logs, and a local Compose service.
- PostgreSQL with PostGIS and pgvector, an Alembic startup migration, async database sessions, and isolated PostgreSQL integration tests.
- Next.js frontend foundation with a responsive Russian-language starter page,
  shared UI and query provider, component testing, and a local Compose service.
- Same-origin API routing, OpenAPI-generated TypeScript types with a drift
  check, and API readiness feedback in the frontend.
- Private local S3 storage with SeaweedFS, a boto3 adapter, and a verified
  backup and restore procedure.
- A PostgreSQL-backed durable queue with atomic enqueue, a Compose worker with
  automatic stalled-job recovery, and a local Mailpit SMTP smoke check.
- GitHub Actions checks for lint, types, tests, branch coverage, Compose build,
  OpenAPI drift, Chromium smoke, and security scans.
- Identity detailed design covering accounts, sessions, access rules, security
  email, privacy, and the planned verification scenarios.
- PostgreSQL-backed account and guest sessions, Argon2id sign-in, same-origin
  CSRF checks, private profile rendering, and an interactive first Admin command.
- Client registration and one-time email verification with asynchronous Mailpit
  delivery, resend, and persisted security markers.
- Password recovery with one-time links, session revocation, and a durable
  security marker for completed resets.
- Self-service profiles, password changes, and confirmed email changes with
  security notices and session revocation.

### Changed

- Documented coordinated PostgreSQL and S3 backup and restore for the local
  Compose stack.
