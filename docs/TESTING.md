# Проверки проекта

## GitHub Actions

Workflow [CI](../.github/workflows/ci.yml) запускается для PR в `main` и после
push в `main`. Проверка **Foundation** выполняется на Ubuntu 24.04. Версии
Python и Node.js берутся из файлов проекта, uv и Actions закреплены в
workflow, зависимости устанавливаются из lockfiles. В Compose используются
`.env.example` и отдельное имя проекта для каждого запуска. Testcontainers
запускает временные PostgreSQL с тестовыми данными, Compose удаляет свои
тестовые тома после прогона. Для CI достаточно токена GitHub с правом чтения
репозитория, который выдаёт сам GitHub Actions.

| Шаг | Что проверяет |
| --- | --- |
| Ruff, ESLint, TypeScript | Стиль, статические ошибки и типы |
| pytest, AnyIO, HTTPX | Настройки, HTTP-контракты, жизненный цикл приложения и безопасные ответы |
| pytest, Testcontainers | Alembic, PostgreSQL с PostGIS/pgvector, транзакции, конкурентность и восстановление worker |
| Vitest, React Testing Library | Компоненты и обработка ответов API |
| Docker Compose, OpenAPI, Playwright | Сборка runtime-образов, совпадение типов с OpenAPI, Chromium smoke через реальный frontend и backend |
| pip-audit и npm audit | Python-зависимости из `uv.lock` и оба npm lockfile |
| Gitleaks | История проверяемой ревизии, с редактированием секретов в выводе |
| Trivy | High/Critical в собственных образах при изменении входов сборки |

