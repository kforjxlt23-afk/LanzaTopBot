# LanzaTopBot

Backend-проект для **эндуро-проката и мотосервиса Lanza Top**: приём заявок, каталог мотоциклов, календарь и бронирования, платежи, возвраты и чеки. Основной источник бизнес-данных — PostgreSQL.

Сейчас в проекте реализованы технический каркас FastAPI и схема базы данных D-087 (включая Phase 6), а также базовые доменные перечисления и seed справочников. Пользовательские интерфейсы и бизнес-сервисы ещё не реализованы; проект не завершён.

## О проекте

Lanza Top — прокат эндуро-мотоциклов и мотосервис. Система создаётся, чтобы:

- принимать заявки на эндуро-катание и обращения в мотосервис;
- показывать каталог из 6 моделей и 9 физических мотоциклов с актуальными тарифами и фотографиями;
- собирать данные участников, уровень опыта и размеры экипировки;
- вести общий календарь и учитывать занятость мотоциклов и время владельца;
- передавать заявки администратору для проверки и подтверждения;
- учитывать платежи, возвраты и версии чеков.

Актуальный парк, тарифы, бизнес-правила и ограничения описаны в `PROJECT_CONTEXT.md` и `DECISIONS.md`; состав таблиц и ограничения БД — в `docs/data-model.md`.

## Почему Telegram Mini App

По решению владельца (D-085, P-015) основная клиентская площадка — **Telegram Mini App**, проектируемая mobile-first. Каталог, карточки моделей, фотографии и клиентские сценарии должны работать внутри Telegram. Telegram-бот остаётся точкой входа, каналом уведомлений и вспомогательным интерфейсом.

Существующий сайт Lanza Top сохраняется и не переписывается. Административный функционал разделён по D-080: полный набор функций — в отдельной веб-панели, оперативные действия — в административном разделе Telegram-бота.

Telegram открывает Mini App по публичному HTTPS URL. Для локальной разработки допускается временный HTTPS-туннель (предпочтительный кандидат — Cloudflare Tunnel Quick Tunnel, не обязательная зависимость), для постоянной эксплуатации потребуется стабильный HTTPS-адрес. Конкретный хостинг и возможность использования существующего домена сайта пока не согласованы; существующий сайт и хостинг не проверялись.

**Сам Telegram Mini App, как и Telegram-бот с веб-панелью, пока не реализован.**

## Архитектура и компоненты

Целевая архитектура (утверждённые решения D-071–D-088):

- **Клиентская площадка:** Telegram Mini App; Telegram-бот — точка входа, уведомления и вспомогательные сценарии; существующий сайт сохраняется отдельно.
- **Администрирование:** веб-панель с полным функционалом (FastAPI + Jinja2/HTMX) и оперативный административный раздел в Telegram-боте. Оба интерфейса используют один доменный слой и одну PostgreSQL.
- **Доменный слой:** общие бизнес-правила, расчёты, проверки доступности, статусы и платежи; интерфейсы не содержат собственных расчётов и SQL.
- **Интеграции:** двусторонняя синхронизация с одним общим Google Calendar (PostgreSQL остаётся мастером данных); фоновый worker на APScheduler для синхронизации, напоминаний и очистки.
- **Инфраструктура:** Docker Compose, переносимая конфигурация через окружение; PostgreSQL — отдельный сервис; постоянные данные — в volumes/внешних каталогах. На первом этапе размещение локальное с возможностью переноса без переписывания бизнес-логики.

Фактическое состояние компонентов:

| Компонент | Назначение | Состояние |
|---|---|---|
| FastAPI-приложение `src/app/` | HTTP-каркас и проверки работоспособности | Реализованы только `GET /health/live` и `GET /health/ready` |
| PostgreSQL + Alembic | Схема бизнес-данных | Реализованы 28 таблиц, VIEW `request_payment_summary`, миграции `0001`–`0007` |
| Доменный слой `src/app/domain/` | Общие правила | Реализованы базовые статусы, матрица переходов, работа с деньгами и ошибки; бизнес-сервисы отсутствуют |
| Seed справочников и каталога | Начальное наполнение БД | Реализован `python -m app.db.seed` |
| Telegram-бот | Клиентские сценарии, уведомления, оперативное администрирование | Не реализован |
| Telegram Mini App | Основной клиентский интерфейс | Не реализован |
| Административная веб-панель | Полный административный функционал | Не реализована |
| API бизнес-операций | Заявки, брони, платежи, чеки | Не реализован |
| Google Calendar, worker, уведомления | Интеграции и фоновая обработка | Не реализованы |
| Файловое хранилище чеков | Физическое хранение файлов | Не реализовано; в БД только метаданные и логические ключи |

