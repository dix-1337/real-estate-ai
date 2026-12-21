# Real Estate AI · Prototype First

Решение владельца от 21.12.2026. Ветка `codex/prototype-first`, база `origin/main`
`2707d858622f91cc21763468c79b00f483b35cf8` (включает IDN-05). Только локальная работа.
Исключения из production-процесса определены в [AGENTS.md](AGENTS.md).
ID ниже показывают покрываемые части [ROADMAP](ROADMAP.md), без приёмки задач или OD.

## Порядок и критерии

- [x] **Каталог** (PRP-02/03/05/06/07, REL-02). Alembic, синтетические данные Минска,
  фото в закрытом S3, фильтры PostgreSQL и детали только активных объектов.
- [x] **Клиенты и администратор** (CLT-02, REQ-03/04/06, PRP-02/05).
  Собственное избранное, заявки на просмотр без дублей, управление объектами и заявками.
- [x] **Сайт** (PUB-01 и UI этих блоков). Главная, каталог, детали и кабинеты из общего API.
- [x] **Знания** (KB-04/05/06, RAG-01/02). Embeddings, pgvector и русский FTS,
  извлечение из опубликованных материалов с указанием источников.
- [x] **Граф консультанта** (AIC-02/05/06/12, PRP-10, LLM-03). Gateway, LangGraph,
  ограниченные read-only tools, подбор из каталога, ответы по материалам.
- [x] **API чата** (AIC-03/04/07, AIM-02). История, права, квоты и поток с явными ошибками.
- [x] **Чат** (AIC-04/07/12). Интерфейс, продолжение диалогов, карточки и источники.
  Различать деморежим и реальный API.
- [x] **Интеграция** (QLT-02/05, REL-01/03). По README запустить Compose с миграциями
  и данными. Проверить регистрацию, вход, фильтрацию, избранное, заявку, администратора,
  диалог, актуальные рекомендации и обоснованные ответы. Регрессия после сборки.
  Без разрешённого ключа и бюджета отметить внешнюю модель непроверенной.

## Состояние для продолжения

