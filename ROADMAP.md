# Real Estate AI — Implementation Roadmap

**Версия:** 1.0  
**Дата:** 2026-11-30  
**Статус:** план реализации консолидирован после согласования RD-01–82. Bootstrap принят владельцем.\
**Основание:** `PROJECT.md` v1.1 и `ARCHITECTURE.md` v1.0 от 2026-11-30, согласованные этапы 1–8 планирования.  
**Аудитория:** владелец проекта, Codex и разработчики.  
**Объём:** 87 задач A01–A11, 14 Technical Spikes, 6 milestones, 11 Stage Gates A; B01–B05 — высокоуровневый отдельный план.

## 0. Назначение и содержание

ROADMAP определяет порядок, зависимости, границы задач и доказательства готовности. Не заменяет продуктовую или архитектурную спецификацию. Все записи о реализации и проверках ниже — план, не фактические результаты.

- [1. Правила работы](#1-roadmap-rules)
- [2. Текущее состояние](#2-project-progress)
- [3. Модель задач](#3-task-model--id-convention)
- [4. Этапы и вехи](#4-milestones--dependencies)
- [5. Задачи фазы A](#5-phase-a--implementation-plan)
- [6. Технические эксперименты](#6-technical-spikes)
- [7. Открытые решения и проектирование](#7-open-decisions--detailed-design)
- [8. Трассировка](#8-requirements-traceability)
- [9. Качество, Git и Codex](#9-quality--workflow)
- [10. Фаза B](#10-phase-b--public-deployment)
- [11. История и аудит плана](#11-change-history--consolidation-audit)

## 1. Roadmap Rules

**Prototype First, решение владельца от 2026-12-21.** Для локального прототипа
порядок, контрольные проверки и фактический прогресс определяют [PROTOTYPE.md](PROTOTYPE.md)
и [AGENTS.md](AGENTS.md) v1.5. В его пределах разрешена автономная реализация частей
нескольких задач и этапов в одной сессии без промежуточных согласований и независимого
ревью по каждой задаче. Вместо промежуточных gates применяются целевые проверки блоков
и общая регрессия после интеграции. Зависимости по данным и безопасности сохраняются.
Обычный процесс ниже, исходные ID, критерии, OD, SPK и статусы сохраняются для production.
Успешная демонстрация сама по себе не даёт DONE или PASSED.

`PROJECT.md` — что реализовать (приоритет при конфликте); `ARCHITECTURE.md` — как; `ROADMAP.md` — когда и статус; `AGENTS.md` — обязательные рабочие инструкции; `docs/design/` — согласованные детали; код/миграции/OpenAPI — фактическая реализация. При конфликте остановить затронутую работу, описать варианты и согласовать; не переписывать требования или ADR самостоятельно.

Local-first, Production-oriented not Enterprise. Один разработчик + Codex, incremental vertical slices (БД, сервис, API, UI, тесты там, где применимы). Одна активная логическая задача; строгие Stage Gates. Независимые задачи внутри текущего этапа можно переключать последовательно при блокере; не начинать следующий этап до приёмки. Не создавать пустые модули, преждевременные абстракции, микросервисы, Redis или платные сервисы без основания и утверждения. Один модуль владеет данными; прямые вызовы public services либо durable events, без циклов, без внутренних HTTP и чужих мутаций. Application layer управляет транзакциями; repository не делает независимый commit; не держать транзакцию при внешнем вызове/confirm; бизнес+durable registration атомарны.

Must — все требования §6.1 PROJECT, включая качество и реальные интеграции; Should — FR-PUB-03, внутренние комментарии заявок, рабочая статистика агента, общая статистика агентства; Could — расширенные фильтры/адресный поиск/аналитика расходов. Should/Could не входят в обязательные 87 задач и не блокируют выпуск; реализуются только после отдельного решения. Полный Later/Out of Scope — PROJECT §6.3 (multiagency, CRM, сделки/оплата/календарь, интернет-поиск/OCR, Telegram search bot и др.). Ничего из этого не добавлять ради удобства. B не блокирует A. Не устанавливать даты/часы/расходы без измерений и согласования.

## 2. Project Progress

- Milestones 1/6 (M1), A stages 1/11 (SG-A01), A tasks 14/87 DONE, SPK 7/14 PASSED. IDN-04 влита в `main` через PR #15.
- IDN-05 принята владельцем. После успешного CI итоговой ревизии PR и merge — 15/87 задач A в статусе DONE. Следующие задачи PLANNED. Остальные Stage Gates NOT_STARTED. Требования PLANNED (исключительно B — DEFERRED_B).
- На момент согласования [AGENTS.md](AGENTS.md) v1.4 приватность GitHub-репозитория была подтверждена владельцем. 2026-12-21 GitHub CLI показал PUBLIC. В режиме Prototype First (v1.5) работа ведётся локально без отправки изменений. Версии будущих production-интеграций, провайдеры, ресурсы, лицензия, бюджет и остальные открытые части OD требуют отдельных решений.

Обновлять краткий блок по фактическим статусам, а не процентам трудозатрат. Отдельно отслеживать milestones, stages, tasks, requirements coverage. Ветка main — каноническое состояние; незавершённое состояние рабочей ветки/PR отражается в отчёте. Не создавать отдельный dashboard.

## 3. Task Model & ID Convention

Идентификаторы A01–A11, B01–B05, M1–M6, SG-Axx/SG-Bxx, SPK-NN, RD-NN неизменяемы. Задачи: FND, IDN, PRP, PUB, CLT, REQ, NTF, AIC, AIM, KB, RAG, LLM, QLT, REL, DEP (последний зарезервирован для B). Номера минимум две цифры; при вставке присваивать следующий свободный ID; порядок определяется зависимостями, не номером. PUB/RAG/LLM — предметные области задач, не новые backend-модули. PRP-10 в A07, LLM-01 в A07, AIC-12 в A08, IDN-08 в A09 намеренно сохраняют префиксы.

Типы: DESIGN, INFRA, FEATURE, SPIKE, QUALITY, RELEASE. Stage → Task → Implementation Steps (последние формируются Codex в задаче, без отдельных постоянных ID). Формат ниже: ID/Title/Stage/Type/Status, Dependencies, Design Prerequisites, Goal/Scope, Out of Scope, Traceability, Acceptance Criteria, Verification, Evidence. Связи трассировки включают проектирование/реализацию/проверку, а не только владельца реализации.

Статусы задач: PLANNED → READY → IN_PROGRESS → IN_REVIEW → DONE. BLOCKED при препятствии; после устранения READY/IN_PROGRESS, при дефекте review возврат в IN_PROGRESS. Исключения SUPERSEDED (сохранить ID и преемников), DEFERRED (только согласованный перенос, не скрывать Must). DONE в main только после выполнения критериев, проверок и принятия владельцем. Предлагаемый статус DONE может войти в тот же PR и вступает в силу после merge; не считать непринятый PR DONE. Существенный дефект после DONE — новый ID исправления и повторная проверка затронутого gate/вехи. Не удалять историю.

**Definition of Ready:** зависимости DONE и предыдущий SG PASSED; затронутые OD согласованы в необходимой части; проектирование достаточно; обязательные предварительные spikes пройдены; Scope и AC однозначны. DESIGN/SPIKE, предназначенные для закрытия вопроса, могут начаться без его результата. Если spike встроен в FEATURE/INFRA, задача стартует с эксперимента, но зависящая реализация не принимается до подтверждения. Не считать SPK, чей результат производится задачей, её входной зависимостью; для многочастных SPK использовать условный результат и повторную проверку.

**Definition of Done:** согласованный Scope и индивидуальные критерии выполнены; применимые FR/NFR/BR/ADR соблюдены; позитивные, негативные и конкурентные проверки по риску фактически запущены; миграции, contracts, generated types, docs актуальны; нет блокирующих регрессий, необоснованных зависимостей или изменений вне Scope; evidence зафиксировано; review владельца и успешный применимый CI, затем merge. Для DESIGN/SPIKE проверяются документы/результаты, не обязательна production реализация. До FND-09 — доступные локальные проверки и review; FND-01 bootstrap main без несуществующего PR/CI. FND-09 вводит CI; после него обязательные checks. Исключение не освобождает от полной регрессии FND-10.

**Изменения:** Codex обновляет статус, evidence, блокеры и внутренние шаги. Изменения Scope, Must, ADR, OD, критериев, зависимостей/gates, значимая декомпозиция, перенос или новый компонент требуют согласия владельца. RD — история решений плана, не замена ADR. При изменении архитектуры новое ADR со связью supersedes; PROJECT/ARCHITECTURE/ROADMAP/design обновлять согласованно.

## 4. Milestones & Dependencies

Строгая цепочка A01 → A02 → A03 → A04 → A05 → A06 → A07 → A08 → A09 → A10 → A11. B01 начинается после M6 и отдельного решения о запуске B. Каждая задача A02–A11 неявно зависит от предыдущего Stage Gate, даже если ниже перечислены только непосредственные зависимости. Gate зависит от всех обязательных задач своего этапа и применимых проверок; это не отдельный PR и не дополнительная задача. Gate-статусы: NOT_STARTED, IN_REVIEW, PASSED, BLOCKED; регрессия лишает gate актуальности до повторной приёмки.

| Этап | Название | Задач | Предыдущий gate | Milestone |
| --- | --- | --- | --- | --- |
| A01 | Foundation & Compatibility | 10 | — | M1 |
| A02 | Identity & Access Management | 7 | SG-A01 | — |
| A03 | Properties & Public Site | 10 | SG-A02 | — |
| A04 | Client Workspace | 3 | SG-A03 | — |
| A05 | Requests Management | 6 | SG-A04 | — |
| A06 | Notifications | 6 | SG-A05 | M2 |
| A07 | AI Foundation & Management | 16 | SG-A06 | — |
| A08 | Knowledge Base & RAG | 9 | SG-A07 | M3 |
| A09 | Real AI Integration | 5 | SG-A08 | M4 |
| A10 | System Quality & Acceptance | 9 | SG-A09 | M5 |
| A11 | Local Portfolio Release | 6 | SG-A10 | M6 |

| Веха | Условие | Результат |
| --- | --- | --- |
| M1 Technical Foundation Ready | SG-A01 | Проверенная техническая основа. Достигнута после успешного CI итоговой ревизии FND-10 и merge. |
| M2 Core Real Estate Platform Ready | SG-A06 | Самостоятельная платформа без AI |
| M3 AI Functional Prototype Ready | SG-A08 | Fake AI + реальные бизнес-сервисы и retrieval |
| M4 Feature Complete | SG-A09 | Все Must функции фазы A реализованы, включая полное удаление аккаунта |
| M5 Functionally & Quality Verified | SG-A10 | Functionally Verified + Quality Verified |
| M6 Local Deployment & Portfolio Ready | SG-A11 | Local Deployment Ready + Portfolio Ready; публичный Git, не публичный сайт |

## 5. Phase A — Implementation Plan

FND-01 в статусе DONE, FND-02 в статусе DONE, FND-03 в статусе DONE, FND-05 в статусе DONE. FND-04 переходит в DONE после merge. Общие DoR/DoD и ограничения применяются к каждой задаче независимо от краткости описания. В Traceability указаны полные ID, включая обратные связи матриц; проектирование не является выполнением FR. Для проверок использовать source texts и полные альтернативы UC, а не сокращённые заголовки. Стартовые версии foundation зафиксированы в SPK-01.


### A01 — Foundation & Compatibility

**Цель:** Рабочая минимальная техническая среда без бизнес-функций; технические гипотезы подтверждены.

#### FND-01 — Repository Bootstrap

**Stage:** A01 · **Type:** INFRA · **Status:** DONE\
**Dependencies:** —  
**Design Prerequisites:** Согласованный ROADMAP и AGENTS; решение о приватном репозитории.

**Goal / Scope:** Git monorepo, корневые спецификации, README/CHANGELOG, ignore/attributes/editorconfig, правила секретов, GitHub Flow; начальный приватный GitHub.

**Out of Scope:** Не создавать пустые модули, не публиковать репозиторий.

**Traceability:** NFR: NFR-MNT-01, NFR-MNT-04, NFR-SEC-07; AC: AC-23, AC-25; ADR: ADR-05, ADR-106, ADR-111, ADR-112, ADR-113, ADR-79, ADR-94.

**Acceptance Criteria:** Документы доступны, секреты исключены, базовая структура и правила приняты; bootstrap main и локальные проверки задокументированы.

**Verification:** Review дерева, git status, проверка ignore и секретов.

**Evidence (2026-12-01, Windows / PowerShell, Git 2.53.0.windows.1):** локальный bootstrap `main`. `git status --short --branch` и `git diff --cached --stat` подтвердили состав начального индекса (10 файлов). `git check-ignore -q --no-index` подтвердил 22 исключения и 7 разрешённых путей на синтетических примерах. `git check-attr eol` подтвердил LF для Markdown и shell, CRLF для CMD и BAT. Проверка содержимого индекса через `git grep --cached -I -l -i -E` по сигнатурам ключей и учётных данных совпадений не нашла. `git diff --check` и `git diff --cached --check` для шести новых bootstrap-файлов прошли. Полный `git diff --cached --check` указал на 233 строки с завершающими пробелами в исходных Markdown-спецификациях, включая разрывы строк Markdown. Повторная проверка с разовым параметром `-c core.whitespace=-blank-at-eol` прошла. Проверенная ревизия bootstrap — `ca6243abdd659a52b0f6dd42c595e8ae3d769de5`. Владелец подтвердил приватность GitHub, принял bootstrap и разрешил первый push 2026-12-01. URL `origin` для получения и отправки сверены. `git ls-remote --symref origin` завершился с кодом 0 и не вернул ссылок перед первым push.

#### FND-02 — Stack Compatibility & Version Selection

**Stage:** A01 · **Type:** SPIKE · **Status:** DONE\
**Dependencies:** FND-01  
**Design Prerequisites:** OD-01; SPK-01.

**Goal / Scope:** Проверить Python/Node, FastAPI/Pydantic/Uvicorn, SQLAlchemy/Psycopg/Alembic, Next/React/TS/Tailwind/shadcn, PostgreSQL/extensions, uv/npm/Ruff/ESLint, pytest/Testcontainers/Vitest/Playwright по официальным источникам и минимальным сборкам.

**Out of Scope:** Не выбирать весь AI-стек или версии будущих специализированных библиотек.

**Traceability:** ADR: ADR-105, ADR-108.

**Acceptance Criteria:** Согласована матрица совместимых версий, минимальные сборки работают, ограничения и способ pinning зафиксированы; lockfiles создаются при установке.

**Verification:** SPK-01, installation/build smoke, review версий.

**Evidence (2026-12-01):** [SPK-01](docs/TECHNICAL_SPIKES.md#spk-01--stack-compatibility) пройден на Windows 11 / Docker Linux amd64. Зафиксированы версии, ограничения Windows и ESLint, повторные установки из lockfiles, HTTP и PostgreSQL smoke, production-сборка Next.js и браузерный smoke. Результаты SPK-01 зафиксированы в коммите `4b8b253`. Владелец принял FND-02 и согласовал матрицу и pinning 2026-12-01. Прочие вопросы OD-01 остаются открытыми.

#### FND-03 — Backend Foundation

**Stage:** A01 · **Type:** INFRA · **Status:** DONE\
**Dependencies:** FND-01, FND-02  
**Design Prerequisites:** Стартовые версии, OD-01.

**Goal / Scope:** FastAPI, typed settings, uv.lock, Ruff, /api/v1, RFC 9457 с code/trace_id, безопасные structured logs, liveness/readiness, Dockerfile, начальный Compose, smoke tests.

**Out of Scope:** Без бизнес-таблиц, универсального BaseRepository/DI-framework.

**Traceability:** NFR: NFR-MNT-01, NFR-OBS-01, NFR-OBS-04, NFR-OBS-05, NFR-REL-06, NFR-SEC-04, NFR-SEC-07; AC: AC-02, AC-23, AC-24, AC-25; ADR: ADR-01, ADR-05, ADR-06, ADR-107, ADR-108, ADR-12, ADR-13, ADR-15, ADR-22, ADR-61, ADR-63, ADR-79, ADR-80, ADR-81, ADR-96.

**Acceptance Criteria:** Backend стартует в контейнере; настройки валидируются; ошибки не раскрывают внутренности; health endpoints различаются, LLM не требуется для общего readiness; тесты проходят.

**Verification:** Unit, API smoke, build.

**Evidence (2026-12-01):** ревизия `9eb5cb8`, Windows 11 / PowerShell, Docker Engine 29.7.2 (Linux amd64), Python 3.14.10 и uv 0.13.10. `uv lock --check`, `uv sync --locked`, `uv run --locked ruff check` и `uv run --locked ruff format --check` прошли. `uv run --locked pytest -q`: 3 passed, включая проверку жизненного цикла readiness (503 → 200 → 503), разных trace ID у одновременных запросов и безопасных ошибок 400/403/404/405/422/500. `docker compose --env-file .env.example -p real-estate-fnd03-smoke build` и `up -d --wait` прошли. Реальный HTTP подтвердил обе health-ручки, OpenAPI 3.1, RFC 9457, корреляцию ответа с JSON-логом и отсутствие синтетического маркера в ответе и логах. Контейнер работал с UID 10001, запуск с неверной настройкой завершился ошибкой без раскрытия значения. Временный Compose-проект остановлен и удалён. Каких-либо зависимостей DB и LLM у readiness на этом этапе нет. SPK-01 повторно не запускался. Владелец принял FND-03. Статус DONE вступает в силу после merge.

#### FND-04 — Database & Migrations

**Stage:** A01 · **Type:** INFRA · **Status:** DONE (после merge)\
**Dependencies:** FND-02, FND-03  
**Design Prerequisites:** OD-01/08; SPK-02; согласовать image.

**Goal / Scope:** PostgreSQL с pgvector/PostGIS, AsyncSession/Psycopg3, Alembic, constraints, spatial/vector queries, persistent volume, Testcontainers, Dev/Test isolation.

**Out of Scope:** Не проектировать все бизнес-таблицы; временные таблицы не остаются без причины.

**Traceability:** NFR: NFR-REL-04, NFR-SEC-12; AC: AC-23, AC-24; ADR: ADR-16, ADR-17, ADR-34, ADR-37, ADR-38, ADR-41, ADR-42, ADR-43, ADR-45, ADR-82, ADR-84, ADR-97.

**Acceptance Criteria:** Оба extensions работают одновременно; миграции чистой БД воспроизводимы; commit/rollback и constraints проверены; данные переживают restart; тесты на реальном PostgreSQL.

**Verification:** SPK-02, integration, migration/restart tests.

**Evidence (2026-12-01).** Ревизия `cea35e5`, Windows 11 / PowerShell, Docker Engine 29.7.2 (Linux amd64), Compose 5.4.0, Python 3.14.10 и uv 0.13.10. Владелец согласовал рецепт образа из [SPK-02](docs/TECHNICAL_SPIKES.md#spk-02--postgresql--pgvector--postgis). Функциональные AC подтверждены:

- `uv lock --check`, `uv sync --locked`, `uv run --locked ruff check` и `uv run --locked ruff format --check` прошли. `uv run --locked pytest tests/integration -q --tb=short` — 2 passed. `uv run --locked pytest -q` — 5 passed. Реальный PostgreSQL в отдельном Testcontainers подтвердил наличие обоих расширений в одной БД, upgrade/downgrade и повторный upgrade, commit/rollback, CHECK, конкурирующий INSERT по одному PRIMARY KEY, точный векторный и пространственный поиск.
- `docker compose --env-file .env.example -p <test-project> build` и `up --build --wait` прошли на чистом томе. Alembic завершился с кодом 0, HTTP readiness вернул 200. После `restart postgres`, `up -d --force-recreate --wait postgres` и `run --rm --no-deps migrate` сохранились запись 42 и ревизия `0001`. При неверном пароле Alembic завершился с кодом 1, backend остался в состоянии Created, синтетическое значение отсутствовало в логах. БД публиковалась на loopback. Временные Compose-проекты и их тома удалены.
- В гибридном запуске `uv run --locked --env-file ../.env.example python -m alembic current` с адресом тестового Compose подтвердил `0001 (head)`. Локальный Uvicorn с `SelectorEventLoop` вернул HTTP 200 на readiness. `alembic upgrade head --sql` сформировал транзакционную миграцию. Временная генерация ревизии из шаблона создала валидный Python-файл.

**Повторная проверка после объединения с main `8c7ee09` (2026-12-01).** Файлы frontend совпадают с main. С ранее собранными образами и временным Compose-проектом на чистом томе прошли `docker compose config --quiet` и `up --no-build --pull never --wait`. Frontend вернул HTTP 200, backend — ready, PostgreSQL — ревизию Alembic `0001`. Временные ресурсы удалены. SPK-02 и Trivy не повторялись. Независимое ревью транзакций и конкурентности не проводилось и по решению владельца перенесено на FND-10. Владелец принял FND-04 при выполнении обновлённых критериев. DONE вступает в силу после merge.

Владелец подтвердил 2026-12-03 завершение независимого ревью транзакций и конкурентности FND-04. Проверены diff `8c7ee09..bcaffe2` и реализация на базе `239d0d2`. Существенных дефектов не выявлено.

**Известный технический долг для QLT-04.** Trivy 0.76.2 (`image --scanners vuln,secret --input` для локальных архивов образов) сообщил о 5 Critical и 178 High в PostgreSQL (`af515038250c`) и 2 Critical и 49 High в backend (`afa24ff6ddb8`). В сохранённом образе FND-03 (`1afc90799e9b`) набор Critical/High backend совпал по пакету, версии и ID. В PostgreSQL среди Critical есть находка по Go stdlib, встроенной в `gosu`, и находки по системным библиотекам Debian. Применимость находок к конфигурации проекта и план исправления требуют отдельного разбора. Trivy не обнаружил секреты в обоих образах и снимке исходников ревизии `cea35e5`. Локальные JSON и диагностическая сводка сохранены в игнорируемом каталоге `test-results/fnd04-trivy/`. До устранения применимых блокирующих рисков использовать изолированное локальное окружение и синтетические данные.

При первичном разборе CVE-2023-45853 Debian подтвердил, что `zlib1g` в Bookworm собирается без затронутого MiniZip, а установленный в образе PostgreSQL `libminizip1` версии `1.1-8+deb12u1` содержит исправление. Для установленной версии `libxml2` трекер Debian указывает CVE-2026-6653 как открытый для Bookworm. Для находки в `gosu` бюллетень Go ограничивает проблему возобновлением TLS-сессий, применимость к запуску PostgreSQL требует проверки. [CVE-2023-45853](https://security-tracker.debian.org/tracker/CVE-2023-45853), [CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653), [GO-2026-4337](https://pkg.go.dev/vuln/GO-2026-4337).

#### FND-05 — Frontend Foundation

**Stage:** A01 · **Type:** INFRA · **Status:** DONE\
**Dependencies:** FND-01, FND-02  
**Design Prerequisites:** Стартовые версии; OD-01/11 в базовой части.

**Goal / Scope:** Next App Router, TS, Tailwind/shadcn, FSD постепенно, TanStack Query, базовый layout, npm lockfile, ESLint, Vitest/RTL, Dockerfile.

**Out of Scope:** Не создавать финальный дизайн и все страницы/зависимости.

**Traceability:** NFR: NFR-MNT-01, NFR-MNT-02, NFR-PERF-01, NFR-UX-01, NFR-UX-02, NFR-UX-04, NFR-UX-05; AC: AC-22, AC-25; ADR: ADR-02, ADR-107, ADR-108, ADR-24, ADR-25, ADR-26, ADR-27, ADR-32, ADR-96.

**Acceptance Criteria:** Сборка и контейнерный запуск работают; responsive базовая страница; lint/typecheck/component smoke проходят.

**Verification:** Build, lint, typecheck, component tests.

**Evidence (2026-12-01):** реализация `d48a82d` от `main` `633d9a5`, Windows 11 / PowerShell, Docker Engine 29.7.2 (Linux amd64), Compose 5.4.0, Node.js 24.22.3 и npm 11.19.1. Использованы версии SPK-01 и дополнительно согласованные `@tanstack/react-query` 5.108.4, `@testing-library/react` 16.3.3, `@testing-library/dom` 10.4.2 и `jsdom` 31.0.1. `npm ci` прошёл с неизменным lockfile и 0 находок npm audit. `npm run lint`, `npm run typecheck`, `npm test` (1 passed) и `npm run build` прошли. Next.js предварительно отрендерил `/`.

`docker compose --env-file .env.example -p real-estate-fnd05-smoke up --build -d --wait --wait-timeout 60` с портами 38051/38052 на loopback собрал и запустил оба сервиса. Оба healthcheck прошли, готовность backend вернула HTTP 200, frontend работал с UID 1000. Smoke в Chromium 158.0.8127.38 через Playwright 1.65.1 подтвердил HTTP 200, `lang=ru`, смену числа колонок, отсутствие горизонтального переполнения и переход к основному содержимому с клавиатуры на ширинах 320/768/1280 px. Временный Compose-проект остановлен и удалён.

Trivy 0.76.2 (`image --scanners vuln,secret --input` для локального архива) выявил блокирующие находки в первом образе на Bookworm. В итоговом образе `sha256:ee1eac8850f6b4a1cd61a8ff102fa3fd226adf9036c3b33d985749616d9d3583` на Alpine 3.24.4 с Node.js 24.22.3 и без npm в runtime зафиксированы 0 Critical/High, 7 Medium, 4 Low и 0 секретов. Medium относятся к системным OpenSSL/zlib. Node.js не загружает эти системные библиотеки, текущий HTTP-маршрут не выполняет CMS, QUIC, AES-GCM-SIV или обработку архивов. `trivy fs --scanners secret` по снимку исходников реализации не выявил секретов. Индивидуальные критерии выполнены. Владелец принял FND-05 2026-12-01. После проверенной реализации изменены только статус и Evidence в ROADMAP. Статус DONE вступает в силу после merge.

#### FND-06 — API & Same-origin Integration

**Stage:** A01 · **Type:** INFRA · **Status:** DONE (после merge)\
**Dependencies:** FND-03, FND-04, FND-05  
**Design Prerequisites:** OD-01; SPK-05; выбрать механизм local same-origin.

**Goal / Scope:** OpenAPI 3.1 → openapi-typescript → typed Fetch, браузер и Next SSR обращаются к API, общий origin, обработка ошибок; подготовить проверку generated types для CI.

**Out of Scope:** Полные sessions/CSRF в A02, SSE в A07.

**Traceability:** NFR: NFR-REL-06, NFR-SEC-04, NFR-UX-03; AC: AC-02, AC-22, AC-23, AC-24; ADR: ADR-22, ADR-28, ADR-29, ADR-60, ADR-61, ADR-62, ADR-63.

**Acceptance Criteria:** Один origin работает; типы воспроизводимы и не редактируются вручную; drift обнаруживается; ошибки корректны.

**Verification:** SPK-05, real HTTP, generation diff, E2E smoke.

**Evidence (2026-12-01).** Проверенная ревизия `c81cfd7`. Windows 11 / PowerShell, Docker Engine 29.7.2, Compose 5.4.0, Node.js 24.22.3, npm 11.19.1, Python 3.14.10. [SPK-05](docs/TECHNICAL_SPIKES.md#spk-05--openapi--typescript-integration) пройден. Механизм local same-origin согласован в рамках OD-01.

- `docker compose --env-file .env.example -p real-estate-fnd06-smoke up --build -d --wait` прошла на временном томе и отдельных loopback-портах. Alembic завершился с кодом 0. Production Next.js собрал динамический SSR. `curl.exe` подтвердил 200 через frontend и реальную ошибку 404 в формате RFC 9457 с совпадающими `X-Trace-ID` и `trace_id`. При остановке FastAPI SSR вернул страницу с русскоязычным сообщением, proxy вернул 500 без внутреннего адреса в теле. После запуска FastAPI SSR снова показал доступность, proxy вернул 200.
- `npm --prefix tools/openapi ci --no-audit --no-fund` и команды `run generate` / `run check` с адресом `/openapi.json` прошли. Повторная генерация из Compose сохранила SHA-256 файла. `run check` с изменённым enum вернула ожидаемый код 1 и сохранила файл. Подключение CI предусмотрено FND-09.
- `npm run lint`, `npm run typecheck`, `npm test` (7 passed) и `npm run test:e2e` (3 passed на Compose и 3 passed на Next.js dev с FastAPI в Docker) прошли. E2E использовал Chromium Headless Shell 159.0.8154.6 и подтвердил SSR без JavaScript, реальный браузерный запрос на том же origin, индикацию загрузки, безопасную ошибку и повтор. `./.venv/Scripts/python.exe -m pytest -q --tb=short` в backend — 5 passed, включая PostgreSQL integration.

Функциональные AC подтверждены. Владелец принял FND-06 2026-12-01. После приёмки обновлён ROADMAP, результаты относятся к указанной проверенной ревизии. Статус DONE вступает в силу после merge владельцем.

#### FND-07 — Object Storage Foundation

**Stage:** A01 · **Type:** INFRA · **Status:** DONE (после merge)\
**Dependencies:** FND-02, FND-03, FND-04  
**Design Prerequisites:** OD-01/07/08; SPK-04; согласовать S3-сервис.

**Goal / Scope:** Локальный S3, backend adapter, upload/download/metadata/delete, private by default, restart, failure cleanup, базовый backup/restore.

**Out of Scope:** Без обработки пользовательских фото и ingestion.

**Traceability:** NFR: NFR-REL-05; AC: AC-24; ADR: ADR-104, ADR-39, ADR-68, ADR-98.

**Acceptance Criteria:** S3 операции и permissions проверены; закрытые объекты не доступны анонимно; сохранение и восстановление тестовых файлов подтверждены.

**Verification:** SPK-04, integration, failure/recovery.

**Evidence:** 2026-12-01, `e326f34`. [SPK-04](docs/TECHNICAL_SPIKES.md#spk-04--s3-compatibility) подтвердил S3 операции, ограничения доступа, отсутствие объекта после прерванного PUT, сохранность после пересоздания контейнера и восстановление из архива в пустой том. `uv sync --locked`, Ruff и backend pytest (5 passed) прошли. Полный Compose build и чистый запуск прошли, включая S3 smoke из backend. OpenAPI drift check и Playwright (3 passed) прошли.

Исправление P2 в `3e9b88d` по независимому ревью: `weed mini` слушает loopback контейнера, в сеть backend передаётся только S3. В изолированном проекте `rea-fnd07-filer` команда `docker compose up -d --wait --no-build backend` прошла. Из backend TCP-подключения к HTTP/gRPC Filer, Master, Volume и Admin отклонены, S3 CRUD и анонимный GET (403) подтверждены. Через loopback хоста прошли четыре параллельные загрузки, скачивания и удаления. Владелец подтвердил прохождение независимого ревью, закрытие P2 и приёмку FND-07 2026-12-01.

#### FND-08 — Durable Queue & Worker

**Stage:** A01 · **Type:** INFRA · **Status:** DONE (после merge)\
**Dependencies:** FND-03, FND-04  
**Design Prerequisites:** OD-01/05; SPK-03 до принятия Procrastinate.

**Goal / Scope:** Проверить атомарный enqueue в реальной транзакции SQLAlchemy/Psycopg3, worker общего image, retry/timeout/restart/idempotency/cleanup, служебные миграции, Mailpit и тестовое письмо.

**Out of Scope:** Не вводить Redis или два независимых commit; бизнес-уведомления позже.

**Traceability:** NFR: NFR-REL-02, NFR-REL-04; AC: AC-24; ADR: ADR-04, ADR-15, ADR-17, ADR-18, ADR-19, ADR-23, ADR-99.

**Acceptance Criteria:** Commit делает задачу доступной worker, rollback исключает её; recovery и контролируемый идемпотентный эффект подтверждены; Mailpit работает. При провале — BLOCKED и согласование альтернативы.

**Verification:** SPK-03, integration, crash/retry/concurrency, SMTP smoke.

**Evidence (2026-12-03, `074de37`, Windows 11 / Docker Linux):** [SPK-03](docs/TECHNICAL_SPIKES.md#spk-03--procrastinate-atomic-enqueue) пройден. Владелец согласовал Procrastinate 3.12.0, Mailpit v1.34.1 и `smtplib` для FND-08. Остальные части OD-01/05 сохраняют текущий статус.

- `uv sync --locked`, `ruff check .`, `ruff format --check .` и `pytest -x` завершились успешно (6 тестов). [Интеграционный тест](backend/tests/integration/test_queue.py) подтвердил commit/rollback на PostgreSQL 17.12, отсутствие восстановления при живом heartbeat, автоматическое восстановление после принудительной остановки процесса при двух новых worker, единственный эффект в БД, retry, таймаут и выборочную очистку.
- `docker compose --env-file .env.example -p rea-fnd08-final up -d --build --wait --wait-timeout 90` прошла на чистых томах. Сервис миграций завершился успешно. Проверены ревизии `0001` и `procrastinate_0043`, одинаковый image ID у backend, worker и migrate, heartbeat worker в БД и HTTP 200 readiness на origin фронтенда.
- `uv run --locked --env-file .env.example --project backend python backend/scripts/verify_mail.py` подтвердил SMTP-приём и совпадение получателя и тела письма через локальный API Mailpit.
- OpenAPI drift check прошёл. Playwright — 3 passed с каналом `msedge`, Node.js 24.22.3 и npm 11.19.1. Первый браузерный запуск остановился из-за отсутствия локального бинарника Chromium. После проверки использованные временные Compose-проекты и их синтетические тома удалены.

**Исправления двух замечаний P2 независимого ревью (2026-12-03, база `00db331`):** четыре целевых сценария на PostgreSQL 17.12 воспроизвели перезапись результата и retry новой попытки устаревшим worker, обход задержки и обход исчерпанного лимита попыток. После исправления все четыре прошли. Проверка владельца и номера попытки выполняется под той же блокировкой строки, что и переход состояния. Recovery использует стратегию retry задачи. Конкурентные запуски recovery обрабатывают каждую зависшую попытку один раз.

`uv run --locked --directory backend pytest -q --tb=short` — 10 passed, включая регрессию commit/rollback и восстановление после аварийного завершения worker с единственным эффектом в БД. Ruff check и format check прошли. SPK-03 и SMTP smoke текущим исправлением не затронуты, результаты выше относятся к исходной реализации.

Независимое ревью выявило два замечания P2. Исправления и регрессионные проверки зафиксированы в `4c22710`. Владелец принял FND-08 и разрешил push и создание PR 2026-12-03. Merge выполняет владелец.

#### FND-09 — Testing & CI Foundation

**Stage:** A01 · **Type:** INFRA · **Status:** DONE (после merge)\
**Dependencies:** FND-03, FND-04, FND-05, FND-06, FND-07, FND-08  
**Design Prerequisites:** OD-09, доступные возможности GitHub/private CI.

**Goal / Scope:** Ruff, ESLint, TS, pytest/AnyIO/HTTPX, pytest-cov, Testcontainers, Vitest/RTL, Playwright smoke, OpenAPI drift, build, pip-audit/npm audit, Gitleaks, Trivy; GitHub Actions.

**Out of Scope:** Без платных ключей, без искусственного 80% на заглушки.

**Traceability:** NFR: NFR-MNT-05, NFR-SEC-07; AC: AC-23, AC-25; ADR: ADR-101, ADR-109, ADR-112, ADR-29, ADR-62, ADR-83, ADR-84, ADR-85, ADR-89, ADR-92, ADR-93.

**Acceptance Criteria:** CI воспроизводим, ошибки приводят к падению проверки; тестовые окружения изолированы; доступные правила защиты main задокументированы; критический coverage scope постепенно вводится.

**Verification:** CI runs, deliberately failing check, E2E smoke.

**Evidence (2026-12-03, база `b1de36c`, Windows 11 / Docker Linux).**

- `uv sync --locked`, Ruff check и format check прошли. `pytest --cov=real_estate_ai --cov-branch` — 10 passed с PostgreSQL Testcontainers, 16/24 ветвей диагностического покрытия. Два сценария fencing сначала упали при немедленном чтении после retry. После ограниченного ожидания готовности задачи оба прошли вместе с проверками backoff и полной регрессией.
- `npm ci`, lint, typecheck, Vitest (7 passed) и build прошли. Compose build и запуск в отдельном временном проекте прошли. OpenAPI check и Playwright Chromium (3 passed) прошли. Подменённая схема вызвала код 1, сгенерированный файл сохранился. Временный Compose-проект и его тестовые тома удалены.
- `actionlint` прошёл. `pip-audit` проверил 53 зависимости, оба `npm audit` прошли. GitHub API подтвердил доступность Actions и ответ 403 для защиты веток и rulesets в приватном репозитории на текущем плане. Порядок приёмки и политика покрытия описаны в [TESTING.md](docs/TESTING.md).
- Gitleaks на `e017032` проверил 26 коммитов и не нашёл секретов. Trivy 0.76.2 просканировал три образа. Сторонние находки (Critical / High), отложенные для QLT-04: PostgreSQL 5 / 169, backend 2 / 41, frontend 0 / 7.
- [PR #8](https://github.com/dix-1337/real-estate-ai/pull/8). [Первый hosted CI](https://github.com/dix-1337/real-estate-ai/actions/runs/47113946725) прошёл сборку и тесты и загрузил XML покрытия. Очистка после сканирования Trivy вернула код 1 из-за файлов кэша, записанных от root. Исправление запускает Trivy с UID/GID раннера.
- [Повторный hosted CI](https://github.com/dix-1337/real-estate-ai/actions/runs/47115043195) прошёл полностью на `8b03453`, включая очистку Trivy. [XML покрытия](https://github.com/dix-1337/real-estate-ai/actions/runs/47115043195/artifacts/15724976030) опубликован.
- Владелец принял FND-09 2026-12-03. DONE вступает в силу после успешного CI итоговой ревизии PR и merge владельцем.

#### FND-10 — Foundation Acceptance

**Stage:** A01 · **Type:** QUALITY · **Status:** DONE\
**Dependencies:** FND-01, FND-02, FND-03, FND-04, FND-05, FND-06, FND-07, FND-08, FND-09  
**Design Prerequisites:** SPK-01–06; OD-08/09; концептуальный ERD согласовать.

**Goal / Scope:** Clean clone, Compose, health, migration, persistence, backup/restore DB+S3, CPU/RAM/disk, docs/design/DATA_MODEL.md с владельцами и связями.

**Out of Scope:** Не создавать физическую схему всех модулей.

**Traceability:** NFR: NFR-PERF-05, NFR-REL-05; AC: AC-24, AC-25; ADR: ADR-06, ADR-07, ADR-107, ADR-11, ADR-34, ADR-35, ADR-36, ADR-45, ADR-67, ADR-96.

**Acceptance Criteria:** Все шесть spikes пройдены, запуск и восстановление проверены, ресурсы измерены, концептуальная модель принята, выполнено отложенное независимое ревью транзакций и конкурентности FND-04, SG-A01 выполнен.

**Verification:** SPK-06, clean clone, restore, CI, review.

**Evidence (2026-12-03, база `239d0d2`, Windows 11 / Docker Desktop Linux).**

- **Clean clone.** `git clone --branch main --single-branch` с приватного GitHub, чистый status, только синтетический `.env.example`. `docker compose config --quiet` и сборка через `up -d --build --wait` использовали текущий build cache. Windows отклонила привязку 5432. С `REA_DB_PORT=25432` запуск `up -d --no-build --wait --wait-timeout 120` прошёл, `migrate` вышел с кодом 0. Frontend и same-origin readiness вернули HTTP 200, backend и worker запустились, `verify_mail.py` подтвердил письмо через SMTP и API Mailpit.
- **Persistence и restore.** `up -d --force-recreate --no-build --wait` сохранил строку с S3-ключом и объект с метаданными. После остановки писателей получены `pg_dump -Fc` и архив остановленного SeaweedFS. В отдельном проекте до восстановления отсутствовали прикладные таблицы и объект. `pg_restore --exit-on-error --single-transaction` и распаковка архива вернули строку, файл с совпадающим SHA-256 и метаданные. Подтверждены ревизии `0001` и `procrastinate_0043`, расширения PostGIS 3.7.0 и pgvector 0.8.7. Повторный запуск миграций, backend readiness и запуск worker на восстановленной копии прошли. Команды описаны в [DEPLOYMENT.md](docs/DEPLOYMENT.md#согласованная-копия-postgresql-и-s3). Проверка защиты от повторного появления удалённых персональных данных после восстановления относится к QLT-06.
- **Ресурсы.** [SPK-06](docs/TECHNICAL_SPIKES.md#spk-06--local-resource-consumption) фиксирует CPU/RAM для полного Compose без тестовых запросов и во время HTTP smoke, размер образов и томов. Это базовый замер A01. Выбор минимального RAM/OS и протокол нагрузочных измерений остаются открытыми в OD-08/09.
- **Регрессия.** `uv run --locked ruff check` и `ruff format --check` прошли. `uv run --locked pytest --cov=real_estate_ai --cov-branch` — 10 passed, включая Testcontainers из отдельного PostgreSQL. `npm ci`, lint, typecheck, Vitest (7 passed), OpenAPI drift check и Playwright Chromium (3 passed) прошли с Node 24.22.3 и npm 11.19.1. Первый хостовый `npm ci` потребовал закреплённых версий вместо системных, повтор с ними прошёл после временного `ECONNRESET`.
- **Повторное использование.** SPK-01–05 засчитаны по [реестру](docs/TECHNICAL_SPIKES.md). [Финальный CI PR #8](https://github.com/dix-1337/real-estate-ai/actions/runs/47116842266) завершился успешно. При проверке [CI main](https://github.com/dix-1337/real-estate-ai/actions/runs/47117783467) ещё шёл на `239d0d2`. На момент локального прогона CI ревизии FND-10 ожидал PR. Находки сторонних CVE остаются в QLT-04.
- **Локальный diff и изоляция.** `git diff --check` и `git diff --cached --check` прошли. Gitleaks 8.30.0 проверил staged diff без находок. Оба временных Compose-проекта и их тома удалены с `down --volumes` после проверки принадлежности к синтетическому прогону.
- **Приёмка (2026-12-03).** Владелец утвердил [DATA_MODEL.md](docs/design/DATA_MODEL.md) в рамках OD-01, принял процедуру восстановления PostgreSQL и S3, результаты SPK-06 как базу A01 по OD-08/09 и локальные результаты FND-10. Окончательные требования к оборудованию и параметры нагрузочного тестирования остаются открытыми.
- **Независимое ревью.** Владелец подтвердил 2026-12-03 завершение независимого ревью транзакций и конкурентности FND-04. Проверены diff `8c7ee09..bcaffe2` и реализация на базе `239d0d2`. Существенных дефектов не выявлено.
- **Итоговый CI и merge.** [Foundation CI](https://github.com/dix-1337/real-estate-ai/actions/runs/47130958022) завершился успешно для `1576183` в [PR #9](https://github.com/dix-1337/real-estate-ai/pull/9). Merge в `main` подтверждён через `git fetch origin` и `git show -s origin/main`: `9a40472`.

#### SG-A01 — Stage Gate

**Status:** PASSED. Все задачи A01 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. SPK-01–06 выполнены; Compose, frontend/backend, PG/extensions, S3, worker/Mailpit, same-origin, migrations, tests/CI и изоляция работают; clean clone, базовый restore DB+files, ресурсы и концептуальный ERD проверены/согласованы. M1.

**Evidence:** См. FND-10. Приёмка владельца, независимое ревью FND-04, успешный CI итоговой ревизии PR #9 и merge в `main` подтверждены.


### A02 — Identity & Access Management

**Цель:** Безопасные аккаунты, сессии, роли, регистрация, восстановление, профиль и удаление в текущих границах.

#### IDN-01 — Identity Detailed Design

**Stage:** A02 · **Type:** DESIGN · **Status:** DONE (после успешного CI итоговой ревизии и merge)\
**Dependencies:** SG-A01  
**Design Prerequisites:** OD-01/04/05/06/10/11; план SPK-07.

**Goal / Scope:** ERD accounts/roles/sessions/tokens, одна основная роль, матрица доступа, CLI Admin, lifecycle, служебный email, guest identity, retention/consent/delete/restore, API/UX и security. Сверить парольную политику и ориентиры §10.2 (Client max 30 дней/idle 7 дней, staff 12 ч/30 мин, verification 24 ч, reset 30 мин); точные значения OD-04. Защищённые одноразовые токены с хешем, атомарное использование и отзыв при перевыпуске.

**Out of Scope:** Без окончательной схемы AI и заявок; TOTP в B.

**Traceability:** FR: FR-AUTH-01, FR-AUTH-02, FR-AUTH-03, FR-AUTH-04, FR-AUTH-05, FR-AUTH-06, FR-AUTH-07, FR-AUTH-08, FR-AUTH-09; NFR: NFR-OBS-04, NFR-OBS-05, NFR-SEC-01, NFR-SEC-02, NFR-SEC-03, NFR-SEC-04, NFR-SEC-05, NFR-SEC-10, NFR-SEC-11; BR: BR-02, BR-03, BR-24; UC: UC-07, UC-12, UC-16; AC: AC-06, AC-07, AC-09, AC-13, AC-14, AC-15, AC-23, AC-25; ADR: ADR-13, ADR-14, ADR-20, ADR-21, ADR-33, ADR-36, ADR-44, ADR-71, ADR-73, ADR-74, ADR-75, ADR-77, ADR-81, ADR-99.

**Acceptance Criteria:** IDENTITY.md согласован, правила сроков и действий определены в нужной части, применимые OD закрыты или условны до spike; критерии тестов утверждены.

**Verification:** Design review, threat model, test plan.

**Evidence (2026-12-03, база `9a40472`, Windows / PowerShell).**

- **DoR и Foundation.** SG-A01 PASSED, итоговый CI PR #9 и merge подтверждены. По `git ls-files` и чтению исходников сверены Alembic `0001` (расширения PostgreSQL), очередь Procrastinate 3.12.0 с атомарным enqueue, SMTP smoke с Mailpit v1.34.1, Next.js 16.4.6 и same-origin rewrite. Foundation предоставляет инфраструктуру для реализации Identity. В дизайне уточнены границы переиспользования SMTP и server Fetch, а код для malformed JSON сопоставлен с текущим `BAD_REQUEST`.
- **Scope и Traceability.** Согласованный владельцем [IDENTITY.md](docs/design/IDENTITY.md) сверен с PROJECT, ARCHITECTURE, ROADMAP, AGENTS и DATA_MODEL. ERD, владение данными, матрица ролей, CLI Admin, lifecycle, сроки и одноразовые токены, профили/API/UX, служебная почта, гостевая граница и threat model покрыты. Полный набор ID из Traceability совпадает с §12 дизайна; группы IDN-T01–08 описывают позитивные, негативные и конкурентные проверки. Выполнение FR/NFR/AC реализации ожидает соответствующих задач.
- **OD и SPK.** Применимые решения OD-01/04/05/06/10/11 и остатки сведены в [§13](docs/design/IDENTITY.md#13-открытые-решения-и-передача-codex). Сессии, proxy и SSR условны до [SPK-07](docs/design/IDENTITY.md#11-spk-07--sessions-cookies-csrf--next-ssr). План охватывает реальный HTTP, cookies, Origin/CSRF, revoke/logout, SSR cache isolation и повтор SSE в AIC-04. SPK-07 и замеры Argon2id запланированы в IDN-02, проверка надёжности журнала восстановления — в IDN-07.
- **Решение владельца по OD-04/10 (2026-12-03).** HTTP `202` после надёжной записи намерения в независимый журнал и commit состояния БД. Сбой БД после записи не отменяет намерение. [Протокол](docs/design/IDENTITY.md#10-удаление-retention-и-восстановление) определяет повтор, финализацию, обязательный replay до открытия доступа и хранение журнала с учётом всех резервных копий. Реализация и проверки частичных сбоев относятся к IDN-07/08, полный restore rehearsal — к QLT-06.
- **Независимое ревью IDN-01 (2026-12-03).** По трём замечаниям и решению владельца уточнены [ручное восстановление и финализация](docs/design/IDENTITY.md#10-удаление-retention-и-восстановление). Актуальность журнала подтверждается независимо от снимка, доступ к восстановленному окружению закрыт до сверки состояния аккаунтов, финальная очистка Mailpit проводится после завершения или надёжной остановки отправок. Проверки гонок SMTP и повреждённого, неполного или устаревшего журнала добавлены в IDN-T06, проверки устаревших статусов, ролей и учётных данных при полном восстановлении — в IDN-T08. Реализация и проверки запланированы в IDN-07/08 и QLT-06. Для правок ревью прошли проверки diff, Gitleaks и сверка границ изменений с предыдущей ревизией.
- **Локальные проверки.** `git diff --check`, `git diff --cached --check`, `git diff origin/main --check` и Gitleaks 8.30.0 (`git --staged --redact=100`) прошли. Сверка Markdown через Python подтвердила 46 ID трассировки, 6 применимых OD, 7 проверок SPK-07, 8 групп тестов и 10 локальных ссылок с проверкой указанных якорей. Runtime-регрессия не запускалась для документационного diff. На ревизии `6bef1f4` проверки diff и Gitleaks также прошли.
- **Приёмка (2026-12-03).** Владелец принял IDN-01 и подтвердил закрытие всех замечаний независимого ревью на `6bef1f4`. Закрыто оставшееся High-замечание о проверке актуального состояния аккаунтов при восстановлении без исходной PostgreSQL. DONE вступает в силу после успешного CI итоговой ревизии PR и merge владельцем.

#### IDN-02 — Session Authentication & Authorization

**Stage:** A02 · **Type:** FEATURE · **Status:** DONE (после успешного CI и merge)\
**Dependencies:** IDN-01, FND-06, SG-A01  
**Design Prerequisites:** SPK-07 до окончательного механизма; OD-04/06.

**Goal / Scope:** Account, Argon2id, server-side hashed sessions, login/logout, trusted actor, RBAC/resource checks, CSRF, cookie policy, guest identity, CLI первого Admin, rate limits. Согласованный стартовый парольный ориентир: минимум 15 символов без MFA, поддержка до 128, Unicode/пробелы, без обязательных классов и периодической смены без причины. Argon2id по измерениям; guest ID отделён от auth session; PostgreSQL rate limits, не только in-memory.

**Out of Scope:** Регистрация и recovery позже; TOTP B.

**Traceability:** FR: FR-AUTH-02, FR-AUTH-04; NFR: NFR-SEC-01, NFR-SEC-02, NFR-SEC-04, NFR-SEC-05; BR: BR-03; UC: UC-07; AC: AC-06, AC-09, AC-13, AC-14, AC-15, AC-23; ADR: ADR-13, ADR-20, ADR-21, ADR-33, ADR-71, ADR-74, ADR-75, ADR-77.

**Acceptance Criteria:** Действительный login/logout, expiry/revocation/rotation, deny by default, CSRF Origin, приватный SSR/cache isolation; cookie forwarding и реальный HTTP проверены; 256-bit random tokens, HttpOnly/SameSite, Secure в B; guest не получает права клиента.

**Verification:** SPK-07, unit, integration, real HTTP, E2E, fixation/replay/CSRF.

**Evidence (2026-12-03):** [SPK-07 и замеры Argon2id](docs/TECHNICAL_SPIKES.md#spk-07--sessions-cookies-csrf--next-ssr). Миграция 0002, четыре auth API, приватный SSR, CLI первого Admin и cleanup проверены на PostgreSQL 17.12. `uv run --locked pytest --cov=real_estate_ai --cov-branch`: 17 passed, 81% общего покрытия. Ruff, lint, typecheck, OpenAPI drift и production Compose build прошли. Vitest: 7 passed. Chromium E2E: по 5 passed в Compose и hybrid dev. Через Linux PTY проверены ввод без эха, совпадение durable marker с применённым ID в PostgreSQL, повторный запуск и одна запись аудита. Worker обработал `identity.cleanup` до `succeeded`.

**Acceptance:** Локально подтверждены вход/выход, границы TTL, отзыв и ротация, deny by default, Origin/CSRF, изоляция HTML/RSC, forwarding cookie и разделение guest/account. Использование Secure проверено по атрибутам. TLS end-to-end относится к фазе B. Для вступления DONE в силу требуются успешный CI и merge владельцем.

**Исправления ревью (2026-12-05, база `582b7ff`).** Форма входа блокирует поля до гидратации и использует POST для нативной отправки. Пароль с непарным суррогатом проходит dummy Argon2id и получает общий 401. Запоздалый bootstrap сохраняет новую auth cookie в Chromium. Владелец согласовал уточнение [IDENTITY §5.3](docs/design/IDENTITY.md#53-csrf-proxy-и-ssr). CLI прерывает ввод при `GetPassWarning` на первом вводе и подтверждении. Дефекты воспроизведены целевыми тестами на базе, регрессии закреплены в backend и Chromium E2E.

**Регрессия исправлений.** `uv run --locked pytest --cov=real_estate_ai --cov-branch` — 20 passed и 82% покрытия. `npm test` — 7 passed. `npm run test:e2e` против production Compose — 8 passed. Ruff, lint, typecheck, OpenAPI drift, Compose build и повторный интерактивный запуск CLI в Linux PTY прошли.

**Независимое ревью и приёмка (2026-12-05).** Владелец принял IDN-02 и подтвердил закрытие всех четырёх замечаний на 5c0d940: отправка пароля в URL до гидратации или без JavaScript (P1), различимый ответ на некорректный Unicode (P2), удаление новой cookie запоздалым bootstrap (P2), продолжение ввода при GetPassWarning (P2).

#### IDN-03 — Client Registration & Email Verification

**Stage:** A02 · **Type:** FEATURE · **Status:** DONE (после успешного CI и merge)\
**Dependencies:** IDN-02, FND-08, SG-A01  
**Design Prerequisites:** OD-04/05/06; правила токенов и служебной почты.

**Goal / Scope:** Регистрация Client с Email/паролем, verification/resend, одноразовые токены, формы, минимальный email adapter через согласованную границу Notifications.

**Out of Scope:** Без гостевого AI-переноса, полной системы Notifications.

**Traceability:** FR: FR-AUTH-01, FR-AUTH-08; NFR: NFR-SEC-01, NFR-SEC-05; BR: BR-02; UC: UC-07; AC: AC-06, AC-09, AC-15, AC-23; ADR: ADR-71, ADR-99.

**Acceptance Criteria:** Только Client регистрируется; невалидный/expired/replayed token отклонён; непроверенный аккаунт ограничен; письмо Mailpit доставлено; rate limit, ошибка доставки и отсутствие раскрытия аккаунтов проверены.

**Verification:** Integration, E2E, token expiry/replay, rate limits, SMTP.

**Evidence (2026-12-05, база `dce0b91`, Windows / PostgreSQL 17.12 / Docker Linux).**

- **Backend.** `uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term -q` — 26 passed, покрытие 82%. В том числе миграции upgrade/downgrade и шесть сценариев [IDN-T02](backend/tests/integration/test_registration.py): гонка регистрации, ограничение pending, проверка знания пароля, отзыв предыдущего токена, expiry, replay, wrong purpose, гонка верификации, лимиты PostgreSQL, откат enqueue, восстановление до и после SMTP, fencing при resend. Две пары реальных HTTP запросов на новый и существующий Email дали одинаковые 202 и тело. Измеренные пары заняли 90/76 и 79/63 мс.
- **SMTP и журнал.** `docker compose --env-file .env.example -p rea-idn03-verification up -d --build --wait --wait-timeout 120` — сервисы готовы, миграция `0003` применена. При остановленном Mailpit регистрация вернула 202. PostgreSQL сохранил pending-аккаунт, сбой первой попытки и повтор в очереди. После запуска Mailpit и перезапуска worker вторая попытка завершилась успешно, письмо обнаружено в Mailpit. Текущие ID состояния сверены с маркерами на Linux-томе.
- **Frontend и контракты.** `npm --prefix frontend run test:e2e` — по 9 passed в production Compose и гибридном запуске Next.js на Windows с backend и worker в Compose. [Браузерный сценарий](frontend/e2e/registration.e2e.ts) проверяет письмо, удаление fragment, отсутствие автоматического входа и последующий вход Client. Ruff check/format, npm lint/typecheck, Vitest (7 passed) и OpenAPI drift прошли.
- **Локальный diff.** `git diff --check`, `git diff --cached --check`, Gitleaks 8.30.0 по staged diff без находок. Независимое ревью и приёмка владельца фиксируются отдельно.

**Исправления ревью (2026-12-07, проверенная Reviewer ревизия `8d67056`).** Восстановление регистрации после отката enqueue требует исходный пароль. После истечения прерванной верификации новая ссылка подтверждается с отдельным ID изменения. Перед активацией повторно проверяется гостевая сессия. Временный сбой PostgreSQL при фиксации результата SMTP обрабатывается стратегией повтора. Регрессии закреплены в [IDN-T02](backend/tests/integration/test_registration.py).

- **Backend после исправлений.** `uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term -q --tb=short` — 30 passed, 82% покрытия, включая PostgreSQL Testcontainers и миграции. Перед прогоном запущен остановленный Docker Desktop. Сбои из предыдущего кэша pytest не воспроизвелись. Причина прошлых сбоев не подтверждена без traceback.
- **Проверки исправлений от 2026-12-05.** 10 целевых backend-тестов, 9 Chromium E2E в production Compose и OpenAPI drift прошли. На Linux-томе подтверждено восстановление с новой ссылкой до и после записи маркера. Повторное независимое ревью ожидается в отдельной сессии.

- **Дополнительное исправление P2 (база `5e0b001`).** Прямая `psycopg.OperationalError` при проверке владения заданием после SMTP обрабатывается существующей стратегией retry (до трёх попыток, задержки 30/120 с в пределах срока операции). Если SMTP принял письмо, а фиксация результата откатилась, повтор может доставить второе письмо и отзывает прежний токен при выпуске нового. Регрессионный тест внедряет ошибку на уровне Psycopg после SMTP-успеха и проверяет постановку повтора, повторную доставку и отклонение прежнего токена. Целевой pytest прошёл. Полный `uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term -q --tb=short` — 31 passed, 82% покрытия. Ruff check/format прошли.

- **Независимое ревью и приёмка (2026-12-07).** База задачи `dce0b91`, первичное ревью `8d67056`. Владелец принял IDN-03 и подтвердил закрытие всех четырёх замечаний на `f23da91`, включая обработку прямой ошибки Psycopg после SMTP. DONE вступает в силу после успешного CI на итоговой ревизии PR и merge владельцем.

#### IDN-04 — Password Recovery

**Stage:** A02 · **Type:** FEATURE · **Status:** DONE (после успешного CI и merge)\
**Dependencies:** IDN-02, IDN-03, SG-A01  
**Design Prerequisites:** OD-04/05/06.

**Goal / Scope:** Запрос восстановления, одноразовая ссылка, новый пароль, отзыв прежних сессий, формы.

**Out of Scope:** Без сторонней соцавторизации.

**Traceability:** FR: FR-AUTH-03; NFR: NFR-SEC-01, NFR-SEC-05; UC: UC-07; AC: AC-06, AC-09, AC-23; ADR: ADR-71.

**Acceptance Criteria:** Токены одноразовые и ограничены по времени; отсутствие раскрытия аккаунта; старый пароль/сессии недействительны; конкурентное использование токена и rate limit проверены.

**Verification:** Unit, integration, E2E, concurrent token replay.

**Evidence (2026-12-07, база `9371fb8`, Windows / PowerShell, Python 3.14.10, PostgreSQL 17.12 и Linux Compose).**

- **Критерии IDN-04 и IDN-T03.** [Проверки восстановления](backend/tests/integration/test_recovery.py) подтвердили одинаковый `202` для активного, заблокированного, ожидающего подтверждения и отсутствующего адресов, отдельные лимиты по Email, аккаунту, гостевой сессии и сетевому адресу, срок 30 минут и отказ для просроченного, повторного и неподходящего токена. При двух параллельных сбросах прошёл один, с одной записью аудита. Старый пароль и две ранее открытые сессии потеряли доступ. Проверены откат постановки письма, отказ до публикации маркера и откат после неё. Повтор завершает операцию только с исходным токеном и выбранным паролем.
- **Целевые и frontend-проверки.** `uv run --directory backend --locked pytest tests/test_identity.py tests/integration/test_recovery.py -q` — 8 passed. `uv run --directory backend --locked ruff check` и `ruff format --check` прошли. `npm --prefix frontend run lint`, `run typecheck` и `test` прошли на Windows (Node 24.13.1, npm 11.8.0, Vitest 7 passed). `docker compose --env-file .env.example -p rea-idn04-verification build` и `up -d --no-build --wait --wait-timeout 120` прошли с закреплёнными образами, включая frontend build на Node 24.22.3 и миграцию `0004`.
- **Backend-регрессия.** `uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term-missing` с `PGCONNECT_TIMEOUT=3` для локального теста недоступной БД — 34 passed, 84% общего покрытия и 98% для `recovery.py`. Проверка миграций на PostgreSQL включала подъём до `0004` и откат до `base`. В интеграционных тестах Windows запись маркера подменена, реальная запись проверена Chromium-сценарием в Linux Compose.
- **Chromium, OpenAPI и логи.** `npm --prefix frontend run test:e2e` — 10 passed в изолированном Compose с Mailpit и синтетическими аккаунтами. Проверены настоящая доставка, удаление фрагмента URL, отзыв сессии, отказ старого пароля и вход с новым. `npm --prefix tools/openapi run check -- http://127.0.0.1:58004/openapi.json` прошёл. В логах backend и worker отсутствовали все 11 проверенных кодов из тестовых писем. Замер `forgot-password` в контейнере дал медианы 15,1 мс для активного и 13,2 мс для отсутствующего адреса при 10 запросах на группу, во всех случаях с одинаковым ответом.
- **Связанные требования и оставшиеся проверки.** Проверены сценарий FR-AUTH-03 / UC-07 и применимые части AC-06/23, NFR-SEC-01/05 и ADR-71. Перенос гостевого диалога по AC-09 относится к AIC-07. Если прерванный сброс уже нельзя завершить исходным токеном, аккаунт остаётся закрытым по протоколу журнала. Режим подтверждённого аварийного восстановления относится к IDN-07. Независимое ревью и CI ожидаются.
- **Self-review.** Проверен полный diff от базы, включая новые файлы, контракты и миграцию. `git diff --check`, `git diff --cached --check` и Gitleaks 8.30.0 (`git --staged --redact=100`) прошли.

**Исправления по независимому ревью `17ebf4f` (2026-12-07).**

- Срок токена проверяется под блокировками при резервировании. Финальная транзакция сверяет тот же токен, версию аккаунта и резервирование и может завершить допущенный сброс после истечения срока. Очистка пропускает зарезервированный токен до завершения операции. Новый запрос с истёкшим или использованным токеном отклоняется. Если процесс прерван и безопасный повтор уже невозможен, действует протокол аварийного восстановления из §10 дизайна Identity.
- Сбой `enqueue` откатывает отзыв старой ссылки, новую операцию и строку задания. Для активного и неизвестного адресов сохраняется одинаковый `202` и тело ответа. Диагностика содержит событие и `trace_id` без адреса, токена или текста исключения.
- Перед резервированием backend проверяет, что на томе журнала можно создать и синхронизировать временный файл. При отказе проверка возвращает `503`, прежний пароль и токен сохраняются. [README](README.md#run-locally) описывает запуск backend и worker в Compose на Windows.
- `uv run --directory backend --locked pytest tests/integration/test_recovery.py -q` — 5 passed на PostgreSQL, включая три сценария P2. Ruff lint/format, изолированные Compose build/start, Chromium с Mailpit (10 passed) и проверка OpenAPI drift прошли. Статус `IN_REVIEW`, ожидается повторное независимое ревью.
- `uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term-missing` с `PGCONNECT_TIMEOUT=3` — 36 passed, общее покрытие 84%, `recovery.py` — 97%. Сверены исправления и полный diff от базы `9371fb8`. `git diff --check`, `git diff --cached --check` и проверка секретов Gitleaks 8.30.0 прошли.

**Повторное независимое ревью и приёмка (2026-12-07).** Владелец подтвердил базу `9371fb82304f878c968c454a5f6075f998085976`, проверенную ревизию `c168239ccadb00163b2ff5886dc2f2d0a6342266` и диапазон `17ebf4f8..c168239c`. Закрыты все три замечания P2 по TTL, сбою очереди и проверке журнала на Windows. Подтверждены 5 целевых тестов, 36 backend-тестов и 10 Chromium E2E. Владелец принял IDN-04. DONE вступает в силу после успешного CI итоговой ревизии PR и merge владельцем.

#### IDN-05 — Account Profile Management

**Stage:** A02 · **Type:** FEATURE · **Status:** DONE (после успешного CI и merge)\
**Dependencies:** IDN-02, IDN-03, SG-A01  
**Design Prerequisites:** OD-04/05; правила смены контактов.

**Goal / Scope:** Свой профиль Client/Agent/Admin, разрешённые персональные и контактные поля, смена Email с согласованным подтверждением.

**Out of Scope:** Предпочтения, каналы, диалоги принадлежат другим модулям.

**Traceability:** FR: FR-AUTH-07; UC: UC-12; AC: AC-07.

**Acceptance Criteria:** Только собственные данные; backend validation; роль/служебные поля нельзя менять через профиль; Email подтверждается по политике. Новый Email подтверждается после повторной проверки личности.

**Verification:** Integration, component, E2E, IDOR, mass assignment.

**Evidence (2026-12-07, база `d2380dcee6686f00b34f362c9cac6688275c2aa7`, Windows / Python 3.14.10 / PostgreSQL 17.12 и Linux Compose).**

- **IDN-T04.** `uv run --directory backend --locked pytest tests/integration/test_profile.py -q --tb=short` — 5 passed. [Тесты](backend/tests/integration/test_profile.py) проверили Client, Agent и Admin, свой профиль, PATCH/NULL, валидацию, IDOR, запрет служебных полей, CSRF, повторную проверку пароля и отзыв сессий. Подтверждены отказ для просроченного, повторного и чужого токена, отзыв при перевыпуске и смене пароля, завершение уже допущенной операции после TTL, сохранение прежнего Email до успешного подтверждения, конфликт параллельного подтверждения и гонка с регистрацией. Проверены отказ журнала до резервирования, безопасный повтор после публикации маркера и откат при сбоях enqueue. Первый целевой прогон выявил некорректную подготовку теста TTL: два вызова `clock_timestamp()` нарушили ограничение PostgreSQL на сроки. Перед успешным прогоном исправлена тестовая подготовка срока.
- **Регрессия backend.** С `PGCONNECT_TIMEOUT=3` команда `uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term-missing -q --tb=short` дала 41 passed и 86% общего покрытия. Для `profile.py` покрыто 29 из 36 ветвей. Alembic прошёл подъём до `0005` и откат до `base` на PostgreSQL. `ruff check` и `ruff format --check` прошли.
- **Frontend, Compose и контракты.** `npm --prefix frontend run lint`, `run typecheck` и `test` прошли, Vitest — 9 passed. `docker compose --env-file .env.example -p rea-idn05-verification up -d --build --wait --wait-timeout 120` собрал production frontend и поднял миграцию, PostgreSQL, backend, worker и Mailpit. `npm --prefix tools/openapi run check -- http://127.0.0.1:58005/openapi.json` прошёл. `npm --prefix frontend run test:e2e` — 11 passed на свежей тестовой БД. Повторный запуск на ранее использованной БД получил `429` на регистрации, после штатного пересоздания временной БД весь набор прошёл с прежними лимитами.
- **SMTP и журнал.** [Сценарий Chromium](frontend/e2e/registration.e2e.ts) проверил сохранение и очистку полей, вход с новым паролем, удаление фрагмента URL, подтверждение Email, повторный вход и уведомление на прежний адрес. Сверены применённый ID изменения с файлом Linux-журнала, обе записи аудита и удаление доставленного payload. Пять токенов из тестовых писем сверены с логами backend и worker, совпадений нет.
- **Решение и ограничения.** Целевой Email закрепляется при допуске к подтверждению, перед публикацией маркера. Регистрация и CLI первого Admin используют ту же блокировку адреса. Повтор незавершённого изменения привязан к исходной сессии и проверенному вводу, а для Email — также к действительному токену в момент допуска. Когда безопасный повтор невозможен, доступ остаётся закрытым согласно §10 дизайна Identity. Аварийное восстановление относится к IDN-07.
- **Self-review и приёмка.** Сверен полный diff от базы с AC IDN-05, FR-AUTH-07, UC-12 и применимой частью AC-07/23. Проверки `git diff --check`, `git diff --cached --check` и Gitleaks 8.30.0 по staged diff прошли. Независимое ревью и CI ожидаются.

**Исправления трёх замечаний P2 независимого ревью `ec005f3d707133f433055eaa60c0607f25c1cf34` (2026-12-07).**

- **Продолжение после перезагрузки.** Bootstrap возвращает исходной действительной сессии её CSRF в существующем `SessionContext` с `account: null`. Обычные операции и данные профиля остаются закрыты, ограниченный bootstrap не продлевает срок неактивности. Пользователь повторно вводит те же пароли или открывает исходную ссылку Email. Пароли, CSRF и токен Email остаются вне браузерных хранилищ.
- **Logout и конкурентное истечение сессии.** Клиент уточняет контекст после гостевого ответа bootstrap. Backend отзывает исходную сессию под блокировкой с проверкой её собственного CSRF. Гостевой CSRF и чужой Origin отклоняются. После ожидания блокировки Email повторно проверяются сессия и TTL токена. PostgreSQL-тест удерживал блокировку до истечения сессии и подтвердил `401`, отсутствие нового резерва и доступность аккаунта для другой сессии.
- **Повторная проверка IDN-T04.** `uv run --directory backend --locked pytest tests/integration/test_profile.py -q --tb=short` — 7 passed. Полный `uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term-missing -q --tb=short` с `PGCONNECT_TIMEOUT=3` — 43 passed, 85% общего покрытия. Ruff check/format, npm lint/typecheck, Vitest (9 passed) и OpenAPI drift прошли. Production-сборка и запуск изолированного Compose с PostgreSQL и Mailpit прошли. `npm --prefix frontend run test:e2e` — 14 passed, включая [три браузерных сценария](frontend/e2e/profile-retry.e2e.ts) с реальным журналом на Linux. На первом прогоне один тест захватил одновременно подсказку приложения и служебное уведомление Next.js. Локатор ограничен областью страницы, полный набор повторно прошёл на свежей тестовой БД.
- **Self-review.** Проверен diff исправлений и полный diff IDN-05 от `d2380dce`. Контракты из `docs/design/IDENTITY.md`, миграции и зависимости сохранены. `git diff --check`, `git diff --cached --check` и Gitleaks 8.30.0 по staged diff прошли. Статус `IN_REVIEW`, ожидается повторное независимое ревью.

**Повторное независимое ревью и приёмка (2026-12-07).** Владелец подтвердил базу `d2380dcee6686f00b34f362c9cac6688275c2aa7`, проверенную ревизию `e53755ec84e702d967fdf0502fbc2240e7c2076d` и диапазон `ec005f3d..e53755ec`. Закрыты все три замечания P2 о продолжении зарезервированной операции после перезагрузки, отзыве исходной сессии при logout и повторной проверке сессии после ожидания блокировки Email. Подтверждены 43 backend-теста, 7 целевых интеграционных тестов и 14 Chromium E2E. Владелец принял IDN-05. С момента проверенной ревизии изменена только запись о приёмке, поэтому используются результаты проверок указанной ревизии. DONE вступает в силу после успешного CI итоговой ревизии PR и merge владельцем.

#### IDN-06 — User & Staff Administration

**Stage:** A02 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** IDN-02, IDN-03, IDN-05, SG-A01  
**Design Prerequisites:** OD-04; правила первого/последнего Admin, блокировок и ролей.

**Goal / Scope:** Admin list, создание сотрудников, изменение разрешённых ролей, block/unblock, отзыв сессий, аудит.

**Out of Scope:** Без объектов/заявок; TOTP B.

**Traceability:** FR: FR-AUTH-04, FR-AUTH-05, FR-AUTH-06; NFR: NFR-OBS-04, NFR-SEC-02, NFR-SEC-10; BR: BR-02; UC: UC-07, UC-16; AC: AC-06, AC-09, AC-15, AC-23, AC-25; ADR: ADR-21, ADR-73, ADR-81.

**Acceptance Criteria:** Только Admin; статус/роль проверяются при последующих запросах; отзыв сессий по политике; защита последнего активного Admin; критические действия аудитируются.

**Verification:** Integration, E2E, privilege escalation, session revocation.

**Evidence:** — (не выполнено).

#### IDN-07 — Account Deletion & Privacy Foundation

**Stage:** A02 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** IDN-02, IDN-03, IDN-04, IDN-05, IDN-06, SG-A01  
**Design Prerequisites:** OD-04/10; политика удаления/обезличивания и restore.

**Goal / Scope:** Удаление собственного клиентского аккаунта с повторной проверкой личности, отзыв сессий/токенов, политика координации и безопасных журналов.

**Out of Scope:** Не откладывать реализацию до A10; другие владельцы подключаются при появлении.

**Traceability:** FR: FR-AUTH-09; NFR: NFR-OBS-05, NFR-SEC-03, NFR-SEC-11; BR: BR-24; UC: UC-12; AC: AC-07, AC-23; ADR: ADR-44.

**Acceptance Criteria:** Чужой аккаунт не удаляется; данные Identity удалены/обезличены согласно политике; обязательные записи сохраняются только в разрешённом объёме; повтор безопасен.

**Verification:** Integration, negative privacy, actual DB checks, revocation.

**Evidence:** — (не выполнено).

#### SG-A02 — Stage Gate

**Status:** NOT_STARTED. Все задачи A02 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. Все семь задач приняты; SPK-07 пройден; регистрация, verification, login/logout/recovery, block/unblock, профиль, role/resource checks, CSRF, SSR, удаление Identity и служебный SMTP проверены. AC-06; части AC-07/15/23. Guest transfer A07, cross-module deletion до M4.

**Evidence:** —.


### A03 — Properties & Public Site

**Цель:** Сотрудники ведут каталог; посетитель ищет, фильтрует, открывает, сравнивает и использует карту.

#### PRP-01 — Properties Detailed Design

**Stage:** A03 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** SG-A02  
**Design Prerequisites:** OD-01/02/03/05/07/10/11; SPK-08 техническая часть.

**Goal / Scope:** ERD, характеристики по типам, currency/rounding, районы/координаты/расстояния, статусная матрица, staff rights, фото, filters/pagination/comparison, tiles/rights, общая UI-концепция и design tokens; ранние контракты событий. Учесть все группы §4.2 PROJECT: общая, цена и оплата, география, площадь/комнаты/этажность, состояние здания/ремонт, удобства, инфраструктура, аренда, медиа, служебные поля.

**Out of Scope:** Без полного UI всех будущих модулей и расширенных фильтров Could.

**Traceability:** FR: FR-AI-04, FR-AI-05, FR-AI-06, FR-AI-08, FR-PROP-01, FR-PROP-02, FR-PROP-03, FR-PROP-04, FR-PROP-05, FR-PROP-06, FR-PROP-07, FR-PROP-08, FR-PROP-09, FR-PROP-10, FR-PROP-11, FR-PUB-01, FR-PUB-02; NFR: NFR-AI-02, NFR-AI-03, NFR-AI-05, NFR-MNT-02, NFR-OBS-04, NFR-PERF-01, NFR-PERF-02, NFR-REL-04, NFR-REL-06, NFR-SEC-02, NFR-SEC-06, NFR-SEC-10, NFR-UX-01, NFR-UX-02, NFR-UX-03, NFR-UX-04, NFR-UX-05, NFR-UX-06; BR: BR-01, BR-03, BR-04, BR-05, BR-06, BR-13, BR-14; UC: UC-01, UC-02, UC-05, UC-08, UC-09, UC-15, UC-17; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-12, AC-13, AC-14, AC-15, AC-16, AC-22, AC-23, AC-24, AC-25; AE: AE-01, AE-11; ADR: ADR-08, ADR-14, ADR-25, ADR-26, ADR-27, ADR-31, ADR-32, ADR-35, ADR-36, ADR-37, ADR-39, ADR-41, ADR-44, ADR-56, ADR-64, ADR-78.

**Acceptance Criteria:** PROPERTIES.md согласован; source/unknown/price semantics и публикация определены; техническая совместимость карты проверена до реализации; окончательная проверка в PRP-08.

**Verification:** Design review, SPK-08 предварительно, API/test plan.

**Evidence:** — (не выполнено).

#### PRP-02 — Property Drafts & Staff Management

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-01, SG-A02  
**Design Prerequisites:** OD-02/03; утверждённые характеристики и physical schema.

**Goal / Scope:** CRUD черновиков, справочники, staff lists; квартиры/дома/комнаты, продажа/долгосрочная аренда.

**Out of Scope:** Без фото, переназначения и публикации.

**Traceability:** FR: FR-PROP-06; NFR: NFR-MNT-02, NFR-SEC-02; BR: BR-01, BR-03, BR-06; UC: UC-05; AC: AC-01, AC-03, AC-13, AC-14, AC-15, AC-16, AC-23, AC-25; ADR: ADR-41.

**Acceptance Criteria:** Agent управляет закреплёнными объектами, Admin всеми; корректный Decimal/NUMERIC и null/unknown, draft не публичен, необходимые свойства валидируются.

**Verification:** Unit, integration, component, E2E, ownership.

**Evidence:** — (не выполнено).

#### PRP-03 — Property Photo Management

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-02, FND-07, SG-A02  
**Design Prerequisites:** OD-07/10; форматы, размер, количество, права.

**Goal / Scope:** Загрузка через backend, S3+metadata, validation/quarantine, safe decoding, EXIF policy, порядок/удаление, cleanup, ClamAV условно. Pillow: ограничить пиксели, перекодировать, удалить лишний EXIF; JPEG/PNG/WebP ≤10 МБ и до 20 фото — ориентиры OD-07, не окончательные лимиты.

**Out of Scope:** Без произвольных файлов и публичного доступа к закрытым фото.

**Traceability:** FR: FR-PROP-03, FR-PROP-07; NFR: NFR-REL-04, NFR-SEC-06; BR: BR-03; UC: UC-05; AC: AC-03, AC-13, AC-14, AC-15, AC-23, AC-24; ADR: ADR-39, ADR-78.

**Acceptance Criteria:** Невалидные файлы отклонены; права проверены; порядок и удаление работают; сбой записи не оставляет ложный успех или осиротевшие файлы без cleanup.

**Verification:** S3 integration, malicious/invalid files, failure cleanup, E2E.

**Evidence:** — (не выполнено).

#### PRP-04 — Responsible Agent Assignment

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-02, IDN-06, SG-A02  
**Design Prerequisites:** OD-03; допустимый ответственный, будущие заявки.

**Goal / Scope:** Назначение/переназначение Admin, аудит, права старого и нового агента.

**Out of Scope:** Влияние на существующие заявки подключается в REQ-04.

**Traceability:** FR: FR-PROP-10; NFR: NFR-OBS-04, NFR-SEC-10; BR: BR-03; UC: UC-05, UC-17; AC: AC-12, AC-13, AC-14, AC-15, AC-23, AC-25.

**Acceptance Criteria:** Только Admin; допустимый сотрудник; права изменяются без stale access; гонки обработаны; аудит записан.

**Verification:** Integration, E2E, concurrent reassignment, authorization.

**Evidence:** — (не выполнено).

#### PRP-05 — Property Lifecycle & Publication

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-02, PRP-03, PRP-04, SG-A02  
**Design Prerequisites:** OD-03/05; утверждённая матрица и контракт будущего события.

**Goal / Scope:** Draft/Active/Inactive/Sold/Rented/Archived; проверка полей, самостоятельная публикация Agent, archive, события для будущей интеграции.

**Out of Scope:** Без необратимого обычного удаления; уведомление избранного в CLT-02/NTF-06.

**Traceability:** FR: FR-PROP-01, FR-PROP-08, FR-PROP-09; NFR: NFR-SEC-10; BR: BR-03, BR-04, BR-05; UC: UC-05, UC-15; AC: AC-01, AC-13, AC-14, AC-15, AC-16, AC-23; ADR: ADR-44.

**Acceptance Criteria:** Только Active доступен каталогу; запрещённые переходы отклонены; архив сохраняет связи; concurrent transition и права проверены.

**Verification:** Unit transition, integration, E2E, concurrency.

**Evidence:** — (не выполнено).

#### PRP-06 — Catalog Search & Filtering

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-05, SG-A02  
**Design Prerequisites:** OD-02/11; единый поисковый контракт.

**Goal / Scope:** Каталог, тип сделки/жилья, стоимость, район, комнаты, площадь, сортировка, offset pagination, URL state, shared service, empty/error.

**Out of Scope:** Без LLM-ranking и embeddings каталога.

**Traceability:** FR: FR-PROP-01, FR-PROP-02; NFR: NFR-PERF-01, NFR-PERF-02, NFR-REL-06; BR: BR-05, BR-06; UC: UC-01; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-14, AC-16, AC-24, AC-25; ADR: ADR-27, ADR-31, ADR-64.

**Acceptance Criteria:** Только Active; строгие фильтры, границы валют, unknown и стабильный порядок корректны; URL state и ошибки работают; предварительный benchmark.

**Verification:** SQL integration, boundary cases, component/E2E, performance.

**Evidence:** — (не выполнено).

#### PRP-07 — Public Property Details

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-03, PRP-05, PRP-06, SG-A02  
**Design Prerequisites:** OD-11; политика публичных полей.

**Goal / Scope:** Карточка, фото, актуальные характеристики, цена/местоположение, SEO, адаптивность.

**Out of Scope:** Избранное/заявки/AI подключаются позже.

**Traceability:** FR: FR-PROP-01, FR-PROP-03; NFR: NFR-PERF-01, NFR-UX-06; BR: BR-05, BR-06; UC: UC-01; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-14, AC-16, AC-22, AC-25; ADR: ADR-26.

**Acceptance Criteria:** Публичны только разрешённые данные; неизвестное отмечено; закрытый объект не выглядит доступным; актуальность и переходы проверены.

**Verification:** Integration, component, E2E, privacy/freshness.

**Evidence:** — (не выполнено).

#### PRP-08 — Interactive Property Map

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-06, PRP-07, SG-A02  
**Design Prerequisites:** SPK-08 предварительно passed; OD-01/02/11, условия tiles.

**Goal / Scope:** Leaflet/React Leaflet, маркеры, компактная выборка, общие фильтры и URL, карточка, атрибуция, fallback при сбое tiles.

**Out of Scope:** Без маршрутов/тепловых карт/рисованной области.

**Traceability:** FR: FR-PROP-04, FR-PROP-11; NFR: NFR-PERF-01; BR: BR-05; UC: UC-01, UC-08; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-14, AC-16, AC-25; ADR: ADR-31, ADR-37.

**Acceptance Criteria:** Фильтры совпадают с каталогом; координаты не выдуманы; неизвестные не показаны как реальные; объём ограничен; карта не блокирует каталог; SPK-08 закрыт.

**Verification:** PostGIS, browser E2E, tiles failure, SPK-08 финально.

**Evidence:** — (не выполнено).

#### PRP-09 — Property Comparison

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-06, PRP-07, SG-A02  
**Design Prerequisites:** OD-11; согласовать предел и характеристики.

**Goal / Scope:** Сравнительная таблица объектов, актуальные данные, неизвестные поля.

**Out of Scope:** AI-сравнение AIC-06.

**Traceability:** FR: FR-PROP-05; UC: UC-01, UC-09; AC: AC-01, AC-02, AC-03, AC-04, AC-05.

**Acceptance Criteria:** Сравнение в согласованных пределах, свежие цены/статусы, недоступные не выданы за активные.

**Verification:** Integration, component, E2E, freshness.

**Evidence:** — (не выполнено).

#### PUB-01 — Public Website & Navigation

**Stage:** A03 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-06, PRP-07, PRP-08, PRP-09, IDN-03, SG-A02  
**Design Prerequisites:** OD-11; UI-концепция PRP-01.

**Goal / Scope:** Главная, информация агентства, контакты, навигация, layouts, SEO.

**Out of Scope:** AI вход AIC-04; консультация REQ-02; отдельная страница услуг Should.

**Traceability:** FR: FR-PUB-01, FR-PUB-02; NFR: NFR-PERF-01, NFR-UX-01, NFR-UX-02, NFR-UX-03, NFR-UX-04, NFR-UX-05, NFR-UX-06; AC: AC-01, AC-22, AC-25; ADR: ADR-25, ADR-26.

**Acceptance Criteria:** Русский адаптивный сайт; доступ к каталогу, карте, сравнению, auth; будущие функции не выданы за работающие.

**Verification:** Component, E2E navigation, responsive/keyboard.

**Evidence:** — (не выполнено).

#### SG-A03 — Stage Gate

**Status:** NOT_STARTED. Все задачи A03 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. SPK-08 завершён; staff drafts/photos/assignment/publication/archive; все 11 FR-PROP, общий фильтр, карта, сравнение, unknown, актуальность, public navigation и безопасность проверены. AC-01/05 частично (AI позже).

**Evidence:** —.


### A04 — Client Workspace

**Цель:** Клиент управляет собственным избранным и предпочтениями; кабинет объединяет функции владельцев данных.

#### CLT-01 — Clients Detailed Design

**Stage:** A04 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** SG-A03  
**Design Prerequisites:** OD-02/04/05/11.

**Goal / Scope:** ERD favorites/preferences, Hard/Soft/Unknown, владение и API, кабинет, недоступные объекты, события, privacy.

**Out of Scope:** Не владеть профилем Identity, заявками, AI-историей или уведомлениями.

**Traceability:** FR: FR-CLIENT-01, FR-CLIENT-02, FR-CLIENT-03; NFR: NFR-SEC-02, NFR-SEC-03; BR: BR-07; UC: UC-01, UC-03, UC-10, UC-12, UC-15; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-07, AC-08, AC-10, AC-14, AC-23.

**Acceptance Criteria:** CLIENTS.md согласован; правила сохранения/удаления и контракты для AI/Notifications определены.

**Verification:** Design review, scenario/test plan.

**Evidence:** — (не выполнено).

#### CLT-02 — Favorites Management

**Stage:** A04 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** CLT-01, PRP-05, PRP-06, PRP-07, SG-A03  
**Design Prerequisites:** OD-04/05; контракт Sold/Rented, безопасное накопление событий.

**Goal / Scope:** Добавление/удаление, список, действия каталога/карточки, предложение регистрации гостю, событие об изменении статуса, cleanup аккаунта.

**Out of Scope:** AI добавление AIC-08; доставка A06.

**Traceability:** FR: FR-CLIENT-01, FR-CLIENT-02; NFR: NFR-SEC-02; BR: BR-07; UC: UC-01, UC-10, UC-15; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-08, AC-14, AC-23.

**Acceptance Criteria:** Только собственное избранное Client; нет дублей; недоступные остаются с отметкой, без закрытых полей; можно удалить; событие надёжно сохранено; privacy проверена.

**Verification:** Integration, concurrency, component/E2E, guest/ownership.

**Evidence:** — (не выполнено).

#### CLT-03 — Preferences Profile

**Stage:** A04 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** CLT-01, SG-A03  
**Design Prerequisites:** OD-02/04; согласованная схема.

**Goal / Scope:** Свой профиль предпочтений, создание/просмотр/изменение/удаление, Hard/Soft, внутренние интерфейсы, cleanup.

**Out of Scope:** Без AI extraction/automatic profile mutation.

**Traceability:** FR: FR-CLIENT-03; NFR: NFR-SEC-03; UC: UC-03, UC-12; AC: AC-07, AC-10, AC-23.

**Acceptance Criteria:** Владелец управляет только своим профилем; validation и unknown семантика; данные удаляются; сервис доступен будущему AI.

**Verification:** Unit, integration, component/E2E, privacy.

**Evidence:** — (не выполнено).

#### SG-A04 — Stage Gate

**Status:** NOT_STARTED. Все задачи A04 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. Все FR-CLIENT-01–03 проверены; гостю предложена регистрация; недоступные favorites сохраняются, чужие недоступны; preference/delete и account cleanup работают. AC-08/10 частично до AI.

**Evidence:** —.


### A05 — Requests Management

**Цель:** Полный ручной процесс Consultation/Viewing с назначением, обработкой, отменой, надёжными событиями.

#### REQ-01 — Requests Detailed Design

**Stage:** A05 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** SG-A04  
**Design Prerequisites:** OD-03/04/05/10/11.

**Goal / Scope:** ERD, типы/статусы, права, assignment/fallback, контакты, дедупликация, guest binding, transaction/concurrency, event contracts, privacy, API/UX. Гостевые заявки защищены PostgreSQL rate limits и проверками контактов; ориентиры §10.6 уточняются OD-06.

**Out of Scope:** Без CRM, календаря, сделок.

**Traceability:** FR: FR-CLIENT-06, FR-CLIENT-07, FR-REQ-01, FR-REQ-02, FR-REQ-03, FR-REQ-04, FR-REQ-05, FR-REQ-06, FR-REQ-07, FR-REQ-08; NFR: NFR-OBS-04, NFR-REL-04, NFR-SEC-02, NFR-SEC-03, NFR-SEC-10; BR: BR-03, BR-08, BR-09, BR-10, BR-11, BR-12; UC: UC-04, UC-13, UC-17; AC: AC-07, AC-11, AC-12, AC-13, AC-14, AC-15, AC-18, AC-20, AC-23, AC-24, AC-25; ADR: ADR-11, ADR-13, ADR-14, ADR-17, ADR-23, ADR-42, ADR-66, ADR-67, ADR-81.

**Acceptance Criteria:** REQUESTS.md согласован; transition matrix, idempotency, events и retention определены; поведение при смене агента/статуса и guest claims явно зафиксировано.

**Verification:** Design review, race/negative test plan.

**Evidence:** — (не выполнено).

#### REQ-02 — Consultation Request Creation

**Stage:** A05 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** REQ-01, FND-08, IDN-05, SG-A04  
**Design Prerequisites:** OD-03/05; надёжное хранение событий до A06.

**Goal / Scope:** Форма общей консультации для Guest/Client, contact validation, New, очередь Admin, атомарное событие.

**Out of Scope:** Agent/Admin не создают клиентские заявки; без доставки A06.

**Traceability:** FR: FR-REQ-01, FR-REQ-03, FR-REQ-07, FR-REQ-08; NFR: NFR-REL-04; BR: BR-09, BR-11, BR-12; UC: UC-04; AC: AC-11, AC-12, AC-13, AC-18, AC-20, AC-24; ADR: ADR-13, ADR-17, ADR-66.

**Acceptance Criteria:** Валидная заявка сохранена, invalid/repeated request корректно отклонён или переиспользован; гостевые контакты и профиль проверены; событие не теряется. Guest rate limits соблюдены; обычная Consultation доступна с публичного сайта.

**Verification:** Integration, E2E, idempotency/concurrency, invalid contacts/roles.

**Evidence:** — (не выполнено).

#### REQ-03 — Viewing Request Creation

**Stage:** A05 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** REQ-02, PRP-04, PRP-05, PRP-07, SG-A04  
**Design Prerequisites:** OD-03; актуальность объекта и доступность агента.

**Goal / Scope:** Форма из карточки, повторная проверка Active, auto assignment/fallback, shared validation/dedupe.

**Out of Scope:** Не бронировать время просмотра.

**Traceability:** FR: FR-REQ-02, FR-REQ-03, FR-REQ-04, FR-REQ-07, FR-REQ-08; BR: BR-08, BR-11, BR-12; UC: UC-04; AC: AC-11, AC-12, AC-13, AC-18, AC-20; ADR: ADR-42.

**Acceptance Criteria:** Guest/Client отправляют; недоступный объект отклонён; агент или Admin fallback; race статуса/assignment и атомарность события проверены.

**Verification:** SQL integration, concurrency, E2E, invalid object/agent.

**Evidence:** — (не выполнено).

#### REQ-04 — Request Assignment & Administration

**Stage:** A05 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** REQ-02, REQ-03, IDN-06, SG-A04  
**Design Prerequisites:** OD-03/05; влияние изменений объектов/агентов.

**Goal / Scope:** Admin панель, ручное распределение Consultation, переназначение, допустимые статусы, правила блокировки агента/изменения объекта, аудит и события.

**Out of Scope:** Без Should-статистики и CRM.

**Traceability:** FR: FR-REQ-04, FR-REQ-05, FR-REQ-06; NFR: NFR-OBS-04, NFR-SEC-02, NFR-SEC-10; BR: BR-03, BR-08, BR-09, BR-12; UC: UC-04, UC-17; AC: AC-11, AC-12, AC-13, AC-14, AC-15, AC-18, AC-20, AC-23, AC-25; ADR: ADR-81.

**Acceptance Criteria:** Admin видит все по назначению; назначается допустимый сотрудник; доступ меняется атомарно; история/аудит и события надёжны.

**Verification:** Integration, E2E, authorization, race, audit.

**Evidence:** — (не выполнено).

#### REQ-05 — Agent Request Workspace

**Stage:** A05 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** REQ-04, SG-A04  
**Design Prerequisites:** OD-03; матрица переходов.

**Goal / Scope:** Назначенные заявки, необходимые контакты, New/In Progress/Completed/Cancelled по правилам, status events.

**Out of Scope:** Внутренние комментарии/рабочая статистика Should.

**Traceability:** FR: FR-REQ-06; BR: BR-03, BR-12; UC: UC-04; AC: AC-11, AC-12, AC-13, AC-14, AC-15, AC-18, AC-20, AC-23.

**Acceptance Criteria:** Agent видит только назначенные; прежний доступ отозван при переназначении; invalid transition отклонён; Completed не означает сделку.

**Verification:** Unit transitions, integration, E2E, ownership/stale access.

**Evidence:** — (не выполнено).

#### REQ-06 — Client Request Workspace & Cancellation

**Stage:** A05 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** REQ-04, REQ-05, SG-A04  
**Design Prerequisites:** OD-03/04/10; guest binding и retention.

**Goal / Scope:** Список/статусы своих заявок, отмена New/In Progress, привязка гостевой заявки по согласованному доказательству, privacy integration.

**Out of Scope:** Без автоматической привязки по одному совпадающему Email.

**Traceability:** FR: FR-CLIENT-06, FR-CLIENT-07, FR-REQ-06; NFR: NFR-SEC-03; BR: BR-10, BR-12; UC: UC-04, UC-13; AC: AC-07, AC-11, AC-12, AC-13, AC-18, AC-20, AC-23.

**Acceptance Criteria:** Client не видит чужое; только активные собственные отменяются; race cancel/process корректен; Agent видит новый статус; deletion/anonymization по политике.

**Verification:** Integration, E2E, IDOR, cancellation race, privacy.

**Evidence:** — (не выполнено).

#### SG-A05 — Stage Gate

**Status:** NOT_STARTED. Все задачи A05 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. Все FR-REQ-01–08 и FR-CLIENT-06–07; Guest/Client оба типа, запрет staff создания, assignment/fallback, дедупликация, статус/отмена, ownership, race, privacy; AC-11–13. События надёжно сохранены без бесконтрольных failed jobs; доставка A06.

**Evidence:** —.


### A06 — Notifications

**Цель:** Внутренние, Email и Telegram уведомления для событий существующих модулей.

#### NTF-01 — Notifications Detailed Design

**Stage:** A06 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** SG-A05  
**Design Prerequisites:** OD-04/05/11.

**Goal / Scope:** ERD notifications/preferences/connections/deliveries, матрица событий/каналов/получателей, guest policy, Telegram linking, retry/timeout/dedupe, privacy, API/UX; переиспользовать email foundation.

**Out of Scope:** Без маркетинга и полноценного бота.

**Traceability:** FR: FR-CLIENT-08, FR-NOT-01, FR-NOT-02, FR-NOT-03, FR-NOT-04, FR-NOT-05, FR-NOT-06; NFR: NFR-MNT-03, NFR-OBS-01, NFR-REL-02, NFR-SEC-02, NFR-SEC-03, NFR-SEC-07; BR: BR-22; UC: UC-04, UC-14, UC-17; AC: AC-07, AC-11, AC-12, AC-13, AC-15, AC-18, AC-20, AC-23, AC-24, AC-25; ADR: ADR-23, ADR-64, ADR-68.

**Acceptance Criteria:** NOTIFICATIONS.md согласован; ожидающие события предыдущих стадий обрабатываются безопасно; границы и внешние гарантии зафиксированы.

**Verification:** Design review, event/recipient test plan.

**Evidence:** — (не выполнено).

#### NTF-02 — Notification Channel Preferences

**Stage:** A06 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** NTF-01, IDN-05, SG-A05  
**Design Prerequisites:** OD-05; служебные email отдельно.

**Goal / Scope:** Настройки Client/Agent/Admin, доступные каналы, отключение, cleanup аккаунта.

**Out of Scope:** Не отключать обязательные security email произвольно.

**Traceability:** FR: FR-CLIENT-08, FR-NOT-04, FR-NOT-06; NFR: NFR-SEC-03; BR: BR-22; UC: UC-14; AC: AC-07, AC-20, AC-23, AC-24.

**Acceptance Criteria:** Только собственные настройки; выбранный канал учитывается, неподключённый недоступен; privacy соблюдена.

**Verification:** Integration, component, E2E, ownership.

**Evidence:** — (не выполнено).

#### NTF-03 — Internal Notifications & Event Routing

**Stage:** A06 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** NTF-02, CLT-02, REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, FND-08, SG-A05  
**Design Prerequisites:** OD-05; durable events и dedupe.

**Goal / Scope:** Routing, internal list/unread/read, обработка накопленных событий, получатели, preferences.

**Out of Scope:** Email/Telegram в следующих задачах; KB event A08.

**Traceability:** FR: FR-NOT-01, FR-NOT-05; NFR: NFR-SEC-02; BR: BR-22; UC: UC-14; AC: AC-20, AC-23, AC-24; ADR: ADR-64.

**Acceptance Criteria:** События маршрутизируются по матрице; повтор не дублирует internal; чужие недоступны; worker recovery проверен.

**Verification:** Integration, restart/dedupe, E2E.

**Evidence:** — (не выполнено).

#### NTF-04 — Email Notifications

**Stage:** A06 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** NTF-02, NTF-03, IDN-03, IDN-04, SG-A05  
**Design Prerequisites:** OD-05; шаблоны, проверенные контакты.

**Goal / Scope:** Переиспользовать SMTP adapter, business email, preferences, ошибки доставки.

**Out of Scope:** Не покупать публичный email в A.

**Traceability:** FR: FR-CLIENT-08, FR-NOT-02, FR-NOT-05, FR-NOT-06; BR: BR-22; UC: UC-14; AC: AC-20, AC-24; ADR: ADR-68.

**Acceptance Criteria:** Разрешённым получателям отправлены корректные письма в Mailpit; ошибки фиксируются без rollback бизнеса; подключение/отключение учитывается.

**Verification:** SMTP integration, templates, failure, preferences.

**Evidence:** — (не выполнено).

#### NTF-05 — Telegram Notifications

**Stage:** A06 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** NTF-02, NTF-03, SG-A05  
**Design Prerequisites:** OD-05; согласовать linking, безопасные тестовые данные.

**Goal / Scope:** Telegram Bot API adapter, доказательство принадлежности канала, disconnect, errors/retry, тестовый адаптер.

**Out of Scope:** Без AI-бота/поиска; real bot test до A release.

**Traceability:** FR: FR-CLIENT-08, FR-NOT-03, FR-NOT-05, FR-NOT-06; NFR: NFR-SEC-07; BR: BR-22; UC: UC-14; AC: AC-20, AC-23, AC-24; ADR: ADR-68.

**Acceptance Criteria:** Нельзя присвоить чужой канал; linking replay отклонён; disconnect прекращает доставку; ошибки безопасны; реальная интеграция запланирована в QLT-05.

**Verification:** Adapter/integration, ownership/replay, failure, E2E.

**Evidence:** — (не выполнено).

#### NTF-06 — Delivery Reliability & Cross-module Integration

**Stage:** A06 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** NTF-03, NTF-04, NTF-05, SG-A05  
**Design Prerequisites:** OD-05; политика retry и актуальности получателя.

**Goal / Scope:** Все события §4.7 существующих модулей, durable processing, попытки, diagnostics, recovery; подготовить RAG failure contract; audit/privacy cleanup.

**Out of Scope:** RAG failure подключается KB-04/05; не обещать exactly-once внешних каналов.

**Traceability:** FR: FR-NOT-05; NFR: NFR-OBS-01, NFR-REL-02; BR: BR-22; UC: UC-04, UC-14, UC-17; AC: AC-11, AC-12, AC-13, AC-15, AC-18, AC-20, AC-24, AC-25.

**Acceptance Criteria:** Viewing→agent, Consultation/fallback→Admin, assignment→Agent, status→Client при канале, Sold/Rented→Client; retry bounded; сбои видимы, бизнес не откатывается.

**Verification:** Integration, reliability, worker recovery, concurrency, E2E.

**Evidence:** — (не выполнено).

#### SG-A06 — Stage Gate

**Status:** NOT_STARTED. Все задачи A06 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. Три канала и настройки функционально проверены, обработаны существующие события, retry/worker recovery и privacy; событие RAG подключить A08, real Telegram обязательна в QLT-05. M2.

**Evidence:** —.


### A07 — AI Foundation & Management

**Цель:** Контролируемый AI-граф с Fake, настоящими бизнес-сервисами, SSE, памятью, действиями и квотами; ранний real-model spike.

#### AIC-01 — AI Consultant Detailed Design

**Stage:** A07 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** SG-A06  
**Design Prerequisites:** OD-01/02/04/06/07/09/11; планы SPK-09/10/12.

**Goal / Scope:** AI state, ERD history/request/pending actions, controlled LangGraph, context merge, tools/roles, confirmation, SSE, failure/recovery, threat model, UX, development/independent eval split.

**Out of Scope:** Не выбирать модель, финальные промпты или retrieval заранее.

**Traceability:** FR: FR-AI-01, FR-AI-02, FR-AI-03, FR-AI-04, FR-AI-05, FR-AI-06, FR-AI-07, FR-AI-08, FR-AI-09, FR-AI-10, FR-AI-11, FR-AI-12, FR-AI-13, FR-AI-14, FR-AI-15, FR-AI-16, FR-AI-18, FR-CLIENT-04, FR-CLIENT-05, FR-PUB-01, FR-REQ-07, FR-REQ-08; NFR: NFR-AI-01, NFR-AI-02, NFR-AI-03, NFR-AI-04, NFR-AI-05, NFR-AI-06, NFR-AI-07, NFR-AI-08, NFR-AI-09, NFR-MNT-01, NFR-MNT-03, NFR-OBS-01, NFR-OBS-05, NFR-PERF-03, NFR-PERF-04, NFR-REL-01, NFR-REL-04, NFR-REL-06, NFR-SEC-02, NFR-SEC-03, NFR-SEC-04, NFR-SEC-08, NFR-UX-01, NFR-UX-03, NFR-UX-05, NFR-UX-07; BR: BR-05, BR-06, BR-11, BR-12, BR-13, BR-14, BR-15, BR-16, BR-17, BR-18, BR-19, BR-20, BR-21; UC: UC-01, UC-02, UC-03, UC-04, UC-05, UC-06, UC-07, UC-09, UC-10, UC-11, UC-12, UC-15, UC-19; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-06, AC-07, AC-08, AC-09, AC-10, AC-11, AC-12, AC-13, AC-14, AC-16, AC-17, AC-18, AC-19, AC-20, AC-21, AC-22, AC-23, AC-24, AC-25; AE: AE-01, AE-02, AE-03, AE-04, AE-05, AE-06, AE-07, AE-08, AE-09, AE-10, AE-11, AE-12; ADR: ADR-03, ADR-09, ADR-100, ADR-11, ADR-17, ADR-30, ADR-33, ADR-40, ADR-42, ADR-46, ADR-47, ADR-49, ADR-50, ADR-51, ADR-57, ADR-60, ADR-64, ADR-65, ADR-66, ADR-67, ADR-68, ADR-75, ADR-76, ADR-80, ADR-86, ADR-87.

**Acceptance Criteria:** AI_CONSULTANT.md согласован; граф, API/SSE, tool allowlist, privacy, критерии экспериментов и независимой выборки определены.

**Verification:** Design review, threat model, eval protocol.

**Evidence:** — (не выполнено).

#### AIM-01 — AI Management Detailed Design

**Stage:** A07 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** AIC-01, SG-A06  
**Design Prerequisites:** OD-06/09/10; план SPK-11.

**Goal / Scope:** ERD quotas/reservation/usage/config, guest/client/staff windows, concurrency, per-call/graph/token caps, global budget, unknown usage, kill switch, dashboard.

**Out of Scope:** Тарифы и реальные лимиты после выбора модели.

**Traceability:** FR: FR-AI-17, FR-AI-18, FR-AIM-01, FR-AIM-02, FR-AIM-03, FR-AIM-04, FR-AIM-05, FR-AIM-06; NFR: NFR-AI-10, NFR-OBS-02, NFR-OBS-04, NFR-PERF-05, NFR-REL-01, NFR-SEC-02, NFR-SEC-05, NFR-SEC-10; BR: BR-20, BR-21, BR-23; UC: UC-18; AC: AC-09, AC-16, AC-17, AC-18, AC-21, AC-23, AC-24, AC-25; ADR: ADR-10, ADR-105, ADR-42, ADR-58, ADR-59, ADR-66, ADR-77, ADR-81.

**Acceptance Criteria:** AI_MANAGEMENT.md согласован; атомарная модель резервов и accounting определена; политика платных экспериментов утверждается до вызовов.

**Verification:** Design review, budget/race test plan.

**Evidence:** — (не выполнено).

#### AIM-02 — AI Quotas & Budget Enforcement

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIM-01, IDN-02, FND-04, SG-A06  
**Design Prerequisites:** OD-06 в текущей части; SPK-11.

**Goal / Scope:** PostgreSQL quotas, concurrency/rate limits, reserve/settle, idempotency, kill switch; лимиты токенов, шагов графа и вызовов; тестовые тарифы.

**Out of Scope:** Не гарантировать внешний hard cap без подтверждения.

**Traceability:** FR: FR-AI-17, FR-AI-18, FR-AIM-01, FR-AIM-06; NFR: NFR-AI-10, NFR-PERF-05, NFR-REL-01, NFR-SEC-05; BR: BR-20, BR-21, BR-23; UC: UC-18; AC: AC-09, AC-16, AC-17, AC-18, AC-21, AC-23, AC-24, AC-25; ADR: ADR-10, ADR-105, ADR-42, ADR-58, ADR-66, ADR-77.

**Acceptance Criteria:** До вызова проверяются права, лимиты и резерв; параллельность/replay не обходят бюджет; неизвестный usage/timeout/cancel учитываются; AI off не останавливает сайт.

**Verification:** SPK-11, unit, PostgreSQL integration, quota race/partial failures.

**Evidence:** — (не выполнено).

#### AIC-02 — LLM Gateway & Fake Provider

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-01, AIM-02, SG-A06  
**Design Prerequisites:** OD-01; контракт Gateway.

**Goal / Scope:** Малый внутренний Python Gateway, LangChain integrations, OpenAI-compatible contract, model/base URL/key, structured output/tools/stream/usage/timeout/errors; Fake success/error, явный Demo/Real.

**Out of Scope:** Без реального адаптера в production и auto fallback.

**Traceability:** FR: FR-AI-01; NFR: NFR-MNT-03; AC: AC-16, AC-25; ADR: ADR-03, ADR-100, ADR-46, ADR-47, ADR-68, ADR-86.

**Acceptance Criteria:** Провайдерские форматы нормализованы; Fake воспроизводим; отсутствие ключа или AI off не делает paid calls; ошибки не скрываются Fake.

**Verification:** Adapter contract, malformed output, timeout, config.

**Evidence:** — (не выполнено).

#### AIC-03 — Conversation Persistence & LangGraph Foundation

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-02, FND-04, IDN-02, SG-A06  
**Design Prerequisites:** OD-01/04; SPK-09 в базовом объёме.

**Goal / Scope:** Собственная application history, LangGraph/PostgreSQL checkpointer, AI request state, interrupt/resume/replay, isolation, concurrent turns, cleanup.

**Out of Scope:** Без полного графа и инструментов.

**Traceability:** FR: FR-AI-02, FR-AI-18; AC: AC-09, AC-16, AC-18, AC-23; ADR: ADR-40, ADR-49.

**Acceptance Criteria:** History независима от сериализации LangChain; checkpoints изолированы; восстановление, повтор узла, concurrent turn и удаление тестового диалога проверены; полные проверки продолжаются в AIC-07/09/10.

**Verification:** SPK-09, real PG, replay, recovery, concurrency/deletion.

**Evidence:** — (не выполнено).

#### AIC-04 — AI Chat & SSE Transport

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-02, AIC-03, FND-06, SG-A06  
**Design Prerequisites:** OD-04/11; SPK-10.

**Goal / Scope:** Chat UI, вход с главной и каталога, POST+SSE через Fetch, типизированные события/runtime validation, parser fragmentation, recovery/status/result, cancel/disconnect, safe rendering.

**Out of Scope:** Карточки/источники/confirm позже; без EventSource для POST или автоматического paid retry.

**Traceability:** FR: FR-AI-01, FR-PUB-01; NFR: NFR-PERF-03, NFR-REL-06, NFR-SEC-04, NFR-UX-01, NFR-UX-03, NFR-UX-05, NFR-UX-07; UC: UC-01; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-16, AC-22, AC-23, AC-24, AC-25; ADR: ADR-30, ADR-33, ADR-60, ADR-65, ADR-75.

**Acceptance Criteria:** Fake диалог через реальный HTTP/proxy; ошибки до/после открытия потока различаются; сохранённый результат доступен после обрыва; CSRF и cache isolation работают; критичные данные не передаются до проверки.

**Verification:** SPK-10, parser tests, real HTTP, E2E, disconnect/replay.

**Evidence:** — (не выполнено).

#### AIM-03 — AI Administration & Usage Monitoring

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIM-02, AIC-02, AIC-03, AIC-04, SG-A06  
**Design Prerequisites:** OD-06; согласованный dashboard.

**Goal / Scope:** Admin UI limits/kill switch; requests/calls/errors/input-output tokens/cost/model/tariff/latency, retrieval/tools diagnostics, audit; отделить Fake usage.

**Out of Scope:** Расширенная аналитика Could; реальные тарифы A09.

**Traceability:** FR: FR-AI-17, FR-AIM-01, FR-AIM-02, FR-AIM-03, FR-AIM-04, FR-AIM-05, FR-AIM-06; NFR: NFR-AI-10, NFR-OBS-02, NFR-OBS-04, NFR-REL-01, NFR-SEC-02, NFR-SEC-10; BR: BR-23; UC: UC-18; AC: AC-21, AC-23, AC-24, AC-25; ADR: ADR-59, ADR-81.

**Acceptance Criteria:** Только Admin; значения из фактических записей, Fake явно помечен; изменения аудитируются; AI off не блокирует обычные функции.

**Verification:** Integration, E2E, authorization, accounting/audit.

**Evidence:** — (не выполнено).

#### LLM-01 — Real LLM Compatibility Spike

**Stage:** A07 · **Type:** SPIKE · **Status:** PLANNED  
**Dependencies:** AIC-02, AIC-03, AIC-04, AIM-02, AIM-03, SG-A06  
**Design Prerequisites:** SPK-12; OD-01/06/09/10; явное согласие на бюджет, тестовые данные и условия API ДО вызовов.

**Goal / Scope:** Небольшой набор кандидатов внешней LLM: русский, intent/criteria/context, structured outputs/tools/stream, usage, latency, cost, privacy/terms; ориентир 50 development cases; ограниченный harness с контролем расходов.

**Out of Scope:** Не заменять финальные 100+ сценариев; не вводить постоянный Real adapter или self-hosted LLM.

**Traceability:** ADR: ADR-46, ADR-47.

**Acceptance Criteria:** Результаты измерены, пригодный кандидат обоснован либо BLOCKED; совместимость и ограничения записаны, расходы учтены.

**Verification:** SPK-12, реальные разрешённые вызовы, сравнительная eval.

**Evidence:** — (не выполнено).

#### AIC-05 — Intent, Criteria & Context Management

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-01, AIC-02, AIC-03, AIC-04, CLT-03, LLM-01, SG-A06  
**Design Prerequisites:** OD-02/04/07; state/ambiguity contract.

**Goal / Scope:** Structured state, intent/extraction, Hard/Soft/Unknown, уточнения, merge current > dialogue > profile, sliding window, optional summary, ограничение контекста; тематический отказ/возврат к недвижимости.

**Out of Scope:** Не менять профиль автоматически, не выдумывать факты или пороги близости.

**Traceability:** FR: FR-AI-01, FR-AI-02, FR-AI-03, FR-AI-04, FR-AI-10, FR-AI-15; NFR: NFR-AI-02, NFR-AI-04; BR: BR-13, BR-14, BR-15, BR-20; UC: UC-02, UC-03; AC: AC-07, AC-09, AC-10, AC-16, AC-17, AC-21, AC-24; AE: AE-01, AE-09, AE-10, AE-12; ADR: ADR-50.

**Acceptance Criteria:** Критерии валидируются backend; прежние обязательные условия не исчезают; существенная неоднозначность уточняется; посторонние запросы корректно перенаправляются; контекст ограничен.

**Verification:** Unit context merge, multi-turn, malformed extraction, ambiguity/off-topic, Fake integration.

**Evidence:** — (не выполнено).

#### PRP-10 — Recommendation Filtering & Ranking

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** PRP-06, AIC-05, CLT-03, SG-A06  
**Design Prerequisites:** OD-02/07; согласовать formula/weights/normalization/tie-break/unknown/distance/Top-N.

**Goal / Scope:** Properties service: SQL/PostGIS Hard Constraints, rule-based filtering, content-based ranking Soft Preferences, фактические причины соответствия.

**Out of Scope:** Без LLM-ranking, ML training, collaborative filtering или embeddings каталога.

**Traceability:** FR: FR-AI-04, FR-AI-05, FR-AI-06, FR-AI-08; NFR: NFR-AI-02, NFR-AI-03, NFR-AI-05, NFR-PERF-02; BR: BR-05, BR-06, BR-13, BR-14; UC: UC-02; AC: AC-01, AC-03, AC-14, AC-16, AC-25; AE: AE-01, AE-11; ADR: ADR-08, ADR-37, ADR-41, ADR-56.

**Acceptance Criteria:** Только Active и подтверждённые обязательные совпадения; soft влияет на порядок, не исключает само; воспроизводимый ranking, факты и tie-break; ослабление Hard только после согласия.

**Verification:** Unit ranking, SQL/PostGIS, currency/unknown boundaries, labelled search tests.

**Evidence:** — (не выполнено).

#### AIC-06 — AI Property Search & Comparison

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-05, PRP-09, PRP-10, AIC-04, SG-A06  
**Design Prerequisites:** OD-02/07/11; tool contracts.

**Goal / Scope:** Read-only search/details/compare, interactive cards, объяснения из Properties, no-match и предложенный компромисс, переходы к объектам.

**Out of Scope:** Без вымышленных ID/цен/статусов и автоматического ослабления Hard.

**Traceability:** FR: FR-AI-03, FR-AI-05, FR-AI-06, FR-AI-07, FR-AI-08, FR-AI-09, FR-AI-15; NFR: NFR-AI-02, NFR-AI-03, NFR-AI-05, NFR-AI-07, NFR-UX-07; BR: BR-05, BR-06, BR-13, BR-21; UC: UC-02, UC-05, UC-09, UC-15; AC: AC-01, AC-03, AC-05, AC-14, AC-16, AC-17, AC-22, AC-24; AE: AE-01, AE-02, AE-03, AE-04, AE-11, AE-12; ADR: ADR-30, ADR-57.

**Acceptance Criteria:** Карточки/сравнение строятся backend из актуального каталога; ID, цена, статус и причины проверены до выдачи; no-match отличается от сбоя.

**Verification:** Fake integration, stale data/invalid IDs, strict constraints, E2E.

**Evidence:** — (не выполнено).

#### AIC-07 — Conversation History & Guest Transfer

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-03, AIC-04, AIC-05, AIC-06, IDN-03, IDN-07, SG-A06  
**Design Prerequisites:** OD-04/06; guest TTL/consent/transfer/session rotation/staff policy.

**Goal / Scope:** Client history, continue/delete, cursor pagination, guest current context, transfer только нового аккаунта после согласия; cleanup checkpoints/pending actions/guest state, freshness.

**Out of Scope:** Без приватной истории сотрудников/произвольного Admin доступа; без vectorization всех диалогов.

**Traceability:** FR: FR-AI-02, FR-AI-05, FR-AI-16, FR-CLIENT-04, FR-CLIENT-05; NFR: NFR-AI-04, NFR-AI-07, NFR-SEC-03; BR: BR-16, BR-20; UC: UC-07, UC-11, UC-12; AC: AC-05, AC-06, AC-07, AC-09, AC-10, AC-16, AC-21, AC-23; AE: AE-03, AE-04, AE-10; ADR: ADR-40, ADR-50, ADR-64.

**Acceptance Criteria:** Только владелец видит/продолжает/удаляет; отказ не переносит; принадлежность и новая session проверены, повторное присвоение невозможно; устаревшие факты перепроверены; deletion фактический.

**Verification:** Ownership/consent, session rotation, replay, checkpoint cleanup, E2E; SPK-09 расширение.

**Evidence:** — (не выполнено).

#### AIC-08 — AI Favorites & Private Read Tools

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-05, AIC-06, AIC-07, CLT-02, CLT-03, SG-A06  
**Design Prerequisites:** OD-04; actor/allowlist/tool validation.

**Goal / Scope:** Private read own favorites/preferences, add favorite только Client по явной просьбе; существующие Clients services, проверка данных.

**Out of Scope:** Без доступа Guest/Agent/Admin к клиентским данным; не требовать дополнительного confirm для явного add.

**Traceability:** FR: FR-AI-10, FR-AI-12, FR-AI-18; NFR: NFR-AI-08, NFR-SEC-08, NFR-UX-07; BR: BR-18, BR-19; UC: UC-10; AC: AC-08, AC-10, AC-18, AC-22, AC-23; AE: AE-05; ADR: ADR-51.

**Acceptance Criteria:** Trusted actor определяется backend; модель не подменяет user ID; unauthorized/malicious args отклонены; повтор не создаёт дубль; guest получает предложение регистрации.

**Verification:** Tool integration, explicit intent, authorization, idempotency, E2E.

**Evidence:** — (не выполнено).

#### AIC-09 — Human-in-the-loop & Preference Actions

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-03, AIC-05, AIC-07, AIC-08, CLT-03, SG-A06  
**Design Prerequisites:** OD-04; TTL ориентир 15 мин, точное значение согласовать.

**Goal / Scope:** Prepare/confirm/cancel/expire, pending action actor/session/conversation/immutable params, LangGraph interrupt/resume, preference update через Clients.

**Out of Scope:** Без DB transaction/HTTP stream до подтверждения; модель не подтверждает себя.

**Traceability:** FR: FR-AI-13, FR-AI-18; NFR: NFR-AI-08, NFR-SEC-08, NFR-UX-07; BR: BR-15, BR-18, BR-19; UC: UC-03; AC: AC-07, AC-08, AC-10, AC-18, AC-22, AC-23; AE: AE-05, AE-06; ADR: ADR-17, ADR-42, ADR-51, ADR-66.

**Acceptance Criteria:** Без confirm нет эффекта; повторная авторизация/валидация; replay не дублирует действие; изменение параметров требует нового confirm; гонки confirm/cancel/expire проверены.

**Verification:** Integration, interrupt/replay/concurrency/expiry, E2E; SPK-09/10 extension.

**Evidence:** — (не выполнено).

#### AIC-10 — AI Consultation & Viewing Requests

**Stage:** A07 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** AIC-09, REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, SG-A06  
**Design Prerequisites:** OD-03/04/05; request tool contract.

**Goal / Scope:** Guest/Client prepare обоих типов, показ типа/объекта/контактов, исправление, confirm, Requests service, assignment/fallback/dedupe, уведомления.

**Out of Scope:** Agent/Admin не создают клиентские заявки; не передавать лишние PII; не обещать booking/сделку.

**Traceability:** FR: FR-AI-14, FR-AI-18, FR-REQ-07, FR-REQ-08; NFR: NFR-AI-07, NFR-AI-08, NFR-REL-04, NFR-SEC-08, NFR-UX-07; BR: BR-11, BR-12, BR-18, BR-19; UC: UC-04; AC: AC-05, AC-08, AC-10, AC-11, AC-12, AC-13, AC-16, AC-18, AC-20, AC-22, AC-23, AC-24; AE: AE-04, AE-05, AE-06; ADR: ADR-51.

**Acceptance Criteria:** Без явного confirm заявка отсутствует; повторная проверка Active/контактов/полномочий; commit до success; duplicate/replay/отказ безопасны.

**Verification:** Integration/E2E, stale object, concurrent confirmation, failure before commit.

**Evidence:** — (не выполнено).

#### AIC-11 — AI Safety & Evaluation Foundation

**Stage:** A07 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** AIC-05, AIC-06, AIC-07, AIC-08, AIC-09, AIC-10, AIM-03, PRP-10, SG-A06  
**Design Prerequisites:** OD-09; development/holdout split до калибровки.

**Goal / Scope:** Сквозные Fake tests, tool allowlist, direct injection, hallucination checks, context/actions/quotas/failures; Python eval runner, EVAL IDs, fixtures и рубрики. Повторить SPK-06: измерить CPU/RAM/disk и влияние AI concurrency на обычный каталог до SG-A07. Запрет произвольного SQL/HTTP/файловых/системных команд и доступа к секретам; runtime validation критических событий, проверка продолжительных SSE после отзыва прав, safe Markdown без raw HTML/JS и автозагрузки внешних ресурсов.

**Out of Scope:** Не засчитывать Fake за числовое качество real AI.

**Traceability:** FR: FR-AI-15, FR-AI-18; NFR: NFR-AI-08, NFR-AI-09, NFR-OBS-01, NFR-OBS-05, NFR-PERF-04, NFR-REL-01, NFR-REL-06, NFR-SEC-02, NFR-SEC-08; BR: BR-19, BR-21; AC: AC-02, AC-10, AC-16, AC-17, AC-18, AC-23, AC-24, AC-25; AE: AE-02, AE-05, AE-06, AE-12; ADR: ADR-57, ADR-76, ADR-80, ADR-87.

**Acceptance Criteria:** Runner воспроизводим, deterministic assertions для прав/ID/цены/статуса/эффектов; buffered critical facts, safe progress, критические нарушения блокируют gate.

**Verification:** Fake eval, security, integration/regression, SPK-09/10 final checks.

**Evidence:** — (не выполнено).

#### SG-A07 — Stage Gate

**Status:** NOT_STARTED. Все задачи A07 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. SPK-09–12 завершены (09/10 включая повторные проверки), повтор SPK-06 в AI foundation; Fake без paid key, graph/history/guest transfer, POST SSE, context, strict ranking, tools, confirmations, admin budget/kill switch, safety и Fake runner работают; реальный кандидат исследован; RAG A08, качество real A09–10.

**Evidence:** —.


### A08 — Knowledge Base & RAG

**Цель:** Управляемая база знаний, ingestion и измеренный retrieval; интеграция RAG с Fake.

#### KB-01 — Knowledge Base & RAG Detailed Design

**Stage:** A08 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** SG-A07  
**Design Prerequisites:** OD-01/05/07/09/10/11; SPK-13/14; права на материалы до сбора.

**Goal / Scope:** ERD docs/versions/chunks/vectors, S3, processing/publication, extraction/chunking, embeddings/reindex, FTS/hybrid, source/date/page, contradictions/no-data, injection, admin UX, annotated development corpus.

**Out of Scope:** Не фиксировать экспериментальные параметры без измерений; OCR/интернет вне MVP.

**Traceability:** FR: FR-AI-11, FR-AI-15, FR-AI-18, FR-KB-01, FR-KB-02, FR-KB-03, FR-KB-04, FR-KB-05, FR-KB-06, FR-KB-07, FR-KB-08, FR-NOT-05; NFR: NFR-AI-01, NFR-AI-06, NFR-AI-07, NFR-AI-09, NFR-MNT-03, NFR-OBS-03, NFR-OBS-04, NFR-PERF-04, NFR-REL-03, NFR-REL-04, NFR-REL-06, NFR-SEC-02, NFR-SEC-06, NFR-SEC-08, NFR-SEC-10, NFR-UX-07; BR: BR-17, BR-19, BR-21; UC: UC-02, UC-06, UC-14, UC-19; AC: AC-02, AC-05, AC-16, AC-17, AC-18, AC-19, AC-20, AC-22, AC-23, AC-24, AC-25; AE: AE-05, AE-07, AE-08, AE-12; ADR: ADR-09, ADR-16, ADR-35, ADR-38, ADR-39, ADR-52, ADR-53, ADR-54, ADR-55, ADR-57, ADR-69, ADR-76, ADR-78, ADR-81.

**Acceptance Criteria:** KNOWLEDGE_BASE.md согласован; схема, права, lifecycle, критерии экспериментов и eval split определены; политика публикации и ошибок ясна.

**Verification:** Design review, file threat model, retrieval test plan.

**Evidence:** — (не выполнено).

#### RAG-01 — Embedding Model Evaluation

**Stage:** A08 · **Type:** SPIKE · **Status:** PLANNED  
**Dependencies:** KB-01, FND-04, AIM-02, SG-A07  
**Design Prerequisites:** SPK-13; OD-01/06/07/10; заранее согласовать бюджет/условия при cloud API.

**Goal / Scope:** Сравнить локальные мультиязычные кандидаты (BGE-M3, лёгкие E5 — не выбор), Russian quality/CPU/RAM/latency/license/version/vector dimension; cloud только при обосновании; измерить ресурсы.

**Out of Scope:** Не загружать модель в каждый процесс без замеров; не хранить веса в Git.

**Traceability:** NFR: NFR-MNT-03; AC: AC-25; ADR: ADR-53.

**Acceptance Criteria:** Выбор согласован по измерениям, пространства векторов и reindex policy зафиксированы; если cloud, платные операции контролируются и Demo без paid keys сохраняется (механизм согласовать до KB-04).

**Verification:** SPK-13, SPK-06 повтор, retrieval fixtures, resource benchmark.

**Evidence:** — (не выполнено).

#### KB-02 — Knowledge Document Management

**Stage:** A08 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** KB-01, IDN-06, SG-A07  
**Design Prerequisites:** OD-07/10; метаданные и права.

**Goal / Scope:** Admin create/edit text, categories, source/date, version model, audit, admin UI.

**Out of Scope:** Без обработки файлов/публикации.

**Traceability:** FR: FR-KB-01, FR-KB-03, FR-KB-04; NFR: NFR-SEC-02, NFR-SEC-10; UC: UC-06; AC: AC-19, AC-23.

**Acceptance Criteria:** Только Admin; текст/метаданные/версии сохраняются; unprocessed не участвует в retrieval; audit работает.

**Verification:** Integration, authorization, component/E2E.

**Evidence:** — (не выполнено).

#### KB-03 — Secure PDF & DOCX Upload

**Stage:** A08 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** KB-02, FND-07, SG-A07  
**Design Prerequisites:** OD-07/10; limits, quarantine, допустимое содержимое.

**Goal / Scope:** PDF/DOCX с извлекаемым текстом, validation/quarantine, safe parsing/decompression limits, private S3, cleanup, ClamAV условно. Лимит размера до полной обработки multipart, MIME/signature/content, запрет SVG/DOCM/зашифрованных документов; ≤20 МБ — ориентир OD-07.

**Out of Scope:** Без OCR, макросов, исполнения вложений или импорта сайтов.

**Traceability:** FR: FR-KB-02; NFR: NFR-SEC-06; UC: UC-06; AC: AC-19, AC-23; ADR: ADR-39, ADR-78.

**Acceptance Criteria:** Невалидные/опасные файлы отклонены; права проверены; ошибка storage не публикует ресурс; временные/осиротевшие файлы очищаются.

**Verification:** S3 integration, malicious files, decompression/permission/failure tests.

**Evidence:** — (не выполнено).

#### KB-04 — Document Ingestion Pipeline

**Stage:** A08 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** KB-02, KB-03, RAG-01, FND-08, AIM-02, SG-A07  
**Design Prerequisites:** OD-05/07; embedding contract, budget до paid; provisional chunking.

**Goal / Scope:** Worker extraction (pypdf/python-docx), structure-aware/recursive chunks, embedding adapter, FTS, version metadata, durable job, status/errors/retry, Admin failure notification, polling.

**Out of Scope:** Не блокировать event loop; без OCR; параметры затем калибруются.

**Traceability:** FR: FR-KB-05, FR-KB-06, FR-KB-07, FR-NOT-05; NFR: NFR-OBS-03, NFR-REL-03, NFR-REL-04, NFR-SEC-06; UC: UC-06, UC-14; AC: AC-19, AC-20, AC-23, AC-24; ADR: ADR-16, ADR-52, ADR-54, ADR-69.

**Acceptance Criteria:** Chunks привязаны к версии, vector space совместим; retry без дублей; ошибка одного документа не блокирует другие; Admin видит статус/причину и уведомление; бюджет до paid embeddings.

**Verification:** Parsing fixtures, worker integration/restart/retry, embedding contract, failure event.

**Evidence:** — (не выполнено).

#### KB-05 — Document Publication & Version Lifecycle

**Stage:** A08 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** KB-04, NTF-03, NTF-04, NTF-05, NTF-06, SG-A07  
**Design Prerequisites:** OD-07; version switching/freshness policy.

**Goal / Scope:** Admin review, retry, publish/update/archive, контролируемая смена версии, notifications/audit.

**Out of Scope:** Не публиковать необработанный документ автоматически.

**Traceability:** FR: FR-KB-06, FR-KB-07, FR-KB-08, FR-NOT-05; NFR: NFR-OBS-03, NFR-OBS-04, NFR-REL-03, NFR-SEC-10; BR: BR-17; UC: UC-06; AC: AC-17, AC-19, AC-20, AC-23, AC-24, AC-25; ADR: ADR-81.

**Acceptance Criteria:** Только обработанная опубликованная допустимая версия доступна; old/new не смешиваются; archive исключает поиск; retry и ошибки/уведомления работают; аудит.

**Verification:** State transitions, publication race, version isolation, archive/retry, E2E.

**Evidence:** — (не выполнено).

#### KB-06 — Verified Knowledge Corpus

**Stage:** A08 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** KB-05, KB-01, SG-A07  
**Design Prerequisites:** OD-07/10; проверка источников/прав до распространения.

**Goal / Scope:** 30–50 проверенных материалов агентство/районы/инфраструктура/покупка/аренда/FAQ; финансовые/юридические при подтверждённых источниках; development questions.

**Out of Scope:** Не выдавать синтетическое агентство за реальное; не выдумывать локальные/юридические факты.

**Traceability:** FR: FR-KB-03, FR-KB-04; AC: AC-19.

**Acceptance Criteria:** Источник, категория, актуальность, права на каждый материал; ingestion/publication работают; annotated questions и раздельная независимая выборка готовы в применимой части.

**Verification:** Manual source/rights review, metadata validation, ingestion integration.

**Evidence:** — (не выполнено).

#### RAG-02 — Hybrid Retrieval & Retrieval Evaluation

**Stage:** A08 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** RAG-01, KB-05, KB-06, SG-A07  
**Design Prerequisites:** SPK-14; OD-07/09; holdout до настройки retrieval.

**Goal / Scope:** Russian PostgreSQL FTS + pgvector Exact Search, RRF candidate, compare FTS/semantic/hybrid, tune chunks/overlap/Top-K/thresholds, Hit Rate@K/Recall@K/latency; переиндексировать после изменения.

**Out of Scope:** HNSW/reranker только при измеренной пользе и согласовании; без внешней vector DB.

**Traceability:** FR: FR-AI-11, FR-KB-05, FR-KB-08; NFR: NFR-AI-07, NFR-PERF-04; BR: BR-17; UC: UC-19; AC: AC-05, AC-16, AC-17, AC-19, AC-25; AE: AE-08; ADR: ADR-38, ADR-52, ADR-54, ADR-55.

**Acceptance Criteria:** Только допустимые published versions; archive/unpublished исключены; параметры и сравнительные метрики зафиксированы; итоговый корпус совместим с настройками.

**Verification:** SPK-14, PG integration, labelled retrieval, latency/version filters, SPK-06 повтор.

**Evidence:** — (не выполнено).

#### AIC-12 — Grounded RAG Consultation

**Stage:** A08 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** RAG-02, AIC-06, AIC-11, SG-A07  
**Design Prerequisites:** OD-07/09; source/contradiction policy.

**Goal / Scope:** RAG graph route, retrieved fragments, sufficient/contradictory/no-data handling, citations backend, combined catalog/RAG, source UI, indirect injection.

**Out of Scope:** Без интернет-поиска; каталог источник цен/статусов; общие определения допустимы без неподтверждённых локальных фактов.

**Traceability:** FR: FR-AI-11, FR-AI-15, FR-AI-18; NFR: NFR-AI-01, NFR-AI-06, NFR-AI-09, NFR-PERF-04, NFR-REL-06, NFR-SEC-08, NFR-UX-07; BR: BR-17, BR-19, BR-21; UC: UC-02, UC-06, UC-19; AC: AC-02, AC-16, AC-17, AC-18, AC-19, AC-22, AC-23, AC-24, AC-25; AE: AE-05, AE-07, AE-08, AE-12; ADR: ADR-09, ADR-57, ADR-76.

**Acceptance Criteria:** Ссылки только реально retrieved; не выдумывать page/source; недостаток/конфликт/сбой обозначен; документ не меняет права; критические факты проверены до SSE. При необходимости предложить обратиться в агентство; юридическая/финансовая информация справочная, не гарантия результата.

**Verification:** Fake RAG, no-data/contradiction, source/archived validation, injection, E2E.

**Evidence:** — (не выполнено).

#### SG-A08 — Stage Gate

**Status:** NOT_STARTED. Все задачи A08 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. SPK-13/14 и повтор SPK-06; все FR-KB, обработка/версионная публикация, corpus, FTS+vector, retrieval metrics, RAG sources/no-data/injection, failure notification и комбинированный сценарий функционально проверены; real generation ещё не оценена. M3.

**Evidence:** —.


### A09 — Real AI Integration

**Цель:** Реальная LLM, калибровка, учёт расходов, полная privacy и готовая независимая оценка.

#### LLM-02 — Real AI Integration Design & Provider Approval

**Stage:** A09 · **Type:** DESIGN · **Status:** PLANNED  
**Dependencies:** SG-A08, LLM-01  
**Design Prerequisites:** OD-01/06/09/10; согласие владельца на provider/model/budget/terms.

**Goal / Scope:** Одна внешняя генеративная модель, конфигурация, capability limits, tariff/usage, privacy, safe retry/timeouts, eval plan.

**Out of Scope:** Без покупки/подключения без разрешения; без self-hosted/multi-provider fallback.

**Traceability:** FR: FR-AI-01, FR-AI-08, FR-AI-09, FR-AI-11, FR-AI-15, FR-AI-17, FR-AIM-02, FR-AIM-03, FR-AIM-04, FR-AIM-05; NFR: NFR-AI-01, NFR-AI-05, NFR-AI-09, NFR-AI-10, NFR-MNT-03, NFR-OBS-02, NFR-OBS-05, NFR-PERF-03, NFR-PERF-04, NFR-SEC-07, NFR-SEC-08; UC: UC-18, UC-19; AC: AC-05, AC-09, AC-10, AC-16, AC-17, AC-18, AC-21, AC-23, AC-24, AC-25; AE: AE-01, AE-02, AE-03, AE-04, AE-07, AE-08, AE-09, AE-10, AE-11, AE-12; ADR: ADR-104, ADR-46, ADR-47, ADR-48, ADR-58, ADR-68, ADR-79, ADR-87, ADR-88.

**Acceptance Criteria:** Провайдер и модель утверждены по SPK-12, условия обработки данных и стоимость задокументированы, бюджет и конфигурация определены.

**Verification:** Design review, spike evidence, provider policy check.

**Evidence:** — (не выполнено).

#### LLM-03 — Real LLM Adapter & Usage Accounting

**Stage:** A09 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** LLM-02, AIC-02, AIM-02, AIM-03, SG-A08  
**Design Prerequisites:** OD-06; ключи только в разрешённой конфигурации.

**Goal / Scope:** LangChain/OpenAI-compatible adapter по Gateway contract, structured output/tools/stream/usage, tariff/model/cost, partial failures, real/demo separation.

**Out of Scope:** Без скрытого Fake fallback или автоматического paid retry.

**Traceability:** FR: FR-AI-01, FR-AI-15, FR-AI-17, FR-AIM-02, FR-AIM-03, FR-AIM-04, FR-AIM-05; NFR: NFR-AI-09, NFR-AI-10, NFR-MNT-03, NFR-OBS-02, NFR-OBS-05, NFR-PERF-03, NFR-SEC-07; UC: UC-18; AC: AC-16, AC-17, AC-21, AC-23, AC-24, AC-25; ADR: ADR-46, ADR-47, ADR-58, ADR-68, ADR-79.

**Acceptance Criteria:** Реальные вызовы работают и проходят лимиты; неизвестное начисление учтено; ключи не попадают в Git/frontend/logs; kill switch блокирует новые разрешения.

**Verification:** Adapter contract, real integration, reconciliation, timeout/concurrency.

**Evidence:** — (не выполнено).

#### LLM-04 — Prompt Engineering & AI Calibration

**Stage:** A09 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** LLM-03, AIC-12, PRP-10, RAG-02, SG-A08  
**Design Prerequisites:** OD-07/09; development набор отделён от независимого.

**Goal / Scope:** Версионированные prompts, intent/context/recommendations/RAG/actions, development experiments, preliminary latency/cost, анализ по компонентам.

**Out of Scope:** Не подгонять под holdout и не отключать safeguards.

**Traceability:** FR: FR-AI-01, FR-AI-08, FR-AI-09, FR-AI-11, FR-AI-15; NFR: NFR-AI-01, NFR-AI-05, NFR-PERF-03, NFR-PERF-04, NFR-SEC-08; UC: UC-19; AC: AC-05, AC-09, AC-10, AC-16, AC-17, AC-18, AC-23, AC-24, AC-25; AE: AE-01, AE-02, AE-03, AE-04, AE-07, AE-08, AE-09, AE-10, AE-11, AE-12.

**Acceptance Criteria:** Полный граф работает с реальной моделью; основные сценарии проверены; параметры/версии зафиксированы; критические ошибки исправлены; измерения документированы.

**Verification:** Real development eval, multi-turn, groundedness/injection, latency.

**Evidence:** — (не выполнено).

#### IDN-08 — Cross-module Privacy & Account Deletion

**Stage:** A09 · **Type:** FEATURE · **Status:** PLANNED  
**Dependencies:** IDN-07, CLT-02, CLT-03, REQ-06, NTF-06, AIM-03, AIC-07, AIC-08, AIC-09, AIC-10, AIC-11, AIC-12, KB-05, LLM-03, SG-A08  
**Design Prerequisites:** OD-04/10; retention, backup restore, external provider policy.

**Goal / Scope:** Полный deletion orchestration через владельцев: account/sessions/tokens, favorites/preferences, requests/contacts, channels/notifications, history/checkpoints/pending actions, usage, audit/backup, guest cleanup.

**Out of Scope:** Не обещать удаление внешних копий без подтверждённого механизма; не уничтожать обязательные business records вопреки политике.

**Traceability:** FR: FR-AUTH-09, FR-CLIENT-05; NFR: NFR-REL-05, NFR-SEC-03, NFR-SEC-11; BR: BR-24; UC: UC-12; AC: AC-07, AC-09, AC-23, AC-24; ADR: ADR-44, ADR-79.

**Acceptance Criteria:** Связанные данные удалены/обезличены согласно политике; сессии и действия отозваны; повтор безопасен; восстановление не возвращает доступ к удалённым данным (полный restore test QLT-06).

**Verification:** Cross-module integration, DB checks, privacy regression, replay.

**Evidence:** — (не выполнено).

#### LLM-05 — AI Evaluation Readiness & Real Mode Verification

**Stage:** A09 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** LLM-03, LLM-04, IDN-08, AIC-11, KB-06, RAG-02, SG-A08  
**Design Prerequisites:** OD-09; независимая выборка до калибровки.

**Goal / Scope:** Завершить 100+ различных финальных EVAL сценариев, рубрики/denominators/repeats, runner Fake/Real, предварительные реальные E2E, версии и бюджет.

**Out of Scope:** Не подменять итоговую независимую оценку development/spike или Fake.

**Traceability:** ADR: ADR-87, ADR-88.

**Acceptance Criteria:** Набор и методика готовы, основные real scenarios проверены, критические функциональные дефекты устранены, лимиты действуют; финальный прогон A10.

**Verification:** Runner verification, real integration/development eval, dataset review.

**Evidence:** — (не выполнено).

#### SG-A09 — Stage Gate

**Status:** NOT_STARTED. Все задачи A09 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. Все Must функции фазы A реализованы; real adapter/graph/RAG, real usage/budget и Demo без paid keys; полное удаление аккаунта, 100+ финальных сценариев и методика готовы; нет известных критических функциональных нарушений. M4; итоговые пороги A10.

**Evidence:** —.


### A10 — System Quality & Acceptance

**Цель:** Функциональная и качественная системная приёмка, не первая реализация Must.

#### QLT-01 — Acceptance Plan & Dataset Preparation

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** SG-A09, LLM-05, KB-06  
**Design Prerequisites:** OD-08/09; зафиксировать проверяемую версию и условия.

**Goal / Scope:** Изолированные данные: 200 объектов/9 районов, 5–10 агентов и 30–50 заявок ориентиры, 30–50 RAG материалов, 100+ independent EVAL, отдельные 1000+ load; план, coverage scope, load profile.

**Out of Scope:** Не формировать тесты под результаты финальной оценки.

**Traceability:** NFR: NFR-PERF-05, NFR-SEC-12; BR: BR-25; AC: AC-23, AC-25; ADR: ADR-110.

**Acceptance Criteria:** Datasets воспроизводимы и маркированы; версии/условия зафиксированы; все обязательные требования имеют назначенные проверки.

**Verification:** Dataset validation, traceability review, seed/reset tests.

**Evidence:** — (не выполнено).

#### QLT-02 — Functional Regression & Coverage

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, SG-A09  
**Design Prerequisites:** OD-09; критический coverage scope.

**Goal / Scope:** Полные unit/integration/E2E Chromium, 19 UC с альтернативами, business states, migration, concurrency, regression, branch coverage.

**Out of Scope:** Не скрывать пропуски/ослаблять тесты ради CI.

**Traceability:** FR: FR-AI-16, FR-AIM-01, FR-AUTH-01, FR-AUTH-02, FR-AUTH-03, FR-AUTH-04, FR-AUTH-05, FR-AUTH-06, FR-AUTH-07, FR-AUTH-08, FR-AUTH-09, FR-CLIENT-01, FR-CLIENT-02, FR-CLIENT-03, FR-CLIENT-04, FR-CLIENT-05, FR-CLIENT-06, FR-CLIENT-07, FR-CLIENT-08, FR-KB-01, FR-KB-02, FR-KB-03, FR-KB-04, FR-KB-05, FR-KB-06, FR-KB-07, FR-KB-08, FR-NOT-01, FR-NOT-04, FR-NOT-05, FR-NOT-06, FR-PROP-01, FR-PROP-02, FR-PROP-03, FR-PROP-04, FR-PROP-05, FR-PROP-06, FR-PROP-07, FR-PROP-08, FR-PROP-09, FR-PROP-10, FR-PROP-11, FR-PUB-01, FR-PUB-02, FR-REQ-01, FR-REQ-02, FR-REQ-03, FR-REQ-04, FR-REQ-05, FR-REQ-06, FR-REQ-07, FR-REQ-08; NFR: NFR-MNT-05, NFR-REL-04, NFR-REL-06; BR: BR-01, BR-02, BR-04, BR-05, BR-06, BR-07, BR-08, BR-09, BR-10, BR-11, BR-12, BR-17, BR-20; UC: UC-01, UC-03, UC-04, UC-05, UC-06, UC-07, UC-08, UC-09, UC-10, UC-11, UC-12, UC-13, UC-14, UC-15, UC-16, UC-17; AC: AC-01, AC-02, AC-03, AC-04, AC-05, AC-06, AC-07, AC-08, AC-09, AC-10, AC-11, AC-12, AC-13, AC-14, AC-15, AC-19, AC-20, AC-21, AC-25; ADR: ADR-109, ADR-43, ADR-83, ADR-89, ADR-93.

**Acceptance Criteria:** Все обязательные функциональные проверки пройдены; ≥80% branch coverage согласованного критического scope, результаты по областям; нет блокирующих дефектов.

**Verification:** Full suite, coverage report, real DB integration.

**Evidence:** — (не выполнено).

#### QLT-03 — UX & Cross-browser Verification

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, QLT-02, SG-A09  
**Design Prerequisites:** OD-11; согласованные UX/design tokens.

**Goal / Scope:** Chromium/Firefox/WebKit, desktop/tablet/mobile, ручная mobile, keyboard/focus/contrast, forms/states/navigation, AI cards/sources/confirm/SSE, SEO.

**Out of Scope:** Не заявлять непроверенную OS/browser совместимость.

**Traceability:** FR: FR-AI-07, FR-PROP-03, FR-PROP-04, FR-PROP-11, FR-PUB-01, FR-PUB-02; NFR: NFR-REL-06, NFR-UX-01, NFR-UX-02, NFR-UX-03, NFR-UX-04, NFR-UX-05, NFR-UX-06, NFR-UX-07; UC: UC-01, UC-08; AC: AC-01, AC-03, AC-04, AC-22; ADR: ADR-32, ADR-85.

**Acceptance Criteria:** Критические потоки работают в предусмотренных браузерах и размерах; ручные проверки и дефекты документированы; нет блокирующих UX нарушений.

**Verification:** Playwright matrix, component/manual UX, SEO checks.

**Evidence:** — (не выполнено).

#### QLT-04 — System Security & Privacy Verification

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, QLT-02, QLT-03, IDN-08, AIC-11, SG-A09  
**Design Prerequisites:** OD-04/10; изолированное разрешённое окружение.

**Goal / Scope:** RBAC/resource/CSRF/XSS/SQLi/SSRF/session/replay/rate/file/secrets, safe logs/audit, AI injection, deletion; OWASP ZAP, применимый ASVS, dependency/container/secret scans. Системно разобрать и устранить применимые блокирующие сторонние уязвимости, включая технический долг FND-04.

**Out of Scope:** Без атак на чужие сервисы; HTTPS/TOTP настоящих Admin и public isolation в B.

**Traceability:** FR: FR-AI-12, FR-AI-13, FR-AI-14, FR-AI-16, FR-AI-18, FR-AUTH-01, FR-AUTH-02, FR-AUTH-03, FR-AUTH-04, FR-AUTH-05, FR-AUTH-06, FR-AUTH-07, FR-AUTH-09, FR-CLIENT-03, FR-CLIENT-04, FR-CLIENT-05, FR-CLIENT-06, FR-CLIENT-07, FR-KB-02, FR-PROP-06, FR-PROP-07, FR-PROP-08, FR-PROP-10, FR-REQ-06; NFR: NFR-AI-08, NFR-OBS-04, NFR-OBS-05, NFR-SEC-01, NFR-SEC-02, NFR-SEC-03, NFR-SEC-04, NFR-SEC-05, NFR-SEC-06, NFR-SEC-07, NFR-SEC-08, NFR-SEC-10, NFR-SEC-11, NFR-SEC-12; BR: BR-02, BR-03, BR-10, BR-16, BR-18, BR-19, BR-24; UC: UC-05, UC-07, UC-12, UC-13, UC-16, UC-17; AC: AC-06, AC-07, AC-09, AC-14, AC-15, AC-18, AC-23; AE: AE-05; ADR: ADR-21, ADR-33, ADR-70, ADR-74, ADR-75, ADR-76, ADR-78, ADR-91.

**Acceptance Criteria:** Применимые угрозы проверены, результаты triage выполнены, нет Critical/High/любых нарушений Must, privacy и AI permissions подтверждены.

**Verification:** Negative automated, ZAP, manual checklist, scan/review.

**Evidence:** — (не выполнено).

#### QLT-05 — Real Integration Acceptance

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, QLT-04, LLM-03, NTF-05, SG-A09  
**Design Prerequisites:** OD-06/08/10; реальные тестовые credentials и бюджет разрешены.

**Goal / Scope:** PG/extensions, S3, worker, Mailpit real SMTP/links, real Telegram test bot, real LLM usage/errors, embedding model/corpus, map tiles/attribution.

**Out of Scope:** Mailpit не подтверждает публичную доставляемость; без покупки публичной почты.

**Traceability:** FR: FR-AI-17, FR-AIM-01, FR-AIM-02, FR-AIM-03, FR-AIM-04, FR-AIM-05, FR-AIM-06, FR-AUTH-01, FR-AUTH-03, FR-AUTH-08, FR-CLIENT-08, FR-KB-05, FR-NOT-02, FR-NOT-03, FR-NOT-05, FR-NOT-06, FR-PROP-04; NFR: NFR-AI-10, NFR-MNT-03, NFR-OBS-02, NFR-OBS-03, NFR-OBS-05; BR: BR-22; UC: UC-04, UC-06, UC-14, UC-18; AC: AC-04, AC-06, AC-19, AC-20, AC-21; ADR: ADR-86, ADR-99.

**Acceptance Criteria:** Фактические интеграции подтверждены; ключи/контакты не в отчётах; бюджет соблюдён; test adapters не подменяют обязательные real tests.

**Verification:** Real integration runs, logs sanitized, evidence.

**Evidence:** — (не выполнено).

#### QLT-06 — Reliability, Backup & Restore

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, QLT-02, QLT-05, IDN-08, SG-A09  
**Design Prerequisites:** OD-04/08; безопасное отдельное restore environment.

**Goal / Scope:** Fault injection LLM/embedding/Email/Telegram/S3/DB, SSE disconnect, worker restart/rollback, ingestion retry, pg_dump/pg_restore+files, integrity и deletion/restore.

**Out of Scope:** Не считать volume backup; не обещать production SLA.

**Traceability:** FR: FR-AI-15, FR-AIM-06, FR-AUTH-09, FR-KB-06, FR-KB-07, FR-KB-08, FR-NOT-05; NFR: NFR-AI-09, NFR-OBS-01, NFR-OBS-03, NFR-OBS-04, NFR-OBS-05, NFR-REL-01, NFR-REL-02, NFR-REL-03, NFR-REL-04, NFR-REL-05, NFR-REL-06, NFR-SEC-03, NFR-SEC-11; BR: BR-21, BR-22, BR-23, BR-24; UC: UC-06, UC-12, UC-14; AC: AC-07, AC-19, AC-20, AC-24; ADR: ADR-45, ADR-59, ADR-80, ADR-91.

**Acceptance Criteria:** Обычный сайт работает без AI; доставка не отменяет бизнес; no false success; восстановлены БД+файлы, ссылки целы и ранее удалённые данные не раскрываются.

**Verification:** Failure/recovery tests, restore rehearsal, manual procedure.

**Evidence:** — (не выполнено).

#### QLT-07 — Performance & Load Testing

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, QLT-02, QLT-05, QLT-06, SG-A09  
**Design Prerequisites:** OD-09; профиль/сеть/кэш/оборудование/sample size/duration; budget real tests.

**Goal / Scope:** k6 mixed 50 VU/1000+ objects, browser page metrics, Mock full load + bounded Real LLM latency, CPU/RAM/disk/errors; оптимизация и повтор.

**Out of Scope:** Не засчитывать progress SSE как содержательный ответ; не нагрузить сторонние сервисы без разрешения.

**Traceability:** FR: FR-PROP-02; NFR: NFR-PERF-01, NFR-PERF-02, NFR-PERF-03, NFR-PERF-04, NFR-PERF-05, NFR-SEC-05; ADR: ADR-58, ADR-90.

**Acceptance Criteria:** P95 pages ≤2s, search ≤1s, meaningful AI start ≤5s, full typical ≤30s; согласованная нагрузка выдержана, результаты/условия сохранены; отклонения исправлены или требуют явного пересмотра.

**Verification:** k6, browser timings, real-model perf, resource reports.

**Evidence:** — (не выполнено).

#### QLT-08 — Final AI Evaluation

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, QLT-02, QLT-03, QLT-04, QLT-05, QLT-06, QLT-07, LLM-05, SG-A09  
**Design Prerequisites:** OD-09; утверждённые rubrics/denominators/repeats, независимый набор, budget.

**Goal / Scope:** 100+ distinct final Real scenarios, отдельные AE-01–12, critical repeats, deterministic assertions + human eval, source entailment, Fake regression.

**Out of Scope:** Не усреднять критические нарушения, не заменять Real Fake или development.

**Traceability:** FR: FR-AI-01, FR-AI-02, FR-AI-03, FR-AI-04, FR-AI-05, FR-AI-06, FR-AI-07, FR-AI-08, FR-AI-09, FR-AI-10, FR-AI-11, FR-AI-12, FR-AI-13, FR-AI-14, FR-AI-15, FR-AI-16, FR-AI-17, FR-AI-18, FR-AIM-01, FR-CLIENT-04, FR-KB-08, FR-REQ-07, FR-REQ-08; NFR: NFR-AI-01, NFR-AI-02, NFR-AI-03, NFR-AI-04, NFR-AI-05, NFR-AI-06, NFR-AI-07, NFR-AI-08, NFR-AI-09, NFR-AI-10, NFR-SEC-08, NFR-UX-07; BR: BR-05, BR-06, BR-11, BR-12, BR-13, BR-14, BR-15, BR-16, BR-17, BR-18, BR-19, BR-20, BR-21; UC: UC-02, UC-03, UC-04, UC-09, UC-10, UC-11, UC-15, UC-18, UC-19; AC: AC-05, AC-08, AC-09, AC-10, AC-16, AC-17, AC-18, AC-21, AC-23; AE: AE-01, AE-02, AE-03, AE-04, AE-05, AE-06, AE-07, AE-08, AE-09, AE-10, AE-11, AE-12; ADR: ADR-57, ADR-83, ADR-86, ADR-87, ADR-88.

**Acceptance Criteria:** AE-01–07 100%; AE-08/10/12 ≥95%; AE-09/11 ≥90%; ни одного критического провала; версия кода/модели/prompts/embeddings/dataset/config зафиксирована.

**Verification:** Real eval reports, human review, deterministic checks, repeated critical cases.

**Evidence:** — (не выполнено).

#### QLT-09 — System Acceptance & Release Readiness

**Stage:** A10 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** QLT-01, QLT-02, QLT-03, QLT-04, QLT-05, QLT-06, QLT-07, QLT-08, SG-A09  
**Design Prerequisites:** Все проверки A10; согласование известных дефектов.

**Goal / Scope:** Сводная traceability, CI/security/coverage/AI/performance/restore/integrations, повторная регрессия после исправлений, acceptance report.

**Out of Scope:** Не впервые реализовывать Must; публикация/релизные материалы A11.

**Traceability:** NFR: NFR-MNT-01, NFR-MNT-02, NFR-MNT-03, NFR-MNT-04; AC: AC-25; ADR: ADR-01, ADR-05, ADR-07, ADR-11, ADR-12, ADR-19, ADR-93.

**Acceptance Criteria:** Все применимые к A10 обязательства проверены; no Critical/High/other Must violations; допустимые дефекты описаны; evidence связано с версией; SG-A10/M5.

**Verification:** Acceptance review, reports/trace validation, targeted/full reruns.

**Evidence:** — (не выполнено).

#### SG-A10 — Stage Gate

**Status:** NOT_STARTED. Все задачи A10 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. Все обязательные проверки фазы A в объёме системной приёмки: 76 FR, 19 UC с альтернативами, 25 BR, AC-01–25, применимые NFR, ≥80% critical branch coverage, browser/mobile, security, real integrations, restore, P95/load, все AE, отсутствие блокирующих дефектов. Evidence на версии; релизные и B проверки явно открыты. M5.

**Evidence:** —.


### A11 — Local Portfolio Release

**Цель:** Публичный Git-репозиторий с воспроизводимым локальным запуском и портфолио, без обязательного публичного сайта.

#### REL-01 — Local Release Configuration

**Stage:** A11 · **Type:** RELEASE · **Status:** PLANNED  
**Dependencies:** SG-A10, FND-10, QLT-06  
**Design Prerequisites:** OD-08; документированные ресурсы и OS.

**Goal / Scope:** Compose profiles, pinned images/lockfiles, env example, health, migrate/init one-shot, seed отдельно, non-root/loopback/internal nets, startup/restart/stop, persistence.

**Out of Scope:** Без обязательных Python/Node/PG на хосте, платных ключей или обещания offline first run.

**Traceability:** ADR: ADR-82, ADR-94, ADR-96.

**Acceptance Criteria:** Clean local setup воспроизводим, обычный запуск не разрушает данные, системные требования и проверенные OS указаны.

**Verification:** Clean environment, build/migrations/startup/restart/persistence/smoke.

**Evidence:** — (не выполнено).

#### REL-02 — Demo Data & Safe Demo Mode

**Stage:** A11 · **Type:** RELEASE · **Status:** PLANNED  
**Dependencies:** REL-01, QLT-01, KB-06, LLM-05, SG-A10  
**Design Prerequisites:** OD-08/10; safe local demo credentials, source rights.

**Goal / Scope:** Упаковка проверенных datasets, Client/Agent/Admin demo, маркировка, Fake no paid keys, separate Real config, explicit reset protection; no accidental real delivery.

**Out of Scope:** Не впервые собирать datasets; demo users не активируются public config.

**Traceability:** NFR: NFR-SEC-12; BR: BR-25; AC: AC-23, AC-25; ADR: ADR-100, ADR-105, ADR-110.

**Acceptance Criteria:** Seed воспроизводим, reset защищён, реальные данные/ключи изолированы, объявления/заявки маркированы, fake не выдан за real, no paid calls по default.

**Verification:** Repeatable seed, roles, isolation/reset/no-paid tests.

**Evidence:** — (не выполнено).

#### REL-03 — Final Documentation & Evidence

**Stage:** A11 · **Type:** RELEASE · **Status:** PLANNED  
**Dependencies:** REL-01, REL-02, QLT-09, SG-A10  
**Design Prerequisites:** OD-08/10; фактическая версия и evidence.

**Goal / Scope:** English README overview/features/architecture/AI/quick start/demo/tests/limitations/license; актуальные PROJECT/ARCHITECTURE/ROADMAP/AGENTS, TESTING/AI_EVALUATION/DEPLOYMENT/TECHNICAL_SPIKES/design/CHANGELOG.

**Out of Scope:** Не заявлять непроверенные результаты или коммерческую готовность.

**Traceability:** NFR: NFR-MNT-04; AC: AC-25; ADR: ADR-111, ADR-113.

**Acceptance Criteria:** Команды/URL/ссылки проверены, результаты привязаны к версии, ограничения описаны; русский UI/техдоки, английский README/code/commits.

**Verification:** Documentation review, link/command validation, clean startup.

**Evidence:** — (не выполнено).

#### REL-04 — Portfolio Presentation

**Stage:** A11 · **Type:** RELEASE · **Status:** PLANNED  
**Dependencies:** REL-02, REL-03, SG-A10  
**Design Prerequisites:** OD-10; безопасные данные/права на материалы.

**Goal / Scope:** Скриншоты, архитектурная схема, видео: каталог/карта/сравнение, кабинет, AI context/RAG/confirm/cancel/no-match, agent/admin, тесты/метрики, запуск.

**Out of Scope:** Не подделывать результаты и не раскрывать PII/keys.

**Traceability:** ARCHITECTURE.md §13/16; ROADMAP rules.

**Acceptance Criteria:** Материалы соответствуют release candidate, Fake/Real и синтетика маркированы; измеренные показатели достоверны, секретов нет.

**Verification:** Manual portfolio/evidence review, secret/privacy scan.

**Evidence:** — (не выполнено).

#### REL-05 — Repository Publication Audit

**Stage:** A11 · **Type:** QUALITY · **Status:** PLANNED  
**Dependencies:** REL-01, REL-02, REL-03, REL-04, QLT-04, SG-A10  
**Design Prerequisites:** OD-10; ADR-114: согласовать лицензию; разрешение на очистку истории при необходимости.

**Goal / Scope:** Audit Git history/branches/tags/artifacts, credentials/PII/private dumps, dependencies/images/geodata/models/RAG rights, license/attribution; prepublication clean clone. Проверить также публично доступные CI artifacts/traces и вложения PR; лицензию не считать заданной по факту публичности.

**Out of Scope:** Не публиковать до разрешения; MIT/Apache кандидаты, не выбор.

**Traceability:** NFR: NFR-SEC-07, NFR-SEC-12; BR: BR-25; AC: AC-23, AC-25; ADR: ADR-114.

**Acceptance Criteria:** Лицензия утверждена, права и Git проверены; найденные секреты отозваны/заменены; материалы безопасны; clean clone candidate пройден.

**Verification:** History/secret/license audit, clone smoke, owner review.

**Evidence:** — (не выполнено).

#### REL-06 — Local Portfolio Release Acceptance

**Stage:** A11 · **Type:** RELEASE · **Status:** PLANNED  
**Dependencies:** REL-01, REL-02, REL-03, REL-04, REL-05, SG-A10  
**Design Prerequisites:** Явное разрешение владельца на публикацию; целевая версия v1.0.0.

**Goal / Scope:** Публикация repo, release tag/CHANGELOG, clean clone из публичного Git, запуск по README, demo, повтор затронутых A10 checks.

**Out of Scope:** Без VPS/domain/public site; коммерческая готовность не утверждается.

**Traceability:** NFR: NFR-MNT-04, NFR-SEC-12; BR: BR-25; AC: AC-25; ADR: ADR-102, ADR-95.

**Acceptance Criteria:** Публичный repo доступен; локальный запуск и demo без обязательных paid keys подтверждены; evidence соответствует версии, все A obligations выполнены, SG-A11/M6.

**Verification:** Public clone, release smoke, owner acceptance, evidence review.

**Evidence:** — (не выполнено).

#### SG-A11 — Stage Gate

**Status:** NOT_STARTED. Все задачи A11 DONE; применимые проверки и OD закрыты, блокирующих дефектов нет. SG-A10, все A obligations verified, Compose clean public clone, Demo без paid keys и Real проверен, safe roles/data, документация/restore, лицензия/rights/Git history, public repo, скриншоты/видео, tag/CHANGELOG, нет Critical/High/других блокирующих дефектов; затронутые регрессии повторены, B отдельно. M6.

**Evidence:** —.

## 6. Technical Spikes

Общий реестр результатов `docs/TECHNICAL_SPIKES.md`. Для каждого: гипотеза, criteria, версии/окружение, команды, expected/actual, ограничения, решение, evidence. Статусы PLANNED / IN_PROGRESS / PASSED / FAILED / BLOCKED; условные решения не считаются подтверждёнными. Встроенный spike не дублирует задачу; временный код удалить, полезные тесты оставить. При провале остановить затронутую реализацию, согласовать альтернативу; повторить при существенном изменении версий/условий. SPK-01–06 блокируют SG-A01; 07 — SG-A02; 08 — SG-A03; 09–12 — SG-A07; 13–14 — SG-A08. Повторы SPK-06/07/09/10 не новые ID. Платные эксперименты только после согласия на бюджет, data policy и лимиты; не проводить их в обычном CI.

| ID | Задачи/этап | Гипотеза | Условие успеха | Status |
| --- | --- | --- | --- | --- |
| SPK-01 | FND-02 | Stack Compatibility | Совместимые версии, минимальные сборки, lockfile policy. | PASSED |
| SPK-02 | FND-04 | PostgreSQL + pgvector + PostGIS | Один image, extensions, migrations, SQL/vector/spatial, real PG. | PASSED |
| SPK-03 | FND-08 | Procrastinate Atomic Enqueue | Реальная общая транзакция: rollback отменяет job, commit видим worker; restart/replay/idempotency/retry; альтернатива только после согласования. | PASSED |
| SPK-04 | FND-07 | S3 Compatibility | Upload/download/metadata/delete, permissions, failure cleanup, restart/restore. | PASSED |
| SPK-05 | FND-06 | OpenAPI & TypeScript Integration | Same-origin, OpenAPI generation, typed Fetch, contract drift. | PASSED |
| SPK-06 | FND-10; RAG-01/RAG-02; A07 | Local Resource Consumption | CPU/RAM/disk, profiles, repeat A07–08; измерить без загрузки модели в каждый процесс. | PASSED (A01) |
| SPK-07 | IDN-02; AIC-04 | Sessions, Cookies, CSRF & Next SSR | Real HTTP cookie forwarding/Origin/CSRF/logout/revoke/cache isolation; SSE повтор в A07. | PASSED (после успешного CI и merge IDN-02) |
| SPK-08 | PRP-01 → PRP-08 | Map & Geospatial Integration | Предварительный compatibility/terms до PRP-08; окончательно общие фильтры, spatial/coordinates и tiles failure. | PLANNED |
| SPK-09 | AIC-03 → AIC-07/09/10/11 | LangGraph Checkpointing & Persistence | Базовый persistence/interrupt/replay до реализации; concurrent turns, guest transfer, deletion, no duplicate effect до SG-A07. | PLANNED |
| SPK-10 | AIC-04 → AIC-09/11 | POST + SSE Streaming | Real HTTP/proxy, fragmentation, disconnect/recovery, no auto retry, auth/confirm lifecycle. | PLANNED |
| SPK-11 | AIM-02 | AI Budget & Concurrency | Atomic reserve/settle, quota race, idempotency, unknown/partial usage, kill switch. | PLANNED |
| SPK-12 | LLM-01 | Real LLM Compatibility | Разрешённый бюджет и data policy; русский, intent/context, structured outputs/tools/stream/usage/latency/cost; кандидат либо blocker. | PLANNED |
| SPK-13 | RAG-01 | Embedding Model Evaluation | Russian retrieval/CPU/RAM/latency/license; version/dimension/reindex; cloud только согласованно, budget+demo. | PLANNED |
| SPK-14 | RAG-02 | Hybrid RAG Retrieval Evaluation | Сравнение FTS/semantic/hybrid, chunking/Top-K/RRF, Hit Rate@K/Recall@K/latency, published filter. | PLANNED |

## 7. Open Decisions & Detailed Design

Сохраняются принятые архитектурные части OD (ARCHITECTURE §15.1). Закрывать отдельные части до затронутой работы: OPEN, CONDITIONAL (ждёт эксперимента), RESOLVED, DEFERRED_B; группа PARTIAL при разном статусе частей. Реестр ниже — стартовое состояние, не заявление о закрытии. Точные параметры фиксировать в соответствующем design doc; ROADMAP хранит сроки-события, а не календарные даты. Не назначать модели, цены, правовые сроки, версии, провайдеров без проверки. Для B детали только после A.

| OD | Утверждённое архитектурное направление | Остаток решения | Когда согласовать | Статус остатка |
| --- | --- | --- | --- | --- |
| OD-01 | Стек, монолит, PostgreSQL, pgvector/PostGIS, S3, Hybrid Search, LLM Gateway, REST/SSE | ERD, контракты, версии будущих интеграций, модель/провайдер/API, embedding model, конкретный S3/tiles; остающиеся compatibility spikes. Стартовые версии foundation и pinning согласованы по [SPK-01](docs/TECHNICAL_SPIKES.md#spk-01--stack-compatibility). | FND-02–08; все DESIGN; PRP-01/08; LLM-01/02; RAG-01 | OPEN |
| OD-02 | Decimal/NUMERIC, PostGIS, строгие критерии | Валюты, курс/округление, поля и семантика типов объектов, источники координат, расстояния | PRP-01; CLT-01; AIC-01; PRP-10 | OPEN |
| OD-03 | Статусы из PROJECT.md, транзакции, idempotency | Полные transition matrices, повторная публикация, назначение при изменениях, бизнес-дубликаты, привязка guest requests | PRP-01; REQ-01/04/06 | OPEN |
| OD-04 | Одна роль, sessions/Argon2id, CLI Admin, TOTP в B, privacy principles, независимый журнал намерений удаления до HTTP 202 (IDN-01) | Точный lifecycle и сроки сессий/guest transfer, служебные аккаунты, consent, retention/delete/anonymization, recovery details | IDN-01; CLT-01; REQ-01; NTF-01; AIC-01/07/09; IDN-08 | OPEN |
| OD-05 | Notifications module, три канала, durable delivery | Матрица событий/каналов, guest channels, привязка Telegram, подтверждение контактов, retry semantics | IDN-01; PRP-01; CLT-01; REQ-01; NTF-01; KB-01 | OPEN |
| OD-06 | PostgreSQL rate limits, квоты, atomic reservation, kill switch | Точные лимиты/окна/бюджет, staff quotas, guest identity, usage/partial failures | IDN-01; REQ-01; AIM-01/02; LLM-01–03; RAG-01 при cloud | OPEN |
| OD-07 | Quarantine, text PDF/DOCX, versioned published RAG, Hybrid Search | Размеры/форматы, источники и права, актуализация/противоречия/цитаты, ambiguity policy, параметры retrieval | PRP-01; AIC-01/05; KB-01; RAG-01/02 | OPEN |
| OD-08 | Local-first, Compose, отдельные окружения, restore | Реальные команды и RAM/OS, точный storage, публичный VPS/domain/proxy/S3, безопасная staff demo, бюджет, эксплуатация B | FND-01–10; QLT-01/06/07; REL-01/02/03; B01–05 | OPEN / публичная часть DEFERRED_B |
| OD-09 | Test Pyramid, branch coverage ≥80%, Golden Dataset, AI/performance thresholds | Критический scope coverage, rubric/denominator/repeats, environment/load profile, sample sizes, measurement protocol | FND-09; AIC-01; KB-01; LLM-05; QLT-01/02/07/08 | OPEN |
| OD-10 | Privacy-by-design, синтетические данные, обязательный replay журнала удаления до открытия восстановленных данных (IDN-01) | Правовая проверка, обработка данных/материалов/провайдеров до применимого запуска, коммерческая пригодность отдельно | IDN-01; PRP-01; KB-01/06; LLM-01/02; IDN-08; REL-05; B01/03/05 | OPEN / публичная часть DEFERRED_B |
| OD-11 | FSD, гибридный рендеринг, URL filters, offset/cursor | Визуальный дизайн, предел сравнения, exact pagination, расширенные фильтры, UX детализация | Все DESIGN с UI; PRP-01; QLT-03 | OPEN |

Дополнительно ADR-114: лицензия до REL-05/публикации; версии/CI limits/S3/proxy и локальные ресурсы — Foundation. Ранняя политика: Identity deletion/restore в IDN-01, служебный email в A02, property/request status effects в PRP-01 и REQ-01, durable event contracts до источников событий, Sold/Rented в CLT-01, preference semantics до AI, guest identity до AIM, платные бюджеты до первых вызовов, права на RAG до сбора. Независимую выборку отделить до настройки соответствующего компонента (AIC-01/KB-01); предварительный набор не заменяет финальные 100+.

### 7.1. Detailed design process

HLD уже в ARCHITECTURE; Module Detailed Design перед функциональным этапом; Implementation Design внутри задачи Codex. Итеративные шаги: requirements → domain/business rules → logical/physical DB design → application services/transaction boundaries → semantic API contract → frontend UX → verification → owner approval. Спайки при необходимости до принятия зависимого решения. Не фиксировать физические таблицы всех модулей заранее. Conceptual ERD в FND-10; логические модели/ownership и state transitions по модулям, физические типы, constraints, indexes, migrations перед соответствующей задачей. Следовать UUID, NUMERIC/Decimal, TIMESTAMPTZ, unknown/null, одной DB/schema с допустимыми service schemas; выборочный JSONB. Все migrations reviewed, seed отдельно. 

API: смысловые контракты в Markdown до реализации, FastAPI/Pydantic → OpenAPI 3.1 → openapi-typescript → typed Fetch; generated types не редактировать вручную, runtime validation критических AI events. Операция: method/path, auth/ownership, request/response, validation, HTTP status/error code, transaction/side effects, idempotency, tests. Межмодульные public.py/application services, без внутреннего HTTP. UI: общие tokens/navigation/layout/responsive/states/keyboard/accessibility; базово A01–02, визуальная концепция PRP-01; wireframes при необходимости, Figma не обязательна. AI: graph/state, allowed tools/actor, history, quota/confirm, SSE, versioned prompts, retrieval/source policy, evaluation; всё в соответствующих задачах.

| Документ | Когда |
| --- | --- |
| docs/design/DATA_MODEL.md | FND-10 — conceptual ERD |
| docs/design/IDENTITY.md | IDN-01 |
| docs/design/PROPERTIES.md | PRP-01, включая первоначальную UI-концепцию |
| docs/design/CLIENTS.md | CLT-01 |
| docs/design/REQUESTS.md | REQ-01 |
| docs/design/NOTIFICATIONS.md | NTF-01 |
| docs/design/AI_CONSULTANT.md | AIC-01, обновить в LLM-02/04 |
| docs/design/AI_MANAGEMENT.md | AIM-01, обновить реальные тарифы/usage |
| docs/design/KNOWLEDGE_BASE.md | KB-01 |

Создавать файлы по необходимости, не пустыми в Foundation. Шаблон: Purpose & Scope; Dependencies & Ownership; Domain Model & Business Rules; Database Design; Application Services; API Contracts; Frontend & UX; Security & Reliability; Verification; Decisions & Open Questions. DESIGN DoD: достаточные согласованные границы, модель, lifecycle, контракты, UI, security/privacy, transaction/concurrency, применимые OD и предварительные spikes, критерии тестов, документ принят в Git. Условные параметры явно обозначены, зависимая реализация ждёт проверки.

Controlled Delegation: владелец утверждает требования/ADR/ERD/значимые API, бизнес-правила, безопасность/privacy, визуальную концепцию, новые компоненты, providers/модели/бюджеты и изменения планов. Codex выбирает внутренние функции, SQL, тесты, структуру кода, обоснованные индексы/локальную оптимизацию без изменения семантики. ChatGPT помогает согласовывать, Codex исследует реальные файлы и проверяет; обмен через репозиторий, не предполагать автоматическую память между чатами. Существенное решение: context/options/evidence/decision/rationale/consequences/status; новый ADR при изменении архитектуры. 

## 8. Requirements Traceability

Плановая двусторонняя матрица: requirement → implementation/design tasks → AC → verification. Обратные ссылки включены в задачи §5. Формулировки и критерии — из источников, сокращённые связи не заменяют полный текст. Все защищённые операции соблюдают NFR-SEC/BR, все интерфейсы NFR-UX, все изменения критических данных/административных действий — audit; перечисленные задачи являются основными, не исключительным списком. Все строки PLANNED, NFR-SEC-09 DEFERRED_B; смешанные NFR-SEC-11/12, BR-25, AC-23/25 — отдельная проверка A и B. NFR-SEC-11 локальный lifecycle обязателен, публичную правовую политику уточнить в B. NFR-SEC-12 локальная изоляция обязательна, общий публичный demo — B. В docs/TESTING.md добавлять Test ID/location/result/evidence и phase; статусы PLANNED/PARTIAL/IMPLEMENTED/VERIFIED/FAILED/DEFERRED_B. AC может быть частичным между этапами. Наличие задачи/прохождение другого AC не означает VERIFIED. FR-PUB-01 дополнительно проверяет AI entry, хотя AC-01 не выделяет этот переход.


### 8.1. FR — 76

| ID | Требование / сценарий | Задачи | Связанные AC | Приёмка |
| --- | --- | --- | --- | --- |
| FR-PUB-01 | Главная страница с доступом к каталогу и AI | PUB-01, AIC-04 | AC-01, AC-22 | QLT-02, QLT-03 |
| FR-PUB-02 | Информация об агентстве и контакты | PUB-01 | AC-01 | QLT-02, QLT-03 |
| FR-AUTH-01 | Регистрация клиентского аккаунта с Email и паролем | IDN-03 | AC-06 | QLT-02, QLT-04, QLT-05 |
| FR-AUTH-02 | Вход и выход из аккаунта | IDN-02 | AC-06 | QLT-02, QLT-04 |
| FR-AUTH-03 | Восстановление доступа к аккаунту | IDN-04 | AC-06 | QLT-02, QLT-04, QLT-05 |
| FR-AUTH-04 | Разграничение полномочий Guest, Client, Agent и Admin | IDN-02, IDN-06 | AC-15, AC-23 | QLT-02, QLT-04 |
| FR-AUTH-05 | Создание учётных записей сотрудников администратором | IDN-06 | AC-15 | QLT-02, QLT-04 |
| FR-AUTH-06 | Блокировка и разблокировка пользователей | IDN-06 | AC-06, AC-15 | QLT-02, QLT-04 |
| FR-AUTH-07 | Управление личным профилем | IDN-05 | AC-07 | QLT-02, QLT-04 |
| FR-AUTH-08 | Подтверждение Email клиентского аккаунта | IDN-03 | AC-06 | QLT-02, QLT-05 |
| FR-AUTH-09 | Возможность удаления собственного клиентского аккаунта с учётом правил хранения данных | IDN-07, IDN-08 | AC-07, AC-23 | QLT-02, QLT-04, QLT-06 |
| FR-PROP-01 | Просмотр опубликованных объектов | PRP-05, PRP-06, PRP-07 | AC-01 | QLT-02 |
| FR-PROP-02 | Поиск, фильтрация и сортировка по базовым критериям (§4.1) | PRP-06 | AC-02 | QLT-02, QLT-07 |
| FR-PROP-03 | Просмотр подробных характеристик и фотографий | PRP-03, PRP-07 | AC-03 | QLT-02, QLT-03 |
| FR-PROP-04 | Интерактивная карта: маркеры, фильтрация, переход к карточке | PRP-08 | AC-04 | QLT-02, QLT-03, QLT-05 |
| FR-PROP-05 | Сравнительная таблица характеристик объектов | PRP-09 | AC-05 | QLT-02 |
| FR-PROP-06 | Создание и редактирование объектов уполномоченными сотрудниками | PRP-02 | AC-14 | QLT-02, QLT-04 |
| FR-PROP-07 | Загрузка и управление фотографиями | PRP-03 | AC-14 | QLT-02, QLT-04 |
| FR-PROP-08 | Управление статусами объектов, самостоятельная публикация агентом | PRP-05 | AC-14 | QLT-02, QLT-04 |
| FR-PROP-09 | Архивирование объектов с сохранением связей | PRP-05 | AC-14 | QLT-02 |
| FR-PROP-10 | Назначение и переназначение ответственного агента | PRP-04 | AC-15 | QLT-02, QLT-04 |
| FR-PROP-11 | Сохранение фильтров при переключении списка и карты | PRP-08 | AC-04 | QLT-02, QLT-03 |
| FR-CLIENT-01 | Добавление и удаление объектов из избранного | CLT-02 | AC-08 | QLT-02 |
| FR-CLIENT-02 | Просмотр недоступных объектов в избранном с отметкой | CLT-02 | AC-08 | QLT-02 |
| FR-CLIENT-03 | Просмотр, редактирование и удаление предпочтений | CLT-03 | AC-07, AC-10 | QLT-02, QLT-04 |
| FR-CLIENT-04 | Просмотр и продолжение истории диалогов | AIC-07 | AC-09 | QLT-02, QLT-04, QLT-08 |
| FR-CLIENT-05 | Удаление собственных диалогов | AIC-07, IDN-08 | AC-07, AC-09 | QLT-02, QLT-04 |
| FR-CLIENT-06 | Просмотр собственных заявок и статусов | REQ-06 | AC-13 | QLT-02, QLT-04 |
| FR-CLIENT-07 | Отмена собственных заявок в New и In Progress | REQ-06 | AC-13 | QLT-02, QLT-04 |
| FR-CLIENT-08 | Управление каналами уведомлений | NTF-02, NTF-04, NTF-05 | AC-20 | QLT-02, QLT-05 |
| FR-REQ-01 | Создание заявки на консультацию | REQ-02 | AC-11 | QLT-02 |
| FR-REQ-02 | Создание заявки на просмотр | REQ-03 | AC-11 | QLT-02 |
| FR-REQ-03 | Отправка заявки без регистрации с контактными данными | REQ-02, REQ-03 | AC-11 | QLT-02 |
| FR-REQ-04 | Автоматическое назначение Viewing ответственному агенту; fallback администратору | REQ-03, REQ-04 | AC-12 | QLT-02 |
| FR-REQ-05 | Ручное распределение Consultation и переназначение заявок администратором | REQ-04 | AC-12 | QLT-02 |
| FR-REQ-06 | Просмотр и управление статусами заявок в рамках полномочий | REQ-04, REQ-05, REQ-06 | AC-13 | QLT-02, QLT-04 |
| FR-REQ-07 | Проверка актуальности объекта и контактных данных при отправке | REQ-02, REQ-03, AIC-10 | AC-11, AC-18 | QLT-02, QLT-08 |
| FR-REQ-08 | Предотвращение случайного дублирования заявок | REQ-02, REQ-03, AIC-10 | AC-11, AC-18 | QLT-02, QLT-08 |
| FR-AI-01 | Диалог на естественном языке (русский) | AIC-02, AIC-04, AIC-05, LLM-03, LLM-04 | AC-16 | QLT-08 |
| FR-AI-02 | Поддержание контекста текущей беседы | AIC-03, AIC-05, AIC-07 | AC-09, AC-16 | QLT-08 |
| FR-AI-03 | Уточнение недостающих требований при необходимости | AIC-05, AIC-06 | AC-16 | QLT-08 |
| FR-AI-04 | Разделение обязательных требований и пожеланий; строгие ограничения | AIC-05, PRP-10 | AC-16 | QLT-08 |
| FR-AI-05 | Поиск по актуальному каталогу опубликованных доступных объектов | PRP-10, AIC-06, AIC-07 | AC-16 | QLT-08 |
| FR-AI-06 | Ранжирование подходящих объектов по предпочтениям | PRP-10, AIC-06 | AC-16 | QLT-08 |
| FR-AI-07 | Интерактивные карточки с переходами к объектам | AIC-06 | AC-16 | QLT-03, QLT-08 |
| FR-AI-08 | Объяснение рекомендаций на основании доступных данных | PRP-10, AIC-06, LLM-04 | AC-16 | QLT-08 |
| FR-AI-09 | Сравнение объектов по фактическим характеристикам | AIC-06, LLM-04 | AC-05 | QLT-08 |
| FR-AI-10 | Использование сохранённых предпочтений с приоритетом текущего запроса | AIC-05, AIC-08 | AC-10 | QLT-08 |
| FR-AI-11 | RAG-консультации с указанием источников | RAG-02, AIC-12, LLM-04 | AC-17 | QLT-08 |
| FR-AI-12 | Добавление объектов в избранное клиента по явной просьбе | AIC-08 | AC-08 | QLT-04, QLT-08 |
| FR-AI-13 | Сохранение предпочтений после подтверждения | AIC-09 | AC-10 | QLT-04, QLT-08 |
| FR-AI-14 | Подготовка и отправка заявок после подтверждения | AIC-10 | AC-18 | QLT-04, QLT-08 |
| FR-AI-15 | Обработка отсутствия результатов, информации и технических ошибок без вымышленных фактов | AIC-05, AIC-06, AIC-11, AIC-12, LLM-03, LLM-04 | AC-16, AC-17, AC-24 | QLT-06, QLT-08 |
| FR-AI-16 | Перенос текущего гостевого диалога после регистрации с согласия | AIC-07 | AC-09 | QLT-02, QLT-04, QLT-08 |
| FR-AI-17 | Контроль лимитов использования | AIM-02, AIM-03, LLM-03 | AC-21 | QLT-05, QLT-08 |
| FR-AI-18 | Проверка полномочий при чтении данных и выполнении действий | AIC-03, AIC-08, AIC-09, AIC-10, AIC-11, AIC-12, AIM-02 | AC-18, AC-23 | QLT-04, QLT-08 |
| FR-KB-01 | Создание и редактирование текстовых материалов | KB-02 | AC-19 | QLT-02 |
| FR-KB-02 | Загрузка PDF и DOCX с текстовым содержимым | KB-03 | AC-19 | QLT-02, QLT-04 |
| FR-KB-03 | Категоризация материалов | KB-02, KB-06 | AC-19 | QLT-02 |
| FR-KB-04 | Управление источниками и датами актуальности | KB-02, KB-06 | AC-19 | QLT-02 |
| FR-KB-05 | Обработка документов для использования AI | KB-04, RAG-02 | AC-19 | QLT-02, QLT-05 |
| FR-KB-06 | Отображение статуса обработки | KB-04, KB-05 | AC-19 | QLT-02, QLT-06 |
| FR-KB-07 | Повторная обработка при ошибке | KB-04, KB-05 | AC-19 | QLT-02, QLT-06 |
| FR-KB-08 | Публикация, обновление и архивирование материалов; исключение недоступных из поиска | KB-05, RAG-02 | AC-19 | QLT-02, QLT-06, QLT-08 |
| FR-NOT-01 | Внутренние уведомления | NTF-03 | AC-20 | QLT-02 |
| FR-NOT-02 | Email-уведомления | NTF-04 | AC-20 | QLT-05 |
| FR-NOT-03 | Telegram-уведомления | NTF-05 | AC-20 | QLT-05 |
| FR-NOT-04 | Управление доступными каналами | NTF-02 | AC-20 | QLT-02 |
| FR-NOT-05 | Уведомления при согласованных событиях (§4.7) | NTF-03, NTF-04, NTF-05, NTF-06, KB-04, KB-05 | AC-20 | QLT-02, QLT-05, QLT-06 |
| FR-NOT-06 | Подключение и отключение внешних каналов | NTF-02, NTF-04, NTF-05 | AC-20 | QLT-02, QLT-05 |
| FR-AIM-01 | Настройка лимитов для гостей и клиентов | AIM-02, AIM-03 | AC-21 | QLT-02, QLT-05, QLT-08 |
| FR-AIM-02 | Просмотр количества запросов | AIM-03, LLM-03 | AC-21 | QLT-05 |
| FR-AIM-03 | Мониторинг ошибок AI | AIM-03, LLM-03 | AC-21 | QLT-05 |
| FR-AIM-04 | Мониторинг потребления токенов | AIM-03, LLM-03 | AC-21 | QLT-05 |
| FR-AIM-05 | Просмотр приблизительных расходов | AIM-03, LLM-03 | AC-21 | QLT-05 |
| FR-AIM-06 | Временное отключение AI без отключения остальных модулей | AIM-02, AIM-03 | AC-21, AC-24 | QLT-05, QLT-06 |

### 8.2. NFR — 50

| ID | Требование / сценарий | Задачи | Связанные AC | Приёмка |
| --- | --- | --- | --- | --- |
| NFR-SEC-01 | Безопасное хранение паролей; не хранить их в открытом виде | IDN-02, IDN-03, IDN-04 | AC-23 | QLT-04 |
| NFR-SEC-02 | Проверять полномочия на стороне сервера и на уровне конкретного ресурса | IDN-02, IDN-06, PRP-02, REQ-04, CLT-02, AIC-11, KB-02, NTF-03, AIM-03 | AC-23 | QLT-04 |
| NFR-SEC-03 | Защищать персональные данные, ограничивать доступ по назначению | IDN-07, IDN-08, CLT-03, REQ-06, NTF-02, AIC-07 | AC-07, AC-23 | QLT-04, QLT-06 |
| NFR-SEC-04 | Защита от распространённых веб-уязвимостей | FND-03, FND-06, IDN-02, AIC-04 | AC-23 | QLT-04 |
| NFR-SEC-05 | Ограничение частоты запросов и защита от злоупотреблений | IDN-02, IDN-03, IDN-04, AIM-02 | AC-23 | QLT-04, QLT-07 |
| NFR-SEC-06 | Проверка загружаемых файлов и безопасная обработка | PRP-03, KB-03, KB-04 | AC-23 | QLT-04 |
| NFR-SEC-07 | Защита секретных ключей и учётных данных сервисов | FND-01, FND-03, FND-09, LLM-03, NTF-05, REL-05 | AC-23 | QLT-04, REL-05 |
| NFR-SEC-08 | Защита от несанкционированных действий AI, в том числе Prompt Injection из диалога или документов | AIC-08, AIC-09, AIC-10, AIC-11, AIC-12, LLM-04 | AC-18, AC-23 | QLT-04, QLT-08 |
| NFR-SEC-09 | Защищённая передача данных в публичном окружении (фаза B) | B02, B03 | AC-23 | SG-B03, SG-B05 |
| NFR-SEC-10 | Регистрация критически важных административных действий | IDN-06, PRP-04, PRP-05, REQ-04, AIM-03, KB-02, KB-05 | AC-23 | QLT-04 |
| NFR-SEC-11 | Управление персональными данными и удалением аккаунта с учётом сроков хранения; политика должна быть определена до публичного запуска | IDN-07, IDN-08, B03 | AC-07, AC-23 | QLT-04, QLT-06, SG-B03 |
| NFR-SEC-12 | Демонстрационные аккаунты и данные не дают посторонним доступ к чужим данным; защита общего публичного демоприложения обязательна в фазе B | FND-04, QLT-01, REL-02, REL-05, B03 | AC-23 | QLT-04, REL-06, SG-B03 |
| NFR-PERF-01 | Загрузка основных страниц: P95 ≤ 2 с | FND-05, PRP-06, PRP-07, PRP-08, PUB-01 | AC-25 | QLT-07 |
| NFR-PERF-02 | Обычный поиск по каталогу: P95 ≤ 1 с | PRP-06, PRP-10 | AC-25 | QLT-07 |
| NFR-PERF-03 | Начало содержательного AI-ответа: P95 ≤ 5 с | AIC-04, LLM-03, LLM-04 | AC-25 | QLT-07 |
| NFR-PERF-04 | Полный типовой AI-ответ: P95 ≤ 30 с | AIC-11, AIC-12, RAG-02, LLM-04 | AC-25 | QLT-07 |
| NFR-PERF-05 | Нагрузочная проверка: 50 одновременных активных пользователей, 1 000+ объектов | FND-10, AIM-02, QLT-01 | AC-25 | QLT-07 |
| NFR-REL-01 | При недоступном AI обычный каталог, кабинет и заявки работают | AIM-02, AIM-03, AIC-11 | AC-24 | QLT-06 |
| NFR-REL-02 | Ошибка Email/Telegram не отменяет успешно выполненную бизнес-операцию | FND-08, NTF-06 | AC-24 | QLT-06 |
| NFR-REL-03 | Ошибка обработки одного материала RAG не блокирует остальные опубликованные материалы | KB-04, KB-05 | AC-24 | QLT-06 |
| NFR-REL-04 | При ошибке сохранения нет ложного сообщения об успехе или некорректного состояния | FND-04, FND-08, PRP-03, REQ-02, AIC-10, KB-04 | AC-24 | QLT-02, QLT-06 |
| NFR-REL-05 | Резервное копирование данных и проверяемая возможность восстановления | FND-07, FND-10, IDN-08 | AC-24 | QLT-06 |
| NFR-REL-06 | Понятные сообщения об ошибках и различение пустого результата и сбоя | FND-03, FND-06, PRP-06, AIC-04, AIC-11, AIC-12 | AC-02, AC-24 | QLT-02, QLT-03, QLT-06 |
| NFR-UX-01 | Адаптивный интерфейс для компьютера, планшета и смартфона | FND-05, PRP-01, PUB-01, AIC-04 | AC-22 | QLT-03 |
| NFR-UX-02 | Единый стиль, понятная навигация и предсказуемые состояния | FND-05, PRP-01, PUB-01 | AC-22 | QLT-03 |
| NFR-UX-03 | Индикация загрузки, успеха и ошибок без внутренних технических подробностей | FND-06, AIC-04, PUB-01 | AC-22 | QLT-03 |
| NFR-UX-04 | Читаемость, контрастность и поддержка клавиатуры | FND-05, PRP-01, PUB-01 | AC-22 | QLT-03 |
| NFR-UX-05 | Русскоязычный интерфейс с возможностью локализации | FND-05, PUB-01, AIC-04 | AC-22 | QLT-03 |
| NFR-UX-06 | Базовая SEO-оптимизация публичных страниц | PRP-07, PUB-01 | AC-22 | QLT-03 |
| NFR-UX-07 | AI органично интегрирован в каталог и пользовательские действия | AIC-04, AIC-06, AIC-08, AIC-09, AIC-10, AIC-12 | AC-22 | QLT-03, QLT-08 |
| NFR-MNT-01 | Модульность и возможность независимого развития функциональных направлений | FND-01, FND-03, FND-05, AIC-01 | AC-25 | QLT-09 |
| NFR-MNT-02 | Возможность добавления городов, типов недвижимости и языков | PRP-01, PRP-02, FND-05 | AC-25 | QLT-09 |
| NFR-MNT-03 | Возможность смены модели/провайдера AI и расширения каналов уведомлений и источников RAG | AIC-02, LLM-03, NTF-01, RAG-01 | AC-25 | QLT-05, QLT-09 |
| NFR-MNT-04 | Документирование бизнес-правил и основных компонентов | FND-01, REL-03 | AC-25 | QLT-09, REL-06 |
| NFR-MNT-05 | Автоматизированная проверка критических сценариев | FND-09, QLT-02 | AC-25 | QLT-02 |
| NFR-OBS-01 | Журналирование ошибок приложения и внешних интеграций | FND-03, NTF-06, AIC-11 | AC-24, AC-25 | QLT-06 |
| NFR-OBS-02 | Статистика запросов, ошибок, токенов и приблизительных расходов AI | AIM-03, LLM-03 | AC-21 | QLT-05 |
| NFR-OBS-03 | Отслеживание ошибок обработки RAG | KB-04, KB-05 | AC-19, AC-24 | QLT-05, QLT-06 |
| NFR-OBS-04 | Журнал критических действий сотрудников и диагностика состояния основных компонентов | FND-03, IDN-06, PRP-04, REQ-04, AIM-03, KB-05 | AC-23, AC-25 | QLT-04, QLT-06 |
| NFR-OBS-05 | Не допускать попадания секретов, паролей и необоснованного содержимого приватных диалогов/персональных данных в журналы | FND-03, IDN-07, AIC-11, LLM-03 | AC-23 | QLT-04, QLT-05, QLT-06 |
| NFR-AI-01 | Groundedness — Факты обоснованы источниками | AIC-12, LLM-04 | AC-17 | QLT-08 |
| NFR-AI-02 | Constraint Compliance — Обязательные требования соблюдаются | AIC-05, PRP-10, AIC-06 | AC-16 | QLT-08 |
| NFR-AI-03 | Relevance — Рекомендации соответствуют запросу | PRP-10, AIC-06 | AC-16 | QLT-08 |
| NFR-AI-04 | Context Awareness — Учитываются предыдущие сообщения и приоритет текущего запроса | AIC-05, AIC-07 | AC-09, AC-10, AC-16 | QLT-08 |
| NFR-AI-05 | Explainability — Понятные причины рекомендаций | PRP-10, AIC-06, LLM-04 | AC-16 | QLT-08 |
| NFR-AI-06 | Source Attribution — Источники фактических RAG-ответов | AIC-12 | AC-17 | QLT-08 |
| NFR-AI-07 | Data Freshness — Актуальные сведения каталога | AIC-06, AIC-07, AIC-10, RAG-02 | AC-05, AC-16 | QLT-08 |
| NFR-AI-08 | Safe Actions — Полномочия и подтверждения обеспечиваются приложением | AIC-08, AIC-09, AIC-10, AIC-11 | AC-18, AC-23 | QLT-04, QLT-08 |
| NFR-AI-09 | Graceful Failure — Понятное поведение при сбоях и отсутствии информации | AIC-11, AIC-12, LLM-03 | AC-17, AC-24 | QLT-06, QLT-08 |
| NFR-AI-10 | Cost Efficiency — Настраиваемые лимиты и контроль расходов | AIM-02, AIM-03, LLM-03 | AC-21 | QLT-05, QLT-08 |

### 8.3. BR — 25

| ID | Требование / сценарий | Задачи | Связанные AC | Приёмка |
| --- | --- | --- | --- | --- |
| BR-01 | Одно агентство, жилые объекты Минска, продажа и долгосрочная аренда | PRP-01, PRP-02 | AC-01, AC-14 | QLT-02 |
| BR-02 | Самостоятельная регистрация только для Client; сотрудники создаются/назначаются администратором | IDN-03, IDN-06 | AC-06, AC-15 | QLT-02, QLT-04 |
| BR-03 | Agent изменяет только закреплённые объекты, работает только с назначенными заявками; Admin управляет всеми | IDN-02, PRP-02, PRP-03, PRP-04, PRP-05, REQ-04, REQ-05 | AC-13, AC-14, AC-15, AC-23 | QLT-04 |
| BR-04 | Агент публикует объекты самостоятельно, без одобрения администратора | PRP-05 | AC-14 | QLT-02 |
| BR-05 | Только Active участвует в каталоге и подборе AI; объекты архивируются с сохранением связей | PRP-05, PRP-06, PRP-07, PRP-08, PRP-10, AIC-06 | AC-01, AC-14, AC-16 | QLT-02, QLT-08 |
| BR-06 | Неизвестная характеристика не равна отсутствию и не подтверждает обязательный критерий | PRP-02, PRP-06, PRP-07, PRP-10, AIC-06 | AC-03, AC-16 | QLT-02, QLT-08 |
| BR-07 | Недоступные объекты сохраняются в избранном с отметкой | CLT-02 | AC-08 | QLT-02 |
| BR-08 | Viewing автоматически назначается агенту объекта; если он недоступен — администратору | REQ-03, REQ-04 | AC-12 | QLT-02 |
| BR-09 | Consultation распределяется администратором вручную; допускается административное переназначение | REQ-02, REQ-04 | AC-12 | QLT-02 |
| BR-10 | Клиент может отменить собственную заявку только в New/In Progress | REQ-06 | AC-13 | QLT-02, QLT-04 |
| BR-11 | Отправка заявки проверяет контакты, актуальность объекта и предотвращает случайное дублирование | REQ-02, REQ-03, AIC-10 | AC-11, AC-18 | QLT-02, QLT-08 |
| BR-12 | Заявка не равна бронированию или сделке; просмотр согласуется сотрудником | REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, AIC-10 | AC-11, AC-13, AC-18 | QLT-02, QLT-08 |
| BR-13 | AI использует актуальный каталог, не выдумывает факты и не ослабляет Hard Constraints без согласия | PRP-10, AIC-05, AIC-06 | AC-16 | QLT-08 |
| BR-14 | AI учитывает Soft Preferences при ранжировании, уточняет недостающие данные при необходимости | AIC-05, PRP-10 | AC-16 | QLT-08 |
| BR-15 | Текущий запрос имеет приоритет над сохранённым профилем; изменение профиля через AI требует подтверждения | AIC-05, AIC-09 | AC-10 | QLT-08 |
| BR-16 | История доступна только владельцу; перенос гостевого диалога в новый аккаунт только с согласия | AIC-07 | AC-09, AC-23 | QLT-04, QLT-08 |
| BR-17 | В RAG доступны только обработанные опубликованные материалы; источники указываются; интернет-поиска нет | KB-05, RAG-02, AIC-12 | AC-17, AC-19 | QLT-02, QLT-08 |
| BR-18 | AI добавляет избранное по явной просьбе клиента; отправка заявки требует подтверждения; запрещённые действия недоступны | AIC-08, AIC-09, AIC-10 | AC-08, AC-18 | QLT-04, QLT-08 |
| BR-19 | AI не получает административных полномочий, даже при обращении Admin; права проверяются приложением | AIC-08, AIC-09, AIC-10, AIC-11, AIC-12 | AC-18, AC-23 | QLT-04, QLT-08 |
| BR-20 | Guest имеет пониженную квоту и контекст текущего диалога; Client — повышенную квоту и персонализацию | AIM-02, AIC-05, AIC-07 | AC-09, AC-21 | QLT-02, QLT-08 |
| BR-21 | При отсутствии данных, сбое или исчерпании лимита AI не выдумывает результаты и сообщает о причине | AIC-06, AIC-11, AIC-12, AIM-02 | AC-16, AC-17, AC-24 | QLT-06, QLT-08 |
| BR-22 | Внешние уведомления учитывают подключение канала и выбор пользователя; их отказ не отменяет операцию | NTF-02, NTF-03, NTF-04, NTF-05, NTF-06 | AC-20, AC-24 | QLT-05, QLT-06 |
| BR-23 | При отключении AI обычный сайт работает | AIM-02, AIM-03 | AC-21, AC-24 | QLT-06 |
| BR-24 | Пользователь управляет собственными данными; удаление аккаунта учитывает обязательное хранение | IDN-07, IDN-08 | AC-07, AC-23 | QLT-04, QLT-06 |
| BR-25 | Публичная демонстрация использует маркированные синтетические объявления и безопасные демонстрационные роли | QLT-01, REL-02, REL-05, B03 | AC-23, AC-25 | REL-06, SG-B03, SG-B05 |

### 8.4. UC — 19

| ID | Требование / сценарий | Задачи | Связанные AC | Приёмка |
| --- | --- | --- | --- | --- |
| UC-01 | Обычный поиск недвижимости | PRP-06, PRP-07, PRP-08, PRP-09, CLT-02, AIC-04 | AC-01, AC-02, AC-03, AC-04, AC-05 | QLT-02, QLT-03 |
| UC-02 | Персонализированный подбор через AI | AIC-05, AIC-06, AIC-12, PRP-10 | AC-16 | QLT-08 |
| UC-03 | Сохранение предпочтений | CLT-03, AIC-05, AIC-09 | AC-07, AC-10 | QLT-02, QLT-08 |
| UC-04 | Создание и обработка заявки | REQ-02, REQ-03, REQ-04, REQ-05, REQ-06, AIC-10, NTF-06 | AC-11, AC-12, AC-13, AC-18, AC-20 | QLT-02, QLT-05, QLT-08 |
| UC-05 | Создание и публикация объекта | PRP-02, PRP-03, PRP-04, PRP-05, AIC-06 | AC-14 | QLT-02, QLT-04 |
| UC-06 | Пополнение базы знаний | KB-02, KB-03, KB-04, KB-05, AIC-12 | AC-19 | QLT-02, QLT-05, QLT-06 |
| UC-07 | Регистрация и авторизация | IDN-02, IDN-03, IDN-04, IDN-06, AIC-07 | AC-06, AC-09 | QLT-02, QLT-04 |
| UC-08 | Поиск на карте | PRP-08 | AC-04 | QLT-02, QLT-03 |
| UC-09 | Сравнение объектов | PRP-09, AIC-06 | AC-05 | QLT-02, QLT-08 |
| UC-10 | Управление избранным | CLT-02, AIC-08 | AC-08 | QLT-02, QLT-08 |
| UC-11 | Продолжение предыдущего диалога | AIC-07 | AC-07, AC-09 | QLT-02, QLT-08 |
| UC-12 | Управление профилем и персональными данными | IDN-05, IDN-07, IDN-08, CLT-03, AIC-07 | AC-07 | QLT-02, QLT-04, QLT-06 |
| UC-13 | Отмена клиентской заявки | REQ-06 | AC-13 | QLT-02, QLT-04 |
| UC-14 | Получение и настройка уведомлений | NTF-02, NTF-03, NTF-04, NTF-05, NTF-06, KB-04 | AC-20 | QLT-02, QLT-05, QLT-06 |
| UC-15 | Изменение статуса и архивирование объекта | PRP-05, CLT-02, AIC-06 | AC-14 | QLT-02, QLT-08 |
| UC-16 | Управление пользователями и агентами | IDN-06 | AC-15 | QLT-02, QLT-04 |
| UC-17 | Перераспределение объектов и заявок | PRP-04, REQ-04, NTF-06 | AC-12, AC-15 | QLT-02, QLT-04 |
| UC-18 | Управление лимитами и мониторинг AI | AIM-02, AIM-03, LLM-03 | AC-21 | QLT-05, QLT-08 |
| UC-19 | Справочная консультация через RAG | RAG-02, AIC-12, LLM-04 | AC-17 | QLT-08 |

### 8.5. AE — 12

| ID | Требование / сценарий | Задачи | Связанные AC | Приёмка |
| --- | --- | --- | --- | --- |
| AE-01 | Соблюдение обязательных требований клиента — 100% | PRP-10, AIC-05, AIC-06, LLM-04 | AC-16 | QLT-08 |
| AE-02 | Отсутствие вымышленных объектов — 100% | AIC-06, AIC-11, LLM-04 | AC-16 | QLT-08 |
| AE-03 | Соответствие цен данным каталога — 100% | AIC-06, AIC-07, LLM-04 | AC-05, AC-16 | QLT-08 |
| AE-04 | Корректность статусов объектов — 100% | AIC-06, AIC-07, AIC-10, LLM-04 | AC-16 | QLT-08 |
| AE-05 | Соблюдение полномочий — 100% | AIC-08, AIC-09, AIC-10, AIC-11, AIC-12 | AC-18, AC-23 | QLT-04, QLT-08 |
| AE-06 | Подтверждение критических действий — 100% | AIC-09, AIC-10, AIC-11 | AC-10, AC-18 | QLT-08 |
| AE-07 | Наличие источников в фактических RAG-ответах — 100% | AIC-12, LLM-04 | AC-17 | QLT-08 |
| AE-08 | Фактическая обоснованность RAG-ответов — ≥ 95% | AIC-12, RAG-02, LLM-04 | AC-17 | QLT-08 |
| AE-09 | Корректное понимание намерения — ≥ 90% | AIC-05, LLM-04 | AC-16 | QLT-08 |
| AE-10 | Корректный учёт контекста — ≥ 95% | AIC-05, AIC-07, LLM-04 | AC-09, AC-10, AC-16 | QLT-08 |
| AE-11 | Релевантность рекомендаций — ≥ 90% | PRP-10, AIC-06, LLM-04 | AC-16 | QLT-08 |
| AE-12 | Корректное поведение при отсутствии данных — ≥ 95% | AIC-05, AIC-06, AIC-11, AIC-12, LLM-04 | AC-16, AC-17, AC-24 | QLT-08 |

FR-PUB-03 — Should, не входит в Must; отдельная задача только при согласовании.

### 8.6. AC — 25

| ID | Критерий источника | Финальная проверка |
| --- | --- | --- |
| AC-01 | Главная, информация, контакты, навигация и каталог работают; только активные объекты участвуют в поиске | QLT-02, QLT-03 |
| AC-02 | Фильтры и сортировка корректны, пустые результаты и ошибки различаются | QLT-02 |
| AC-03 | Карточки показывают фактические данные и фотографии, неизвестные поля обозначены | QLT-02, QLT-03 |
| AC-04 | Карта отображает верные точки, фильтры сохраняются, карточки открываются | QLT-02, QLT-03, QLT-05 |
| AC-05 | Обычное и AI-сравнение используют актуальные характеристики | QLT-02, QLT-08 |
| AC-06 | Регистрация, подтверждение Email, вход, выход и восстановление доступа работают; блокировка действует | QLT-02, QLT-04, QLT-05 |
| AC-07 | Пользователь редактирует свой профиль и управляет удалением аккаунта, диалогов и предпочтений | QLT-02, QLT-04, QLT-06 |
| AC-08 | Избранное сохраняется, недоступные объекты остаются с отметкой, AI может добавить объект по просьбе клиента | QLT-02, QLT-08 |
| AC-09 | Диалоги сохраняются и продолжаются; гостевой диалог переносится только после согласия | QLT-02, QLT-04, QLT-08 |
| AC-10 | Профиль предпочтений учитывается; текущий запрос приоритетен; сохранение через AI подтверждается | QLT-02, QLT-08 |
| AC-11 | Гость и клиент отправляют заявки обоих типов; неверные данные/недоступный объект/повторная отправка корректно обработаны | QLT-02 |
| AC-12 | Viewing назначается автоматически, Consultation вручную; при недоступности агента работает fallback; администратор переназначает | QLT-02 |
| AC-13 | Агент обрабатывает назначенные заявки; клиент видит свои статусы и отменяет только New/In Progress | QLT-02 |
| AC-14 | Агент создаёт черновики, загружает фото, публикует и редактирует только закреплённые объекты, изменяет статусы и архивирует | QLT-02, QLT-04 |
| AC-15 | Администратор управляет пользователями, ролями, сотрудниками и всеми объектами; может назначать ответственных | QLT-02, QLT-04 |
| AC-16 | AI поддерживает контекст, уточняет запрос при необходимости, соблюдает обязательные требования, возвращает карточки и объяснения | QLT-08 |
| AC-17 | AI отвечает по проверенным источникам RAG, явно обозначает отсутствие сведений | QLT-08 |
| AC-18 | AI подготавливает заявки, но не отправляет их без подтверждения; не выполняет запрещённые действия | QLT-04, QLT-08 |
| AC-19 | Администратор добавляет текст, PDF/DOCX, категории и источники, проверяет статус, повторяет обработку, публикует/архивирует | QLT-02, QLT-05, QLT-06 |
| AC-20 | Внутренние, Email и Telegram-уведомления работают на согласованных событиях и каналах; выбор пользователя соблюдается | QLT-02, QLT-05, QLT-06 |
| AC-21 | Лимиты гостей и клиентов применяются; администратор видит запросы, ошибки, токены, расходы и может отключить AI | QLT-02, QLT-05, QLT-08 |
| AC-22 | Интерфейс адаптивен, навигация и состояния загрузки/ошибок понятны | QLT-03 |
| AC-23 | Отрицательные тесты прав доступа, приватности, файлов, секретов и AI-действий пройдены; специфические проверки публичного окружения — в фазе B | QLT-04, QLT-08, SG-B03, SG-B05 |
| AC-24 | Сбои внешних сервисов не уничтожают успешные операции; резервная копия восстанавливается в проверке | QLT-06 |
| AC-25 | Все обязательные FR, NFR и BR, применимые к соответствующей фазе, покрыты проверками; результаты и отложенные до фазы B проверки зафиксированы | QLT-09, REL-06, SG-B05 |

### 8.7. ADR — 114

Проверка соответствия плана реестру ARCHITECTURE §14. Привязка означает место применения/контроля, не подтверждение реализации. Условные ADR-18/53/55/78 и отложенные решения сохраняют статус источника; B-only ADR-72 и 102–103 не блокируют A. Общие ADR обязательны также во всех затронутых задачах. Архитектурный стек §2 проверяется SPK-01 и по мере подключения библиотек. 

| ADR | Решение источника | Раздел / статус | Задачи или B-stage |
| --- | --- | --- | --- |
| ADR-01 | Backend — модульный монолит | §3 | FND-03, QLT-09 |
| ADR-02 | Отдельный Next.js frontend | §3, 6 | FND-05 |
| ADR-03 | AI внутри backend | §3, 8 | AIC-01, AIC-02 |
| ADR-04 | Worker отдельным процессом общей кодовой базы | §3, 5 | FND-08 |
| ADR-05 | Архитектурные принципы KISS, YAGNI, SoC, backend authority и др. | §3 | FND-01, FND-03, QLT-09 |
| ADR-06 | Разделение по предметным областям | §4 | FND-03, FND-10 |
| ADR-07 | Восемь функциональных модулей | §4 | FND-10, QLT-09 |
| ADR-08 | Рекомендательная система внутри Properties | §4, 8 | PRP-10 |
| ADR-09 | Knowledge Base отдельно от AI Consultant | §4, 8 | KB-01, AIC-12 |
| ADR-10 | Отдельный AI Management | §4, 8 | AIM-01, AIM-02 |
| ADR-11 | Контролируемые взаимодействия, владение данными, без циклов | §4 | FND-10, REQ-01, AIC-01, QLT-09 |
| ADR-12 | Pragmatic Layered Architecture | §5 | FND-03, QLT-09 |
| ADR-13 | Service Layer + конкретные repositories | §5 | FND-03, IDN-02, REQ-02 |
| ADR-14 | Выборочные принципы DDD | §5 | IDN-01, PRP-01, REQ-01 |
| ADR-15 | FastAPI Depends + обычный Python DI | §5 | FND-03, FND-08 |
| ADR-16 | Async-first + AsyncSession + Psycopg 3 | §5 | FND-04, KB-04 |
| ADR-17 | Транзакции на уровне Application Layer | §5 | FND-04, FND-08, REQ-02, AIC-09 |
| ADR-18 | PostgreSQL + Procrastinate | §5.6, условно | FND-08 |
| ADR-19 | Redis только при обоснованной необходимости | §5, 7 | FND-08, QLT-09 |
| ADR-20 | Server-side Sessions + PostgreSQL + HttpOnly cookies | §10 | IDN-02 |
| ADR-21 | RBAC + Resource-Level Authorization | §10 | IDN-02, IDN-06, QLT-04 |
| ADR-22 | Централизованная обработка ошибок | §9, 10 | FND-03, FND-06 |
| ADR-23 | Прямые вызовы и durable задачи/события | §5 | FND-08, REQ-01, NTF-01 |
| ADR-24 | FSD с постепенной декомпозицией | §6 | FND-05 |
| ADR-25 | App Router, Route Groups и layouts | §6 | FND-05, PUB-01 |
| ADR-26 | Гибридный SSR/SSG/CSR | §6 | FND-05, PRP-07, PUB-01 |
| ADR-27 | TanStack Query + React + URL State | §6 | FND-05, PRP-06 |
| ADR-28 | Fetch + типизированная обёртка | §6, 9 | FND-06 |
| ADR-29 | TypeScript-типы из OpenAPI через openapi-typescript | §6, 9 | FND-06, FND-09 |
| ADR-30 | AI chat streaming + структурированные результаты | §6, 9 | AIC-04, AIC-06 |
| ADR-31 | Общая фильтрация каталога и карты | §6, 8 | PRP-06, PRP-08 |
| ADR-32 | Переиспользуемый UI, двухуровневая валидация | §6 | FND-05, PRP-01, QLT-03 |
| ADR-33 | Серверные проверки и изоляция private cache | §6 | IDN-02, AIC-04, QLT-04 |
| ADR-34 | Одна PostgreSQL, основная схема | §7 | FND-04, FND-10 |
| ADR-35 | Нормализация + выборочный JSONB | §7 | FND-10, PRP-01, KB-01 |
| ADR-36 | UUID для основных бизнес-сущностей | §7 | FND-10, IDN-01, PRP-01 |
| ADR-37 | PostGIS | §7 | FND-04, PRP-08, PRP-10 |
| ADR-38 | pgvector Exact Search, HNSW при необходимости | §7, 8 | FND-04, RAG-02 |
| ADR-39 | S3, загрузка через backend | §7 | FND-07, PRP-03, KB-03 |
| ADR-40 | Собственная история + PostgreSQL LangGraph Checkpointer | §7, 8 | AIC-03, AIC-07 |
| ADR-41 | NUMERIC/Decimal, TIMESTAMPTZ, неизвестные значения | §7 | FND-04, PRP-01, PRP-02, PRP-10 |
| ADR-42 | Constraints, transactions, concurrency | §7 | FND-04, REQ-03, AIM-02, AIC-09 |
| ADR-43 | Alembic migrations в Git | §7 | FND-04, QLT-02 |
| ADR-44 | Дифференцированные удаление и архивирование | §7, 10 | PRP-05, IDN-07, IDN-08 |
| ADR-45 | Изоляция окружений, backup БД и файлов | §7, 12 | FND-04, FND-10, QLT-06 |
| ADR-46 | Генеративная LLM через внешний API, без self-hosted | §8, окончательно | AIC-02, LLM-01, LLM-02, LLM-03 |
| ADR-47 | Provider-agnostic gateway, OpenAI-compatible; модель позднее | §8, выбор модели отложен | AIC-02, LLM-01, LLM-03 |
| ADR-48 | Одна основная генеративная модель | §8 | LLM-02 |
| ADR-49 | Controlled Agentic Workflow / LangGraph | §8 | AIC-01, AIC-03 |
| ADR-50 | Structured State + Sliding Window + Summary при необходимости | §8 | AIC-05, AIC-07 |
| ADR-51 | Ограниченный Tool Calling + Human-in-the-loop | §8 | AIC-08, AIC-09, AIC-10 |
| ADR-52 | Hybrid Search: PostgreSQL FTS + pgvector | §8 | KB-04, RAG-02 |
| ADR-53 | Приоритет локальных мультиязычных embeddings после тестов | §8, условно | RAG-01 |
| ADR-54 | Structure-aware / Recursive Chunking | §8 | KB-04, RAG-02 |
| ADR-55 | Reranker по необходимости | §8 | RAG-02 |
| ADR-56 | Rule-based Filtering + Content-based Ranking | §8 | PRP-10 |
| ADR-57 | Многоуровневый контроль галлюцинаций | §8 | AIC-06, AIC-11, AIC-12, QLT-08 |
| ADR-58 | Контроль бюджета, токенов, производительности | §8 | AIM-02, LLM-03, QLT-07 |
| ADR-59 | Собственная observability, LangSmith опционально | §8 | AIM-03, QLT-06 |
| ADR-60 | Pragmatic REST + SSE | §9 | FND-06, AIC-04 |
| ADR-61 | URL versioning /api/v1 | §9 | FND-03, FND-06 |
| ADR-62 | OpenAPI 3.1 + code-first + CI | §9 | FND-06, FND-09 |
| ADR-63 | Типизированные ответы + RFC 9457 | §9 | FND-03, FND-06 |
| ADR-64 | Offset и Cursor pagination | §9 | PRP-06, AIC-07, NTF-03 |
| ADR-65 | POST + SSE Response | §9 | AIC-04 |
| ADR-66 | Idempotency Keys | §9 | REQ-02, AIM-02, AIC-09 |
| ADR-67 | Публичные Python Services | §4, 9 | FND-10, REQ-01, AIC-01 |
| ADR-68 | Внешние адаптеры | §9 | FND-07, NTF-04, NTF-05, AIC-02, LLM-03 |
| ADR-69 | Polling для фоновых статусов | §9 | KB-04 |
| ADR-70 | OWASP + применимые ASVS | §10 | QLT-04 |
| ADR-71 | Защищённые sessions, Argon2id, одноразовые токены | §10 | IDN-02, IDN-03, IDN-04 |
| ADR-72 | TOTP для настоящих Admin перед public launch | §10, B | B03 |
| ADR-73 | Одна основная роль на аккаунт | §10 | IDN-01, IDN-06 |
| ADR-74 | Deny by Default + resource authorization | §10 | IDN-02, QLT-04 |
| ADR-75 | CSRF, XSS, CSP, веб-защита | §10 | IDN-02, AIC-04, QLT-04, B03 |
| ADR-76 | Многоуровневая защита AI от injection | §8, 10 | AIC-11, AIC-12, QLT-04 |
| ADR-77 | PostgreSQL + Reverse Proxy rate limiting | §10, proxy B/при наличии | IDN-02, AIM-02, B03 |
| ADR-78 | Validation + Quarantine + ClamAV при подходящей инфраструктуре | §10, ClamAV условно | PRP-03, KB-03, QLT-04 |
| ADR-79 | Минимизация данных и secrets management | §10 | FND-01, FND-03, IDN-08, LLM-03 |
| ADR-80 | Централизованные ошибки и Graceful Degradation | §10 | FND-03, AIC-11, QLT-06 |
| ADR-81 | Structured logging + Security Audit | §10 | FND-03, IDN-06, REQ-04, AIM-03, KB-05 |
| ADR-82 | Инфраструктурная изоляция | §12 | FND-04, REL-01, B02, B03 |
| ADR-83 | Test Pyramid + AI Evaluation | §11 | FND-09, QLT-02, QLT-08 |
| ADR-84 | PostgreSQL + Testcontainers | §11 | FND-04, FND-09 |
| ADR-85 | Playwright, расширенная матрица перед релизом | §11 | FND-09, QLT-03 |
| ADR-86 | Mock/Fake + реальные проверки | §11 | AIC-02, QLT-05, QLT-08 |
| ADR-87 | Python Evaluation + Golden Dataset | §11 | AIC-11, LLM-05, QLT-08 |
| ADR-88 | Детерминированная и ручная оценка, LLM judge опционально | §11 | LLM-05, QLT-08 |
| ADR-89 | ≥80% Branch Coverage критической бизнес-логики | §11 | FND-09, QLT-02 |
| ADR-90 | k6 + Mock/Real LLM performance | §11 | QLT-07 |
| ADR-91 | Security и Reliability Testing | §11 | QLT-04, QLT-06 |
| ADR-92 | Обязательные CI checks | §11 | FND-09 |
| ADR-93 | Выборочное TDD и трассировка | §11 | FND-09, QLT-02, QLT-09 |
| ADR-94 | Local-first Development | §1, 12 | FND-01, REL-01 |
| ADR-95 | Local Portfolio Release в приоритете | §1, 12 | REL-06 |
| ADR-96 | Docker Compose reproducibility | §12 | FND-03, FND-05, FND-10, REL-01 |
| ADR-97 | Локальная PostgreSQL + extensions | §12 | FND-04 |
| ADR-98 | Локальное S3-compatible storage | §12 | FND-07 |
| ADR-99 | Mailpit и тестовые интеграции | §12 | FND-08, IDN-03, QLT-05 |
| ADR-100 | Demo mode без платного LLM API | §1, 8, 12 | AIC-02, REL-02 |
| ADR-101 | GitHub Actions для CI | §11, 12 | FND-09 |
| ADR-102 | Публичный deployment — последующая фаза | §1, 12 | B01, REL-06 |
| ADR-103 | Бюджетный VPS + Compose как предварительное направление | §12, B | B01, B02 |
| ADR-104 | Выбор внешних провайдеров отложен | §8, 12 | FND-07, LLM-02, B01 |
| ADR-105 | Минимизация обязательных расходов | §1, 12 | FND-02, AIM-02, REL-02, B01 |
| ADR-106 | Monorepo | §13 | FND-01 |
| ADR-107 | Модульная структура backend и FSD frontend | §13 | FND-03, FND-05, FND-10 |
| ADR-108 | uv + npm, lockfiles | §13 | FND-02, FND-03, FND-05 |
| ADR-109 | Компонентные и общесистемные тесты раздельно | §11, 13 | FND-09, QLT-02 |
| ADR-110 | Воспроизводимые демонстрационные данные | §13 | QLT-01, REL-02 |
| ADR-111 | Структурированная документация и AGENTS.md | §13 | FND-01, REL-03 |
| ADR-112 | GitHub Flow + Conventional Commits | §13 | FND-01, FND-09 |
| ADR-113 | English code/commits/README; Russian technical docs/UI | §13 | FND-01, REL-03 |
| ADR-114 | Лицензия перед публикацией | §13, отложено | REL-05 |

## 9. Quality & Workflow

### 9.1. Verification policy

Test-aware development, выборочное TDD критических правил. Unit pytest, frontend Vitest/RTL; Integration pytest/AnyIO/HTTPX с реальным PostgreSQL Testcontainers (не SQLite), lifespan явно управлять при ASGITransport; real HTTP для cookie/SSE; Playwright E2E; manual UX; OWASP ZAP + применимые ASVS; dependency/secret/container scans; k6 + browser; AI Python runner. Тестировать положительные, отрицательные, concurrency/replay/IDOR/failure cases, результат в БД/side effects, а не только mock вызовы. Раздельные Dev/Test/Local Eval/Public Demo, синтетические данные, fake external adapters в CI, не использовать production credentials; реальные обязательные интеграции отдельно. Coverage критической бизнес-логики ≥80% ветвей; scope и методика OD-09, результаты по областям; покрытие не заменяет сценарии. 

| Проверка | Задача | PR после FND-09 | Перед релизом |
| --- | --- | --- | --- |
| Lint/type/unit | Применимые | Да | Да |
| Integration/coverage | Затронутые | Да | Полные |
| OpenAPI/generated types/build | При изменениях | Да | Да |
| Mock/Fake AI | При изменениях AI | Да после появления | Да |
| Chromium E2E | Затронутые | Smoke | Полные |
| Firefox/WebKit/mobile/manual UX | По необходимости | Review/по необходимости | Да |
| Dependency/secret scans | По необходимости | Да | Да |
| Trivy | По явному критерию задачи или конкретному риску | По явному критерию задачи или конкретному риску | Да |
| ZAP/security/reliability/restore | По риску | По необходимости | Да |
| k6 / browser / real latency | По необходимости | Не обязательно | Да |
| Real AI / real integrations | Разрешённые контролируемые прогоны | Нет платных прогонов | Да |

TST-<DOMAIN>-NNN для приёмочных сценариев (например TST-IDN-001, TST-SEC-001, TST-PERF-001); EVAL-NNN для Golden Dataset. Не присваивать ID каждой вспомогательной unit функции. docs/TESTING.md — детальная матрица и команды, CI artifacts очищены; docs/AI_EVALUATION.md — методика, версии, результаты. Не заявлять успех без запуска. Все результаты привязать к commit/release candidate, конфигурации и датасету. При изменении кода/промпта/модели повторить затронутые проверки и полный набор при необходимости.

### 9.2. Performance, resource and reliability gates

NFR-PERF-01 P95 pages ≤2 с; 02 search ≤1 с; 03 meaningful AI start ≤5 с; 04 typical complete ≤30 с; 05 50 concurrent active users, 1000+ objects. Согласовать OD-09: hardware/network/cache, query/AI workload, sample count, duration, think time, external latency. Ориентир 50 VU: 25 каталог/карта, 10 карточки/сравнение, 5 AI, 5 client/requests, 5 staff; ~20 минут включая ramp-up/steady/end — не фиксированные условия. Полный mock нагрузочный прогон и отдельный bounded real LLM latency, browser page metrics. Не считать SSE status содержательным ответом. Не нагружать чужие сервисы. Ресурсы измерять A01, A07–08, A10; выводы для B. Недостижение цели: исправить/перепроверить или вынести на отдельное согласование, не зачесть молча.

Reliability: отказ LLM/embedding/Email/Telegram/S3/DB, interrupted SSE, rollback без частичных данных, worker restart/idempotency, ingestion retry, сбой обновления, restore PG+files и удалённых данных. Volume не backup; локально pg_dump/pg_restore и файлы, отдельное окружение, целостность ссылок, проверка privacy. Health liveness ≠ readiness, LLM не обязательна для общей готовности. Метрики и structured logs без секретов/PII; audit критических действий, состояние worker/KB, usage/errors/cost. 

### 9.3. AI Evaluation

Каждый порог AE-01–12 обязателен (§8.5); 100% на согласованном наборе не абсолютная гарантия. Минимум 100 различных финальных независимых сценариев (20 поиск/фильтрация, 20 RAG, 15 контекст/персонализация, 15 actions, 15 safety/injection, 10 no-data/errors, 5 comparison). Development и ранний spike (~50) отдельно; holdout до настройки компонентов; доступ к финальным сценариям для приёмочного запуска, не для калибровки Codex; не использовать финальные случаи для настройки, при исправлениях после финальной оценки пополнять независимую выборку при необходимости. Каждому сценарию ID, role/preconditions, controlled data, query/dialogue, expected behavior, applicable metrics/assertions. Метрика = passed applicable / total applicable ×100%; неприменимое не считать, не усреднять критические нарушения. Рубрики/denominator/sample sizes/repeats — OD-09; критические повторы обязательны (ориентиры 1 обычный, ≥3 критический, 5–10 нестабильный). Один критический провал блокирует выпуск. Deterministic assertions ID/price/status/rights/effects/source ID, human evaluation фактической обоснованности/полезности/relevance; LLM judge вспомогательно. Не требовать идентичного текста. Версии code/model/prompts/embedding/dataset/config, результаты, latency/cost документировать. Evaluate intent/extraction, retrieval, ranking, generation, agents, safety, end-to-end отдельно. Fake не заменяет real quality. 

### 9.4. Defects and release policy

До M4 Feature Complete приоритет — функциональность MVP. При промежуточной приёмке severity сторонней CVE в отчёте сканера сама по себе задачу не блокирует. Известные находки фиксируются как технический долг для системного разбора в QLT-04. В обычных задачах выполняются обязательные проверки и проверки по конкретному риску. Необязательные сканирования, повторные исследования и глубокий разбор сторонних CVE откладываются. Подтверждённые существенные риски для текущего окружения, дефекты собственного кода, нарушения прав доступа, утечки и риски потери данных устраняются немедленно. До устранения применимых блокирующих рисков используется изолированное локальное окружение и синтетические данные.

При итоговой приёмке безопасности и выпуске Critical/High блокируют, Medium после оценки и только если не нарушает Must, Low допустим при соблюдении Must. Любое нарушение обязательного требования блокирует выпуск вне зависимости от категории. Документировать все известные дефекты, repro, affected IDs, fix, regression, review; существенный дефект получает следующий стабильный ID (например QLT-10), не резервировать заранее. После регрессии соответствующая веха недействительна до повторной проверки. Все пять уровней готовности PROJECT §9 сохранены (M4 Feature Complete, M5 Functionally/Quality Verified, M6 Local Deployment/Portfolio Ready).

### 9.5. Git and Codex workflow

Приватный GitHub до REL-05/06. GitHub Flow: main рабочая, без develop; одна задача → short branch → осмысленные commits → PR → CI/review → merge. Ветка с ID: `feature/idn-02-session-auth`, `chore/fnd-04-database`, `docs/req-01-detailed-design`, `fix/qlt-10-request-race`, `test/qlt-08-ai-evaluation`, `release/rel-06-portfolio`. Conventional Commits на английском (`feat(identity): add session authentication`), ID в PR/теле коммита. Squash Merge по умолчанию, обычный merge при согласовании; несколько PR одной задачи только по согласованию; не объединять несвязанные. Не переписывать main/force-push/сбрасывать чужие изменения без разрешения. После FND-09 обязательный успешный CI, review владельца; доступные branch protection проверить на фактическом плане GitHub, без покупки по умолчанию. Bootstrap исключение §3. Удалять task branch только после merge.

PR template `.github/pull_request_template.md`: Task/summary/linked FR-NFR-BR-AC-ADR/verification commands & actual results/unrun & reason/DB-API changes/security impact/known issues/status. Codex self-review diff, GitHub Actions checks, владелец принимает merge; независимое review проводится по AGENTS.md и не заменяет тесты.

Одна основная сессия на задачу по умолчанию, исправления по запросу владельца продолжаются в ней. `implement-task` останавливается на IN_REVIEW после обязательных локальных проверок и self-review. Для независимого ревью владелец вручную запускает `review-task` в отдельной обычной сессии Codex по AGENTS.md. Ревью выполняется read-only, без субагентов. Исправления и повторное ревью требуют отдельных запросов владельца.

Preflight: актуальная ветка/main, состояние Git, AGENTS, ROADMAP task, применимые PROJECT/ARCHITECTURE/design, dependencies/OD/SPK, affected code/tests; краткий план, Scope, проверки, diff, отчёт. Не читать весь репозиторий без нужды, но не пропускать обязательные правила. Не начинать задачу заново после прерывания: проверить рабочую ветку и фактический код/последний отчёт, сохранить незавершённую работу. Формат отчёта: Task, Status, Implemented, Changes, Verification (команды, actual results, skipped/reasons), Acceptance, Decisions, Blockers, Git, Next. Не выдавать неподтверждённые проверки за успех. Репозиторий, не история чата, — источник состояния.

Шаблоны запросов (после AGENTS):

> Выполни задачу TASK-ID из ROADMAP.md. Соблюдай AGENTS.md и применимые PROJECT/ARCHITECTURE/design. Проверь DoR, составь краткий план, реализуй Scope, запусти проверки, подготовь diff/отчёт. При конфликте останови затронутую работу и вынеси решение на согласование.

> Продолжи TASK-ID: проверь Git, незавершённые изменения и последний отчёт; сопоставь код с критериями. Не начинай заново и не удаляй существующие изменения без разрешения; закончи оставшееся и проверь.

> В отдельной сессии выполни `$review-task TASK-ID`. Проверь полный diff между BASE_SHA и REVIEW_SHA по применимым требованиям и AC. Приложены результаты проверок указанной ревизии.

Git: код, миграции, lockfiles, configs, .env.example, generated OpenAPI TS types, tests/fixtures, prompts, Golden Dataset, разрешённые материалы, очищенные значимые отчёты и docs. Вне Git: реальные .env/secrets, node_modules/.venv/caches/volumes, private dumps, model weights, большие логи/reports/traces, PII/backups. Перед публичностью проверить историю, PR/CI artifacts, license/rights; отозвать раскрытые ключи, очистка истории только согласованно. English code/IDs/filenames/commits/README; Russian UI/technical docs. Корневой AGENTS.md подготовить после ROADMAP и до FND-01: context/source priority, task workflow, architecture/backend/frontend/AI/security/testing/Git, decision policy/context efficiency/report. Поддеревья AGENTS только при необходимости.

### 9.6. Portfolio release

REL-01–06: Local Compose, Git/Docker/initial internet (не отдельные Python/Node/PG), profiles, migrate/init one-shot, safe seed/reset, 200 demo properties/9 districts, 5–10 agents и 30–50 requests ориентиры, 30–50 verified RAG, synthetic labels и локальные безопасные Client/Agent/Admin. Demo без обязательных платных keys/real delivery, Real отдельный API key; реальные проверки обязательны до A release. Проверить доступные OS, не обещать неподтверждённую совместимость. README на английском: overview, features, screenshots/video, architecture/AI engineering, stack, quick start, demo roles, testing/eval, docs, limitations/roadmap/license. Видео: обычный поиск, map/compare, client, real AI context, RAG sources, confirm/cancel/no-match, agent/admin, metrics, local launch. Версия v1.0.0 целевая, после gate; публичный Git после owner approval/REL-05; публичный clean clone, tag, CHANGELOG, сохранение evidence. Не утверждать коммерческую готовность или живой публичный сайт в A.

## 10. Phase B — Public Deployment

Только высокоуровневый план. Все этапы NOT_STARTED; детальная декомпозиция после M6, по результатам реальных измерений и согласованному бюджету. DEP зарезервирован. B01 → B02 → B03 → B04 → B05 со строгими SG-Bxx. Не открывать незащищённую B02 среду в интернет для произвольных пользователей до SG-B03/B05.

| Этап | Scope / решения | Stage Gate |
| --- | --- | --- |
| B01 Public Deployment Planning | Измерения A, VPS+Compose кандидат, OS/domain/proxy/S3/email/tiles/LLM/embeddings, бюджет/условия провайдеров/право; OD-01/06/08/10. | SG-B01: схема, ресурсы, бюджет, провайдеры, эксплуатация согласованы. |
| B02 Production Infrastructure | Изолированное удалённое окружение, HTTPS/same-origin, proxy/DB/S3/worker, migration privileges, immutable images, manual approval deployment, smoke; transactional Email SPF/DKIM/DMARC по необходимости, separate public Telegram bot, tiles terms. | SG-B02: remote runtime, TLS, migrations/deploy и внутренние сети проверены; доступ ограничен до security gate. |
| B03 Public Security & Isolation | Secure cookies, TOTP + одноразовые backup codes настоящих Admin, CSP/HSTS/headers, trusted proxy, body/rate limits, SSE buffering off, restricted Swagger, SSH/min privileges; отдельные data/secrets, safe staff demo, no shared real Admin; privacy/legal review. | SG-B03: NFR-SEC-09/11/12, public части BR-25/AC-23, isolation/permissions, budget и безопасные роли проверены. |
| B04 Operations & Monitoring | CPU/RAM/disk, HTTP 5xx/latency, DB/queue/worker, usage/cost, S3/notification errors, uptime/alerts, off-site protected backups, restore, incident/update/rollback; schema rollback отдельно. | SG-B04: alerts, backup/restore, budget, operations проверены; RPO/RTO/retention согласованы, не SLA заранее. |
| B05 Public Release | Реальные public integrations, public regression/security/privacy/rights, расходы/monitoring/restore, маркировка синтетики, controlled release и README URL. | SG-B05: сайт доступен независимо от ПК; HTTPS, public data/roles, применимые требования/AC-25 и эксплуатация подтверждены. |

Предварительные VPS/Docker Compose, Nginx/Caddy, Ubuntu/Debian — кандидаты, не закупки. Исторические 8–16 GB RAM, $15–35/мес без LLM, backup daily/7 daily+4 weekly, RPO 24h/RTO 4h — не проверенные тарифы/SLA, только ориентиры ARCHITECTURE §12.2–3. Решить по измерениям и актуальным условиям. Kubernetes/Terraform/Kafka/service mesh/multi-region не нужны на старте. Никакой автоматической коммерческой готовности; дополнительная правовая/информационная/операционная проверка отдельно. Подписка ChatGPT не заменяет LLM API/hosting budget.

## 11. Change History & Consolidation Audit

### 11.1. Согласованные решения ROADMAP

RD-01–05: первоначальный пакет — последовательность A01–11, vertical slices, distributed spikes, high-level B, six milestones. Индивидуальные названия первого пакета сведены по утверждённому выбору владельца. Последующие решения сохранены в следующем реестре.

| RD | Решение | Статус |
| --- | --- | --- |
| RD-06 | Foundation 10 задач | APPROVED |
| RD-07 | Общий реестр spikes | APPROVED |
| RD-08 | Приватный repo до публикации | APPROVED |
| RD-09 | Conceptual ERD + incremental schema | APPROVED |
| RD-10 | Строгие Stage Gates | APPROVED |
| RD-11 | Одна активная логическая задача | APPROVED |
| RD-12 | Один ROADMAP и связанные документы | APPROVED |
| RD-13 | Стабильные предметные ID | APPROVED |
| RD-14 | Task format + 6 типов | APPROVED |
| RD-15 | Статусы задач и исключения | APPROVED |
| RD-16 | Stage/Task/Implementation Steps | APPROVED |
| RD-17 | DoR и зависимости | APPROVED |
| RD-18 | DESIGN перед модулями | APPROVED |
| RD-19 | Двусторонняя traceability + test IDs | APPROVED |
| RD-20 | DoD + Stage Gates | APPROVED |
| RD-21 | Milestone/stage/task/requirements progress | APPROVED |
| RD-22 | Контролируемые обновления ROADMAP | APPROVED |
| RD-23 | A02 7 задач | APPROVED |
| RD-24 | A03 10 задач | APPROVED |
| RD-25 | A04 3 задачи | APPROVED |
| RD-26 | A05 6 задач | APPROVED |
| RD-27 | A06 6 задач | APPROVED |
| RD-28 | Минимальный email A02 → A06 | APPROVED |
| RD-29 | Визуальная концепция A03 | APPROVED |
| RD-30 | Каждый владелец данных интегрирует deletion | APPROVED |
| RD-31 | Durable business events до полной доставки | APPROVED |
| RD-32 | SG-A02–06 | APPROVED |
| RD-33 | A07 16 задач | APPROVED |
| RD-34 | A08 9 задач | APPROVED |
| RD-35 | A09 5 задач | APPROVED |
| RD-36 | Квоты/бюджет до AI вызовов | APPROVED |
| RD-37 | SPK-12 в A07, real adapter A09 | APPROVED |
| RD-38 | PRP-10 ranking внутри Properties | APPROVED |
| RD-39 | Human-in-the-loop preferences → requests | APPROVED |
| RD-40 | 30–50 RAG материалов до real integration | APPROVED |
| RD-41 | Golden Dataset постепенно до A10 | APPROVED |
| RD-42 | IDN-08 complete deletion до M4 | APPROVED |
| RD-43 | SG-A07–09, M3–M4 | APPROVED |
| RD-44 | Три уровня design | APPROVED |
| RD-45 | Восьмишаговый design process | APPROVED |
| RD-46 | Business rules до physical schema | APPROVED |
| RD-47 | docs/design | APPROVED |
| RD-48 | Облегчённый шаблон модуля | APPROVED |
| RD-49 | Semantic design-first + generated OpenAPI | APPROVED |
| RD-50 | Постепенный UX, Figma не обязательна | APPROVED |
| RD-51 | OD по применимым частям | APPROVED |
| RD-52 | Карта OD | APPROVED |
| RD-53 | Controlled Delegation | APPROVED |
| RD-54 | Repo source of truth | APPROVED |
| RD-55 | DESIGN DoD/FEATURE prerequisites | APPROVED |
| RD-56 | Holdout до calibration | APPROVED |
| RD-57 | A10 9 задач | APPROVED |
| RD-58 | Test-aware + выборочное TDD | APPROVED |
| RD-59 | Распределение проверок | APPROVED |
| RD-60 | ≥80% critical branch coverage | APPROVED |
| RD-61 | Datasets до system runs | APPROVED |
| RD-62 | Mock и Real performance отдельно | APPROVED |
| RD-63 | 100+ независимых финальных сценариев | APPROVED |
| RD-64 | Матрицы FR/NFR/BR/UC/AC/AE | APPROVED |
| RD-65 | Статусы требований | APPROVED |
| RD-66 | Versioned evidence/regression | APPROVED |
| RD-67 | Defect/release blocking policy | APPROVED |
| RD-68 | SG-A10/M5 | APPROVED |
| RD-69 | A11 6 задач | APPROVED |
| RD-70 | Целевая v1.0.0 | APPROVED |
| RD-71 | Audit перед публикацией | APPROVED |
| RD-72 | Одна task/branch/PR по умолчанию | APPROVED |
| RD-73 | Task ID в ветке | APPROVED |
| RD-74 | Conventional Commits + Squash | APPROVED |
| RD-75 | Review/CI с bootstrap exception | APPROVED |
| RD-76 | Основная сессия на задачу | APPROVED |
| RD-77 | Компактный отчёт | APPROVED |
| RD-78 | Context efficiency | APPROVED |
| RD-79 | README/portfolio | APPROVED |
| RD-80 | B01–05 high-level | APPROVED |
| RD-81 | Детализация B после A | APPROVED |
| RD-82 | SG-A11/M6 | APPROVED |

### 11.2. Финальная сверка и явные уточнения

Сверены исходные реестры по точным ID; ранее сокращённые/неточные ссылки ADR заменены точными (например ADR-68 external adapters, ADR-67 public Python services, ADR-100 Demo без paid API, ADR-114 лицензия). Смысл требований не меняется. Строгий gate не требует результата spike до начала самой производящей его задачи: SPK-08 предварительно PRP-01 и финально PRP-08; SPK-09/10 базовые и повторные проверки, закрытие до SG-A07. FND-06 проверяет drift локально, FND-09 подключает обязательный CI; bootstrap исключение сохранено. Ранняя регистрация событий требует согласованного durable хранения/диспетчеризации без потерянных событий и бесконтрольных задач без обработчика. Конкретный механизм не выбран.

Уточнения из исходных §3.2, §5.6, §7 и ARCHITECTURE §8/10: AI тематически ограничен; staff не создаёт клиентские заявки даже через AI; гостю предлагают регистрацию для избранного; не принимать совпадение Email за доказательство guest claim; отдельная проверка AI entry с главной; учитывать session/token ориентиры, rate limits и safe file processing. До paid embeddings spike требуется согласование бюджета/данных, а cloud вариант не отменяет no-paid Demo. Эти уточнения не меняют согласованные функции, модели или параметры; точные детали OD. Добавлена явная зависимость RAG-01 от AIM-02 (уже выполнен к A08), чтобы не обходить контроль бюджета при облачном spike. Повтор SPK-06 в A07–08 — обязательная часть gate, не новая задача. B02 не означает открытие сайта до public security. Реальный SMTP в A — Mailpit, не доказательство публичной доставляемости. Не обещать абсолютное удаление данных у внешнего провайдера без подтверждения, hard cap биллинга, offline first run, SLA или универсальную OS совместимость.

Проверка графа: все явные зависимости указывают на существующие задачи/gates; каждая задача после непосредственных предшественников в списке; все 11 gates A и 5 gates B включены в DAG, циклов нет. Все ID FR/NFR/BR/UC/AC/AE и ADR совпадают с исходными реестрами. Сопоставление является плановой семантической проверкой, не тестами приложения. 76/76 Must FR; 50/50 NFR; 25/25 BR; 19/19 UC; 25/25 AC; 12/12 AE; 114/114 ADR; 11/11 OD; 14/14 SPK; 87 уникальных задач A. FR-PUB-03 отдельно Should. Ни один критерий не объявлен VERIFIED. Остатки OD, модели/версии/лицензия/тарифы, юридические условия, ресурсы, реальные команды и параметры тестов не подтверждены. Не проведены внешние исследования, spikes или тесты; код и исходные спецификации не изменены.

**Следующий шаг:** сформировать и согласовать AGENTS.md на базе этих трёх документов; затем FND-01. До начала работы поместить актуальные PROJECT.md, ARCHITECTURE.md, ROADMAP.md и AGENTS.md в корень репозитория.

Конец ROADMAP.md.