## Текущее состояние

### Этап разработки

- **D-087 Phase 6 (D-088) завершена в объёме схемы:** Этапы 1–2 (миграции, ORM, ограничения, тесты) и Этап 3 (актуализация документации) закоммичены и опубликованы.
- **Коммит:** `38b9720` (`D087: implement Phase 6 financial core and receipts`). Изменения отправлены в GitHub; локальная ветка `main` синхронизирована с `origin/main`.
- **Следующий этап — Phase 7:** schema parity, итоговая проверка unit/integration/race-тестов, приведение документации в соответствие с реализацией и приёмка. **Phase 7 ещё не начата.**
- Ранее закоммичены: каркас D-086 (`6bfa8fc`) и фазы D-087 0–5 (`ce9b814`, `c9a76af`, `75a7ec6`, `c3512a1`, `24a8b17`, `df2f1e5`).

### Backend

- Пакет `src/app/`: конфигурация из переменных окружения `APP_*` и `DB_*`, логирование в stdout, FastAPI-приложение.
- Endpoint'ы: `GET /health/live` (процесс жив) и `GET /health/ready` (проверка `SELECT 1` к PostgreSQL; при недоступной БД — `503`).
- Точка входа: `python -m app.main_api` (`uvicorn app.main_api:app`).
- API бизнес-операций, Telegram-бот, worker, Mini App и административная панель не реализованы.

### База данных и Phase 6

- **Миграции:** `0001`–`0007`, текущая версия Alembic (head) — **`0007`**.
- **Состав:** **28 таблиц** в `Base.metadata.tables` и **1 VIEW** `request_payment_summary` (VIEW намеренно не входит в `Base.metadata.tables`).
- **Phase 6 добавила 7 таблиц:** `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history` — и VIEW `request_payment_summary` (миграции `0006`–`0007`).
- **Финансовая модель:** `requests.total_amount` nullable (`NULL` — стоимость не назначена, `0` — бесплатная заявка); `prepayment_amount` — условие предоплаты, а не лимит платежей; межтабличные правила обеспечиваются триггерами.
- **Платежи:** статусы `awaiting_verification`, `confirmed`, `voided`; новый платёж только `awaiting_verification`; в фактическую оплату входит только `confirmed`; аннулирование только из `awaiting_verification` с причиной.
- **Возвраты:** `pending`, `completed`, `cancelled`; сумма `pending + completed` по платежу не превышает подтверждённый платёж; конкурентная защита лимита — на уровне PostgreSQL.
- **Чеки:** версионирование по `receipt_group_id` и `version_no`, одна текущая версия на группу (`uq_receipts_current_per_group`), атомарная замена текущей версии, хранение старых версий, привязка группы к платежу `NULL → payment_id` с проверкой согласованности и историей `receipt_group_history`. `upload_source` — `TEXT NOT NULL` без enum/CHECK; значения пока не утверждены.
- **История и целостность:** таблицы `request_finance_history`, `payment_history`, `payment_refund_history`, `receipt_group_history` защищены от UPDATE/DELETE/TRUNCATE (append-only); финансовые записи и чеки защищены от удаления; миграции имеют downgrade guards.
- **Сводный статус оплаты:** VIEW `request_payment_summary` раздельно агрегирует платежи и возвраты и вычисляет `net_paid_amount`, `available_refund_amount`, `remaining_amount`, `overpaid_amount`, `aggregate_status` по формулам D-088.
- **Ограничения и триггеры:** CHECK/UNIQUE/FK, триггеры допустимых статусов и неизменяемости, deferred-проверки привязки чеков, advisory-lock по группе чеков, `FOR UPDATE` платежа при возвратах, EXCLUDE-ограничение резерваций мотоциклов (Фаза 5).
- Подробное описание полей, ограничений и триггеров — в `docs/data-model.md`.

