# Real Estate AI

Real Estate AI is a local-first real estate agency application. The planned MVP
includes a public property catalog, client accounts, request management, and an
AI assistant that answers using the catalog and verified knowledge sources.

## Development status

The FastAPI backend and PostgreSQL with PostGIS and pgvector run locally in
Docker Compose. The frontend and application features are planned.

- [Product specification](PROJECT.md) describes requirements and business rules.
- [Architecture](ARCHITECTURE.md) records technical decisions and system boundaries.
- [Roadmap](ROADMAP.md) tracks tasks, dependencies, and acceptance criteria.
- [Contributor instructions](AGENTS.md) define the development and review workflow.
- [Changelog](CHANGELOG.md) records significant changes.

## Run the backend

With Docker Compose available, run from the repository root:

```sh
docker compose up --build --wait
```

Compose runs Alembic after PostgreSQL starts, then starts the backend once the
migration succeeds. Open [OpenAPI](http://127.0.0.1:8000/docs) or check
`/api/v1/health/live` and `/api/v1/health/ready`. Readiness tracks the
application lifecycle. PostgreSQL and the backend publish their ports only
on loopback. Copy `.env.example` to `.env` to override the ports, log level,
or local development credentials. PostgreSQL uses those credentials when it
initializes an empty volume. Stop the stack with `docker compose down` to
retain the database volume.

For hybrid development, start only PostgreSQL with
`docker compose up -d --build --wait postgres`, then run these PowerShell
commands from the repository root. Use `../.env` if you configured overrides.

```powershell
cd backend
uv sync --locked
uv run --locked --env-file ../.env.example python -m alembic upgrade head
uv run --locked --env-file ../.env.example uvicorn --app-dir src --factory real_estate_ai.main:create_app `
  --loop real_estate_ai.infrastructure.database:database_loop_factory `
  --host 127.0.0.1 --no-access-log --no-proxy-headers --no-server-header
```

Use Python 3.14.10 and uv 0.13.10 for local checks. The integration tests use
the database image built by Compose and start separate disposable PostgreSQL
containers on dynamically assigned loopback ports.

```sh
docker compose build postgres
cd backend
uv sync --locked
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked pytest
```

## Contribution and local configuration

The private GitHub repository uses GitHub Flow. After the initial bootstrap on
`main`, use one short-lived branch per roadmap task and write Conventional
Commits. The project owner authorizes pushes and pull requests and accepts
changes before merging. Required CI checks apply once CI is introduced.

Keep local environment values in an ignored `.env` file. Use
[.env.example](.env.example) for settings documentation and safe placeholders.
Review staged filenames and content before committing. Keep real credentials,
personal data, private dumps, and local generated output out of Git.
