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
- Local prototype with a Russian home page, filterable Minsk catalog, private
  property images, client favorites, viewing requests and admin workflows.
- Repeatable demo import of 200 offers and 30 knowledge entries, local CPU
  embeddings, pgvector and Russian full-text retrieval with citations.
- LangGraph chat with constrained tools, an optional Chat Completions gateway,
  a clearly labeled deterministic mode, SSE, private history and usage limits.
- GPT-6 Luna support for streamed tool calls through AnyModel in real mode.

### Changed

- The demo catalog now uses 64 generated Minsk housing illustrations with
  repeatable, property-specific galleries and fewer neighboring duplicate covers.
- Real-mode chat now composes and verifies contextual replies from catalog
  results and published evidence within the existing two-call limit.
- Added a scoped Prototype First workflow and separate progress checklist.
  Production task acceptance and release gates remain separate.
- Documented coordinated PostgreSQL and S3 backup and restore for the local
  Compose stack.

### Fixed

- Preserve catalog filters, pending edits and conversation drafts during navigation
  and transient failures. Recheck the assistant mode before submitting a question.
- Validate listing and action payloads, restore guest actions after session expiry,
  and keep photo previews from exhausting the administrator's save quota.
- Respect explicit search limits and numbered follow-ups in chat, keep history
  ordered after clock adjustments and settle interrupted usage before admission.
