# Локальное развёртывание

## Identity

Для локального HTTP используйте точный origin из `REA_IDENTITY_ORIGIN`.
По умолчанию это `http://127.0.0.1` с портом frontend. Если frontend открыт
как `localhost`, укажите этот же host в настройке backend. При включении
`REA_IDENTITY_SECURE` задайте HTTPS origin и отдельный секрет
`REA_IDENTITY_RATE_KEY` в backend. В синтетической локальной среде доступно
значение из `.env.example`. Сетевые лимиты используют TCP peer процесса
FastAPI. В Compose запросы через Next.js разделяют bucket его контейнера,
поэтому данная конфигурация рассчитана только на локальную среду.

CLI первого Admin запускается из терминала после миграций:

```sh
docker compose run --rm backend /app/.venv/bin/python -m real_estate_ai.modules.identity.cli
```

Используйте Linux-контейнер и при гибридном запуске на Windows. CLI вводит
пароль без эха, сохраняет security marker на отдельном томе
`security-ledger` и после активации пишет событие в аудит. При сбое
между резервированием и активацией аккаунт остаётся закрытым.
Сохраните журнал и базу для сверки по протоколу восстановления.
[Протокол маркеров и восстановления](design/IDENTITY.md#10-удаление-retention-и-восстановление).

Регистрация и подтверждение Email пишут маркеры на тот же Linux-том.
Для этих операций в Windows используйте backend в Compose. Форма
регистрации использует версию локального согласия `local-demo-v1`.
Письма отправляет worker, используя `REA_SMTP_HOST` и `REA_SMTP_PORT`.
В Compose это `mailpit:1025`. Ссылка строится из `REA_IDENTITY_ORIGIN`
worker, который должен совпадать с origin backend. Используйте
синтетические адреса. Mailpit ограничивает возраст писем 24 часами.
Перед публикацией демонстрационных материалов удалите из Mailpit
письма с одноразовыми ссылками.

Worker каждый час очищает истёкшие неподтверждённые аккаунты, операции
верификации, протухшие и отозванные сессии, истёкшие rate-limit buckets
и записи security audit старше 90 дней. При остановке worker API
продолжает проверять сроки на каждом запросе. Если SMTP-попытка осталась
без определённого исхода, запись о ней сохраняется для сверки при удалении.

## Объекты S3

Compose запускает SeaweedFS 4.56 в режиме `weed mini` и создаёт закрытый
бакет `rea-objects`. Постоянный том `objectdata` хранит объекты и метаданные.
Backend обращается к S3 через отдельную сеть Compose. Учётная запись backend
ограничена чтением, записью и листингом одного бакета. На хосте доступен
только S3 по loopback. Admin UI, WebDAV и API управления IAM отключены.
Все интерфейсы `weed mini` слушают loopback контейнера, включая HTTP и gRPC
Filer, Master и Volume. В сеть Compose передаётся только S3 через TCP-реле
на порту 8333. Подпись S3 проверяет SeaweedFS.

Для гибридного режима запустите `docker compose up -d --wait object-storage`.
Backend использует порт `REA_S3_PORT` на `127.0.0.1`, если не указан
`REA_S3_ENDPOINT`. Пример в `.env.example` содержит синтетические значения.
Для локальных данных переопределите `REA_S3_ACCESS_KEY` и
`REA_S3_SECRET_KEY` в игнорируемом Git файле `.env`. Используйте буквы ASCII,
цифры, дефис или подчёркивание.

Адаптер передаёт объект одним PUT. Незавершённый запрос не оставляет
multipart-сессию. При потерянном ответе запись могла завершиться на сервере.
Вызывающая логика должна проверить метаданные по исходному ключу перед
повтором или очисткой. Используйте ключи, сгенерированные сервером, и
ограничивайте размер до передачи содержимого адаптеру.

## Резервное копирование и восстановление

Команды ниже одновременно воспроизводят SPK-04 в отдельных Compose-проектах
с синтетическими данными. Запускайте их в PowerShell из корня репозитория.
Требуются свободные порты 18333 и 18334, Python и uv по README, новые имена
Compose-проектов и новый каталог архива.

```powershell
$env:PYTHONPATH = 'backend/src'
$env:REA_S3_PORT = '18333'
docker compose --env-file .env.example -p rea-fnd07 up -d --wait object-storage
uv run --project backend --locked python backend/scripts/verify_storage.py seed
docker port rea-fnd07-object-storage-1
docker exec rea-fnd07-object-storage-1 netstat -lnt
docker compose --env-file .env.example -p rea-fnd07 stop object-storage
uv run --project backend --locked python backend/scripts/verify_storage.py outage

$backup = (New-Item -ItemType Directory -Force backups/fnd07-spk04).FullName
docker compose --env-file .env.example -p rea-fnd07 run --rm --no-deps --entrypoint /bin/sh -v "${backup}:/backup" object-storage -ec 'test ! -e /backup/objects.tar.gz && umask 077 && tar -czf /backup/objects.tar.gz -C /data .'

docker compose --env-file .env.example -p rea-fnd07 up -d --force-recreate --wait object-storage
uv run --project backend --locked python backend/scripts/verify_storage.py restart

$env:REA_S3_PORT = '18334'
docker compose --env-file .env.example -p rea-fnd07-restore run --rm --no-deps --entrypoint /bin/sh -v "${backup}:/backup:ro" object-storage -ec 'test -z "$(ls -A /data)" && tar -xzf /backup/objects.tar.gz -C /data'
docker compose --env-file .env.example -p rea-fnd07-restore up -d --wait object-storage
uv run --project backend --locked python backend/scripts/verify_storage.py restore
```

Архив включает весь остановленный том и служебные ключи SeaweedFS.
Храните его как приватные данные. Для восстановления используйте доверенный
архив и пустой том отдельного проекта. Для данных приложения, связанных с
записями PostgreSQL, нужен согласованный снимок обоих хранилищ без записей
на время резервного копирования.

После проверки остановите оба тестовых проекта через `docker compose down`
с соответствующим `-p`. Удаляйте тома и архив только после проверки, что
они принадлежат этому синтетическому прогону.

### Согласованная копия PostgreSQL и S3

Для локальной проверки используйте два изолированных Compose-проекта с
синтетическими данными. Укажите свободные loopback-порты для каждого проекта
и проверьте его имя и окружение перед командами. Положите в исходное
окружение объект с метаданными и строку PostgreSQL с его ключом и SHA-256.

1. Остановите все процессы, которые пишут в исходные PostgreSQL и S3,
   включая backend, worker и запущенные на хосте процессы. Оставьте
   PostgreSQL запущенным. Остановите `object-storage` и снимите архив
   `objects.tar.gz` по команде выше. До окончания копирования сохраняйте
   запрет на запись в оба хранилища.
2. Снимите и скопируйте дамп из исходного проекта. Здесь `$source` — его
   имя, а `$backup` — абсолютный путь к новому каталогу копии.

   ```powershell
   docker compose --env-file .env.example -p $source exec -T postgres sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/foundation.dump'
   docker compose --env-file .env.example -p $source cp postgres:/tmp/foundation.dump "${backup}/foundation.dump"
   ```

3. В целевом проекте `$target` с новыми томами сначала запустите только
   PostgreSQL. Убедитесь, что прикладные таблицы отсутствуют и `migrate`
   ещё не запускался. Восстановите дамп одной транзакцией.

   ```powershell
   docker compose --env-file .env.example -p $target up -d --wait postgres
   docker compose --env-file .env.example -p $target cp "${backup}/foundation.dump" postgres:/tmp/foundation.dump
   docker compose --env-file .env.example -p $target exec -T postgres sh -ec 'pg_restore --exit-on-error --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" /tmp/foundation.dump'
   ```

4. Восстановите `objects.tar.gz` в пустой том целевого проекта по команде
   выше, затем запустите `object-storage` и `migrate`. Сверьте обе
   ревизии Alembic и расширения PostgreSQL. Получите ключ из восстановленной
   строки, скачайте сам объект и сравните его метаданные и SHA-256. Дамп
   PostgreSQL тоже содержит приватные данные и хранится вместе с архивом
   S3 с ограниченным доступом.

## Очередь и локальная почта

Compose запускает отдельный worker из образа backend. Перед стартом
backend и worker сервис `migrate` выполняет обе команды Alembic по
порядку. У очереди отдельная таблица ревизий `alembic_version_queue`,
используются миграции из установленного пакета Procrastinate.

```powershell
cd backend
uv run --locked --env-file ../.env.example python -m alembic upgrade head
uv run --locked --env-file ../.env.example python -m alembic -n queue upgrade head
```

Для обновления версии Procrastinate остановите worker и процессы,
создающие задачи, сделайте резервную копию БД и примените новые служебные
миграции перед их запуском. Миграции библиотеки необратимы средствами
Alembic. Проверка обновления из SPK-03 описывает переход с 3.11.0 на 3.12.0.

В прикладной транзакции передавайте текущую `AsyncSession` в
`enqueue_in_transaction()`. Приложение завершает общую транзакцию после
сохранения данных и задачи. Передавайте в payload идентификаторы, поскольку
Procrastinate хранит параметры задач в БД и выводит их в логи.

Worker обновляет heartbeat каждые 5 секунд. При запуске и затем каждые
10 секунд он проверяет до 100 выполняющихся задач, для которых запись
worker пропала или её heartbeat старше 30 секунд. Восстановление применяет
стратегию retry задачи, включая лимит попыток и задержку. Для правил по типу
исключения потерю worker обозначает `WorkerHeartbeatExpired`. Если стратегия
не разрешает повтор, задача переходит в `failed`. Procrastinate применяет
переход под блокировкой строки. Worker записывает результат или retry,
только пока текущая попытка принадлежит ему и её номер совпадает.
Возможен повтор после сохранения эффекта. Для каждого обработчика нужен
устойчивый ключ идемпотентности. Этот механизм подтверждён для эффекта в
PostgreSQL. Доставка писем регулируется отдельным решением в OD-05.

Worker исполняет до двух заданий одновременно. Асинхронный обработчик
получает таймаут 30 секунд. Параметры retry задаются при регистрации
обработчика. Ежедневная очистка удаляет успешные задания старше семи дней.
Неуспешные задания сохраняются для диагностики.

Mailpit доступен на `http://127.0.0.1:8025/` и принимает SMTP на
`127.0.0.1:1025`. Для проверки из корня репозитория запустите
`docker compose up -d --wait mailpit`, затем
`uv run --locked --env-file .env.example --project backend python backend/scripts/verify_mail.py`.
Скрипт отправляет синтетическое сообщение через SMTP и проверяет
получателя и содержимое через локальный API Mailpit.
