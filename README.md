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

Telegram-бот, worker, Mini App, административная панель, бизнес-модели и бизнес-логика ещё не реализованы. Redis и Caddy в каркас не входят.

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
