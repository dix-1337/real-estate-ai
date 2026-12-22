# Real Estate AI

Real Estate AI is a local-first prototype for a real estate agency in Minsk.
The Russian interface connects a property catalog, client accounts, viewing
requests, a small admin console and a chat assistant to the same PostgreSQL database.
All offers, illustrations and agency policies are for demonstration only.

## Development status

FastAPI, Next.js, PostgreSQL with PostGIS and pgvector, SeaweedFS, a Procrastinate
worker and Mailpit run locally in Docker Compose. The default chat uses a rule-based
Russian planner, LangGraph and real local retrieval. The demo needs no LLM key
or paid service. The optional real mode supports GPT-6 Luna through AnyModel.

- [Prototype scope and verification](PROTOTYPE.md) tracks the local prototype separately.
- [Product specification](PROJECT.md) describes requirements and business rules.
- [Architecture](ARCHITECTURE.md) records technical decisions and system boundaries.
- [Roadmap](ROADMAP.md) tracks tasks, dependencies, and acceptance criteria.
- [Contributor instructions](AGENTS.md) define the development and review workflow.
- [Changelog](CHANGELOG.md) records significant changes.

## Run locally

Use Docker Desktop with Linux containers or Docker Engine with Compose v2.
From the repository root, start a separate local project. These PowerShell
settings keep the demo apart from development and avoid a host PostgreSQL on
port 5432. Repeat the three settings in each new terminal, or put the equivalent
values in a local ignored `.env`. In Bash use `export NAME=value`.

```powershell
$env:COMPOSE_PROJECT_NAME = "rea-prototype"
$env:REA_DB_NAME = "real_estate_prototype"
$env:REA_DB_PORT = "55462"
docker compose up --build --wait --wait-timeout 180
docker compose exec -T backend /app/.venv/bin/python -m real_estate_ai.demo
```

The first import needs internet access to download about 135 MB of
[quantized multilingual E5 small](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78).
The importer checks pinned hashes and caches the tokenizer and ONNX model
in the `model-weights` volume. CPU inference needs no GPU. Re-run the import
after an interrupted download. To refresh an older demo, rebuild both the backend
and frontend and rerun the same import. It replaces only the original photo sets
on untouched seeded listings. Operator edits and publication states are preserved.
On an empty database expect 200 synthetic listings, 188 active offers, 64 generated
[shared illustrations](backend/src/real_estate_ai/modules/properties/photos/README.md)
in use, nine legacy files retained in private S3 and 30 knowledge entries.
The import creates no user accounts.

