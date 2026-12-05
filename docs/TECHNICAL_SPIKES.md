# Технические эксперименты

## SPK-01 — Stack Compatibility

Дата проверки — 2026-12-01. Задача — FND-02. База эксперимента — `d4db5cb`.
Владелец принял FND-02 и согласовал матрицу стартовых версий и правила pinning 2026-12-01. Остальные части OD-01 остаются открытыми.

**Гипотеза.** Утверждённый стек собирается и выполняет минимальные сценарии
на Windows с Linux-контейнером PostgreSQL. Установки воспроизводятся по
`uv.lock` и `package-lock.json`. Критерии — успешные установки, запуск
HTTP API, работа PostgreSQL с двумя расширениями, production-сборка
frontend и smoke-проверки основных инструментов.

### Среда и матрица

Windows 11 Home x64 (10.0.26300), WSL 2.6.3, Docker Desktop
`desktop-linux` (Engine 29.7.2, Compose 5.4.0, linux/x86_64).
В PATH были Python 3.13.3, Node 24.13.1 и npm 11.8.0.
`uv` 0.13.10 установлен через WinGet и вызван по полному пути.
Проверенные runtime установлены в каталог эксперимента. ZIP Node сверён
с SHA-256 из официального `SHASUMS256.txt`.

| Слой | Согласованные версии | Официальные источники |
| --- | --- | --- |
| Python | CPython 3.14.10, uv 0.13.10 | [Жизненный цикл CPython](https://devguide.python.org/versions/), [CPython 3.14.10](https://www.python.org/downloads/release/python-31410/), [uv lock и sync](https://docs.astral.sh/uv/concepts/projects/sync/) |
| Backend | FastAPI 0.165.0, Pydantic 2.14.4, Uvicorn 0.55.0 | [Политика версий FastAPI](https://fastapi.tiangolo.com/deployment/versions/), [Pydantic](https://docs.pydantic.dev/latest/install/), [Uvicorn](https://www.uvicorn.org/settings/) |
| SQL и миграции | SQLAlchemy 2.1.9 (`asyncio`), Psycopg 3.3.9 (`binary`), Alembic 1.20.1 | [SQLAlchemy PostgreSQL dialect](https://docs.sqlalchemy.org/en/21/dialects/postgresql.html), [Psycopg 3](https://www.psycopg.org/psycopg3/docs/basic/install.html), [Alembic](https://alembic.sqlalchemy.org/en/latest/tutorial.html) |
| PostgreSQL | PostgreSQL 17.12 Bookworm, PostGIS 3.7.0, pgvector 0.8.7 | [PostgreSQL support](https://www.postgresql.org/support/versioning/), [PGDG APT](https://www.postgresql.org/download/linux/debian/), [PostGIS 3.7.0](https://postgis.net/2026/10/PostGIS-3.7.0/), [pgvector](https://github.com/pgvector/pgvector) |
| JavaScript | Node.js 24.22.3 LTS, npm 11.19.1 | [Node.js LTS](https://nodejs.org/en/about/previous-releases), [дистрибутив Node.js](https://nodejs.org/dist/v24.22.3/), [npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci/) |
| Frontend | Next.js 16.4.6, React и React DOM 19.3.1, TypeScript 6.0.3, Tailwind CSS и `@tailwindcss/postcss` 4.3.5, PostCSS 8.5.34, shadcn CLI 4.23.1 | [Установка Next.js](https://nextjs.org/docs/app/getting-started/installation), [Tailwind v4 и React 19 в shadcn](https://ui.shadcn.com/docs/tailwind-v4), [shadcn CLI](https://ui.shadcn.com/docs/cli) |
| Lint | Ruff 0.17.6, ESLint 10.16.0, `@next/eslint-plugin-next` 16.4.6, `typescript-eslint` 8.74.0 | [Ruff](https://docs.astral.sh/ruff/installation/), [поддержка ESLint](https://eslint.org/version-support/), [Next ESLint plugin](https://nextjs.org/docs/app/api-reference/config/eslint) |
| Тесты | pytest 9.2.0, Testcontainers 4.15.0, Vitest 5.1.2, Playwright 1.65.1 | [pytest](https://docs.pytest.org/en/stable/getting-started.html), [Testcontainers](https://testcontainers-python.readthedocs.io/en/latest/), [Vitest](https://vitest.dev/guide/), [Playwright](https://playwright.dev/docs/intro) |

Точные версии проверены по метаданным издателей в PyPI и npm Registry
и по установленным пакетам. В frontend-пробе также закреплены
`@types/node` 24.19.4, `@types/react` 19.3.3 и `@types/react-dom`
19.3.0. Для сгенерированной кнопки пресет shadcn `base-nova` установил
`@base-ui/react` 1.9.0, `class-variance-authority` 0.7.1, `cn`
0.5.2, `lucide-react` 1.84.0 и `tw-animate-css` 1.4.0. Пресет
служил для проверки генерации и сборки.

### Проверки и фактический результат

| Проверка | Команды и наблюдаемый эффект |
| --- | --- |
| Python, установка и lint | `uv python install 3.14.10 --no-bin`, `uv lock --python 3.14.10`, `uv sync --locked --python 3.14.10`, `uv lock --check`, `uv run --locked ruff check .`. Разрешено 39 пакетов, из них 38 установлены на Windows. Ruff прошёл. |
| HTTP | `uv run --locked pytest -s -q`. Один тест поднимал Uvicorn на loopback и получил OpenAPI 3.1, HTTP 200 для `{"value":2}` и HTTP 422 для `{"value":0}` на маршруте с моделью Pydantic. |
| PostgreSQL | Тот же прогон pytest. Второй тест создал отдельный контейнер PostgreSQL 17.12 с tmpfs и портом на loopback. Alembic выполнил upgrade с двумя `CREATE EXTENSION`; проверены версии, запросы `<->` и `ST_DWithin`, чтение записи через async SQLAlchemy/Psycopg и удаление тестовой таблицы на downgrade. Дополнительный HTTP-запрос к Uvicorn с `--loop spike_loop:make_loop` вернул 200 и `{"count":1}` из PostgreSQL. Итоговый прогон — 2 passed. |
| JavaScript, генерация и lockfile | `npm install --strict-peer-deps`, `shadcn init --defaults --template next --no-monorepo button`, `npm install --package-lock-only`, `npm ci --strict-peer-deps`, `npm ls --depth=0`. shadcn сгенерировал кнопку, npm установил 389 пакетов из lockfile, SHA-256 файла при `npm ci` сохранился. |
| Frontend | `npm run lint`, `npm run build`, `npm run typecheck`, `npm run unit`, `playwright install chromium`, `npm run e2e`. ESLint и `tsc --noEmit` прошли. Next.js собрал статическую страницу в production-режиме. Vitest — 1 passed. Playwright — 1 passed в Chromium 159.0.8154.6 (ревизия 1255): HTTP 200, видимый shadcn Button и вычисленный `padding-top: 16px` от Tailwind. |

Временный DB-образ собран на базе
`postgres:17.12-bookworm@sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7`.
`docker run --rm --entrypoint dpkg-query` подтвердил версии
`postgresql-17-postgis-3` и `postgresql-17-postgis-3-scripts`
`3.7.0+dfsg-2.pgdg12+1` и `postgresql-17-pgvector`
`0.8.7-2.pgdg12+1`. Версии расширений подтверждены запросом к
`pg_extension`. Это основа для повторной проверки образа в SPK-02.

Контрольные суммы временных lockfiles (SHA-256):

- `uv.lock` — `2cde9b2a18da41fd73b870d9cafe0d7b22aa778b3ca8b21a7d394d53c7f17147`.
- `package-lock.json` — `b128b4c5f85678b1fef2b58c4360ff2e5a52c9f1f3ff06b339ee491bee0ab5f1`.

### Ограничения и pinning

- Windows: Psycopg async с системным `ProactorEventLoop` вернул
  `InterfaceError`. Повтор с явным `SelectorEventLoop` через
  `asyncio.run(..., loop_factory=...)` прошёл. Способ создания цикла
  для тестового Uvicorn дополнительно проверен через `--loop` с импортируемой фабрикой. Интеграция в штатные точки входа относится к foundation. [Psycopg async](https://www.psycopg.org/psycopg3/docs/advanced/async.html)
- Docker: первое подключение Testcontainers подтвердило запуск PostgreSQL.
  Финальный прогон использовал явный loopback, временное хранилище и
  отключил Ryuk только для этого процесса. Контейнер удалялся контекстным
  менеджером. Формат настройки тестового окружения и CI остаётся предметом FND-09.
- ESLint 10 и `eslint-config-next@16.4.6` конфликтовали через peer
  dependencies, включая `eslint-plugin-import` и `eslint-plugin-jsx-a11y`.
  Кандидат — ESLint 10, рекомендованные правила `typescript-eslint` и
  рекомендованные/Core Web Vitals правила официального Next-плагина напрямую.
  Установка с `--strict-peer-deps` прошла без `--force` и
  `--legacy-peer-deps`. TypeScript 6.0.3 попадает в диапазон
  `typescript-eslint` `>=4.8.4 <6.1.0`.
- Для foundation закрепить точные версии runtime, менеджеров пакетов и прямых
  зависимостей согласно согласованной матрице. Проверять актуальность
  `uv.lock` через `uv lock --check` и устанавливать через
  `uv sync --locked`. Коммитить `package-lock.json` вместе с манифестом и
  устанавливать через `npm ci`. Обновлять версии и lockfiles осознанно в одном
  изменении с повтором затронутых проверок. Для образов закреплять patch-тег
  и digest, для расширений PostgreSQL — версии пакетов PGDG.
- Результаты относятся к указанной смеси Windows и linux/amd64. Полный
  Compose-запуск, переносимость на другие платформы, CI и стек AI данным
  экспериментом не проверялись. Временные smoke-файлы и lockfiles служили
  эксперименту. Рабочие lockfiles появятся вместе с пакетами приложений.

## SPK-02 — PostgreSQL + pgvector + PostGIS

Дата проверки — 2026-12-01. Задача — FND-04. База эксперимента — `633d9a5`.
Статус — PASSED.

**Гипотеза.** Образ из SPK-01 поддерживает оба расширения в одной БД.
На чистой БД должны пройти миграции Alembic, SQL-запросы через AsyncSession
и Psycopg, точный векторный и пространственный поиск. Тестовая БД должна
быть изолирована от Dev, а запись в Dev — пережить перезапуск с тем же томом.

**Среда.** Windows 11 / PowerShell, Docker Engine 29.7.2 (Linux amd64),
Compose 5.4.0, Python 3.14.10, uv 0.13.10. SQLAlchemy 2.1.9,
Psycopg 3.3.9, Alembic 1.20.1, Testcontainers 4.15.0 и pytest 9.2.0
взяты из согласованной матрицы SPK-01.

| Проверка | Команда и результат |
| --- | --- |
| Образ | `docker build --pull=false -t real-estate-spk02-postgres:candidate -` собрал кандидат по рецепту SPK-01; ID `sha256:46f870fc6bc32e2282b46bce13066445ec3bdab1f2d333faf21ddbd68a3ebd46`. `docker run --rm --entrypoint dpkg-query` подтвердил три закреплённых пакета. |
| Миграции и запросы | `uv run --project test-results/spk02-fnd04 --locked pytest test-results/spk02-fnd04/test_database.py -q --tb=short` — 1 passed. Alembic применил миграцию к чистому PostgreSQL 17.12 и выполнил downgrade и повторный upgrade. `pg_extension` подтвердил PostGIS 3.7.0 и vector 0.8.7. Запросы `<->` и `ST_DWithin` вернули только ожидаемую запись. Commit виден в отдельной сессии, rollback сохранил прежнее состояние, CHECK и PRIMARY KEY вернули SQLSTATE 23514 и 23505. |
| Перезапуск | Временный Compose-проект с именованным томом и без опубликованного порта БД прошёл `up -d --wait`, `restart postgres` и `up -d --force-recreate --wait`. `psql` подтвердил сохранность записи 42 после обоих действий и наличие обоих расширений. |

Тестовый контейнер использовал tmpfs и динамический порт на loopback.
Первый запуск пробы остановился при настройке контейнера из-за повторной
передачи аргумента `ports`. Повтор с настройкой loopback через карту портов
и штатным tmpfs mount прошёл. В пробе Ryuk отключался только для процесса
pytest, контейнер удалялся контекстным менеджером. Временный Compose-проект
и его тестовый том удалены, данные Dev не использовались.

**Решение владельца от 2026-12-01.** Для FND-04 согласован проверенный
рецепт из SPK-01: `postgres:17.12-bookworm` с digest
`sha256:1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7`,
`postgresql-17-postgis-3` и `postgresql-17-postgis-3-scripts` версии
`3.7.0+dfsg-2.pgdg12+1` и `postgresql-17-pgvector` версии
`0.8.7-2.pgdg12+1`. Рецепт закрепляет базовый образ и три прямых пакета.
Транзитивные пакеты APT зависят от состояния репозиториев при сборке.
Результат относится к проверенному окружению и синтетическим данным.

## SPK-05 — OpenAPI & TypeScript Integration

**Статус:** PASSED, 2026-12-01. База эксперимента — `bcaffe2`, Windows 11 /
PowerShell, Docker Engine 29.7.2, Next.js 16.4.6, TypeScript 6.0.3,
openapi-typescript 7.13.0 и Playwright 1.65.1 с локальным Chrome.

**Гипотеза.** Next.js может проксировать `/api/v1/*` на существующий FastAPI
и читать тот же API из SSR. OpenAPI 3.1 достаточно для генерации типов ответов
и проверки drift.

| Проверка | Результат |
| --- | --- |
| `docker compose --env-file .env.example -p real-estate-spk05 up -d --wait --no-build backend` | PostgreSQL, миграция и FastAPI стартовали в изолированном проекте. Использованы альтернативные loopback-порты, поскольку Windows не дал привязать 5432. |
| Next.js dev с временным rewrite и Playwright | SSR без JavaScript отобразил `ready`. Браузер получил 200 по origin Next.js. Запрос к отсутствующему маршруту вернул 404 и `application/problem+json`. `X-Trace-ID` совпал с `trace_id` в теле. |
| Два запуска `openapi-typescript` с OpenAPI URL FastAPI, затем `--check` | HTTP вернул OpenAPI 3.1. Хеш сгенерированного файла совпал при повторной генерации. Проверка актуальности завершилась кодом 0. |
| `--check` со схемой, где добавлено значение enum `Health.status` | Код 1 и сообщение `Generated types are not up-to-date!`. Проверка исходной схемы снова вернула 0. |
| `tsc --ignoreConfig --strict --noEmit --skipLibCheck` | TypeScript 6.0.3 принял тип ответа readiness из сгенерированного `paths`. |

**Решение OD-01, согласовано владельцем при условии успешного SPK-05.**
Браузер использует относительные URL, Next.js rewrites маршрутизирует только
`/api/v1/*`, SSR использует заданный на сервере origin FastAPI. В standalone
rewrite определяется при сборке, поэтому Compose использует один внутренний
адрес для сборки и выполнения. Для генератора выделен отдельный npm lockfile
с TypeScript 5 как peer-зависимостью. Версия TypeScript приложения — 6.0.3.

Проверки сессий, CSRF и SSE относятся к SPK-07 и SPK-10. Актуальность
генерируемых типов проверяется локальной командой FND-06. Подключение CI
предусмотрено FND-09.

## SPK-04 — S3 Compatibility

**Дата:** 2026-12-01. **Результат:** PASSED. Проверенная ревизия `e326f34`.
Windows 11, PowerShell, Docker Engine 29.7.2, Compose 5.4.0, Linux amd64,
CPython 3.14.10, uv 0.13.10. Использовались два отдельных Compose-проекта
с синтетическими объектами и один проект для smoke полного стека.

Владелец согласовал SeaweedFS 4.56 (`weed mini`) и boto3 1.44.15
для локального хранения в рамках OD-01/08. Применимая часть OD-07 для FND-07
ограничена закрытым хранением. Правила форматов, quarantine и публикации
остаются предметом соответствующих задач.

| Команда или проверка | Фактический результат |
| --- | --- |
| `uv run --project backend --locked python backend/scripts/verify_storage.py seed` | PUT, GET и HEAD подтвердили содержимое и метаданные объекта 5 632 000 байт. Анонимный GET и CreateBucket с ключом приложения получили 403. Прерванный PUT отсутствовал при HEAD. |
| `docker port`, `netstat -lnt`, `docker network inspect` | Только S3 опубликован на loopback хоста. Admin HTTP/gRPC слушали loopback контейнера. В сети хранения находились backend и SeaweedFS. |
| `docker compose stop object-storage`, `verify_storage.py outage` | Адаптер вернул ошибку хранилища при отключении S3. |
| Холодный `tar` тома и `up -d --force-recreate --wait object-storage`, затем `verify_storage.py restart` | Содержимое и метаданные совпали. Прерванный PUT отсутствовал, запрет анонимного доступа сохранился. |
| Распаковка в свежий том, `up -d --wait object-storage`, затем `verify_storage.py restore` | Содержимое и метаданные совпали. Анонимный GET получил 403. Повторный DELETE завершился успешно, HEAD подтвердил отсутствие объекта. |
| `docker compose --env-file .env.example -p rea-fnd07-smoke up --build --wait`, затем чистый запуск `up --wait --no-build` | Стек собрался и поднялся, Alembic завершился с кодом 0. Same-origin readiness вернул 200, backend из контейнера загрузил, скачал и удалил тестовый объект через внутреннюю сеть. |
| `uv sync --locked`, `uv run --locked ruff check`, `uv run --locked ruff format --check`, `uv run --locked pytest` | Lockfile и Ruff прошли, pytest — 5 passed, включая PostgreSQL. |
| `npm --prefix tools/openapi run check -- http://127.0.0.1:18007/openapi.json`, `npm run test:e2e` | OpenAPI-типы актуальны, Playwright — 3 passed на origin порта 13007. |

Первый restore остановился на проверке пустого тома: Docker скопировал
файлы из образа. Параметр `nocopy: true` устранил это поведение. При
промежуточном пересоздании backend прокси Next.js кратковременно вернул 500.
Чистый запуск и последующие E2E прошли. Команды для повторения SPK-04
приведены в [локальной инструкции](DEPLOYMENT.md#резервное-копирование-и-восстановление).

## SPK-03 — Procrastinate Atomic Enqueue

**Результат:** PASSED 2026-12-03 на базе `fc71fa1`, Windows 11 / PowerShell,
Python 3.14.10, SQLAlchemy 2.1.9, Psycopg 3.3.9 и существующий образ проекта
`real-estate-ai-postgres:17.12`. Проверки использовали отдельный контейнер
PostgreSQL с tmpfs, случайным портом на loopback и синтетическими данными.
Procrastinate установлен во временное окружение `uv run --with`.

| Проверка | Наблюдаемый результат |
| --- | --- |
| `uv run --locked --directory backend --with procrastinate==3.12.0 --with psycopg==3.3.9 python ../private/spk03_queue.py` | `Task.configure(connection=driver_connection).defer_async()` использует Psycopg 3 соединение из `AsyncSession`. Отдельное соединение worker не видело запись и задачу до commit. После rollback их не было, после commit worker выполнил задачу и записал эффект. |
| Retry, timeout, конкурентное выполнение | Повтор после ошибки, вызванной после записи эффекта, завершился успешно со второй попытки. Два задания одновременно обрабатывали один логический ключ, и уникальное ограничение оставило одну запись. Таймаут в обработчике перевёл задачу в `failed` без побочного эффекта. |
| Принудительная остановка процесса и восстановление | Worker остановлен после фиксации эффекта. Задача осталась в `doing`, стала доступна через `get_stalled_jobs()` после истечения heartbeat и возвращена в очередь через `retry_job()`. Новый процесс завершил её, количество записей эффекта осталось равным одной. Для восстановления нужен явный вызов, одного перезапуска worker недостаточно. |
| Очистка через `delete_old_jobs()` | Старая успешная задача и связанные события удалены. Новая успешная, старая ожидающая и старая неуспешная задачи сохранены. |
| `uv run` с Procrastinate 3.11.0 и 3.12.0, `../private/spk03_migration.py bootstrap/upgrade` | Создана исходная схема 3.11.0, применены пять поставляемых pre/post SQL-миграций 3.12.0. Задача, поставленная до обновления, обработана worker 3.12.0. Чистая установка схемы 3.12.0 проверена первым экспериментом. |
| `uv run --locked --directory backend pytest`, Ruff check и format check | 5 тестов прошли, включая проверки PostgreSQL. Ruff прошёл. |

Кандидат для OD-01 — `procrastinate==3.12.0` с `PsycopgConnector` без
дополнительных extras. Пробное разрешение зависимостей на копии lockfile
добавило `asgiref 3.13.0`, `attrs 26.1.0`, `croniter 7.0.0` и
`psycopg-pool 3.3.3`. Версии всех ранее закреплённых пакетов сохранились.
Для локального SMTP smoke предлагается
`axllent/mailpit:v1.34.1@sha256:1c0beb8db617aa61841cfcbb166529a6c246f606059038e3b0bf08d609fbfb3d`.
Манифест образа проверен через `docker buildx imagetools inspect`.
Письмо можно отправить через стандартный `smtplib`.

Идемпотентность подтверждена для синтетического эффекта в PostgreSQL.
Политика доставки бизнес-уведомлений остаётся предметом OD-05.

## SPK-06 — Local Resource Consumption

**Результат A01:** PASSED, 2026-12-03, ревизия `239d0d2`.
Гипотеза — текущий foundation можно запустить на рабочей машине и снять
базовые замеры CPU, RAM и диска. Пороги для выбора минимальной конфигурации
не согласованы (OD-08/09).

**Среда.** Windows 11 10.0.26300, Ryzen 7 7840H (8 ядер, 16 потоков),
15,2 GiB видимой ОС RAM, Docker Desktop с Linux/WSL2, Engine 29.7.2,
Compose 5.4.0, Docker VM с 16 логическими CPU и 7,35 GiB RAM. Новый
Compose-проект, новые тома, `.env.example` и PostgreSQL на порту 25432.
В `compose.yaml` пока нет именованных профилей. Для полного локального
запуска работали шесть контейнеров, `migrate` был завершён.

**Метод.** Пять снимков `docker stats --no-stream` после readiness
и пять во время smoke. Один локальный клиент выполнил 60 итераций запросов
к `/` и `/api/v1/health/ready` через frontend с паузой 200 мс между
итерациями. Все 120 ответов — HTTP 200. В таблице приведены диапазоны суммы
по шести контейнерам для каждого снимка. 100% CPU соответствует одному
логическому CPU. Это краткие отсчёты, в том числе с фоновыми healthchecks.
Память Docker VM и других процессов хоста в суммы не входит.

| Полный Compose | CPU | RAM |
| --- | ---: | ---: |
| Без тестовых запросов | 3,3–33,2% | 426–438 MiB |
| HTTP smoke | 8,7–177,5% | 436–455 MiB |

**Диск.** `docker image inspect` для пяти уникальных образов показал
суммарно 684,4 MiB без вычета общих слоёв. `du -sk` до записи
восстановительной фикстуры показал 72 100 KiB для PostgreSQL и 484 KiB
для SeaweedFS. Build cache, виртуальный диск Docker и хостовые зависимости
в эти значения не входят.

**Решение OD-08/09 для A01.** Владелец принял замеры SPK-06 как базу сравнения 2026-12-03. Требования к оборудованию и параметры нагрузочного тестирования остаются открытыми. Foundation запускался без AI-компонентов, моделей и
платных ключей. Измерения на 50 активных пользователей и 1 000+ объектов
остаются в QLT-07. Повторить SPK-06 в A07 и A08 с измерением AI и
retrieval, включая влияние на каталог и память процессов с embeddings.

## SPK-07 — Sessions, Cookies, CSRF & Next SSR

**Статус:** PASSED после успешного CI и merge IDN-02. Независимое ревью и приёмка подтверждены владельцем на 5c0d940. Повтор для SSE запланирован в AIC-04.
[План эксперимента](design/IDENTITY.md#11-spk-07--sessions-cookies-csrf--next-ssr).

**Среда.** Foundation на `a1d8b1a`, проверенная реализация `215965f`.
Windows 11 и Docker Desktop с Linux
containers, Docker Engine 29.7.2, Compose 5.4.0, PostgreSQL 17.12,
Python 3.14.10, Next.js 16.4.6, Node 24.22.3 и Playwright 1.65.1 Chromium.
В изолированных PostgreSQL и Compose использовались синтетические
аккаунты. Фикстура эксперимента проверяла rewrite Foundation с помощью
минимального FastAPI и защищённого SSR, а готовый срез проверялся штатными тестами.

| Критерий | Наблюдение |
| --- | --- |
| SPK-07-01 | В Chromium bootstrap создал HttpOnly guest cookie. Login вернул две отдельные строки Set-Cookie через Next, выдал auth cookie и удалил guest. Идентификаторы недоступны через document.cookie. Политика HTTPS проверена отдельно по атрибутам обеих cookie. |
| SPK-07-02 | Два browser context без JS получили только свой профиль. Probe проверил передачу только auth cookie, навигацию RSC, Back, reload и no-store. Production Next отдаёт также private. Next dev переписывает HTML Cache-Control в no-store. |
| SPK-07-03 | Отклонены отсутствующий, чужой и null Origin, неверный и чужой CSRF. Guest POST logout и доступ к /auth/me отклонены. Валидный Origin и текущий CSRF разрешили login и logout. |
| SPK-07-04 | Login сменил guest/auth ID и CSRF. Повтор старых токенов отклонён. Logout и изменение версии полномочий видны второму backend с общей PostgreSQL. Отдельная сессия осталась действительна после logout. |
| SPK-07-05 | Absolute и idle expiry не возобновились при replay. Параллельное чтение сохранило монотонный last_seen. При недоступной БД защищённый запрос вернул 503 RFC 9457. |
| SPK-07-06 | Foundation rewrite оставлен. Uvicorn игнорирует forwarded headers. В Compose и hybrid dev смена присланных X-Forwarded-For/Host/Proto не меняла результат Origin и общий TCP peer bucket, после заполнения получен 429 с Retry-After. |
| SPK-07-07 | Test-only DELETE с JSON прошёл real HTTP через Next, OpenAPI объявил requestBody, openapi-typescript 7.13.0 сгенерировал тип. Отклонённый запрос вернул безопасный RFC 9457. |

**Проверки.** Production Compose и hybrid dev прошли
`npm run test:e2e` по 5 тестов. Для hybrid установлен
`REA_E2E_NEXT_DEV=1`. Постоянные сценарии отражены в
[Chromium E2E](../frontend/e2e/identity.e2e.ts) и
[PostgreSQL integration](../backend/tests/integration/test_identity_postgres.py).
Временный probe запускался через Uvicorn с `--no-proxy-headers`,
`docker compose up --build -d`, `node build/spk07/browser.mjs`,
`python build/spk07/db_probe.py` и `openapi-typescript`.
Реальная TLS-проверка отложена до B согласно плану. Атрибуты `Secure`,
`HttpOnly`, host-only `Path=/`, имена `__Host-*` и `SameSite=Lax`
проверяются на настройке HTTPS origin в integration.

### IDN-02 — Argon2id и blocklist

Одноразовый запуск `docker compose run --no-deps --rm` на образе backend
с `uv run --no-project --no-build --with argon2-cffi==25.1.0 --with argon2-cffi-bindings==26.2.0`.
Один процесс с 16 доступными CPU, Docker VM с 7,35 GiB RAM. По 24 операции
на режим после начального hash/verify. KDF вынесен из event loop в потоки.
Профиль RFC_9106_LOW_MEMORY, 64 MiB, t=3, p=4, salt 16 B, digest 32 B.

| Операция | p95 при 1 KDF | p95 при 2 KDF |
| --- | ---: | ---: |
| Hash | 53,8 мс | 77,7 мс |
| Verify | 60,2 мс | 71,6 мс |

Пиковый RSS процесса 158,8 MiB. При двух одновременных KDF
p95 задержки таймера event loop составил 1,1 мс, максимум 2,1 мс.
OOM не наблюдался. Применён исходный профиль и предел в 2 KDF
одновременно с очередью до 8 на процесс и 503 при перегрузке.

Владелец согласовал `argon2-cffi==25.1.0`, `email-validator==2.4.0`,
`react-hook-form@7.92.0` и `zod@4.6.7` 2026-12-03.
Изменения транзитивных зависимостей ограничены
`argon2-cffi-bindings`, `cffi`, `dnspython` и `pycparser`.

Локальный blocklist берётся из дистрибутива Django по коммиту
`47fe39af56ecd0ad73b9c7562511015e96b91b80`. В архиве проверено 19 640
строк списка распространённых паролей, собранного Royce Williams.
SHA-256 архива
`3c1baed62596de36860824eb3f436d5932d37ca8b06e59df78f5a44ec175afe4`.
Лицензия BSD-3-Clause включена в репозиторий. При проверке нового пароля
используется NFC и casefold для сравнения с полным значением. Хеш
сохраняет регистр и пробелы нормализованного пароля.
[Архив Django](https://github.com/django/django/blob/47fe39af56ecd0ad73b9c7562511015e96b91b80/django/contrib/auth/common-passwords.txt.gz)
[Описание списка](https://docs.djangoproject.com/en/5.2/topics/auth/passwords/#django.contrib.auth.password_validation.CommonPasswordValidator)
[Лицензия](../backend/src/real_estate_ai/modules/identity/DJANGO-LICENSE).