**Важно про историю финансовых событий:** таблицы истории и защита append-only реализованы на уровне БД, но **автоматическая запись событий в `request_finance_history`, `payment_history` и `payment_refund_history` на уровне сервисного слоя пока не реализована** — SQL-триггеры не создают записи истории. Для `receipt_group_history` запись истории при привязке группы должен атомарно вставлять вызывающий код в той же транзакции; deferred-триггеры отклоняют привязку без согласованной записи. Запись событий во все четыре таблицы — обязательство будущего доменного/сервисного слоя.

### Тесты

- **335 unit-тестов** и **86 integration-тестов** пройдено.
- Alembic проверен: `upgrade head` → `0007`, `alembic check` — новых операций нет, downgrade/re-upgrade `0006`/`0007`/`0005` и `head`.

### Что пока не реализовано

- Бизнес-сервисы и бизнес-процессы: расчёт стоимости (`pricing`), проверка доступности и автоподбор техники, сервисы заявок, бронирований, платежей, возвратов, календаря и финансовых условий.
- Автоматическая запись событий финансовой истории в `request_finance_history`, `payment_history`, `payment_refund_history` (см. выше).
- Telegram-бот (aiogram 3), Telegram Mini App, административная веб-панель, FSM, авторизация/сессии/проверка прав, административный аудит, уведомления.
- API бизнес-операций и фоновый worker/APScheduler.
- Интеграция с Google Calendar, таблицы синхронизации и обработка конфликтов.
- Физическое файловое хранилище чеков, платёжные интеграции, отчёты и экспорт, автоматизация резервного копирования и восстановления по D-081.
- Phase 7 (schema parity, итоговая документация, приёмка).

Технические наблюдения Phase 6 (потенциальный deadlock триггеров условий предоплаты и описательный характер реестра `IMMUTABLE_COLUMNS`) не исправлялись и зафиксированы в `docs/data-model.md` и `TASKS.md`.

## Технологии

