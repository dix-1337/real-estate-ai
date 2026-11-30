# Локальное объектное хранилище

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