Ошибки сборки, тестов, drift check, сбои сканеров и находки Gitleaks
завершают проверку с ошибкой. Сторонние CVE выводятся в журнал. Применимые
существенные риски и дефекты собственного кода разбираются по
[политике ROADMAP §9](../ROADMAP.md#9-quality--workflow),
системный разбор сторонних CVE относится к QLT-04.

### Покрытие

Backend публикует XML с покрытием строк и ветвей на 7 дней. Текущий отчёт
даёт исходный уровень по `real_estate_ai`. Перечень критических файлов и
порог ≥80% покрытия ветвей вводятся по мере реализации критической
бизнес-логики и согласования соответствующей части OD-09. Итоговый scope
включает реализованные критические области из ARCHITECTURE §11.1, включая
авторизацию, подбор объектов, заявки, подтверждения и AI tools/quotas,
публикацию KB и удаление персональных данных.

### Защита main

GitHub API подтвердил, что Actions включены для закрытого репозитория.
Запросы к branch protection и rulesets вернули HTTP 403 с требованием
GitHub Pro для приватного репозитория. До появления этой возможности
владелец перед merge проверяет успешный **Foundation** на последней
ревизии PR и выполняет review. Если защита станет доступна, владелец
сможет потребовать PR и успешный **Foundation**, ограничить прямые
push, force push и удаление `main`.
[Документация GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

## Локальный прогон

Команды установки, lint, typecheck, unit, сборки и E2E приведены в
[README](../README.md). Для покрытия после сборки образа PostgreSQL
выполните из корня:

```sh
uv run --directory backend --locked pytest --cov=real_estate_ai --cov-branch --cov-report=term-missing --cov-report=xml:coverage/coverage.xml
```

OpenAPI drift и Chromium smoke запускаются после readiness Compose.
Для изолированного smoke используйте `--env-file .env.example -p <test-project>`
и свободные loopback-порты. Передавайте адрес backend в `run check`,
а origin frontend при необходимости через `REA_E2E_ORIGIN`.

Для полного прогона нужен новый проект Compose с отдельными томами. Проверки
смены пароля и Email завершают одноразовые операции. При повторном полном
прогоне выберите новое имя проекта и свободные порты. Тестовые учётные записи
не предназначены для рабочей демонстрации. Следующий пример для PowerShell
использует порты, отличные от быстрого запуска из README. Выполните в новой
сессии из корня с установленными зависимостями и Chromium.

```powershell
$env:COMPOSE_PROJECT_NAME = "rea-check-" + [guid]::NewGuid().ToString("N")
$env:REA_DB_NAME = "real_estate_e2e"
$env:REA_DB_PORT = "55461"
$env:REA_BACKEND_PORT = "8121"
$env:REA_FRONTEND_PORT = "3121"
$env:REA_S3_PORT = "8431"
$env:REA_SMTP_PORT = "1121"
$env:REA_MAILPIT_PORT = "8125"
$env:REA_E2E_ORIGIN = "http://127.0.0.1:3121"
$env:REA_E2E_MAILPIT_ORIGIN = "http://127.0.0.1:8125"
$env:REA_AI_MODE = "demo"
docker compose --env-file .env.example up --build --wait --wait-timeout 180
npm --prefix tools/openapi run check -- http://127.0.0.1:8121/openapi.json
docker compose --env-file .env.example exec -T backend /app/.venv/bin/python -m real_estate_ai.demo
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Get-Content -Raw -Encoding utf8 backend/tests/check_retrieval.py |
  docker compose --env-file .env.example exec -T backend /app/.venv/bin/python -
Get-Content -Raw -Encoding utf8 backend/tests/seed_identity_e2e.py |
  docker compose --env-file .env.example exec -T backend /app/.venv/bin/python -
npm --prefix frontend run test:e2e -- --workers=2
docker compose --env-file .env.example stop
```

Импорт загружает проверенные по SHA-256 веса Multilingual E5 small в отдельный
том и строит индекс из 30 материалов. Для первого запуска требуется доступ к
Hugging Face. Скрипт `check_retrieval.py` проверяет 17 контрольных вопросов,
включая отсутствие фактов. Он использует ONNX Runtime на CPU, pgvector и
русский полнотекстовый поиск. В браузере `assistant.e2e.ts` проверяет режим
`demo` до отправки вопросов, карточки, источники, историю и обрыв SSE.
`platform.e2e.ts` проходит путь от каталога до обработки заявки и проверяет
публикацию. В этих тестах нет вызовов внешней LLM. Тесты шлюза с MockTransport
проверяют контракт SDK. Проверка реального провайдера требует отдельного
разрешения, ключа и бюджета.

В Bash передайте в ту же команду `exec -T` файл через перенаправление stdin.
Фикстура проверяет имя базы и создаёт три тестовых Client для входа, ещё
три с незавершённой сменой пароля или Email и одного Admin. Миграция должна
быть уже применена.
Сценарии регистрации и восстановления пароля читают доставленные письма
через API Mailpit. Восстановление проверяет удаление токена из URL,
отзыв ранее открытой сессии и повторный вход с новым паролем.
При нестандартном порте задайте `REA_E2E_MAILPIT_ORIGIN` вместе с
`REA_E2E_ORIGIN`. Запускайте backend и worker в Compose, чтобы проверить
запись маркеров на Linux-томе.

В `tests/integration/test_recovery.py` PostgreSQL-проверки покрывают
независимые лимиты, гонку за токен, откат транзакции и повтор после сбоя
журнала. На Windows публикация маркера подменяется в интеграционных тестах.

Для IDN-T04 файл `tests/integration/test_profile.py` проверяет доступ Client,
Agent и Admin к собственному профилю, валидацию и запрет служебных полей,
повторную проверку пароля, TTL и отзыв токенов, гонку за новый Email и откат
при отказе очереди. Браузерный сценарий в `e2e/registration.e2e.ts` проверяет
изменение профиля, повторный вход и оба письма о смене Email через Mailpit.
В Linux Compose эти действия публикуют реальные маркеры смены пароля и Email.
Сценарии `e2e/profile-retry.e2e.ts` проверяют продолжение из исходной сессии
после перезагрузки и её отзыв при выходе после устаревшего ответа bootstrap.
Для повторного полного Chromium-прогона используйте свежую тестовую БД,
чтобы восстановить исходные сессии сценариев и общий лимит регистрации.

При запуске браузерных тестов против `next dev` установите
`REA_E2E_NEXT_DEV=1`. Next в dev принудительно отправляет `no-store`.
Production smoke дополнительно проверяет директиву `private`.

Для npm audit и pip-audit можно повторить шаг из корня в Bash с `jq`:

```sh
bash .github/scripts/audit-dependencies.sh
```
