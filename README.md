# Real Estate AI

Real Estate AI is a local-first real estate agency application. The planned MVP
includes a public property catalog, client accounts, request management, and an
AI assistant that answers using the catalog and verified knowledge sources.

## Development status

The FastAPI backend and Next.js frontend foundations run locally in Docker
Compose. The frontend serves a Russian-language starter page while the catalog
is under development.

- [Product specification](PROJECT.md) describes requirements and business rules.
- [Architecture](ARCHITECTURE.md) records technical decisions and system boundaries.
- [Roadmap](ROADMAP.md) tracks tasks, dependencies, and acceptance criteria.
- [Contributor instructions](AGENTS.md) define the development and review workflow.
- [Changelog](CHANGELOG.md) records significant changes.

## Run locally

With Docker Compose available, run from the repository root:

```sh
docker compose up --build --wait
```

Open the [frontend](http://127.0.0.1:3000/) or [OpenAPI](http://127.0.0.1:8000/docs).
The backend exposes
`/api/v1/health/live` and `/api/v1/health/ready`. Readiness tracks the
application lifecycle. Both services bind to loopback by default. To override
a host port or the backend log level, copy `.env.example` to `.env` and
adjust the values. Stop the local stack with `docker compose down`.

### Frontend checks

Use Node.js 24.22.3 and npm 11.19.1 from the `frontend` directory.

```sh
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

Run `npm run dev` for the frontend development server on port 3000.

### Backend checks

Use Python 3.14.10 and uv 0.13.10 from the repository root.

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