Критерии локальной демонстрации выполнены. По отдельному запросу владельца
в локальном чате включена и проверена GPT-6 Luna через AnyModel.
Запуск и демонстрация — [README](README.md#run-locally), регрессия — [TESTING](docs/TESTING.md#локальный-прогон).
На этом компьютере проект `rea-prototype`, БД `real_estate_prototype`, порт БД 55462
из-за занятого 5432, веб-интерфейс на `http://127.0.0.1:3000`. Установочных аккаунтов нет.
При возобновлении сверить `git status -sb`, `git log` и текущий diff. Следующая
production-задача требует отдельной команды. Push, merge и публикация не разрешены.

## Подключение AnyModel 21.12.2026

- В игнорируемом Git файле `.env` сохранены параметры текущего Compose-проекта
  и режим `real`. Ключ передаётся только backend через `REA_LLM_KEY`.
  [Настройка и возврат в demo](README.md#assistant-modes). Для остальных установок
  по умолчанию остаётся demo. Локальный лимит — 65 536 токенов за скользящие 24 часа.
- `GET https://anymodel.org/v1/models` вернул `cx/gpt-6-luna` с поддержкой
  обязательного вызова инструментов. Для Luna в Chat Completions передаётся
  `reasoning_effort=none`. На синтетический запрос об аренде двухкомнатной
  квартиры в Центральном районе до 1450 BYN шлюз получил `gpt-6-luna`,
  `finish_reason=tool_calls` и `SearchProperties` со всеми пятью условиями.
- `uv run --directory backend --locked pytest -q tests/test_consultant.py tests/integration/test_consultant_graph.py tests/integration/test_assistant.py --tb=short`
  — 28 passed после воспроизведения отсутствующего параметра в двух тестах.
  Ruff для шлюза и его тестов прошёл. `docker compose config --quiet` и
  `docker compose up --no-deps --build -d --wait --wait-timeout 160 backend` успешны.
- Разовый прогон Playwright в Chromium на `/assistant` в режиме «Внешняя модель»
  проверил семь вопросов из README с системными инструкциями `SYSTEM` и `GROUND`.
  Первичный поиск и уточнение дали 31 и 6 совпадений, проверены карточки и
  первый объект. Ответы о Первомайском районе и записи на просмотр подтверждены
  текстами источников. По комиссии получен отказ из-за нехватки сведений,
  по цене до 1 BYN — пустая выдача. Время ответа в браузере от 1,4 до 9,7 с.
- В `ai_usage` завершены все 7 запросов, 9 вызовов, 6283 токена. С отдельной
  проверкой шлюза всего 10 вызовов, 6719 входных и 399 выходных токенов.
  По [тарифу AnyModel](https://anymodel.org/ru/pricing) оценка составила
  $0,000267 при разрешённых $1 на эти проверки. Фактическое списание
  в кабинете не сверялось. Автопополнение не включалось.
  Ключ отсутствовал в diff, логах backend и frontend, HTML и публичной конфигурации.
  Это проверка подключения на синтетических данных. Полная AI Evaluation не проводилась.

## Проверки блоков

- `uv run --directory backend --locked pytest -q tests/integration/test_catalog.py tests/integration/test_database.py::test_clean_database_migration_and_round_trip -x` — 2 passed на PostgreSQL 17.12. Проверены 0005 → 0006, downgrade, 188 активных из 200, фильтры, повторный импорт и доступ к фото. S3 в этом тесте in-memory, реальный S3 проверяется в Compose. Цены в целых BYN, аренда за месяц.

- `uv run --directory backend --locked pytest -q tests/integration/test_viewings.py -x` — 1 passed с проверками ролей, CSRF, гонок, назначения в общую очередь Admin, отмены и скрытия архивных объектов. В изолированном Compose `rea-prototype-1221` миграции до 0007, seed 200, HTTP 200 для фото из S3, активных 188. Сгенерированы TS-типы по API.

- `npm --prefix frontend run typecheck`, `run lint`, Vitest главной, сборка Next.js в Compose и `run test:e2e -- platform.e2e.ts --workers=1` — успешно (2 E2E). Chromium проверил выбор, избранное, просмотр с обработкой и отменой, создание и снятие объявления. При первом снимке не дождались загрузки фото, повторная проверка в браузере подтвердила 6 ответов 200 с S3 и отображение на 390 px.

- `pytest -q tests/integration/test_knowledge.py -x` — 1 passed с контрольными векторами. В Compose `python -m real_estate_ai.demo` добавил 30 материалов, сохранил объявления. `backend/tests/check_retrieval.py` — 12/12 на CPU Multilingual E5 small (ONNX, 384), pgvector и русском FTS. Контрольные примеры не заменяют полную оценку. Веса вне Git, версия и SHA-256 в `knowledge_base/weights.py`.

- `pytest -q tests/test_consultant.py -x` — 13 passed, включая LangChain и фрагментированные tool calls через MockTransport. `pytest -q tests/integration/test_consultant_graph.py -x` — 1 passed с LangGraph и PostgreSQL, включая уточнение и повторную проверку цены и статуса. Внешний провайдер не вызывался. Для real требуются явная конфигурация, ключ и бюджет.

- `pytest -q tests/integration/test_assistant.py -x --tb=short` — 2 passed. Проверены SSE, продолжение, повторы, отзыв сессии, чужой диалог, удаление, гостевая квота, сбой embeddings, конкуренция за резерв. Миграция 0009 в Compose и `npm --prefix tools/openapi run generate` с его API успешны. Оплачиваемых вызовов не было.

- `npm --prefix frontend test -- src/_pages/assistant/stream.test.ts` — 3 passed. `run typecheck` и сборка Next.js в Compose успешны. `run test:e2e -- assistant.e2e.ts --workers=1` — 3 passed после исправления ожидания навигации и области поиска alert в тестах. Chromium проверил карточки из API, RAG по району и правилам, неизвестные сведения, историю, удаление и восстановление оборванного потока одним GET без второго POST. Проверен интерфейс на 390 и 1440 px.

- Интеграция чата. Исправлены общие единицы диапазонов, отрицания, выбор по номеру и переход от объекта к Первомайскому району. При изменении цены старая подборка скрывается, детали показывают актуальную цену. `pytest -q tests/test_consultant.py tests/integration/test_consultant_graph.py tests/integration/test_knowledge.py tests/integration/test_assistant.py --tb=short` — 27 passed. Расширенный `check_retrieval.py` — 17/17 с E5. `assistant.e2e.ts:24` прошёл, в чистом Compose проверен диалог из семи вопросов по README.

## Итоговая проверка 21.12.2026

- В новом проекте `docker compose up --build --wait --wait-timeout 180` и импорт по README прошли.
  PostgreSQL подтвердил ревизию 0009, 200 объявлений, 188 активных, 9 изображений и 30 индексированных
  материалов. В Compose проверены Next.js, FastAPI, приватный S3, worker и Mailpit.
- `uv run --directory backend --locked pytest -q --tb=short --cov=real_estate_ai --cov-branch --cov-report=term:skip-covered`
  — 72 passed, итоговое покрытие 87%. После уточнения маршрутизации и отказов RAG
  повторно прошли 27 затронутых тестов и проверка семи вопросов на ревизии кода `fc2c6d0`.
- `ruff check`, `ruff format --check`, `npm --prefix frontend run lint`, `run typecheck`,
  `npm --prefix frontend test` (12 passed), `npm --prefix tools/openapi run check` — успешно.
- Playwright в изолированном `rea-prototype-1221`, `npm --prefix frontend run test:e2e -- --workers=2`.
  17 passed из 19. После уточнения области поиска ссылки «Войти» в основной форме
  повтор `registration.e2e.ts:42 registration.e2e.ts:85 --workers=1` — 2 passed.
  Итог — проверены все 19 сценариев, включая регистрацию и вход через Mailpit.
- На этапе исходной демопроверки ключа и разрешённого бюджета ещё не было. В режиме
  demo работает детерминированный разбор, реальные инструменты и локальные embeddings.
  Веса и токенизатор вне Git. CI и production-приёмка не проводились.

Открытые production-требования остаются в ROADMAP, включая расширенное управление
сотрудниками, полное удаление данных, уведомления, расширенное администрирование,
полную AI Evaluation, нагрузочные испытания и публичное развёртывание.
