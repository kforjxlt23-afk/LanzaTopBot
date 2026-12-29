# Lanza Top

Серверная часть проекта Lanza Top: Telegram Mini App, административная веб-панель и Telegram-бот для эндуро-проката и мотосервиса.

## Текущее состояние

Реализован технический каркас (этап D086, фазы 1–2):

- пакет `src/app/`;
- конфигурация из переменных окружения (`APP_*` и `DB_*`);
- стандартное логирование в stdout;
- FastAPI-приложение с `GET /health/live` и `GET /health/ready`;
- точка входа `python -m app.main_api`;
- PostgreSQL 16, SQLAlchemy 2 Async + asyncpg, Alembic;
- миграция `0001` включает расширение `btree_gist`;
- `Dockerfile` и `docker-compose.yml`: сервисы `db`, `migrate`, `app`, а также профиль `test` с `db-test` и `tests`;
- unit-тесты и интеграционные тесты на изолированной тестовой PostgreSQL.

В рамках D-087 выполнены и закоммичены: Фаза 0 (документация, `ce9b814`), Фаза 1 (конвенции схемы, enum'ы, матрица переходов, `c9a76af`), Фаза 2 (таблицы `locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`, миграция `0002` и идемпотентный seed `python -m app.db.seed`, коммит `75a7ec6`), Фаза 3 (таблицы `clients`, `admin_users`, миграция `0003`, коммит `c3512a1`), Фаза 4 (десять таблиц заявок, черновиков, участников, финансов и истории, миграция `0004` и нумерация `YYYY-NNNNNN`, коммит `24a8b17`) и Фаза 5 (таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, миграция `0005`, коммит `df2f1e5`). **Этапы 1 и 2 Phase 6 D-087 (D-088) реализованы и проверены, изменения не закоммичены:** 7 новых таблиц (`request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`), VIEW `request_payment_summary`, миграции `0006`–`0007`. **Фактически сейчас:** **28 таблиц и 1 VIEW** (`request_payment_summary`), миграции `0001`–`0007`, head `0007`.

Telegram-бот, worker, Mini App, административная панель и бизнес-логика ещё не выполнены. Фаза 7 (parity, документация, приёмка) не начата. Redis и Caddy в каркас не входят.

## Требования

- Python 3.12.
- Docker Desktop с Docker Compose v2 (для запуска стека и тестовой PostgreSQL).

## Установка для разработки

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Для Linux/macOS активация окружения выполняется командой `source .venv/bin/activate`.

## Конфигурация

Настройки читаются из переменных окружения. Приложение не загружает `.env` само: в Docker Compose файл `.env` подхватывается Compose, в локальном запуске переменные задаются в окружении. Реальные секреты нельзя добавлять в репозиторий; `.env` исключён из Git.

| Переменная | Обязательна | Значение по умолчанию | Допустимые значения |
|---|---|---|---|
| `APP_ENV` | да | — | `development`, `test`, `production` |
| `APP_LOG_LEVEL` | нет | `INFO` | `CRITICAL`, `ERROR`, `WARNING`, `INFO`, `DEBUG` |
| `APP_HOST` | нет | `localhost` | имя хоста или адрес без схемы и пути |
| `APP_PORT` | нет | `8000` | целое число от 1 до 65535 |
| `DB_HOST` | нет | `localhost` | имя хоста или адрес без схемы и пути |
| `DB_PORT` | нет | `5432` | целое число от 1 до 65535 |
| `DB_NAME` | да | — | непустое имя базы |
| `DB_USER` | да | — | непустое имя пользователя |
| `DB_PASSWORD` | да | — | непустой пароль |

Ошибки конфигурации содержат имя неверной переменной и допустимые варианты, но не выводят переданное значение. `DB_PASSWORD` исключён из `repr`, логов и текстов ошибок. SQLAlchemy URL собирается через `URL.create`, поэтому спецсимволы пароля (включая `%`) экранируются корректно.

`DB_*` обязательны для `python -m app.main_api`, команд Alembic и Compose-сервисов. Unit-тесты HTTP-слоя и `/health/live` не требуют базы данных.

## Запуск в Docker Compose

```powershell
Copy-Item .env.example .env
# заполнить .env реальными значениями
docker compose up -d --build
```

Состав основного профиля:

| Сервис | Назначение |
|---|---|
| `db` | `postgres:16`; переменные `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` берутся из `DB_USER`, `DB_PASSWORD`, `DB_NAME`; данные в named volume `pgdata` |
| `migrate` | одноразовый сервис: `alembic upgrade head`, запускается после готовности `db` |
| `app` | `uvicorn app.main_api:app`; стартует после успешного завершения `migrate`; healthcheck на `/health/live`; порт `${APP_PORT:-8000}` |

Порт основной PostgreSQL на хост не публикуется. Если он нужен локальным инструментам, добавьте публикацию в `docker-compose.override.yml` (файл исключён из Git).

Проверка:

```powershell
Invoke-RestMethod http://localhost:8000/health/live
Invoke-RestMethod http://localhost:8000/health/ready
```

Ожидаемый ответ обоих endpoints: `{"status":"ok"}`.

- `/health/live` — процесс жив, зависимости не проверяются.
- `/health/ready` — выполняет `SELECT 1` к PostgreSQL; при недоступной БД возвращает `503` с `{"detail":"database unavailable"}`.

Данные сохраняются в named volume `pgdata`: пересоздание контейнеров (`docker compose down` и затем `up -d`) их не удаляет. Команда `docker compose down -v` удаляет volume и данные.

## Миграции

Alembic берёт URL подключения в таком порядке:

1. `config.attributes["sqlalchemy_url"]` (используется интеграционными тестами);
2. `sqlalchemy.url` из `alembic.ini` (в репозитории пустой);
3. переменные `DB_*`.

Если источник не задан, команда завершается ошибкой конфигурации и не использует неявную базу по умолчанию.

```powershell
docker compose run --rm migrate
docker compose run --rm migrate alembic current
docker compose run --rm migrate alembic downgrade base
docker compose run --rm migrate alembic revision -m "new migration"
```

Первая миграция `migrations/versions/0001_enable_btree_gist.py` в `upgrade` включает расширение `btree_gist` через `CREATE EXTENSION IF NOT EXISTS`. `downgrade` намеренно **не удаляет** расширение: оно действует на весь кластер и могло существовать до миграции, поэтому откат оставляет `btree_gist` установленным, чтобы не затронуть объекты вне ответственности миграции и другие базы кластера. Удаление расширения при необходимости выполняется отдельным осознанным административным действием. `CREATE EXTENSION` требует привилегий: в Compose пользователь `DB_USER` — суперпользователь образа PostgreSQL. При будущем разделении ролей роль миграций должна оставаться привилегированной.

Миграция `migrations/versions/0002_locations_sources_catalog.py` (`revision = '0002'`, `down_revision = '0001'`) создаёт пять таблиц D-087 Фазы 2: `locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`, включая ограничения, FK `ON DELETE NO ACTION`, partial unique `uq_locations_is_default`/`uq_motorcycle_model_images_is_primary` и индексы `ix_motorcycle_model_images_model_id`/`ix_motorcycle_units_model_id`. `downgrade` удаляет эти таблицы и индексы в обратном порядке, не удаляя `btree_gist`.

Миграция `migrations/versions/0003_clients_admin_users.py` (`revision = '0003'`, `down_revision = '0002'`) создаёт таблицы `clients` и `admin_users` с ограничениями `pk_clients`, `uq_clients_telegram_id`, `uq_clients_phone_normalized`, `pk_admin_users`, `uq_admin_users_telegram_id`, `uq_admin_users_login`, `ck_admin_users_role`. Начальные записи и администратор по умолчанию не создаются. `downgrade` удаляет `admin_users` и `clients`, не затрагивая таблицы Фазы 2 и `btree_gist`.

Миграция `migrations/versions/0004_requests.py` (`revision = '0004'`, `down_revision = '0003'`) создаёт десять таблиц заявок, черновиков, участников, финансов и истории с PK/UNIQUE/CHECK/FK `ON DELETE NO ACTION`, индексами, append-only триггером `request_status_history` и триггерами ограничения участников 1–10 для эндуро. `downgrade` удаляет объекты Фазы 4 в обратном порядке, сохраняя таблицы Фаз 2–3 и `btree_gist`.

Миграция `migrations/versions/0005_bookings_calendar_reservations.py` (`revision = '0005'`, `down_revision = '0004'`) создаёт таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, CHECK-матрицы привязок и периода `[)`, EXCLUDE `ex_motorcycle_reservations_unit_period` (`WHERE released_at IS NULL`), семь дополнительных индексов, append-only функцию `prevent_booking_status_history_mutation()` и триггер `trg_booking_status_history_append_only`. `downgrade` удаляет триггер, функцию, индексы и таблицы в обратном порядке, сохраняя данные Фаз 2–4 и `btree_gist`.

Миграция `migrations/versions/0006_financial_core.py` (`revision = '0006'`, `down_revision = '0005'`) реализует финансовую основу Phase 6: перенос `total_amount` из `request_finance` в `requests` (nullable), таблицы `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, ограничения, триггеры и индексы; `downgrade` при наличии `NULL` в `requests.total_amount` отказывается от выполнения, не преобразуя `NULL` в `0`. Миграция `migrations/versions/0007_receipts_and_payment_summary.py` (`revision = '0007'`, `down_revision = '0006'`) создаёт `receipts`, `receipt_group_history`, версионирование чеков, историю привязки и VIEW `request_payment_summary`. Миграции `0001`–`0005` не изменялись; сейчас head — `0007` (изменения Этапов 1–2 Phase 6 не закоммичены).

## Seed справочников и каталога

Seed D-087 Фазы 2 запускается только из корня проекта на Windows; `.env` автоматически не загружается, поэтому `DB_*` нужно задать в окружении:

```powershell
$env:DB_HOST = "localhost"
$env:DB_PORT = "5432"
$env:DB_NAME = "lanzatop"
$env:DB_USER = "lanzatop"
$env:DB_PASSWORD = "..."
.\.venv\Scripts\python.exe -m app.db.seed
```

Команда выполняется в одной транзакции: создаёт отсутствующие записи (1 локацию `novo_mineevo`, 8 источников, 6 моделей, 6 главных изображений с логическими `storage_key`, 9 экземпляров), пропускает совпадающие и никогда не перезаписывает существующие. При расхождении значимых полей или конфликте unique constraints выводится `Seed failed: ...`, возвращается ненулевой код, все изменения откатываются. Перед вставкой изображений проверяются файлы, SHA-256 по `assets/catalog_images.json` и фактические размеры WebP; SHA-256 в БД не сохраняется. Запуск seed внутри Docker в рамках Фазы 2 не поддерживается.

## Локальный запуск без Docker

Нужна доступная PostgreSQL 16 с базой из `DB_*` (по умолчанию `localhost:5432`) и Python 3.12:

```powershell
$env:APP_ENV = "development"
$env:DB_NAME = "lanzatop"
$env:DB_USER = "lanzatop"
$env:DB_PASSWORD = "..."
.\.venv\Scripts\alembic upgrade head
python -m app.main_api
```

## Тесты

Unit-тесты не требуют базы данных; интеграционные тесты без `TEST_DATABASE_URL` пропускаются с явным сообщением.

```powershell
python -m pytest
```

Запуск интеграционных тестов с Windows-хоста через тестовую БД Compose (порт `127.0.0.1:5433`):

```powershell
docker compose --profile test up -d db-test
$env:TEST_DATABASE_URL = "postgresql+asyncpg://lanzatop_test:<DB_TEST_PASSWORD>@127.0.0.1:5433/lanzatop_test"
python -m pytest -m integration
```

Либо только внутри отдельного контейнера:

```powershell
docker compose --profile test run --rm tests
```

Тестовая среда:

- `db-test` работает на `tmpfs` (`/var/lib/postgresql/data`), поэтому данные не переживают остановку/пересоздание контейнера; вход выполняется только через `127.0.0.1:5433`.
- Init-скрипт `docker/test-db/init/10-test-marker.sql` устанавливает маркер `lanzatop.environment = 'test'` для базы из `POSTGRES_DB`.
- Интеграционные тесты отказываются работать, если имя базы из `TEST_DATABASE_URL` не начинается с `lanzatop_test` или маркер не равен `test`.
- Каждый прогон создаёт собственную базу `lanzatop_test_<hex>` через `CREATE DATABASE` в режиме autocommit и в конце удаляет только это сгенерированное имя (`DROP DATABASE ... WITH (FORCE)`). Существующие базы и схемы не изменяются, `DROP SCHEMA` не используется.
- Alembic получает URL тестовой базы через `config.attributes` (без интерполяции ConfigParser); при миграциях переменные `DB_*` удаляются из окружения, чтобы исключить обращение к основной базе приложения.
- Пароль в `DB_TEST_PASSWORD` должен быть URL-безопасным, так как он подставляется в `TEST_DATABASE_URL`.
