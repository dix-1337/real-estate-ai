# Real Estate AI

Real Estate AI is a local-first real estate agency application. The planned MVP
includes a public property catalog, client accounts, request management, and an
AI assistant that answers using the catalog and verified knowledge sources.

## Development status

FastAPI, Next.js, PostgreSQL with PostGIS and pgvector, SeaweedFS, a Procrastinate
worker, and Mailpit run locally in Docker Compose. The frontend serves a
Russian-language starter page while the catalog is under development.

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

Compose runs the application and queue migrations after PostgreSQL starts,
then starts the backend, worker, and frontend. Open the
[frontend](http://127.0.0.1:3000/) or check
[`/api/v1/health/ready`](http://127.0.0.1:3000/api/v1/health/ready) on
the same origin. Next.js proxies `/api/v1/*` to FastAPI. Server rendering
queries FastAPI on the internal Compose network. Readiness tracks the
application lifecycle. [OpenAPI docs](http://127.0.0.1:8000/docs) are available
on the backend development port. The services publish their ports only on
loopback. Copy `.env.example` to `.env` to override the ports, log level,
or local development credentials. PostgreSQL uses those credentials when it
initializes an empty volume. Stop the stack with `docker compose down` to
retain the database and object storage volumes. Inspect local test emails in
[Mailpit](http://127.0.0.1:8025/). See the [local deployment guide](docs/DEPLOYMENT.md)
for queue operations and S3 backup and restore.

To create the first local Admin, run the interactive command after migrations
and then sign in at [the login page](http://127.0.0.1:3000/login).

```sh
docker compose run --rm backend /app/.venv/bin/python -m real_estate_ai.modules.identity.cli
```

See the [Identity deployment notes](docs/DEPLOYMENT.md#identity) for the exact
origin, cookie mode, and security ledger settings.

Open [client registration](http://127.0.0.1:3000/register) using a synthetic
email address. Open the verification link in Mailpit and enter the password
from registration. Sign in after verification.

For hybrid development, start the data services with
`docker compose up -d --build --wait postgres object-storage mailpit`, then run these PowerShell
commands from the repository root. Use `../.env` if you configured overrides.

```powershell
cd backend
uv sync --locked
uv run --locked --env-file ../.env.example python -m alembic upgrade head
uv run --locked --env-file ../.env.example python -m alembic -n queue upgrade head
uv run --locked --env-file ../.env.example uvicorn --app-dir src --factory real_estate_ai.main:create_app `
  --loop real_estate_ai.infrastructure.database:database_loop_factory `
  --host 127.0.0.1 --no-access-log --no-proxy-headers --no-server-header
```

To also run the worker on the host, open a second PowerShell session in
`backend`, set `$env:PYTHONPATH = 'src'`, and run
`uv run --locked --env-file ../.env.example python -m real_estate_ai.worker`.

For registration, email verification, and password reset on Windows, run the
backend and worker in Compose and run Next.js on the host. Start the services
from the repository root with `docker compose up -d --build --wait backend worker mailpit`.
The backend writes security markers to the Linux volume. A backend running
directly on Windows returns `503` for a valid reset before changing the account.

### Frontend checks

Use Node.js 24.22.3 and npm 11.19.1 from the `frontend` directory.

```sh
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

Run `npm run dev` for the frontend development server on port 3000. In
hybrid development, Next.js targets `http://127.0.0.1:8000` by default.
Set `REA_BACKEND_ORIGIN` in the frontend process if you start FastAPI on
another port. For a custom standalone build, set the same backend origin
at build time (the rewrite destination) and runtime (server rendering).
The Compose image uses `http://backend:8000` in both places.

Install Chromium once from `frontend`. Run the smoke tests against a
[dedicated E2E stack with synthetic accounts](docs/TESTING.md#локальный-прогон).
Set `REA_E2E_ORIGIN` if you use a different frontend port.

```sh
npx playwright install chromium
npm run test:e2e
```

### OpenAPI types

Run these commands from the repository root with FastAPI running. Use the
backend URL of the revision under test. The separate tool lockfile pins
openapi-typescript and its TypeScript 5 peer.

```sh
npm --prefix tools/openapi ci
npm --prefix tools/openapi run generate -- http://127.0.0.1:8000/openapi.json
npm --prefix tools/openapi run check -- http://127.0.0.1:8000/openapi.json
```

Commit updates to the generated `frontend/src/shared/api/schema.ts` with
the source contract changes. The check exits with a failure if generated
types are out of date and leaves the file untouched.

### Backend checks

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
changes before merging. The Foundation check runs on pull requests to
`main`. See the [testing guide](docs/TESTING.md) for the CI and review policy.

Keep local environment values in an ignored `.env` file. Use
[.env.example](.env.example) for settings documentation and safe placeholders.
Review staged filenames and content before committing. Keep real credentials,
personal data, private dumps, and local generated output out of Git.