Open [Real Estate AI](http://127.0.0.1:3000/) using the exact address shown.
The browser origin must match the CSRF configuration. Use synthetic data only.

Compose runs the application and queue migrations after PostgreSQL starts,
then starts the backend, worker, and frontend. Check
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

### Walk through the prototype

1. [Register a client](http://127.0.0.1:3000/register) with a made-up address
   under `example.com` and a unique passphrase of 15 to 128 characters.
   Open the verification link in [Mailpit](http://127.0.0.1:8025/), enter
   the registration password and [sign in](http://127.0.0.1:3000/login).
2. In [Каталог](http://127.0.0.1:3000/catalog) choose аренда, a flat,
   Центральный район and an upper price of 1450 BYN. Open the listing, view
   the photos, save it with the heart and submit a viewing request. Check
   [Избранное](http://127.0.0.1:3000/account/favorites) and
   [Заявки](http://127.0.0.1:3000/account/requests). Rent is monthly.
3. Open [AI-консультант](http://127.0.0.1:3000/assistant) or use
   **Спросить об объекте** on a property. Try the questions below. Reload,
   choose a saved conversation to continue it or use **Удалить диалог**.
   Guests can use one temporary thread. A client account keeps private history.
4. Create the first local Admin in the same Compose project with the interactive
   command below. Use another synthetic address and a private passphrase.
   In another browser profile, sign in and open [Управление](http://127.0.0.1:3000/admin)
   to create a draft, choose demo photos, publish, edit or withdraw it. Open
   [Заявки](http://127.0.0.1:3000/admin/requests) to process a request.
   Reload the client's list to see the new status. A request does not book a time.

```sh
docker compose exec backend /app/.venv/bin/python -m real_estate_ai.modules.identity.cli
```

See the [Identity deployment notes](docs/DEPLOYMENT.md#identity) for the exact
origin, cookie mode, and security ledger settings.

| Try in chat | Expected behavior |
| --- | --- |
| Снять квартиру в Минске до 1800 BYN | Up to five active cards from PostgreSQL with links |
| Две комнаты, до 1450 | Narrow the earlier search |
| Подробнее о первом | Read current listing details, including unknown fields |
| Расскажи о Первомайском районе | A district excerpt with a dated source link |
| Как записаться на просмотр? | The demo agency procedure and a source |
| Какая комиссия агентства? | No claim when evidence is missing |
| Снять квартиру до 1 рубля | An empty result without relaxing the limit |

### Assistant modes

Use the backend variables in [`.env.example`](.env.example). Keep overrides
and credentials in an ignored `.env` or the local environment. Never pass a
key to the browser or a build argument. Recreate the backend after changes
with `docker compose up -d --wait backend`.

- `REA_AI_MODE=demo` is the default. The deterministic planner understands
  common Russian search phrases. Start a new conversation
  to reset filters. Local E5 embeddings (384 dimensions), pgvector and Russian
  full-text search retrieve published entries covering nine districts and
  21 demo agency topics. Expand **Источник** to inspect the evidence.
- `REA_AI_MODE=real` requires an approved HTTPS Chat Completions base URL
  including its API prefix in `REA_LLM_BASE_URL`, `REA_LLM_MODEL`, `REA_LLM_KEY`
  and a positive `REA_AI_DAILY_TOKENS`. Use only a provider and budget
  you authorize. Its model must support streamed required tool calls with
  parallel calls disabled and usage reporting. The question, active filters,
  selected public listing fields or a published passage can leave the machine.
  The gateway makes at most two calls per question. There is no automatic
  paid retry or fallback to demo.
- `REA_AI_MODE=off` disables new questions. Listings and requests still work.

For [AnyModel](https://anymodel.org/ru/faq), set `REA_LLM_KEY` privately in
the ignored root `.env` and use the following settings. Check the
[provider's current rates](https://anymodel.org/ru/pricing) before enabling real mode.

```dotenv
REA_AI_MODE=real
REA_LLM_BASE_URL=https://anymodel.org/v1
REA_LLM_MODEL=cx/gpt-6-luna
REA_AI_DAILY_TOKENS=200000
```

The local limit covers a rolling 24-hour window for the entire backend.
Each question reserves 32,768 tokens. A successful response with usage
releases the unused portion. Failed calls or missing usage retain the
reservation. The provider applies its own billing and key limits separately.
The chat shows **Внешняя модель** when configured. To switch back, set
`REA_AI_MODE=demo` and recreate the backend.

In real mode, the first model call selects a read-only tool. After SQL search
or retrieval, the model writes a short reply with references to listing
fields or published sentences. The backend checks the references and wording,
inserts the verified values, and supplies the cards and source links. If it
cannot validate the draft, it shows verified catalog data or explains the gap.
This keeps numeric values, amenities and source claims under server control.

The browser receives progress, then verified text fragments and a saved
result over POST + SSE. After a disconnect, **Обновить диалог**
reads the saved state without resubmitting the question. Interrupting a stream
may still incur provider charges. The rolling 24-hour limits are 8 questions
per guest session, 40 per client and 20 per staff account. A real request
reserves one token against the shared allowance. Completed requests are charged
at reported usage. Failed or unmetered requests count for at least 32768 tokens.
In-flight requests can exceed the remaining allowance. Set spending limits at the provider as well.

### Hybrid development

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

The repository uses GitHub Flow. The local Prototype First workflow allows
multiple functional blocks on one branch with a commit per block.
Outside the prototype, use one short-lived branch per roadmap task and write
Conventional Commits. The project owner authorizes pushes and pull requests and accepts
changes before merging. The Foundation check runs on pull requests to
`main`. See the [testing guide](docs/TESTING.md) for the CI and review policy.

Keep local environment values in an ignored `.env` file. Use
[.env.example](.env.example) for settings documentation and safe placeholders.
Review staged filenames and content before committing. Keep real credentials,
personal data, private dumps, and local generated output out of Git.