| Назначение | Технология | Состояние |
|---|---|---|
| Язык | Python 3.12 | Используется |
| HTTP/backend | FastAPI + Uvicorn | Используется (сейчас только health-endpoint'ы) |
| БД | PostgreSQL 16 + `btree_gist` | Используется в Docker Compose |
| ORM и драйвер | SQLAlchemy 2 Async + asyncpg | Используется |
| Миграции | Alembic | Используется |
| Часовые пояса | `tzdata` | Используется |
| Тестирование | pytest, pytest-asyncio, httpx | Используется |
| Контейнеризация | Docker, Docker Compose | Используется |
| Telegram-бот | aiogram 3 | Утверждено (P-001, D-071); компонент не реализован, зависимость ещё не подключена |
| Веб-интерфейс | Jinja2 + HTMX | Утверждено (P-001, D-071); компонент не реализован, зависимости ещё не подключены |
| Планировщик | APScheduler | Утверждено (P-001, D-071); компонент не реализован, зависимость ещё не подключена |

В утверждённом стеке тестирования (P-013, D-082) также указан `coverage.py`; отчёт о покрытии в текущей конфигурации не настроен. Redis и Caddy в проект не входят.

## Структура проекта

```
.
├── src/app/
│   ├── main_api.py              # точка входа FastAPI: uvicorn app.main_api:app
│   ├── config.py, logging.py    # конфигурация APP_*/DB_* и логирование
│   ├── api/                     # FastAPI-приложение и роуты /health/live, /health/ready
│   ├── domain/                  # базовые statuses, transitions, money, errors (без бизнес-сервисов)
│   └── db/
│       ├── base.py, session.py, types.py, mixins.py, constraints.py, integrity.py
│       ├── request_numbering.py # атомарная нумерация заявок YYYY-NNNNNN
│       ├── models/              # ORM-модели 28 таблиц и read-only маппинг VIEW
│       └── seed/                # идемпотентный seed справочников и каталога
├── migrations/                  # Alembic: env.py, versions/0001–0007
├── tests/
│   ├── unit/                    # unit-тесты без БД
│   └── integration/             # schema/seed/race-тесты на отдельной тестовой PostgreSQL
├── docker/test-db/init/         # init-скрипт маркера тестовой БД
├── docs/data-model.md           # модель данных D-087/D-088
├── assets/                      # seed-изображения каталога, catalog_images.json, логотип
├── Dockerfile, docker-compose.yml, .env.example, pyproject.toml, alembic.ini
└── проектная документация: AGENTS.md, ARCHITECTURE.md, DECISIONS.md,
    PROJECT_CONTEXT.md, TASKS.md, CHANGELOG_D087.md
```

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

`DB_*` обязательны для `python -m app.main_api`, команд Alembic и Compose-сервисов. Unit-тесты HTTP-слоя и `/health/live` не требуют базы данных. Для тестового профиля Compose используются отдельные переменные `DB_TEST_NAME`, `DB_TEST_USER`, `DB_TEST_PASSWORD` (см. `.env.example` и раздел «Тестирование»).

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

Ожидаемый ответ обоих endpoint'ов: `{"status":"ok"}`.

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

Текущая история миграций:

| Ревизия | Содержание |
|---|---|
| `0001` | Включает расширение `btree_gist` (`CREATE EXTENSION IF NOT EXISTS`); downgrade расширение не удаляет |
| `0002` | Справочники и каталог: `locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units` |
| `0003` | `clients`, `admin_users` |
| `0004` | Таблицы заявок, черновиков, участников, деталей, техники, строк расчёта, финансов и `request_status_history`; нумерация `YYYY-NNNNNN` |
| `0005` | `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`; EXCLUDE-ограничение резерваций |
| `0006` | Финансовая основа Phase 6: перенос `total_amount` в `requests`, `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, ограничения и триггеры |
| `0007` | `receipts`, `receipt_group_history`, версионирование и привязка чеков, VIEW `request_payment_summary` |

Миграции `0001`–`0005` в Phase 6 не изменялись. Head — `0007`. `CREATE EXTENSION` требует привилегий: в Compose пользователь `DB_USER` — суперпользователь образа PostgreSQL; при будущем разделении ролей роль миграций должна оставаться привилегированной.

## Seed справочников и каталога

Seed D-087 Фазы 2 запускается из корня проекта (подтверждённый сценарий — Windows/PowerShell); `.env` автоматически не загружается, поэтому `DB_*` нужно задать в окружении:

```powershell
$env:DB_HOST = "localhost"
$env:DB_PORT = "5432"
$env:DB_NAME = "lanzatop"
$env:DB_USER = "lanzatop"
$env:DB_PASSWORD = "..."
.\.venv\Scripts\python.exe -m app.db.seed
```

Команда выполняется в одной транзакции: создаёт отсутствующие записи (1 локацию `novo_mineevo`, 8 источников, 6 моделей, 6 главных изображений с логическими `storage_key`, 9 физических экземпляров), пропускает совпадающие и никогда не перезаписывает существующие. При расхождении значимых полей или конфликте unique constraints выводится `Seed failed: ...`, возвращается ненулевой код, все изменения откатываются. Перед вставкой изображений проверяются файлы, SHA-256 по `assets/catalog_images.json` и фактические размеры WebP; SHA-256 в БД не сохраняется. Запуск seed внутри Docker в рамках Фазы 2 не поддерживается.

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

## Тестирование

Unit-тесты не требуют базы данных; интеграционные тесты без `TEST_DATABASE_URL` пропускаются с явным сообщением.

```powershell
python -m pytest tests/unit -q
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

Текущие результаты: **335 unit passed**, **86 integration passed**.

## Документация

- `PROJECT_CONTEXT.md` — требования, бизнес-контекст, парк и тарифы.
- `DECISIONS.md` — реестр утверждённых решений и их статусов (включая D-085, D-086, D-087, D-088).
- `ARCHITECTURE.md` — архитектура системы и границы компонентов.
- `docs/data-model.md` — фактическая модель данных D-087/D-088, ограничения, триггеры, VIEW.
- `TASKS.md` — этапы, выполненное, открытые вопросы и следующие шаги.
- `AGENTS.md` — правила работы над проектом.
- `CHANGELOG_D087.md` — история изменений D-087.
- `assets/catalog_images.json` — соответствие моделей и seed-изображений каталога.
