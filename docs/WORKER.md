# Redis и воркер

[Назад к запуску](../README.md) · [Маршруты FastAPI](http://127.0.0.1:8000/docs) · [Проверки](TESTS.md)

Воркер — обычный второй процесс Python. Его точка входа находится в [backend/app/worker.py](../backend/app/worker.py). Он пользуется теми же настройками, SQLAlchemy и функциями обработки, что и FastAPI. Из новых библиотек во время работы нужна только `redis`. Сервер Redis запускается из образа `redis:7-alpine`.

## Обычный запуск с PostgreSQL из pgAdmin

1. В корне проекта выполните `docker compose up -d redis`. В [compose.yaml](../compose.yaml) открыт только локальный порт `127.0.0.1:6379`. Данные Redis сохраняются в Docker-том с AOF.
2. Выполните `.\venv\Scripts\python.exe -m alembic upgrade head`, затем запустите FastAPI и Vite по [инструкции](../README.md).
3. В отдельном окне из корня проекта выполните `.\venv\Scripts\python.exe -m backend.app.worker`. Стандартные настройки уже включают очередь. Вся тройка процессов должна работать одновременно.

| Параметр `.env` | Значение по умолчанию | Для чего нужен |
| --- | --- | --- |
| `DP_HOST`, `DP_PORT`, `DP_NAME`, `DP_USER`, `DP_PASSWORD` | Настройте под свою БД | Одинаковые для API и воркера |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Адрес Redis и номер его логической базы |
| `WORKER_ENABLED` | `true` | Фоновые задания |
| `MAX_CSV_MB` | `400` | Общий предел на один CSV или XML, 400 × 1024² байт |
| `RAW_DIRECTORY` | `ml/data/raw` в корне | Файлы под сгенерированным именем, отдельно для каждой организации |
| `REPORT_DIRECTORY` | `storage/reports` в корне | Готовые выгрузки и временные файлы |
| `AUTH_SECRET_KEY` | Задайте свой ключ | Подпись токенов API |

После изменения настроек перезапустите оба процесса Python. При смене локального порта Redis укажите `REDIS_PORT` для Compose и тот же порт в `REDIS_URL` для Python. Каталоги файлов должны быть доступны обоим процессам. Примеры настроек лежат в [.env.example](../.env.example).

## Что происходит после нажатия кнопки

1. Роутер проверяет пользователя и его роль. При загрузке FastAPI сначала принимает весь файл и сохраняет его на диске. По сети передача файла занимает время даже с воркером.
2. Сервис создаёт запись задания. [submit](../backend/app/processing/queue.py) делает `commit`, чтобы другой процесс уже видел запись. Затем командой `RPUSH` в список `finsight:<имя_БД>:tasks` добавляется короткое сообщение, например `experiment:17`. Сам файл, содержимое транзакций и токены в Redis не передаются.
3. [main](../backend/app/worker.py) ожидает сообщение через `BLPOP`. [run_job](../backend/app/worker.py) пробует получить блокировку PostgreSQL на пару «тип задания, ID». Пока она занята, второй воркер пропускает это задание.
4. `execute` читает актуальное состояние из PostgreSQL. Для завершённой задачи повторная доставка безопасна. Для незавершённой вызывается одна из трёх функций ниже.
5. Интерфейс [обновляет состояние](../frontend/src/shared/api/useRequest.ts) примерно раз в две секунды, пока идёт обработка. При уходе со страницы останавливается опрос, само задание остаётся у воркера.

| Пример сообщения | Где хранится состояние | Функция | Нормальный путь |
| --- | --- | --- | --- |
| `import:8` | `datasets` | [import_dataset](../backend/app/processing/service.py) | `uploaded → validating → importing → ready` |
| `experiment:17` | `ml_experiments` | [train_experiment](../backend/app/processing/experiments.py) | `pending → running → succeeded` |
| `report:4` | `reports` | [build_report](../backend/app/processing/reports.py) | `pending → running → succeeded` |

В зависимости от расширения файла `import_dataset` вызывает [чтение CSV](../backend/app/processing/csv_import.py) или [чтение XML](../backend/app/processing/xml_import.py). В обоих случаях `parse_transaction` проверяет поля операции. Импорт и сохранение прогнозов разбиты на партии по 1 000 записей. У отчёта сначала расширение `.part`, после успешной записи файл переименовывается в `.csv`. При скачивании сервер повторно проверяет права. Уход со страницы или окончание минутного ожидания автоматической загрузки не удаляет отчёт. Его можно получить из истории.

## Как проверить работу

~~~powershell
docker compose ps
docker compose exec -T redis redis-cli PING
Invoke-RestMethod http://127.0.0.1:8000/health/worker
~~~

Ожидается `PONG`. На странице [статуса](http://127.0.0.1:8000/health/worker) поле `enabled` обозначает фоновый режим, `redis` — доступность Redis, `worker` — наличие сигнала от воркера, `queued` — число ожидающих сообщений. Сигнал обновляется каждые 8 секунд и истекает через 30 секунд. После остановки воркера возможна задержка индикатора. При недоступном Redis индикатор не может подтвердить работу процесса.

Пример запросов для Query Tool в pgAdmin. Они читают только состояние задач.

~~~sql
SELECT id, status, attempt_number, imported_rows, invalid_rows
FROM datasets ORDER BY id DESC LIMIT 10;

SELECT id, model_type, status, train_rows, test_rows, prediction_rows
FROM ml_experiments ORDER BY id DESC LIMIT 10;

SELECT id, report_type, status, file_size_bytes
FROM reports ORDER BY id DESC LIMIT 10;
~~~

## Что делать при сбое

| Симптом | Действие |
| --- | --- |
| Воркер остановился | Повторите `python -m backend.app.worker` в виртуальном окружении. При запуске он находит незавершённые задания. |
| Недоступен Redis | Выполните `docker compose up -d redis`. Работающий воркер также проверяет PostgreSQL примерно раз в 15 секунд между заданиями. |
| Статус `invalid` | Исправьте кодировку, заголовок CSV, структуру XML или значения операций и загрузите исправленный файл. Карточка показывает до 100 ошибок строк. |
| Статус `failed` | Посмотрите сообщение и проверьте доступность файлов. Для импорта есть повторная обработка, для обучения и выгрузки создайте новый запуск. |
| Воркер работает, очередь пуста, процесс долгий | Проверьте `imported_rows` или `prediction_rows`. Полученное сообщение уже снято из списка Redis. Один воркер выполняет задания последовательно. |
| Курс временно недоступен | Повторите пересчёт позднее. Работа с выписками и экспериментами обходится без внешнего запроса. |

PostgreSQL хранит состояние, по которому задачи восстанавливаются после сбоя до или после доставки сообщения. При аварийном завершении процесса PostgreSQL освобождает блокировку соединения. Следующая попытка очищает неполные строки этого задания и пересчитывает их с начала. Статус `failed` уже завершён и не запускает бесконечные повторы.

Для отладки небольших примеров можно указать `WORKER_ENABLED=false` и перезапустить API. В этом режиме обработчики выполняются в HTTP-запросе, Redis и процесс воркера не требуются. Перед переключением дождитесь конца текущих задач. Новые большие файлы удобнее обрабатывать в фоне.

<a id="docker"></a>
## Полностью в Docker

Эта конфигурация поднимает ещё одну PostgreSQL внутри Docker. Используйте её для проверки и демонстрации. Она имеет собственные тома и не подключается к рабочей базе из pgAdmin.

Из корня проекта в PowerShell один раз создайте локальный файл с отдельными случайными значениями. Команды сохраняют существующий файл при повторном запуске.

~~~powershell
if (-not (Test-Path -LiteralPath .env.docker)) {
    @(
        "DP_PASSWORD=$([guid]::NewGuid().ToString('N'))"
        "AUTH_SECRET_KEY=$([guid]::NewGuid().ToString('N'))$([guid]::NewGuid().ToString('N'))"
        "REDIS_PORT=6389"
        "API_PORT=8001"
        "WEB_PORT=5174"
    ) | Set-Content -LiteralPath .env.docker -Encoding ascii
}
~~~

В каждом новом окне PowerShell снова задайте массив `$dc`. Он хранит одинаковые параметры Compose, а `@dc` подставляет их в команды.

~~~powershell
$dc = @("-p","finsight-demo","--env-file",".env.docker","-f","compose.yaml","-f","compose.full.yaml")
docker compose @dc build api web
docker compose @dc up -d --wait --wait-timeout 120
docker compose @dc ps
Invoke-RestMethod http://127.0.0.1:5174/api/health/worker
~~~

Откройте [интерфейс в Docker](http://127.0.0.1:5174) и [документацию API](http://127.0.0.1:8001/docs). При старте `migrate` применяет миграции и штатно завершается. API и воркер используют один образ, один том `files` и адрес `redis://redis:6379/1`. PostgreSQL хранит данные в `database-data`. Nginx раздаёт собранный React, перенаправляет `/api/` в FastAPI и допускает тело запроса до 405 МБ с учётом полей формы.

~~~powershell
docker compose @dc logs --tail 30 worker
docker compose @dc run --rm tests
docker compose @dc run --rm --build frontend-tests
~~~

В [инструкции к тестам](TESTS.md#checks) приведены сквозная проверка API, запрос реального курса и нагрузка через Nginx. Запуск `up --wait` проверяет готовность API и наличие сигнала воркера в Redis.

Для остановки демонстрации используйте `docker compose @dc down`. Именованные тома сохранятся. Для остановки локального варианта завершите процессы Vite, FastAPI и воркера сочетанием Ctrl+C в их окнах, затем выполните `docker compose stop redis`. При следующем запуске очередь и история будут доступны снова.
