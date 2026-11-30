# Real Estate AI

Real Estate AI is a local-first real estate agency application. The planned MVP
includes a public property catalog, client accounts, request management, and an
AI assistant that answers using the catalog and verified knowledge sources.

## Development status

The FastAPI backend foundation runs locally in Docker Compose. The database, frontend, and application features will be added in later tasks.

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

Open [OpenAPI](http://127.0.0.1:8000/docs) or check
`/api/v1/health/live` and `/api/v1/health/ready`. Readiness tracks the
application lifecycle. The service binds to loopback by default. To override
the host port or application log level, copy `.env.example` to `.env` and
adjust the values. Stop the local stack with `docker compose down`.

To run the checks outside Docker, use Python 3.14.10 and uv 0.13.10:

```sh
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
