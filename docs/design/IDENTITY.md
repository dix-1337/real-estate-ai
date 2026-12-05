# Real Estate AI — Identity Detailed Design

**Task:** IDN-01 · A02 · DESIGN\
**Версия:** 1.0 · 2026-12-03\
**Статус:** дизайн согласован владельцем и проверен на базе A01 `9a40472`. Протокол удаления и восстановления согласован по OD-04/10 (§10). Дизайн принят владельцем 2026-12-03. SPK-07 и измерения Argon2id запланированы в IDN-02.\
**Основание:** [PROJECT.md](../../PROJECT.md) v1.1 (§3, §4.4–4.5, UC-07/12/16, §8–9, Appendix A/B), [ARCHITECTURE.md](../../ARCHITECTURE.md) v1.0 (§4–7, §9–11, ADR), [ROADMAP.md](../../ROADMAP.md) (IDN-01–08, SG-A02, SPK-07, §7–9), [AGENTS.md](../../AGENTS.md) v1.2, [DATA_MODEL.md](DATA_MODEL.md).

## 1. Scope и границы

Identity владеет аккаунтами, профилем, контактами, аутентификацией, ролями, статусами, сессиями, гостевой идентичностью, одноразовыми операциями и координацией удаления. Реализация A02 относится к IDN-02–07. Foundation принят и влит в `main`, SG-A01 пройден. База проверки IDN-01 и результаты сверки указаны в [ROADMAP](../../ROADMAP.md#idn-01--identity-detailed-design).

- FastAPI modular monolith, PostgreSQL, SQLAlchemy AsyncSession/Psycopg 3, Alembic; Argon2id, server-side sessions, HttpOnly cookie, same-origin Next.js, RFC 9457, OpenAPI → generated TS. Foundation предоставляет Procrastinate 3.12.0 с атомарным enqueue, Mailpit v1.34.1 и SMTP smoke на `smtplib`. Минимальный SMTP-адаптер приложения относится к IDN-03.
- Guest — не аккаунт. Одна основная роль: `client`, `agent`, `admin`. Саморегистрация только Client. Staff — общее обозначение Agent/Admin, не роль.
- Identity сообщает идентичность, роль и доступность; Properties/Requests/Clients/AI Consultant проверяют собственные ресурсы. Notifications владеет каналами, AI Management — AI-квотами. Нет внутренних HTTP-вызовов и чужих мутаций таблиц.
- Без OAuth/JWT/внешнего IdP, Redis, SMS, RBAC-конструктора, нового DI/UoW framework, multi-tenant, заранее созданных пустых модулей. TOTP настоящих Admin и backup codes — B; полноценные Notifications — A06; гостевой перенос — AIC-07; полное межмодульное удаление — IDN-08 до M4.

## 2. Структура и внутренний контракт

Целевой набор файлов внутри существующего backend package (`modules/identity/` — ориентир, согласовать с фактическим деревом): `router.py`, `schemas.py`, `models.py`, `repositories.py`, `services.py`, `security.py`, `policies.py`, `dependencies.py`, `public.py`, `tasks.py`, `cli.py`. Добавлять только по необходимости очередной задачи; при росте разделять services по use cases. Общий SMTP и технический аудит могут жить в общей инфраструктуре; не дублировать их.

Router/Depends → application services → repositories, policies, security. Application управляет транзакциями, repositories не делают commit. ORM и API DTO разделены. `public.py` предоставляет узкие типизированные операции (названия Python не публичный API): `resolve_actor`, `require_role`, `get_account_summary`, `is_available_agent`, `get_contact_for_authorized_use`, `revalidate_actor`. Возвращать минимальные DTO; контакты только по назначению после проверок модуля-потребителя. Trusted actor содержит вид `guest`/`account`, внутренний ID, роль для аккаунта, внутренний ID сессии, версию полномочий; никогда не содержит bearer token, пароль или хеш. Контекст строит сервер, а не тело HTTP/LLM. Worker имеет ограниченный системный контекст, не Admin.

Защищённые операции повторно проверяют актуальность actor в сервисе-владельце; критические записи — в той же транзакции с блокировкой/условной проверкой аккаунта и сессии. Порядок блокировок: admin-invariant lock (если нужен) → аккаунты в стабильном порядке UUID → сессии/токены → ресурсы. Не держать транзакцию во время SMTP, хеширования паролей, LLM, SSE-ожидания или пользовательского подтверждения.

## 3. ERD и физическая модель

```mermaid
erDiagram
    ACCOUNTS ||--o{ AUTH_SESSIONS : owns
    ACCOUNTS ||--o{ ACCOUNT_TOKENS : owns
    ACCOUNTS o|--o{ SECURITY_AUDIT : actor
    GUEST_SESSIONS {
        uuid id PK
        bytea token_hash UK
    }
    RATE_LIMITS {
        text scope PK
        bytea subject_key PK
        timestamptz window_start PK
    }
    ACCOUNT_DELETIONS {
        uuid account_id PK
        timestamptz requested_at
    }
```

Имена таблиц/полей ниже — предлагаемый физический контракт; Python Enum + текстовый CHECK, UTC TIMESTAMPTZ, UUID для идентификаторов. Все поля NOT NULL, если не помечены `?`. PK/UNIQUE создают индекс; FK и cleanup-поля индексировать по указанным запросам. SHA-256/HMAC-SHA-256 хранятся как BYTEA с CHECK длины 32. Все даты сравнивать с серверным временем; граница `now >= expires_at` недействительна.

| Таблица | Поля и инварианты |
| --- | --- |
| `accounts` | `id UUID PK`, `email VARCHAR(254) UNIQUE`, `password_hash TEXT?`, `role`, `status`, `email_verified_at?`, `first_name VARCHAR(100)?`, `last_name VARCHAR(100)?`, `phone VARCHAR(16)?`, `consent_version VARCHAR(64)?`, `consented_at?`, `security_version BIGINT DEFAULT 0`, `created_at`, `updated_at`, `pending_expires_at?`. Для active: пароль и verified_at обязательны; pending: verified_at NULL и deadline, Client имеет пароль, приглашённый Staff — нет. BLOCKED сохраняет признаки прежней активации. Consent-поля парные. `deleting` только Client. |
| `auth_sessions` | `id UUID PK`, `account_id FK CASCADE`, `token_hash UNIQUE`, `csrf_token BYTEA` (32 случайных байта, секрет, не cookie), `security_version`, `created_at`, `last_seen_at`, `expires_at`, `revoked_at?`. Индексы account_id и expires_at; cleanup по expiry/revoke/idle. |
| `account_tokens` | `id UUID PK` (ID операции), `account_id FK CASCADE`, `purpose`, `target_email VARCHAR(254)?` (только email_change), `security_version`, `token_hash? UNIQUE`, `created_at`, `operation_expires_at`, `issued_at?`, `expires_at?`, `used_at?`, `revoked_at?`, `delivery_state`, `delivery_attempt INTEGER DEFAULT 0`. Один незавершённый и неотозванный operation на (account_id,purpose): partial UNIQUE WHERE used_at IS NULL AND revoked_at IS NULL; перед новой операцией отзывать даже истёкшую. До выпуска hash/issued/expires NULL; после — вместе. Индексы account_id и deadlines. |
| `guest_sessions` | `id UUID PK`, `token_hash UNIQUE`, `csrf_token BYTEA`, `created_at`, `last_seen_at`, `expires_at`, `revoked_at?`; индекс expires_at. Гость не имеет FK к accounts, прав Client или истории. |
| `rate_limits` | `scope`, `subject_key` (HMAC), `window_start`, `window_end`, `count INTEGER CHECK >= 0`; составной PK (scope,subject_key,window_start); индекс window_end. Никаких открытых email/IP в ключах. |
| `security_audit` | `id UUID PK`, `actor_kind`, `actor_account_id UUID?`, `action`, `resource_kind?`, `resource_id UUID?`, `outcome`, `occurred_at`, `trace_id?`, ограниченные метаданные (например старая/новая роль). Индексы occurred_at, actor_account_id. Ссылки на аккаунты логические, без каскада и без обязательного FK; при удалении обнулить/обезличить по политике. |
| `account_deletions` | `account_id UUID PK` без FK, `requested_at`, `completed_at?`. Строка с NULL completed_at означает незавершённое удаление; независимый restore ledger описан в §10. Без Email, пароля и контактов. |

Назначения токенов: `email_verification`, `password_reset`, `staff_invitation`, `email_change`. Delivery state: `queued`, `sending`, `sent`, `failed`, `cancelled`; состояние доставки не доказывает получение. Валидность токена определяется хешем, TTL, назначением, текущим аккаунтом/версией и отсутствием used/revoked, не статусом SMTP. Служебные таблицы очереди — существующие, не дублировать.

Email: обрезать внешние пробелы, валидировать адрес (без DNS-доставляемости), приводить весь адрес к нижнему регистру как сознательную политику MVP; домен IDNA, без удаления `+tag` или точек. Не обещать SMTPUTF8; в A поддерживать ASCII local-part. `UNIQUE` на каноническом значении — окончательная защита от гонки. Профиль: имя/фамилия необязательны, trim, 1–100 символов после trim либо NULL, не принимать управляющие символы; phone необязателен, `+` и 8–15 цифр (первая не 0), без SMS-проверки. Это проверка формата, не владения номером. Запросить новую прямую зависимость только если имеющихся средств валидации недостаточно.

Миграции по IDN-02–07, не создавать будущие таблицы других модулей. `security_version` увеличивается при изменении пароля/Email/роли/блокировке/удалении; пересоздание сессии при login. При обычном rehash без смены пароля версия не меняется. DB constraints + проверки приложения, никаких глобальных soft-delete flags.

## 4. Жизненный цикл и матрица доступа

| Событие | Предусловие | Результат |
| --- | --- | --- |
| Register | Guest, уникальный Email, пароль, согласие | Client pending, срок 7 дней, verification |
| Invite | Active Admin, уникальный Email, роль Agent/Admin | Staff pending без пароля, срок 7 дней, invitation |
| Verify / accept invitation | Pending, действительный токен, до deadline | Active; подтверждение Email; для Staff установка пароля и согласие |
| Block | Admin, цель не он сам, не deleting, не последний active Admin | Blocked; отзыв всех сессий/токенов, bump version |
| Unblock | Admin, blocked | Active если ранее активирован; иначе pending (только до deadline); старые сессии/токены не восстанавливать |
| Change role | Admin, другой active Staff | Agent ↔ Admin; отзыв всех сессий/токенов; защита последнего active Admin |
| Delete | Active Client, текущий пароль и подтверждение | Deleting (deny all), затем физическое удаление/обезличивание по §10 |
| Cleanup | Неактивированный аккаунт старше deadline (включая blocked без активации) | Удаление Identity и токенов; старые ссылки недействительны |

Client ↔ Staff запрещены; отдельные аккаунты с разными Email. Staff не удаляет себя; увольнение = блокировка; окончательная судьба служебных записей по OD-04/10 и связям, не автоматическое удаление в A02. Самоблокировка/самосмена роли запрещены. Первый Admin — защищённая интерактивная CLI, пароль без echo, без аргумента CLI/env с открытым паролем, только локальный оператор с доступом к окружению. Проверка отсутствия ранее созданного Admin, создание сразу active с verified_at как доверенная bootstrap-аттестация (не утверждение о доставке письма), запись аудита. Повторный запуск не меняет чужую учётную запись; аварийное восстановление доступа отдельно документировать, не добавлять публичный bootstrap. Все операции, уменьшающие количество active Admin, включая параллельные, сериализовать общим PostgreSQL transaction advisory lock, затем повторно проверить actor и count. Запретить последнего active Admin блокировать/понижать. Не полагаться на предварительный count вне транзакции.

| Операция | Guest | Client | Agent | Admin |
| --- | --- | --- | --- | --- |
| Публичный каталог/карта/сравнение, AI с лимитом | Да | Да | Да | Да |
| Создание клиентской заявки | Да | Да | Нет | Нет |
| Профиль и каналы | Нет | Свои | Свои | Свои |
| Избранное/предпочтения/история/клиентские заявки | Нет | Свои | Нет | Нет |
| Объекты, публикация, назначенные заявки и контакты по ним | Нет | Нет | Закреплённые/назначенные | Все в пределах назначения |
| Назначения, управление пользователями, KB/AI | Нет | Нет | Нет | Да |
| Удаление аккаунта | Нет | Свой | Нет | Нет |

Pending/blocked не получают защищённую сессию; публичные функции доступны как Guest без доступа к данным аккаунта. Staff AI не получает административных tools и сохранённой клиентской истории. Admin не читает произвольно личные диалоги. В будущих модулях доступность агента = active + role agent; эффект на существующие назначения при блокировке/смене роли — OD-03 (PRP-01/REQ-01), не скрытая мутация Identity.

## 5. Пароли, сессии, CSRF, ограничения

### 5.1. Пароли

NFC перед проверкой и хешированием; 15–128 Unicode code points после NFC, пробелы разрешены и не trim; не обрезать; разрешить paste/password manager, без композиционных требований и периодической смены. Локальный документированный blocklist распространённых/скомпрометированных паролей; происхождение, лицензия и состав закрепляются IDN-02, без внешнего API. Новый пароль проверяется при регистрации/сбросе/смене/приглашении/CLI. Argon2id (`argon2-cffi`), начальный RFC_9106_LOW_MEMORY (64 MiB, t=3, p=4, salt=16 B, hash=32 B); параметры и версия пакета условны до замеров в IDN-02. Измерить одиночный и параллельный hash/verify, CPU/RAM в Compose; ориентир p95 <= 500 ms одиночного verify, отсутствие OOM и блокировки event loop. Начальный предел 2 одновременно выполняемых KDF на процесс, ограничить очередь ожидания (например 8), отказ 503 при перегрузке; скорректировать по замерам. Не снижать ниже OWASP baseline без согласования. Неверный/несуществующий аккаунт — dummy verify аналогичной стоимости; один общий ответ. Rehash после корректного verify с compare-and-set, не перезаписывать конкурентную смену пароля. Проверять snapshot security_version/hash повторно под lock перед выдачей сессии/чувствительной операцией.

### 5.2. Сессии и cookies

| Вид | Absolute TTL | Idle TTL | Cookie (local HTTP / HTTPS) |
| --- | --- | --- | --- |
| Client | 30 дней | 7 дней | `rea_session` / `__Host-session` |
| Staff | 12 ч | 30 мин | те же |
| Guest | 7 дней | 24 ч | `rea_guest` / `__Host-guest` |

Все session IDs: 32 случайных байта через `secrets`, base64url без padding, DB только SHA-256. Cookie HttpOnly, SameSite=Lax, Path=/, без Domain, Max-Age не больше absolute TTL, Secure в HTTPS; имена/режим зависят от явной конфигурации, не от входного заголовка. HTTP-режим только локально. Cookie expiry не заменяет проверку TTL на сервере. Каждый защищённый запрос сверяет сессию, статус, текущую роль, security_version; обновляет last_seen_at монотонно при успешном использовании, не продлевая абсолютный срок. Не делать фоновый polling, искусственно поддерживающий активность. Запросы со старыми cookie после revoke/expiry не получают защищённый доступ; DB outage — 503, не Guest fallback для защищённой операции.

Login создаёт новый auth token и CSRF; несколько устройств разрешены. При повторном login существующая сессия этого браузера отзывается, остальные сохраняются. Logout отзывает текущую сессию, очищает cookie с тем же Path/Domain и CSRF/private cache. Смена пароля/Email/роли, блокировка, удаление — отзыв всех сессий и несовместимых токенов, повторный вход. Ротация уровня полномочий через отзыв и выдачу нового ID только после login. Guest cookie после login очищается/отзывается; исключение — строго ограниченный transfer handoff AIC-07 (§9), не дающий гостевого доступа. Logout не восстанавливает старого гостя. Не связывать сессию жёстко с IP/UA.

### 5.3. CSRF, proxy и SSR

`POST /auth/bootstrap` — единственное начальное исключение из требования CSRF: обязательный точный Origin (scheme/host/port из конфигурации), JSON, запрет cross-origin; rate limit до создания сессии. Если текущая auth или guest сессия действительна, вернуть её CSRF. Иначе создать гостевую сессию. Bootstrap оставляет недействительную auth cookie до перезаписи при login или истечения срока. Это защищает новую auth cookie от запоздавшего ответа bootstrap. При недействительной auth cookie для login требуется действительная guest сессия и её CSRF, полученный через bootstrap. Действительная auth сессия всегда имеет приоритет над guest. Не выполнять бизнес-действий. Все прочие POST/PATCH/PUT/DELETE, включая login/recovery/guest, требуют действительный `X-CSRF-Token` (base64url 32 bytes, constant-time compare с серверным значением) и допустимый Origin; отсутствие/null/неизвестный Origin — 403. CSRF привязан к активной auth либо guest сессии; не принимать guest CSRF как auth. Если auth cookie недействительна, защищённый endpoint возвращает 401; публичная мутация требует повторного bootstrap и осознанного retry. GET не подтверждает токены и не меняет бизнес-данные. Никакого wildcard CORS credentials. Не доверять клиентскому Host/X-Forwarded-*; только согласованный proxy, который очищает/перезаписывает эти заголовки. При невозможности надёжно извлечь IP применять консервативный peer bucket; проверить SPK-07.

Next SSR читает cookie запроса, передаёт только нужные cookie в FastAPI через server Fetch. Текущий helper Foundation читает публичные данные без проброса cookie. Проброс для Identity должен быть добавлен и проверен в IDN-02; `cache: no-store`, динамический рендеринг, `Cache-Control: no-store, private` для auth/API/HTML/RSC с персональными данными, без общего cache. Mutations идут из браузера на same-origin API, а не через Server Components; Set-Cookie проходит proxy без потерь. CSRF только in-memory; private query cache очищать при logout/смене пользователя, включая ошибки 401; синхронизация вкладок через событие без секретов либо revalidate при focus. Guards — UX. При смене сессии/CSRF в другой вкладке не повторять автоматически чувствительную мутацию. Auth routes: noindex, no-referrer, no third-party content; проверить утечки в error/log/traces. CSP и прочие заголовки по ARCHITECTURE §10.4.

### 5.4. Стартовые лимиты (OD-06, настраиваемые, измерить)

| Операция | Основной bucket | Независимый сетевой bucket |
| --- | --- | --- |
| Login | 5 неуспешных/15 мин на нормализованный Email | 50 попыток/15 мин на IP |
| Register | 5/час на IP | тот же |
| Forgot / resend / email-change request | 3/час на Email или account, отдельно по назначению | 30/час на IP по назначению |
| Verify / reset / accept / confirm, password reauth | 10/15 мин на account/операцию или guest | 50/15 мин на IP |
| Bootstrap / обычное Identity API | 120/мин на session (если есть) | 600/мин на IP |
| Admin invite/resend | 20/час на Admin (resend также 3/час на цель) | 60/час на IP |

Применять независимые buckets, не только комбинацию email+IP. Для reset/verify также лимитировать случайные невалидные токены через IP/guest; не использовать предоставленный неизвестный токен как единственный ключ. PostgreSQL fixed window, атомарный UPSERT/условное обновление, стабильный порядок нескольких ключей. Лимит сохраняется независимо от rollback бизнес-операции. Для login резервировать слот до KDF; успешный вход освобождает только свой слот того же окна (не сбрасывать чужие неудачи). Сетевой bucket считает все попытки. `429` + Retry-After; без постоянного lockout; одинаковая политика для существующих/несуществующих Email. HMAC ключи отдельным environment secret, не логировать, очищать истёкшие buckets за 24 ч; при отказе БД fail closed. Ограничить auth JSON body (старт 16 KiB), не буферизовать большие тела. AI/guest-request quotas, CAPTCHA, глобальный AI budget — вне IDN-01; guest identity и сетевой сигнал передавать владельцам без fingerprinting.

## 6. Use cases и служебная почта

**Общие правила токенов.** 32 случайных байта, base64url, только SHA-256 в БД. Verification/invitation/email change — 24 ч; reset — 30 мин. TTL от выпуска, не позднее operation deadline (от принятия команды — тот же TTL, для pending также не позднее pending_expires_at). Очередь не продлевает срок бесконечно. Новая операция атомарно отзывает предыдущую того же назначения. Использование — account lock → token lock/conditional update → проверка purpose, hash, версии, срока, состояния → бизнес-изменение + used_at в одной транзакции. При rollback токен не расходуется. Хеширование/проверка пароля до lock, затем сверка snapshot. GET ссылки не меняет состояние, frontend читает токен из URL fragment, удаляет fragment через history.replaceState, отправляет токен в POST body после явного действия. Ссылки формировать из конфигурируемого доверенного public origin; не из Host. Не логировать URL с секретами, тела запросов и писем. Страницы без внешних ресурсов и с Referrer-Policy: no-referrer. Ошибка токена унифицирована для expired/used/revoked/unknown.

| Сценарий | Поведение |
| --- | --- |
| Регистрация | Guest вводит Email, пароль, согласие. Создание pending Client + операция письма + enqueue атомарно. Уникальность — constraint; повтор на существующий Email не меняет пароль/роль/статус и не перевыпускает токен автоматически. Одинаковый 202 для нового/существующего адреса. Pending deadline не продлевается resend. |
| Верификация | Pending Client предъявляет verification token и пароль, заданный при регистрации; проверка и активация атомарны. Это защищает от активации чужого предварительно зарегистрированного аккаунта. При забытом пароле pending-аккаунт не активируется через recovery: новый владелец может зарегистрироваться после очистки (не позднее 7 дней + 24 ч). Нет auto-login. |
| Resend | Одинаковый 202; новый verification только для pending Client до deadline. Отзыв старой операции + enqueue; cooldown через rate limit. |
| Login | При неверном пароле/несуществующем аккаунте один 401. Только после корректной проверки пароля допустимы отдельные PENDING/BLOCKED ошибки. Проверить deadline и статус, создать auth session, отозвать прежнюю сессию этого браузера, audit. |
| Recovery | Одинаковый 202 для всех синтаксически валидных Email; только active аккаунт получает reset. Не менять состояние аккаунта до предъявления токена. Новый пароль, отзыв всех сессий/токенов, bump version, аудит; повторный вход. |
| Profile | PATCH разрешает только first_name/last_name/phone; пропущенное поле не меняется, NULL очищает. Email/роль/status/password/security_version не принимаются. |
| Change password | Active + текущий пароль + новый пароль; атомарное изменение, отзыв всех сессий/токенов и аудит; повторный вход. |
| Change email | Active + текущий пароль + новый канонический Email; до подтверждения старый Email действителен. Новый адрес не резервируется; проверка уникальности окончательно в транзакции подтверждения. Подтверждение из авторизованной сессии того же аккаунта + токен; token bound к security_version. Смена Email, verified_at, bump version, отзыв всех сессий/токенов; уведомление на старый адрес через durable mail job, без ссылки для изменения. При конфликте 409, старый Email остаётся. |
| Staff invite | Active Admin создаёт pending Agent/Admin; сотрудник устанавливает собственный пароль и принимает текст согласия на странице приглашения, token доказывает владение Email. Никаких временных паролей, auto-login или регистрации Staff. Admin может resend приглашение до deadline; старый токен отозван. |
| Block / role change | Атомарный отзыв сессий, токенов и audit. Заблокированный аккаунт не получает recovery. Unblock не восстанавливает старые credentials-ссылки; для pending Staff нужен resend Admin. |

Не раскрывать существование Email в публичных register/resend/forgot (одинаковые статус, тело, разумно сопоставимое время; не делать SMTP в HTTP). Для уже авторизованного профиля и Admin допустим конфликт уникальности 409 по назначению. Не гарантировать абсолютную неразличимость времени; тестировать существенные различия. Recovery не использует security questions.

**Email boundary (OD-05).** Identity владеет назначением, адресатом и шаблоном security email. Для минимального SMTP-адаптера переиспользовать проверенный в FND-08 SMTP-путь через Mailpit и атомарную постановку заданий; при появлении Notifications перенести/переиспользовать транспорт через согласованный интерфейс, не переносить правила токенов. Служебные письма не зависят от предпочтений маркетинговых/обычных уведомлений. В A только синтетические адреса и Mailpit. Письма на русском; адресат и link формируются сервером; без пароля и лишних PII. Сбой SMTP не отменяет созданный аккаунт или смену Email; HTTP 202 означает принятие, не доставку. Повтор возможен через resend, ошибка диагностируется безопасно.

Алгоритм worker: в транзакции проверить, что операция ещё актуальна, account/security_version/status подходят, deadline не истёк, и текущая попытка имеет право выполнения согласно механизму fencing FND-08. Увеличить delivery_attempt, выпустить новый случайный токен, сохранить только hash + issued/expires, commit. Затем отправить SMTP вне транзакции. Завершение попытки обновляет delivery_state условно по operation_id + delivery_attempt; устаревшие задачи не могут перевыпустить/отозвать токен новой операции или перезаписать её статус. При новом retry той же актуальной операции выпускается новая ссылка (старая недействительна); если ссылка уже использована — retry no-op. SMTP может доставить письмо дважды/не по порядку, exactly-once не обещаем; действительна только последняя актуальная ссылка. Проверить crash после commit до send и после send до ack, resend vs worker, блокировку/смену Email, stop/restart. Повтор: до 3 попыток всего, задержки 30/120 с, timeout SMTP 10 с, без retry после deadline, permanent failure завершить; уточнить совместимость с существующим queue API. Raw token только в памяти worker/письме, не в job args, БД или логах. Для письма на старый Email после смены допустим минимальный PII payload в защищённой очереди, удалить его после завершения/истечения; никаких токенов. Mailpit содержит реальные для demo ссылки: loopback, очистка писем с истёкшими ссылками/при удалении и перед публичной публикацией материалов. Не включать Mailpit в долгосрочные backup.

Допуск к SMTP для любого письма аккаунта, включая уведомление на прежний Email, регистрируется в PostgreSQL перед вызовом SMTP. В короткой транзакции worker блокирует ту же строку аккаунта, что и при переводе в `deleting`, проверяет состояние и сохраняет незавершённую попытку с UUID аккаунта и ID попытки. С момента commit попытка учитывается как начатая, даже если worker ещё не открыл SMTP-соединение. Каждый повтор получает отдельный допуск по тем же правилам. Если аккаунт уже `deleting` или отсутствует, worker не получает допуска. SMTP выполняется вне транзакции. Worker закрывает попытку только по исходу, который подтверждает запись письма в Mailpit или окончательный отказ без последующей записи. В IDN-07 проверить семантику ответа на закреплённой версии Mailpit. При тайм-ауте, потере ответа или падении worker отметка остаётся незавершённой до подтверждения остановки по §10.

## 7. HTTP API и UX

Префикс `/api/v1`. JSON DTO, extra=forbid на входе (включая nested), generated TypeScript обновлять штатно. Для всех Identity ответов no-store. Полномочия: G — действительная гостевая сессия; A — active account любой роли; C — active Client; D — active Admin; B — bootstrap по §5.3. G/A и CSRF требуются для POST с токеном; reset/verify/invite выполняются как G (при наличии авторизации UI предлагает сначала выйти); Email change confirm — A. Публичный GET каталога не требует bootstrap. API не возвращает token_hash/password_hash/security_version/CSRF других сессий. `password`/`current_password`/`new_password` — секреты, redaction в validation errors обязательна.

| Task | Method / path | Actor | Body / query | Success |
| --- | --- | --- | --- | --- |
| IDN-02 | POST `/auth/bootstrap` | B | `{}` | 200 SessionContext + cookie при необходимости |
| IDN-02 | POST `/auth/login` | G/A | email, password | 200 SessionContext + новая cookie |
| IDN-02 | POST `/auth/logout` | A | `{}` | 204 + clear cookie |
| IDN-02 | GET `/auth/me` | A | — | 200 AccountProfile |
| IDN-03 | POST `/auth/register` | G | email, password, consent_version, consent_accepted=true | 202 generic accepted |
| IDN-03 | POST `/auth/verify-email` | G | token, password | 204 |
| IDN-03 | POST `/auth/resend-verification` | G | email | 202 generic accepted |
| IDN-04 | POST `/auth/forgot-password` | G | email | 202 generic accepted |
| IDN-04 | POST `/auth/reset-password` | G | token, new_password | 204 |
| IDN-05 | PATCH `/account/profile` | A | first_name?, last_name?, phone? | 200 AccountProfile |
| IDN-05 | POST `/account/change-password` | A | current_password, new_password | 204 + clear cookie |
| IDN-05 | POST `/account/change-email` | A | current_password, new_email | 202 accepted |
| IDN-05 | POST `/account/confirm-email` | A | token | 204 + clear cookie |
| IDN-06 | GET `/admin/users` | D | role?, status?, q?, offset=0, limit=25 (1–100) | 200 {items,total,offset,limit} |
| IDN-06 | POST `/admin/users` | D | email, role=agent/admin | 201 AdminAccount (pending) |
| IDN-06 | POST `/admin/users/{id}/resend-invitation` | D | `{}` | 202 accepted |
| IDN-06 | PATCH `/admin/users/{id}/role` | D | role=agent/admin | 200 AdminAccount |
| IDN-06 | POST `/admin/users/{id}/block` | D | `{}` | 200 AdminAccount |
| IDN-06 | POST `/admin/users/{id}/unblock` | D | `{}` | 200 AdminAccount |
| IDN-06 | POST `/auth/accept-invitation` | G | token, new_password, consent_version, consent_accepted=true | 204 |
| IDN-07 | DELETE `/account` | C | current_password, confirm=true | 204 при завершении или 202 при принятом, ещё незавершённом удалении; clear cookie |

`AccountProfile`: id, email, email_verified (bool), role, first_name, last_name, phone. `SessionContext`: kind=guest/account, account (null или AccountProfile), csrf_token. `AdminAccount`: id, email, role, status, first_name, last_name, email_verified, created_at, updated_at; телефон не нужен в списке. Admin list: стабильный created_at DESC,id DESC; q — ограниченная длина (100), поиск по Email/имени, параметризованный LIKE с escape. `accepted` = `{ "accepted": true }`. Profile GET использует `/auth/me`. Удаление DELETE body проверить через proxy/Fetch/OpenAPI в SPK-07; при несовместимости согласовать action POST, не менять контракт молча. Не возвращать приватную информацию через GET query.

Ошибки через существующий RFC 9457 `application/problem+json`, `code`, `trace_id`. Безопасные ошибки полей относятся к контрактам Identity, базовый ответ Foundation их не содержит. 400 malformed (`BAD_REQUEST`, код Foundation); 401 `AUTH_REQUIRED`/`INVALID_CREDENTIALS`; 403 `ACCESS_DENIED`, `CSRF_FAILED`, `EMAIL_NOT_VERIFIED`, `ACCOUNT_BLOCKED` (последние два только после доказанного знания пароля); 404 `RESOURCE_NOT_FOUND`; 409 `STATE_CONFLICT`, `EMAIL_UNAVAILABLE` (только authorized/Admin), `LAST_ACTIVE_ADMIN`; 422 `VALIDATION_ERROR`, `WEAK_PASSWORD`, `INVALID_OR_EXPIRED_TOKEN`; 429 `RATE_LIMIT_EXCEEDED` + Retry-After; 503 `SERVICE_UNAVAILABLE`. Переиспользовать существующие общие коды Foundation; не переименовывать их. Повтор block/unblock/role=текущая — безопасный no-op после проверки actor и ограничений. Повтор удаления с отозванной сессией — 401 без изменений; внутренний повтор идемпотентен. Не сообщать об успешном удалении при 202.

**Frontend:** существующий App Router/FSD, формы RHF + Zod после утверждения/проверки версий; browser typed Fetch, server Fetch для SSR. `/login`, `/register`, `/verify-email`, `/forgot-password`, `/reset-password`, `/accept-invitation`, `/confirm-email`, `/account/profile`, `/agent/profile`, `/admin/profile`, `/admin/users`; layouts с серверным guard, редиректы только локальные allowlisted paths, без open redirect. После login — безопасный исходный маршрут или профиль по роли. Pending UI объясняет verification/resend без раскрытия аккаунта; generic recovery и registration response; формы показывают loading/error/success на русском, disabled double submit, доступные labels, paste. Токены не передавать в аналитические события. Профиль показывает подтверждённый Email и отдельные действия смены пароля/Email. Admin list с пагинацией/фильтрами и явным подтверждением block/role; нет редактирования произвольных полей. Delete: отдельное предупреждение о необратимости, текущий пароль, confirm; 202 — принятие, не завершение. Удалять приватный query cache и прекращать защищённые запросы при logout/401/изменении роли/удалении; новые данные получать по новой session.

## 8. Аудит и минимизация данных

Security audit в PostgreSQL: login success/failure, подозрительные rate-limit события (ограничить объём), CLI Admin, staff creation/activation, block/unblock, role changes, password/email changes, deletion requested/completed, подтверждение согласия (версия и время, без копии текста). Критические успешные административные мутации и их audit — одна транзакция. Неуспешные login/denials аудитировать отдельной транзакцией, не терять при rollback; не писать каждое невалидное обращение без лимита. Access audit не предоставляет возможность чтения чужих диалогов. Нет UI редактирования audit; хранить 90 дней, логи 30 дней. Trace ID для корреляции; не логировать пароли, хеши, raw session/CSRF/reset tokens, полные headers/body, Email/phone и текст писем. Для неизвестных аккаунтов не сохранять raw Email; сетевой сигнал минимизировать (HMAC при необходимости). Admin API не возвращает audit как часть списка пользователей.

Согласие: version + timestamp, явное `consent_accepted=true` при регистрации/принятии приглашения; текущую версию валидировать backend, текст локального demo хранить в репозитории. CLI — запись версии и подтверждение оператором. Это не готовое юридическое основание обработки реальных данных; финальные тексты/правовые основания OD-10 до применимого запуска. Перенос диалога и deletion — отдельные явные действия, не включать их в согласие по умолчанию. Не собирать маркетинговые согласия и fingerprinting.

## 9. Guest identity и будущий transfer (OD-04/06)

Guest ID — внутренний UUID гостевой сессии, не bearer secret. Отдельная cookie и CSRF, absolute 7 дней/idle 24 ч. Создавать лениво для защищённой от CSRF гостевой мутации; обычный каталог не требует записи в БД. Guest dialog — один текущий, TTL 24 ч после активности; историю и долгосрочный профиль не предоставлять. Субъект гостевой квоты = guest ID + независимый сетевой контроль (точные AI quotas в AIM-01/02); смена cookie не обходит global budget. Не привязывать гостевые заявки по Email автоматически.

AIC-07 добавляет проверяемый transfer handoff: при фактическом создании нового Client связать registration attempt с исходным guest ID сервером, после verification и первого login доказать владение исходной гостевой cookie (тот же браузер) до её отзыва. Выдать ограниченное одноразовое разрешение, привязанное к новому аккаунту, новой auth session и текущему guest dialogue; срок не позже исходных guest/dialog TTL. Не выдавать разрешение для существующего аккаунта, повторной регистрации, другого браузера без доказательства владения или Staff. Предложить пользователю transfer/decline; перенос только по отдельному CSRF-protected подтверждению, атомарно проверить owner/consent/expiry и сменить владельца один раз. После отказа/expiry/revoke очистить разрешение; исходный гостевой контекст не становится доступным через старую cookie. Не переносить pending actions/подтверждения и guest quota автоматически. A02 не создаёт таблицы AI или handoff заранее; точные schema/API, очистка checkpoints и конкурентные проверки — AIC-07/SPK-09.

## 10. Удаление, retention и восстановление

**Решение OD-04/10 (2026-12-03).** HTTP 202 допустим после надёжной записи намерения в независимый журнал и commit состояния удаления в PostgreSQL. После записи намерение необратимо. Финализация требует подтверждённой записи журнала.

| Категория | Политика фазы A |
| --- | --- |
| Auth/guest sessions и account tokens | Не действуют сразу по expiry/revoke; физическая очистка за 24 ч |
| Pending Client / Staff invitation | Deadline 7 дней от создания; cleanup за 24 ч, без продления срока resend |
| Rate-limit buckets | Cleanup за 24 ч после окна |
| Guest dialogue | 24 ч после активности (AIC-07) |
| Логи / security audit | 30 / 90 дней |
| Backup DB+S3 | 30 дней; защищённый доступ, изолированное восстановление |
| История Client | До удаления пользователем, с применимой политикой хранения |
| Deletion ledger | Не меньше срока существования последнего снимка, способного вернуть удалённые данные |

Периодическая cleanup job через существующий worker; безопасные batch DELETE по deadlines, повтор идемпотентен, не блокировать login надолго. Если worker остановлен, доступ всё равно проверяет deadline. Неактивированные аккаунты после deadline не активировать даже до cleanup. Удаление Client — необратимо, без grace period. Staff — block, окончательная политика отложена.

**IDN-07 / порядок удаления:**

1. **Подготовка в БД.** После проверки текущего пароля, CSRF и явного подтверждения в транзакции повторно проверить active Client, сессию и версию под блокировкой аккаунта. Установить `deleting`, отозвать сессии и токены, записать `account_deletions` с исходным `requested_at` и событие аудита. Commit исключает дальнейший доступ клиента. Запись об удалении с тем же UUID используется при каждом внутреннем повторе.
2. **Надёжная запись вне транзакции.** В отдельном persistent volume Compose хранить один неизменяемый файл на UUID аккаунта. Содержимое — исходное время запроса. Принадлежность окружению проверять по метаданным журнала. Ограничить доступ к тому и копиям. Записать временный файл в том же каталоге, выполнить fsync файла, атомарно опубликовать без перезаписи и выполнить fsync каталога. При совпадении данных повторно выполнить fsync файла и каталога перед подтверждением записи. Конфликт или нечитаемая запись блокируют подтверждение и финализацию. Внешние операции выполняются без открытой транзакции БД.
3. **Подтверждение и возобновление.** После надёжной записи в новой транзакции повторно сверить состояние удаления и атомарно поставить задачу финализации через существующую очередь. Одновременно зафиксировать постановку в записи удаления, чтобы повтор не создавал второе задание. Повторы используют один UUID, условные переходы состояния и идемпотентную обработку задания. После commit вернуть `202` и очистить cookie. `204` допустим при подтверждённой финализации. При сбое до записи журнала аккаунт остаётся `deleting`, ответа `202` нет. Существующий worker периодически сверяет незавершённые записи БД и дописывает журнал. При сбое после публикации файла worker повторно подтверждает запись и продолжает с commit постановки задачи. Сбой БД или потеря HTTP-ответа не отменяют сохранённого намерения. Если после восстановления строки БД нет, журнал заново инициирует удаление по UUID.
4. **Финализация.** Проверить надёжную запись журнала. После commit `deleting` новые попытки SMTP запрещены. Дождаться определённого исхода всех ранее допущенных попыток, включая письма на прежний Email. Истечение lease очереди, тайм-аут клиента и отзыв токена не доказывают, что Mailpit больше не примет письмо. При неопределённом исходе оператор изолирует SMTP-вход локального Mailpit, останавливает все отправляющие worker и завершает или надёжно прерывает обработку уже принятых SMTP-соединений. После этого проверить, что нет отложенной записи в почтовое хранилище, и только тогда закрыть неопределённые попытки. Если остановку подтвердить нельзя, сохранить `deleting` и оставить `completed_at` пустым. После остановки отправок выполнить финальную очистку Mailpit и подтвердить отсутствие писем аккаунта, включая письма на прежние адреса. Если адресную очистку подтвердить нельзя, оператор может очистить выделенный синтетический Mailpit целиком. Затем через application layer удалить данные Identity, аккаунт, сессии и токены, обезличить ссылки аудита и очистить связанные PII в заданиях в рамках политики. Установить `completed_at` только после всех обязательных эффектов. Ожидание, остановка SMTP и очистка Mailpit выполняются вне транзакции БД. Повтор безопасен по UUID. Отсутствие аккаунта не отменяет очистку связанных записей.
5. При появлении владельцев данных добавить их операции удаления в композиции (без циклических импортов); IDN-08 завершает orchestration и доказательства: Clients — favorites/preferences delete; AI Consultant — conversations/messages/checkpoints/pending actions delete; Notifications — каналы/настройки/персональные доставки delete; Requests — допустимая история anonymized, контакты и свободный текст проверены, связи/назначения сохраняются только по согласованной политике; AI Management — usage anonymized; аудит минимизирован. Не считать межмодульное удаление завершённым при ошибке одного владельца; не оставлять доступным удаляемый аккаунт. Точные FK и правила допустимой бизнес-истории согласовать в REQ-01/IDN-08, внешние LLM копии — до соответствующего подключения. Не обещать удаление писем из внешнего почтового ящика пользователя.

**Ручное восстановление.** Оператор останавливает доступ пользователей и всех писателей, включая worker и отправителей SMTP. До обработки снимка оператор подтверждает, что независимый журнал этого окружения покрывает все подтверждённые намерения удаления и все надёжно записанные маркеры состояния безопасности к моменту остановки записи. Для локального MVP основанием служит исходный том журнала с подтверждённой непрерывностью хранения, который не откатывали и не подменяли, либо копия, сверенная с исходным журналом после остановки записи. Для копии требуется подтвердить, что после сверки новые записи не принимались. Backup manifest, совпадающий контрольный хеш и целостность старой копии сами по себе не подтверждают её актуальность. Если происхождение, полноту или актуальность нельзя подтвердить независимо от старого снимка PostgreSQL/S3, доступ остаётся закрытым.

1. В изолированном окружении восстановить согласованную пару PostgreSQL и S3, подключив подтверждённый журнал без его отката. Обработать все записи журнала через владельцев данных, в том числе если строки удаления в БД нет или снимок считает удаление завершённым. Подготовленные операции из снимка без записей журнала провести через шаги 2–4 протокола удаления.
2. Инвалидировать старые auth/guest sessions, одноразовые токены и задания security mail. Очистить кэши и локальный Mailpit после подтверждённой остановки отправок по шагу 4 протокола удаления. Подтвердить отсутствие подлежащих удалению данных.
3. После отзыва прежних сессий и токенов сверить маркер состояния безопасности каждого уцелевшего аккаунта с независимым журналом. При точном совпадении и отсутствии незавершённого изменения действуют восстановленные статус, роль, пароль и подтверждённый контакт. Аккаунт без совпадения или без маркера остаётся заблокированным для login, recovery, выдачи сессий и приватных операций. Разблокировка возможна после независимой проверки личности и полномочий, установки новых учётных данных и подтверждения контакта через тот же протокол записи. Email из неподтверждённого состояния не используется для восстановления доступа.
4. После подтверждения полноты обеих частей журнала, обработки удалений, отзыва сессий и изоляции несовпавших аккаунтов разрешить обслуживание подтверждённых аккаунтов. Исходная PostgreSQL для этого не требуется. Оператор фиксирует основания допуска без учётных данных и контактов. Если подтверждённого active Admin нет, доверенный локальный оператор в изолированном окружении создаёт через защищённую интерактивную CLI нового Admin с новым UUID, уникальным Email и новыми учётными данными. Применяется тот же протокол журнала с подтверждением контакта оператором и записью аудита. Под общей блокировкой инварианта Admin повторно проверить отсутствие доступного подтверждённого Admin перед подготовкой и перед активацией. CLI не восстанавливает старые аккаунты, не меняет чужие роли и недоступна по HTTP.

**Маркеры состояния безопасности (OD-04/10).** На томе журнала удаления хранить в отдельном каталоге последний надёжно записанный маркер каждого аккаунта. Единственные данные записи — UUID аккаунта и уникальный ID изменения. PostgreSQL хранит ID, применённый вместе с соответствующим состоянием безопасности, и маркер незавершённого изменения. В охват входят создание, блокировка и разблокировка, смена роли, установка или смена пароля и подтверждение или смена подтверждённого контакта. Записи не содержат паролей, хешей, контактов или профилей. Критические изменения проходят три шага:

1. Под блокировкой аккаунта зарезервировать новый ID и исходный применённый ID. Зафиксировать незавершённое изменение в PostgreSQL, закрыв доступ до завершения. Пока журнал не записан, изменение состояния не применяется. Для создания зарезервировать UUID без выдачи доступа.
2. Вне транзакции БД обновить запись журнала атомарно с проверкой исходного ID под исключительной файловой блокировкой для этого UUID. Для создания требуется отсутствие записи. Повтор с тем же новым ID подтверждает существующую запись после fsync файла и каталога. Устаревший повтор не может затереть новый ID. Использовать fsync и атомарную публикацию на томе журнала удаления.
3. В новой транзакции проверить резервирование под блокировкой, атомарно применить новое состояние и ID, отозвать несовместимые сессии и токены и снять отметку незавершённого изменения. Успех возвращать после commit. Сбой до записи журнала оставляет старое состояние и закрытый доступ на незавершённой операции. Сбой между журналом и commit даёт несовпадение ID. Повтор может завершить только то же проверенное изменение, если исходная команда и её результат надёжно связаны с зарезервированным ID. При потере этой связи новый ввод не привязывается к старому ID. Если безопасно повторить его невозможно, оставить аккаунт закрытым и выполнить подтверждённое восстановление личности и полномочий с новым ID. При таком восстановлении исходным для проверки записи служит подтверждённый текущий ID журнала. Не присваивать ID из журнала прежнему состоянию и не откатывать журнал к ID из БД.

Полнота и актуальность маркеров подтверждаются так же, как для журнала удаления. Для каждого существующего аккаунта хранится последний маркер. Для удалённых аккаунтов запись можно убрать после завершения удаления и выбытия снимков, способных вернуть аккаунт. Запись об удалении имеет приоритет при восстановлении.

**Распределение реализации.** IDN-02 вводит проверку доступа при незавершённом изменении и маркер для первого CLI Admin. IDN-03 применяет протокол к регистрации и верификации. IDN-04 покрывает сброс пароля, IDN-05 — смену пароля и подтверждённого контакта, IDN-06 — создание и активацию Staff, блокировку, разблокировку и смену роли. IDN-07 реализует сверку при восстановлении и аварийный режим CLI, IDN-08 подключает владельцев межмодульных данных. Полная проверка восстановления относится к QLT-06.

**Хранение и ограничения.** Вести инвентарь снимков PostgreSQL и S3 и указывать окружение и состояние журнала в backup manifest. Хранить актуальную защищённую копию журнала отдельно от снимков. Удалять запись журнала только после завершения удаления и подтверждения, что ни одна доступная резервная копия больше не может вернуть эти данные. Очистка журнала не должна пересекаться с восстановлением. Технический максимум хранения backup в A — 30 дней, включая время жизни всех копий, если не согласовано исключение. Отдельный локальный том защищает от отката снимков. Если после потери тома сохранилась только копия без независимого подтверждения актуальности, восстановленное окружение остаётся закрытым. Пригодность атомарной публикации и fsync на фактической Compose/Windows среде проверяется в IDN-07. Без подтверждения надёжности выдача `202` и финализация блокируются. Межмодульная обработка относится к IDN-08, полная проверка восстановления — к QLT-06.


OD-10: сроки и согласия выше применимы только к синтетической локальной фазе A. Законодательство Беларуси, обязательное хранение заявок/служебных данных, правовые основания и внешняя обработка требуют отдельной проверки до применимого запуска; юридическая политика не утверждена этим документом.

## 11. SPK-07 — Sessions, Cookies, CSRF & Next SSR

**Статус:** PASSED после успешного CI и merge IDN-02. Локальные результаты IDN-02 зафиксированы в [SPK-07](../TECHNICAL_SPIKES.md#spk-07--sessions-cookies-csrf--next-ssr). Повтор SSE/revalidation в AIC-04. Проверять существующий same-origin путь FND-06, не заменять proxy заранее. Минимальный вертикальный срез с синтетическими аккаунтами/гостем и test-only guarded endpoint или фактическим `/auth/me`; переиспользовать успешные проверки в постоянных tests. Реальный PostgreSQL/Testcontainers, Compose production Next + hybrid dev, HTTPX/curl и Playwright Chromium; не только ASGI mocks. HTTPS cookie policy проверить на тестовом HTTPS origin или явно отложить реальную TLS-проверку до B (атрибуты/config проверяются в A).

| ID | Проверка / критерий |
| --- | --- |
| SPK-07-01 | Browser same-origin POST bootstrap/login → отдельные Set-Cookie корректно проходят Next proxy; правильные Path, SameSite, HttpOnly, Secure/имена по окружению; JS не читает auth/guest ID. |
| SPK-07-02 | Next SSR без JS получает только cookie текущего запроса; два browser context A/B, приватные SSR/HTML/RSC, navigation/back и reload не смешивают аккаунты; no-store. |
| SPK-07-03 | Origin+CSRF: отсутствующий/чужой/null Origin, отсутствующий/неверный/чужой token, login CSRF и guest POST отклонены; bootstrap cross-origin отклонён; валидный запрос проходит. |
| SPK-07-04 | Fixation: новая auth cookie/CSRF после login, старые guest/previous session не дают auth; logout, revoke и смена роли действуют для replay и второго процесса; old auth token не принимается. |
| SPK-07-05 | Absolute/idle TTL на границе, last_seen monotonic; истёкший ID не воскресает после повторного запроса; Guest не получает права Client; DB outage fail closed. |
| SPK-07-06 | Trusted proxy headers: forged forwarded-for/Host/Proto не обходят Origin/rate-limit; реальный сетевой сигнал либо документированный peer fallback; Compose и hybrid dev. |
| SPK-07-07 | Проверка DELETE JSON forwarding + безопасные RFC 9457 ошибки без credentials; SSR не теряет cookies, клиентские мутации не требуют Server Actions. |

Сохранить версии, конфигурацию, команды, commit, test IDs, observed status/header checks (секреты редактировать) в `docs/TECHNICAL_SPIKES.md`; применимый CI/независимый review. SPK-07 PASSED только после всех применимых проверок; несовместимость — BLOCKED и согласование минимальной альтернативы. Argon2id benchmark из §5.1 — дополнительная проверка IDN-02, не заменяет SPK-07. В AIC-04 повторно проверить отзыв полномочий во время SSE, прекращение защищённого вывода и revalidation перед confirm/commit; интервалы/контракты SSE определяет AI design.

## 12. Acceptance, test plan и traceability

Позитивные, негативные и конкурентные проверки на реальном PostgreSQL; unit для policies/expiry/validation, integration для DB/queue/HTTP, component/E2E для UI. Использовать текущие CI и TESTING.md. Целевой branch coverage критической бизнес-логики ≥80% (не всех generated/ORM файлов); критический scope фиксировать в TESTING.md. Не заменять поведенческие проверки процентом. ID тестов ниже — устойчивые группы сценариев, конкретные test names фиксирует Codex. Независимый review auth/access, конкурентности и удаления обязателен по AGENTS.md §7 до DONE соответствующей реализации.

| Test group / task | Критерии реализации и проверки | Traceability |
| --- | --- | --- |
| IDN-T01 / IDN-02 | SPK-07; пароль/Unicode/NFC/blocklist/rehash; CLI Admin идемпотентен; login/logout, разные устройства, revoked/expired sessions, rate limit concurrency, dummy verify, DB failure, роль и deny by default, forged actor, IDOR на границе | FR-AUTH-02/04; BR-03; UC-07; AC-06/09/13/14/15/23 |
| IDN-T02 / IDN-03 | Регистрация только Client, UNIQUE race, одинаковый публичный ответ, pending ограничен, password proof при verification; expired/replayed/wrong purpose; resend инвалидирует старый; Mailpit реальное письмо; enqueue rollback, retry/fencing/crash, no secrets | FR-AUTH-01/08; BR-02; UC-07; AC-06/09/15/23 |
| IDN-T03 / IDN-04 | Recovery для active, одинаковый ответ, rate limit; 2 параллельных reset — один эффект; прежний пароль/сессии недействительны; токен не логируется; rollback не расходует токен | FR-AUTH-03; UC-07; AC-06/09/23 |
| IDN-T04 / IDN-05 | Только свой профиль, PATCH/NULL/validation, mass assignment; change password/email с reauth, old Email до confirm, конфликт UNIQUE, чужая auth session, токен от старой версии, отзыв сессий; UI | FR-AUTH-07; UC-12; AC-07/23 |
| IDN-T05 / IDN-06 | Admin list/create/invite/activate; self-block/self-role denied, Client↔Staff denied, staff without Admin denied; block/unblock and replay, конкурентные понижения/блокировки сохраняют active Admin; audit atomic, stale actor rejected | FR-AUTH-04/05/06; BR-02/03; UC-16; AC-06/09/15/23/25 |
| IDN-T06 / IDN-07 | Проверка пароля, явного подтверждения, CSRF, владельца и роли, немедленного отзыва сессий. Отказ записи до 202, сбой БД после надёжной записи и до постановки задания, повтор записи и финализации, проверка фактического удаления, сроков очистки и минимизации аудита. Параллельное удаление и SMTP: новая попытка не получает допуска, ранее допущенные попытки до отправки и после приёма письма учитываются до подтверждённого исхода, в том числе для прежнего Email. При тайм-ауте или падении worker `completed_at` отсутствует до подтверждённой остановки. После финальной очистки Mailpit и возобновления worker отложенная попытка не создаёт письмо. Восстановление Identity из снимка до запроса с обязательным применением подтверждённого журнала. Удалённый аккаунт недоступен. Повреждённая, неполная или целая устаревшая копия журнала оставляет доступ закрытым. | FR-AUTH-09; BR-24; UC-12; AC-07/23 |
| IDN-T07 / AIC-07 | Guest proof, новый Client + новая session, согласие/отказ, expiry, replay, ownership, очистка; отдельные AI тесты | FR-AI-16; UC-07; AC-09 (интеграционная граница) |
| IDN-T08 / IDN-08, QLT-06 | Межмодульное удаление, сбой владельца, идемпотентный повтор и ограничения внешних провайдеров. Полное ручное восстановление PostgreSQL и S3 с обязательным применением журнала до открытия доступа. Целая, но устаревшая копия журнала без подтверждения актуальности блокирует открытие. Снимок до блокировки аккаунта, понижения роли, смены пароля или смены Email: отзыв сессий сам по себе не открывает login, recovery или приватные API. Проверить каждый тип критического изменения, падение до записи журнала и между записью и commit, устаревший повтор, снимок с незавершённой операцией и совпадающим ID, отсутствующий или несовпадающий ID. Без исходной БД после обработки удалений совпавшие аккаунты обслуживаются по сохранённой роли и статусу, для остальных вход и recovery закрыты, в том числе по Email из снимка. Проверить локальный bootstrap нового Admin при отсутствии подтверждённых Admin и отказ при наличии такого Admin, включая параллельный запуск. | FR-AUTH-09; NFR-SEC-03/11; BR-24; AC-07/23/24 |

**Полный набор Traceability IDN-01 по ROADMAP (не означает выполнение требований):**

- FR: FR-AUTH-01, FR-AUTH-02, FR-AUTH-03, FR-AUTH-04, FR-AUTH-05, FR-AUTH-06, FR-AUTH-07, FR-AUTH-08, FR-AUTH-09.
- NFR: NFR-OBS-04, NFR-OBS-05, NFR-SEC-01, NFR-SEC-02, NFR-SEC-03, NFR-SEC-04, NFR-SEC-05, NFR-SEC-10, NFR-SEC-11.
- BR: BR-02, BR-03, BR-24. UC: UC-07, UC-12, UC-16. AC: AC-06, AC-07, AC-09, AC-13, AC-14, AC-15, AC-23, AC-25.
- ADR: ADR-13, ADR-14, ADR-20, ADR-21, ADR-33, ADR-36, ADR-44, ADR-71, ADR-73, ADR-74, ADR-75, ADR-77, ADR-81, ADR-99.

**Threat model:** credential theft/replay/fixation → Argon2id, token hash/TTL, revoke (§5–6/T01–03); CSRF/XSS/cache leakage → Origin+synchronizer, HttpOnly/no-store/safe UI (§5/T01); BOLA/mass assignment/privilege escalation → trusted actor, allowlists, resource checks (§2/4/7/T04–05); brute force/DoS/enumeration → PostgreSQL buckets, bounded KDF, generic response (§5–6/T01–03); concurrency/race → UNIQUE, locks, CAS, fencing, atomic audit (§2–6/T01–05); PII/restore → minimal records, independent ledger, fail closed (§8–10/T06/08). TLS/HSTS, public staff TOTP и отдельная public demo isolation — B, не обещание сертификации.

**IDN-01 Acceptance:** дизайн согласован владельцем. Сроки, действия, схема/API/UX, threat model, план SPK-07 и группы тестов зафиксированы. В §10 зафиксированы согласованные уточнения по трём замечаниям независимого ревью. Владелец принял дизайн 2026-12-03 и подтвердил закрытие всех замечаний независимого ревью на `6bef1f4`. Статус DONE вступает в силу после успешного CI и merge. DESIGN review не требует production-кода или успешного SPK-07 заранее. SG-A02 требует всех IDN-01–07 DONE, успешного SPK-07, реального SMTP, проверок Identity и независимого review; AC-06 и применимые части AC-07/15/23. AC-09/13/14 и полное AC-07 проверяются в соответствующих будущих модулях. Не объявлять весь FR закрытым по одному дизайну.

## 13. Открытые решения и передача Codex

| OD | Состояние в границах Identity | Остаток |
| --- | --- | --- |
| OD-01 | Предлагаемый физический ERD/API §3/7, утверждённая архитектура; условность SPK-07 и версии/параметры KDF | Фактические версии и compatibility IDN-02; остальной ERD в DESIGN владельцев |
| OD-04 | Согласованы роли, контакты, сессии, гостевые сроки, lifecycle, необратимое удаление Client, блокировка Staff | Детали transfer AIC-07, привязки/retention заявок REQ-01, служебная история и полный deletion IDN-08 |
| OD-05 | Служебный Email, token purpose/TTL, подтверждение контактов, доставка §6 | Бизнес-уведомления/Telegram/каналы в NTF-01 и последующих задачах |
| OD-06 | Guest identity, auth buckets и ограничения §5/9; точные стартовые числа проверяются IDN-02 | AI budget, quotas staff, guest requests, partial usage — AIM/REQ |
| OD-10 | Техническая локальная privacy policy, сроки, согласие, независимый журнал и обязательный replay §8/10 | Подтверждение ledger IDN-07; политика реальных данных/провайдеров, правовая проверка до применимого запуска, IDN-08/B |
| OD-11 | Маршруты, состояния форм, API, pagination §7 | Визуальный дизайн/доступность — в реализациях, прочие UX в DESIGN владельцев |

Согласованный дизайн включает DTO и коды ошибок, pending deadlines, проверку знания пароля при verification, инварианты ролей и статусов, блокировки, стартовые rate limits и KDF, имена cookie, resend invitation, схему удаления и worker cleanup. Гарантия сохранения принятого удаления и порядок восстановления зафиксированы в §10. Эксплуатационные настройки уточняются по измерениям с фиксацией evidence. Существенные изменения контрактов и ADR согласовываются с владельцем. IDN-02 — отдельная задача после DONE IDN-01.

## 14. Официальные технические источники

Проверены 2026-12-03 для выбранных механизмов (не заявление о полной NIST/ASVS compliance и не выбор новых версий пакетов):

- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/) — длина, blocklist, нормализация и парольная политика.
- [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi Choosing Parameters](https://argon2-cffi.readthedocs.io/en/stable/parameters.html) — Argon2id и проверка параметров на оборудовании.
- [OWASP Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — ротация/expiry, cookies, synchronizer token и Origin.
- [OWASP Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reauthentication, uniform errors, одноразовый recovery.
- [Next.js cookies](https://nextjs.org/docs/app/api-reference/functions/cookies), [fetch](https://nextjs.org/docs/app/api-reference/functions/fetch) — SSR и явное no-store; совместимость закреплённой версии и proxy проверяет SPK-07.

Конкретные сроки, роли, endpoints, TTL, лимиты, retention, queue/ledger и UX — решения Real Estate AI, а не значения, предписанные перечисленными источниками.
