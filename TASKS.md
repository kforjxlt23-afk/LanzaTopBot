# TASKS

## 1. Текущий этап

**Этап:** D086 (фазы 1–2) выполнен, проверен и закоммичен (`6bfa8fc`). D087 — предметная модель: решения утверждены; **выполнены и закоммичены Фаза 0 (документация, `ce9b814`), Фаза 1 (конвенции схемы, enum'ы, матрица переходов, `c9a76af`), Фаза 2 (пять таблиц, миграция `0002` и seed, `75a7ec6`), Фаза 3 (таблицы `clients` и `admin_users`, миграция `0003`, `c3512a1`), Фаза 4 (десять таблиц заявок, черновиков, участников, финансов и истории, миграция `0004`, нумерация `YYYY-NNNNNN`, `24a8b17`) и Фаза 5 (таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, миграция `0005`, EXCLUDE-ограничение резерваций и append-only история броней, `df2f1e5`)**. **D-087 Phase 6 (D-088): Этапы 1 и 2 реализованы и проверены** — финансовая модель, платежи и возвраты, история финансовых изменений, чеки и версионирование, история привязки групп чеков, VIEW `request_payment_summary`, SQL-триггеры, ограничения и конкурентная защита; миграции `0006`–`0007`; unit — **335 passed**, integration — **86 passed**; Alembic upgrade/check/downgrade/re-upgrade успешно проверены. **Изменения находятся в рабочем дереве и не закоммичены; commit и push не выполнялись.** **Фактически сейчас:** **28 таблиц** в `Base.metadata.tables` (`locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`, `clients`, `admin_users`, `request_number_sequences`, `requests`, `request_drafts`, `enduro_details`, `service_details`, `request_participants`, `request_motorcycles`, `request_price_lines`, `request_finance`, `request_status_history`, `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`), миграции `0001`–`0007`, head `0007`, **1 VIEW** (`request_payment_summary`). Этап 3 (актуализация документации после реализации Этапов 1–2) выполнен. Фаза 6 не объявляется полностью завершённой: впереди согласование коммита изменений и Фаза 7 (parity, документация, приёмка). Вопросы Q1, Q2, Q5 закрыты владельцем; решения Phase 6 согласованы владельцем и зафиксированы в D-088. Следующий шаг — согласование коммита и отдельное разрешение на Фазу 7.

**Статус:** архитектура и бизнес-правила утверждены в объёме, зафиксированном в `DECISIONS.md`, включая D-086, D-087 и D-088 (Q-R1–Q-R6 закрыты заказчиком, Q1, Q2, Q5 — владельцем; решения Phase 6 согласованы владельцем и зафиксированы в D-088). Актуальная документационная база D085 сохранена коммитом `67f4614`; технический каркас D086 — коммитом `6bfa8fc` (`D086: implement API and PostgreSQL foundation`); документация D087 Фазы 0 — коммитом `ce9b814` (`D087: finalize database design documentation`); Фаза 1 D087 — коммитом `c9a76af` (`D087: implement phase 1 foundation`); Фаза 2 D087 — коммитом `75a7ec6` (`D087: implement phase 2 catalog and seed`); Фаза 3 D087 — коммитом `c3512a1` (`D087: implement phase 3 clients and admin users`); Фаза 4 D087 — коммитом `24a8b17` (`D087: complete phase 4 requests`); Фаза 5 D087 — коммитом `df2f1e5` (`D087: complete phase 5 bookings and reservations`). Реализованы фаза 1 (FastAPI, конфигурация `APP_*`, логирование, `/health/live`, unit-тесты) и фаза 2 (PostgreSQL 16, SQLAlchemy 2 Async + asyncpg, Alembic, `btree_gist`, `/health/ready`, Dockerfile/Docker Compose, профиль `test`, интеграционные тесты). В Фазе 1 D087 добавлены доменные `StrEnum`, матрица переходов Q-R2, денежные помощники на `Decimal`, naming convention и валидатор имён, общие типы и mixin'ы, реестр целостности, заготовка пакета моделей и интеграция metadata с Alembic. В Фазе 2 D087 добавлены ORM-модели, миграция `0002` и идемпотентный seed справочников/каталога. В Фазе 3 D087 добавлены ORM-модели и миграция `0003` для `clients` и `admin_users`. В Фазе 4 D087 добавлены ORM-модели десяти таблиц заявок, миграция `0004`, модуль атомарной нумерации `app.db.request_numbering`, unit- и integration/race-тесты; Фаза 4 закоммичена `24a8b17`. В Фазе 5 D087 добавлены ORM-модели и миграция `0005` для `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, append-only триггер истории броней, EXCLUDE-ограничение резерваций, unit- и integration/race-тесты; Фаза 5 закоммичена `df2f1e5`. Этапы 1 и 2 Phase 6 (D-088) реализованы и проверены: финансовая основа, платежи, возвраты, история финансовых изменений, чеки и версионирование, история привязки групп чеков, VIEW `request_payment_summary`, SQL-триггеры и ограничения; миграции `0006`–`0007`, head `0007`; изменения **не закоммичены**. Этап 3 (актуализация документации) выполнен. Фаза 7 (parity, документация, приёмка) не начата; Telegram-бот, worker, Mini App и административная панель не реализованы.

**Дата обновления:** 2026-12-28. Завершены Фаза 3 (закоммичена `c3512a1`), Фаза 4 (закоммичена `24a8b17`) и Фаза 5 (закоммичена `df2f1e5`). Этапы 1 и 2 Phase 6 D-087 (D-088) реализованы и проверены (7 таблиц, VIEW `request_payment_summary`, миграции `0006`–`0007`, head `0007`; 335 unit, 86 integration); изменения не закоммичены. Этап 3 — документация актуализирована, код и миграции не изменялись. Открытых вопросов D087/D088 нет: Q1, Q2 и Q5 закрыты владельцем; решения Phase 6 согласованы владельцем и зафиксированы в D-088 (см. `DECISIONS.md`, D-087 раздел 18 и D-088).

---

## 2. Что уже сделано

- Изучено ТЗ 1.0 (PDF, 8 страниц): клиентские сценарии, тарифы, заявки, календарь, оплата, уведомления, административная часть.
- Собрана первая версия архитектуры.
- Уточнена архитектура до версии 1.1:
  - два административных интерфейса — веб-панель и раздел в Telegram;
  - единая PostgreSQL и общая бизнес-логика;
  - PostgreSQL — главный источник бизнес-данных;
  - двусторонняя синхронизация с одним общим Google Calendar; все его события учитываются при проверке занятости, перенос на занятый интервал запрещён (D-066, D-067);
  - несколько платежей на заявку, история платежей, несколько чеков;
  - смешанные группы: участники на своих байках не занимают парк;
  - раздельные правила занятости;
  - три жизненных цикла: заявка, бронь, платёж;
  - локальное первоначальное размещение на компьютере владельца, переносимость и отдельный отзывной технический доступ первоначального разработчика (D-068–D-070).
- Сформирован реестр решений: утверждено / принято как основа / предложения.
- Сформирован список открытых вопросов.
- Утверждено D-080: Telegram-бот — оперативные административные действия; полный административный функционал — в веб-панели.
- Утверждено D-081: локальный запуск как фоновые службы; закрытое файловое хранилище чеков; ротация резервных копий 7 ежедневных / 4 еженедельных / 6 ежемесячных; копии на основном компьютере, внешнем накопителе и в облаке заказчика; шифрование и тестовое восстановление.
- Утверждено D-082: автоматизированное тестирование на pytest, отдельная тестовая PostgreSQL, unit/integration/contract/E2E, отчёты о покрытии; провал обязательных тестов блокирует выпуск.
- 12.12.2026 внесено уточнение бренда и актуального парка: Lanza Top, фирменные цвета чёрный/красный/жёлтый/белый, 6 моделей и 9 физических мотоциклов; логотип добавлен в `assets/`.
- D-084: проверены шесть отдельных изображений 1400×1000 WebP; каждому файлу сопоставлена модель и назначена роль начальной главной фотографии. Создан `assets/catalog_images.json` с model_key, именем файла, метаданными и SHA-256. Файлы и манифест входят в текущую проектную базу.
- Созданы постоянные документы проекта:
  - `PROJECT_CONTEXT.md`;
  - `DECISIONS.md`;
  - `ARCHITECTURE.md`;
  - `TASKS.md`;
  - `AGENTS.md`.
- D086, фаза 1: пакет `src/app/`, конфигурация `APP_*`, стандартное логирование, FastAPI с `GET /health/live`, точка входа `src/app/main_api.py`, unit-тесты.
- D086, фаза 2:
  - `DatabaseSettings` (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, обязательный `DB_PASSWORD` без вывода значения в ошибки/логи/`repr`);
  - SQLAlchemy 2 Async + asyncpg (`src/app/db/base.py`, `src/app/db/session.py`), engine в lifespan FastAPI, `GET /health/ready` (200/503);
  - Alembic (`alembic.ini`, `migrations/env.py`, `migrations/script.py.mako`), миграция `0001` включает `btree_gist`;
  - `Dockerfile` (target `runtime` и `dev`), `.dockerignore`, `docker-compose.yml` (сервисы `db` с named volume `pgdata`, одноразовый `migrate`, `app`; профиль `test`: `db-test` на tmpfs с init-маркером и `tests`), `.env.example`;
  - unit-тесты и интеграционные тесты (`tests/integration/`): изолированная уникальная временная БД на прогон, предохранители по имени и маркеру, без разрушительных операций над исходной БД;
  - локальная проверка (последний подтверждённый запуск после исправления миграции `btree_gist`): 47 unit-тестов, 10 интеграционных тестов, всего 57 passed (host и Compose), доставка миграций и сохранность данных в `pgdata` подтверждены.
- D087, Фаза 0 (документация):
  - зафиксированы решения D-087, включая Q-R1–Q-R6; добавлены D-086 и D-087 в `DECISIONS.md`;
  - создан `docs/data-model.md` (24 таблицы и 1 VIEW, поля, связи, статусы, ограничения);
  - создан `CHANGELOG_D087.md`;
  - синхронизированы `ARCHITECTURE.md`, `PROJECT_CONTEXT.md`, `AGENTS.md`, `TASKS.md`;
  - код, тесты, миграции, БД и Docker не изменялись.
- D087, Фаза 1 (конвенции схемы, enum'ы, матрица переходов; закоммичена `c9a76af`):
  - созданы `src/app/domain/{__init__,errors,statuses,transitions,money}.py`: утверждённые `StrEnum`, матрица переходов заявки Q-R2, `InvalidStatusTransition`, денежные помощники на `Decimal` без `float`/`bool`;
  - созданы `src/app/db/{types,mixins,constraints,integrity}.py` и `src/app/db/models/__init__.py`: типы PostgreSQL, `UuidPkMixin`/`CreatedAtMixin`/`UpdatedAtMixin`/`TimestampMixin`, naming convention, `check_in()` и `validate_metadata_identifiers()` с проверкой 63 байт UTF-8, реестр утверждённых правил целостности без новых триггеров;
  - изменены `src/app/db/base.py` (naming convention) и `migrations/env.py` (импорт `models`, вызов валидатора metadata, `compare_type=True`);
  - добавлены unit-тесты (`tests/unit/test_domain_{statuses,transitions,money,layering}.py`, `tests/unit/test_db_{naming,mixins_types,integrity}.py`) и integration-тест `tests/integration/test_metadata.py`;
  - бизнес-таблицы, миграции, seed, БД, Docker, `.env`, `config.py`, `session.py`, API и существующие тесты не изменялись;
  - проверки: baseline — 47 unit passed, 10 integration skipped; итог — 193 unit passed, integration — 2 passed, 11 skipped (`TEST_DATABASE_URL` не задан, PostgreSQL локально недоступен, Docker не запускался); `alembic upgrade head --sql`, `alembic history`, `alembic heads` — только ревизия `0001`; `Base.metadata.tables` пуст; `git diff --check` без замечаний.
- D087, Фаза 2 (пять таблиц, миграция `0002`, seed; закоммичена `75a7ec6`):
  - созданы ORM-модели `src/app/db/models/{location,source,catalog}.py`, обновлён `src/app/db/models/__init__.py`; metadata содержит ровно 5 таблиц Phase 2, `validate_metadata_identifiers()` проходит;
  - создана миграция `migrations/versions/0002_locations_sources_catalog.py` (`revision = '0002'`, `down_revision = '0001'`) с ограничениями, FK `ON DELETE NO ACTION`, partial unique `uq_locations_is_default`/`uq_motorcycle_model_images_is_primary`, обычными индексами `ix_motorcycle_model_images_model_id`/`ix_motorcycle_units_model_id`; `downgrade` удаляет объекты в обратном порядке;
  - создан пакет `src/app/db/seed/` (`errors.py`, `locations.py`, `sources.py`, `catalog.py`, `assets.py`, `runner.py`, `cli.py`, `__init__.py`, `__main__.py`): одна транзакция, создание отсутствующих и пропуск совпадающих записей, отсутствие перезаписи, `SeedConflictError` с полным откатом при расхождениях/конфликтах unique, `ON CONFLICT DO NOTHING` не используется; CLI `python -m app.db.seed` работает из корня проекта на Windows;
  - seed: 1 локация `novo_mineevo`, 8 источников, 6 моделей с дословными описаниями из `PROJECT_CONTEXT.md` §3.5 (`power_hp INTEGER NULL`), 6 главных изображений с логическими `storage_key`, 9 экземпляров; SHA-256 проверяется по `assets/catalog_images.json`, размеры WebP (`1400×1000`) читаются из файлов без Pillow;
  - добавлены unit-тесты `tests/unit/test_db_phase2_models.py`, `tests/unit/test_seed_data.py`; обновлены `tests/unit/test_db_naming.py`, `tests/unit/test_db_mixins_types.py`; обновлены `tests/integration/test_metadata.py`, `tests/integration/test_migrations.py`; добавлены `tests/integration/test_phase2_schema.py`, `tests/integration/test_phase2_seed.py`;
  - проверки: unit — **217 passed**; integration на Windows с `TEST_DATABASE_URL` (`db-test`, `127.0.0.1:5433`) — **25 passed**; на отдельной временной БД `alembic upgrade head` — успешно, `alembic check` — `No new upgrade operations detected.`, `alembic downgrade 0001` и повторный `alembic upgrade head` — успешно, `alembic current` — `0002 (head)`; `0001_enable_btree_gist.py` и Docker-файлы не изменялись; `git diff --check` без замечаний.
- D087, Фаза 3 (клиенты и администраторы; закоммичена `c3512a1`):
  - созданы ORM-модели `src/app/db/models/client.py` (`Client`) и `src/app/db/models/admin_user.py` (`AdminUser`), обновлён `src/app/db/models/__init__.py`; metadata содержит ровно 7 таблиц, `validate_metadata_identifiers()` проходит;
  - создана миграция `migrations/versions/0003_clients_admin_users.py` (`revision = '0003'`, `down_revision = '0002'`): таблицы `clients` и `admin_users` с типами, nullable/defaults и ограничениями `pk_clients`, `uq_clients_telegram_id`, `uq_clients_phone_normalized`, `pk_admin_users`, `uq_admin_users_telegram_id`, `uq_admin_users_login`, `ck_admin_users_role`; без FK, лишних CHECK, индексов и seed; `downgrade` удаляет `admin_users` и `clients`;
  - добавлены unit-тесты `tests/unit/test_db_phase3_models.py` и integration-тесты `tests/integration/test_phase3_schema.py`; обновлены `tests/unit/test_db_naming.py`, `tests/unit/test_db_mixins_types.py`, `tests/unit/test_db_phase2_models.py`, `tests/integration/test_metadata.py`, `tests/integration/test_phase2_schema.py`, `tests/integration/test_migrations.py` (добавлен тест `0003 → 0002 → head` с сохранением таблиц Фазы 2 и `btree_gist`);
  - проверки: unit — **227 passed**; integration на Windows с `TEST_DATABASE_URL` (`db-test`, `127.0.0.1:5433`) — **31 passed**; на отдельной временной БД `alembic upgrade head` — `0003 (head)`, `alembic check` — `No new upgrade operations detected.`, `alembic downgrade 0002` — `0002`, повторный `alembic upgrade head` — `0003 (head)`; `src/app/db/seed/**`, миграции `0001`/`0002`, существующие модели Фазы 2, Docker-файлы и `.env*` не изменялись; `git diff --check` без замечаний. Впоследствии закоммичена `c3512a1`.
- D087, Фаза 4 (заявки, черновики, участники, финансы, нумерация, история; закоммичена `24a8b17`):
  - созданы ORM-модели `src/app/db/models/request.py` (`RequestNumberSequence`, `Request`, `RequestDraft`), `request_details.py` (`EnduroDetails`, `ServiceDetails`), `request_items.py` (`RequestParticipant`, `RequestMotorcycle`, `RequestPriceLine`), `request_finance.py` (`RequestFinance`), `request_history.py` (`RequestStatusHistory`); обновлён `src/app/db/models/__init__.py`; metadata содержит ровно 17 таблиц, `validate_metadata_identifiers()` проходит;
  - создана миграция `migrations/versions/0004_requests.py` (`revision = '0004'`, `down_revision = '0003'`): десять таблиц, PK/UNIQUE/CHECK/FK `ON DELETE NO ACTION`, индексы по FK и запросам без дублей, триггеры неизменяемости `requests.public_no`, append-only `request_status_history`, блокировки/лимита участников и отложенной проверки 1–10 для эндуро; `downgrade` удаляет триггеры, функции, таблицы и индексы в обратном порядке с сохранением данных Фаз 2–3;
  - создан `src/app/db/request_numbering.py`: формат `YYYY-NNNNNN`, единая последовательность для `enduro` и `service`, год по `Europe/Moscow`, атомарный upsert `ON CONFLICT (year) DO UPDATE ... WHERE last_value < 999999 RETURNING last_value`, ошибка `RequestNumberExhausted` при исчерпании без переноса в следующий год;
  - зафиксированы закрытые владельцем Q1, Q2, Q5: CHECK `bike_source <> 'company' OR motorcycle_model_id IS NOT NULL`; `requests.source_id`/`client_id` NOT NULL, `request_drafts.client_id` NULL и `direction` NOT NULL; `request_price_lines.quantity/hours` — `NUMERIC(12,2)` с CHECK, `enduro_details` nullable-поля и `paid_hours` 1–7, размеры участников `TEXT NULL`, `request_motorcycles.quantity/hours` — `INTEGER`; обновлены `src/app/db/integrity.py` и unit-тест реестра;
  - добавлены unit-тесты `tests/unit/test_db_phase4_models.py`, `tests/unit/test_request_numbering.py`; обновлены exact-set/реестровые и integration-тесты metadata, Phase 2/3 schema; добавлены integration/race-тесты `tests/integration/test_phase4_schema.py` (17 таблиц, ограничения, индексы, триггеры/функции, пустые таблицы; CHECK/UNIQUE/FK; неизменяемость `public_no`; append-only история; черновики; детали; платежи/финансы; участники 0/1/10/11 и сервис без лимита; конкурентная нумерация и исчерпание; конкурентные вставки и перенос участников без deadlock; downgrade `0004 → 0003` с сохранением данных и `btree_gist`, повторный upgrade);
  - проверки: unit — **261 passed**; integration на Windows с `TEST_DATABASE_URL` (`db-test`, `127.0.0.1:5433`) — **44 passed**; `alembic check` — `No new upgrade operations detected.`; `alembic downgrade 0003` и повторный `alembic upgrade head` — успешно; `git diff --check` без замечаний; Docker-файлы, seed, `.env*` и миграции `0001`–`0003` не изменялись. Впоследствии закоммичена `24a8b17` (`D087: complete phase 4 requests`).
- D087, Фаза 5 (брони, календарь, резервации, история броней; закоммичена `df2f1e5`):
  - созданы ORM-модели `src/app/db/models/booking.py` (`Booking`), `calendar.py` (`CalendarEntry`), `reservation.py` (`MotorcycleReservation`), `booking_history.py` (`BookingStatusHistory`); обновлён `src/app/db/models/__init__.py`; metadata содержит ровно 21 таблицу, `validate_metadata_identifiers()` проходит;
  - создана миграция `migrations/versions/0005_bookings_calendar_reservations.py` (`revision = '0005'`, `down_revision = '0004'`): четыре таблицы, PK/UNIQUE/CHECK/FK `ON DELETE NO ACTION`, матрица привязок `calendar_entries` и `motorcycle_reservations`, CHECK полуоткрытого непустого периода `[)`, EXCLUDE `ex_motorcycle_reservations_unit_period` c `WHERE released_at IS NULL`, ровно семь дополнительных индексов, append-only функция `prevent_booking_status_history_mutation()` и триггер `trg_booking_status_history_append_only` (`BEFORE UPDATE OR DELETE`, SQLSTATE `check_violation`); `downgrade` удаляет триггер, функцию, индексы и таблицы в обратном порядке с сохранением данных Фаз 2–4 и `btree_gist`;
  - добавлены unit-тесты `tests/unit/test_db_phase5_models.py`; обновлены exact-set/реестровые и integration-тесты metadata, Phase 2/3/4 schema; добавлены integration/race-тесты `tests/integration/test_phase5_schema.py` (21 таблица, колонки/типы/defaults, ограничения/индексы/триггер/функция, пустые таблицы; CHECK/UNIQUE/FK; матрица `calendar_entries` и `motorcycle_reservations`; период `[)`; EXCLUDE, освобождение по `released_at` и сохранение при `completed`; append-only история; конкурентные пересекающиеся и соседние резервации; downgrade `0005 → 0004` с сохранением данных Фаз 2–4 и `btree_gist`, повторный upgrade);
  - проверки: unit — **276 passed**; integration на Windows с `TEST_DATABASE_URL` (`db-test`, `127.0.0.1:5433`) — **55 passed**; `alembic check` — `No new upgrade operations detected.`; `alembic upgrade head`, `alembic downgrade 0004` и повторный `alembic upgrade head` — успешно; `git diff --check` — без замечаний; Docker-файлы, seed, `.env*`, зависимости и миграции `0001`–`0004` не изменялись. Закоммичена `df2f1e5` (`D087: complete phase 5 bookings and reservations`); Фаза 6 не начиналась.
- D-088 / Phase 6 (только документация, без реализации; 2026-12-25):
  - согласованы и отражены в восьми документах: `requests.total_amount` nullable (`NULL` — не назначена, `0` — бесплатная) с переносом из `request_finance.total_amount`; `prepayment_amount` — условие предоплаты, не лимит платежей; при `total_amount IS NULL` недопустимо `prepayment_amount > 0`; история финансовых условий `request_finance_history`;
  - 7 целевых таблиц Phase 6: `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`; VIEW `request_payment_summary`; итого 28 таблиц + 1 VIEW; миграции `0006`–`0007`; фактически 21 таблица и `0001`–`0005`;
  - правила платежей (несколько платежей и ожидающих одновременно, `awaiting_verification`/`confirmed`/`voided`, полномочия, причина `voided`, подтверждение без чека, запрет новых чеков к `voided`), возвратов (`pending`/`completed`/`cancelled`, частичные и последовательные, лимит `pending + completed` на уровне PostgreSQL), чеков (`upload_source TEXT NOT NULL` без enum/CHECK, `uploaded_by_type` + субъектные FK, независимые группы версий, `uq_receipts_current_per_group`, поздняя привязка `NULL → payment_id`), `receipt_group_history` (append-only, защита от удаления), формул VIEW и `aggregate_status` (включая `paid` для бесплатной заявки при `net_paid_amount = 0`), append-only и защиты финансовых записей от удаления, downgrade guard `0006` при `NULL` в `requests.total_amount`;
  - код, ORM-модели, миграции, тесты, Docker и `.env*` не изменялись; реализация Phase 6 не выполнялась и требует отдельного разрешения.
- D-087 Phase 6, Этапы 1–2 (реализованы и проверены, изменения **не закоммичены**; 2026-12-28):
  - **Этап 1 — финансовая модель:** миграция `0006_financial_core.py` (`revision = '0006'`, `down_revision = '0005'`): перенос `total_amount` из `request_finance` в `requests` (nullable), `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`; CHECK-ограничения, межтабличные триггеры условий предоплаты (`trg_request_finance_conditions`, `trg_requests_total_amount_guard`), триггеры статусов/неизменяемости платежей и возвратов, конкурентная защита лимита возвратов (`FOR UPDATE` платежа), append-only/delete/truncate guards; downgrade guards (отказ при `NULL` в `requests.total_amount`, отсутствии `request_finance`, непустых новых таблицах) и roundtrip `total_amount`.
  - **Этап 2 — чеки и VIEW:** миграция `0007_receipts_and_payment_summary.py` (`revision = '0007'`, `down_revision = '0006'`): таблицы `receipts` и `receipt_group_history`, `uq_receipts_current_per_group` (partial unique по `is_current`), версионирование и атомарная замена текущей версии триггером, прямой UPDATE только `NULL → payment_id`, deferred-триггеры согласованности привязки и истории, advisory-lock по группе чеков → `payments FOR SHARE` → строки чеков/истории, append-only/delete/truncate guards; VIEW `request_payment_summary` (все заявки, раздельные агрегаты платежей и возвратов, формулы D-088 и `aggregate_status`); downgrade guards при непустых `receipts`/`receipt_group_history`; `upload_source` остаётся `TEXT NOT NULL` без CHECK/enum; `receipt_groups` и `uq_receipts_current_per_payment` не создавались.
  - **ORM и реестр:** добавлены модели `request_finance_history`, `payment`, `payment_history`, `payment_refund`, `payment_refund_history`, `receipt`, `receipt_group_history` и standalone read-only маппинг VIEW `RequestPaymentSummary` вне `Base.metadata.tables`; `Base.metadata.tables` содержит ровно 28 таблиц. В `src/app/db/integrity.py` `receipt_group_history` добавлена в append-only и защиту от удаления, `request_id` — в immutable-колонки `receipts`; `IMMUTABLE_COLUMNS` остаётся описательным реестром (окончательная защита — SQL-триггеры).
  - **Тесты:** unit — **335 passed**; integration — **86 passed**, включая `tests/integration/test_phase6_stage2_schema.py` — 8 passed и `tests/integration/test_phase6_stage2_race.py` — 6 passed (плюс `test_phase6_schema.py` и `test_phase6_race.py` Этапа 1). Покрыты backfill, CHECK/переходы/append-only/delete/truncate, downgrade guards и roundtrip, версии чеков, привязка/история, все сценарии VIEW, конкурентные возвраты, загрузка версии, привязка групп, гонки `void`/binding и отсутствие deadlock с возвратами.
  - **Alembic:** ранее подтверждены на временной БД `upgrade head`, `alembic check` (`No new upgrade operations detected`), `downgrade 0006 → upgrade 0007 → downgrade 0005 → upgrade head`, `alembic current` — `0007 (head)`; временная БД удалена. Миграции `0001`–`0005` не изменялись; `0006`–`0007` — untracked; commit и push не выполнялись.
- D-087 Phase 6, Этап 3 (актуализация документации; 2026-12-28): обновлены восемь документов (`DECISIONS.md`, `docs/data-model.md`, `TASKS.md`, `ARCHITECTURE.md`, `PROJECT_CONTEXT.md`, `AGENTS.md`, `README.md`, `CHANGELOG_D087.md`): статус Phase 6 (28 таблиц, 1 VIEW, миграции `0001`–`0007`, head `0007`), исправлено описание `is_current`/`replaced_at`, зафиксированы разграничение полномочий на уровне домена/интерфейса, известное ограничение без `receipt_groups` и два технических наблюдения. Код, миграции и тесты не изменялись.

---

## 3. Что ещё не сделано

### 3.1. До начала программирования

- Редакционная ревизия документации D085 завершена; пять основных документов проверены на согласованность.
- Обновлённая документационная база зафиксирована коммитом `67f4614` (`D085: synchronize project documentation`) и отправлена в `origin/main`.
- Технический этап D086 (фазы 1–2) реализован, проверен и закоммичен (`6bfa8fc`); Фаза 0 D087 закоммичена (`ce9b814`); Фаза 1 D087 закоммичена (`c9a76af`); Фаза 2 D087 закоммичена (`75a7ec6`); Фаза 3 D087 закоммичена (`c3512a1`); Фаза 4 D087 закоммичена (`24a8b17`); Фаза 5 D087 закоммичена (`df2f1e5`). Этапы 1 и 2 Phase 6 (D-088: 7 таблиц, VIEW, миграции `0006`–`0007`, head `0007`) реализованы и проверены, но **не закоммичены**; Этап 3 (документация) выполнен. Следующий шаг — согласование коммита изменений и отдельное разрешение владельца на Фазу 7 (parity, документация, приёмка).
- Не блокировать создание локального каркаса ожиданием интеграционных секретов: токен Telegram и доступ к Google Calendar потребуются на соответствующих этапах интеграции и должны быть получены безопасно под контролем заказчика.
- Существующий сайт и его хостинг пока не проверены: у разработчика нет доступа к панели хостинга. Не менять сайт. Проверку домена/хостинга выполнить отдельно, когда заказчик предоставит необходимые сведения или доступ.
- Отдельные начальные фотографии шести моделей уже находятся в `assets/` и описаны в `assets/catalog_images.json` (D-084). Дополнительные фотографии для старта каркаса не требуются.
- Телефон владельца и первоначальные значения справочников запрашивать только перед реализацией соответствующих пользовательских сценариев/справочников.

### 3.2. Этапы разработки

| Этап | Содержание | Статус |
|---|---|---|
| 0 | Закрытие критических бизнес-вопросов и подготовка исходных материалов | Выполнен в части утверждённых решений и стартовых ассетов; интеграционные доступы — по мере реализации соответствующих этапов |
| 1 | Каркас: репозиторий, Docker, конфиг, БД, миграции, логи, базовые тесты | Выполнен (D086, фазы 1–2); закоммичен `6bfa8fc` |
| 2 | Справочники: модели, экземпляры, цены, источники, роли | Частично выполнен (Фаза 2 D087: таблицы и seed; CRUD и интерфейсы не начаты) |
| 3 | Доменное ядро: формулы, предоплата, статусы, матрица переходов | Не начат |
| 4 | Бронирование и календарь: резервации, exclusion, буферы, перенос/отмена | Не начат |
| 5 | Клиентский бот: эндуро, сервис, контакты, размеры, чеки | Не начат |
| 6 | Веб-панель: вход, заявки, оплаты, чеки, справочники | Не начат |
| 7 | Админ-раздел бота: уведомления, карточки, быстрые действия, календарь | Не начат |
| 8 | Google Calendar: OAuth, outbox, inbound, конфликты, сверка | Не начат |
| 9 | Уведомления, напоминание за сутки, экспорт Excel/CSV | Не начат |
| 10 | Стабилизация: безопасность, бэкапы, приёмка, документация, развёртывание | Не начат |

---

## 4. Состояние бизнес-вопросов

### 4.1. Решённые уточнения

1. **Смешанная группа — решено D-065.** Гид стоит 1 000 ₽/час на всю группу независимо от числа участников и состава; аренда байков Lanza Top оплачивается отдельно. Индивидуальный выбор модели для арендатора предусмотрен D-031.
2. **Обучение на собственном мотоцикле — решено D-051.** Разрешено; тариф обучения остаётся 2 000 ₽/час на всю группу, аренда мотоцикла компании не начисляется.
3. **Предоплата для групп от 4 человек — решено D-052.** Необходимость предоплаты определяет администратор индивидуально; если назначена, сумма равна стоимости первого часа по стандартному расчёту.
4. **Стоимость мотосервиса — решено D-053.** Администратор вручную указывает итоговую стоимость после согласования с клиентом; предоплата за сервисный визит не требуется. Фиксированный прайс и автоматический калькулятор типовых работ не вводятся.
5. **Статус отменённого сервисного визита — решено D-054.** Используется отдельный статус «Отменён».
6. **Занятость сервиса — решено D-055.** Утверждённые сервисные визиты блокируют время владельца; до утверждения слот не блокируется, отмена освобождает время.
7. **Способ оплаты — решено D-056.** Клиент задаёт предпочтение, администратор согласовывает фактический способ; допускаются несколько отдельных платежей разными способами.
8. **Статус новой заявки — решено D-059.** После отправки клиентом заявка получает статус «Новая» и ожидает рассмотрения администратора.
9. **Переплата — решено D-060.** Сумма переплаты фиксируется отдельно; возврат или зачёт выбирает администратор.
10. **Срочные изменения — решено D-061.** При изменении/отмене менее чем за 24 часа уведомляется клиент и дополнительно предупреждается администратор.
11. **Экипировка для клиентов на своих байках — решено D-062.** Размеры уточняются по необходимости, если клиенту нужна экипировка Lanza Top.
12. **График и длительность аренды — решено D-063.** Работа ежедневно 11:00–18:00; максимальная аренда — 7 часов.
13. **Повторная загрузка чеков — решено D-064.** Все версии сохраняются, предыдущие помечаются как заменённые.
14. **Тариф гида для любой группы — решено D-065.** 1 000 ₽/час на всю группу независимо от состава; аренда байков компании отдельно.
15. **Google Calendar — решено D-066 и D-067.** Перенос на занятое время запрещён; занятость определяется всеми событиями общего календаря (брони, сервисные визиты, ручные записи).
16. **Передача и сопровождение — решено D-068–D-070.** Разработчик получает отдельный отзывной технический доступ по согласованию; первоначальное размещение локальное; заказчик контролирует аккаунты и получает комплект для самостоятельной эксплуатации и переноса.

### 4.2. Состояние оставшихся вопросов

- **Q-008 закрыт D-057, D-058, D-066 и D-067.** Один общий Google Calendar; удаление связанного события бронирования отменяет бронь; перенос на занятое время запрещён; при проверке учитываются все события календаря.
- **Q-015 снят ранее.** Актуальный парк — 9 физических мотоциклов и 6 моделей.
- Других открытых бизнес-вопросов из текущего списка Q-001–Q-014 не осталось. Требования по размещению, переносимости и постпередаточному сопровождению зафиксированы D-068–D-070. P-001–P-003 и P-005–P-014 утверждены решениями D-071–D-083; начальные фото и связи зафиксированы D-084. Все технические предложения P-001–P-014, необходимые для текущего проектного контура, утверждены. Вопросы D087 Q-R1–Q-R6 закрыты заказчиком; вопросы Q1, Q2 и Q5 закрыты владельцем перед Фазой 4; решения Phase 6 согласованы владельцем и зафиксированы в D-088; дополнительных открытых бизнес-вопросов D087/D088 нет. Допустимые значения `upload_source` остаются открытым техническим вопросом до определения интерфейсов загрузки и в документации фиксируются только как `TEXT NOT NULL` без enum/CHECK.

---

## 5. Ближайший следующий шаг

1. ~~Подготовить и согласовать задачу D086 для OpenCode: локальный каркас проекта, Dockerfile и Docker Compose, конфигурация окружения, PostgreSQL, Alembic, логирование, healthchecks и базовые тесты — строго в пределах утверждённой архитектуры.~~ Выполнено (фазы 1–2).
2. ~~Выполнить D086 локально на компьютере владельца и проверить результат по критериям приёмки.~~ Выполнено; Docker используется только для Lanza Top.
3. ~~Сохранить результат D086 в Git/GitHub.~~ Выполнено: коммит `6bfa8fc` (`D086: implement API and PostgreSQL foundation`).
4. Подключать Telegram и Google Calendar после подготовки безопасных доступов на соответствующих этапах.
5. Для проверки Mini App внутри Telegram использовать временный HTTPS-туннель. Выбор постоянного домена/хостинга не входит в текущий этап.

**Состояние:** бизнес-вопросы Q-001–Q-014 закрыты решениями, Q-015 снят; P-001–P-015 имеют статусы, указанные в `DECISIONS.md`. Стартовые изображения моделей получены и связаны с моделями по D-084. Технический каркас D086 (фазы 1–2) реализован, проверен и закоммичен (`6bfa8fc`). Решения D087 приняты; вопросы Q-R1–Q-R6 закрыты заказчиком, Q1, Q2 и Q5 — владельцем; выполнены и закоммичены Фаза 0 (`ce9b814`), Фаза 1 (`c9a76af`), Фаза 2 (пять таблиц, миграция `0002`, seed; `75a7ec6`), Фаза 3 (`c3512a1`), Фаза 4 (`24a8b17`) и Фаза 5 (таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, миграция `0005`; `df2f1e5`). **Фактически сейчас:** 28 таблиц и 1 VIEW (`request_payment_summary`), миграции `0001`–`0007`, head `0007`. Этапы 1 и 2 Phase 6 реализованы и проверены (335 unit, 86 integration; Alembic upgrade/check/downgrade/re-upgrade), изменения **не закоммичены**; Этап 3 (документация) выполнен. Фаза 7 не начата; Phase 6 не объявляется полностью завершённой до коммита и приёмки. Открытых бизнес-вопросов D087/D088 нет.

## 6. Правила ведения задач

- Задача считается выполненной только после проверки результата.
- Нельзя закрывать открытый вопрос предположением.
- Изменения утверждённых решений фиксируются в `DECISIONS.md` с датой и основанием.
- После каждого этапа обновляются `TASKS.md` и, при необходимости, `ARCHITECTURE.md`.
- Программный код начинается только в рамках утверждённой архитектуры и закрытых критических бизнес-правил; отсутствие интеграционных секретов не блокирует независимые локальные этапы каркаса.


## Новые задачи по D-085 — Mini App и Docker-first

- [ ] Изучить существующий сайт: стек, текущий домен, хостинг, доступные способы публикации/проксирования и ограничения тарифа. Не менять сайт до отдельного согласования.
- [ ] Спроектировать клиентские сценарии и навигацию Telegram Mini App (mobile-first) на основе утверждённых требований.
- [ ] Определить безопасную схему Telegram Web App initData validation на backend; не доверять данным клиента без серверной проверки.
- [ ] Подготовить Dockerfile для приложений и Docker Compose для локального запуска; состав контейнеров определить по фактической структуре кода.
- [ ] Настроить persistent volumes/каталоги для PostgreSQL и файлов; проверить сохранность данных при пересоздании контейнеров.
- [ ] Подготовить `.env.example`, healthchecks, команды миграций, запуска, остановки, обновления, резервного копирования и восстановления.
- [ ] Проверить локальный запуск Mini App через временный HTTPS-туннель из настоящего Telegram. Проверить актуальные ограничения бесплатного инструмента перед выбором.
- [ ] Проверить, можно ли использовать существующий домен/хостинг сайта для постоянного HTTPS URL Mini App; при необходимости сравнить альтернативы и стоимость до покупки услуг.
- [ ] Проверить перенос всей системы и данных на чистую Docker-среду/другой хост без изменения бизнес-логики.

## D087 — предметная модель (фазы)

Решения: `DECISIONS.md` (D-087, D-088), схема и правила: `docs/data-model.md`, история изменений: `CHANGELOG_D087.md`. **Фактически сейчас:** **28 таблиц и 1 VIEW** (`request_payment_summary`), миграции `0001`–`0007`, head `0007`; 7 таблиц Phase 6 реализованы Этапами 1–2 (изменения не закоммичены). Вопросы Q-R1–Q-R6 закрыты заказчиком, Q1, Q2 и Q5 — владельцем; решения Phase 6 согласованы владельцем и зафиксированы в D-088.

- [x] **Фаза 0 — документация.** Синхронизированы `DECISIONS.md`, `ARCHITECTURE.md`, `PROJECT_CONTEXT.md`, `TASKS.md`, `AGENTS.md`; созданы `docs/data-model.md` и `CHANGELOG_D087.md`. Код, тесты, миграции, БД и Docker не изменялись.
- [x] **Фаза 1 — конвенции схемы, enum'ы, матрица переходов.** Naming convention, базовые mixin'ы, типы PostgreSQL, enum'ы статусов/направлений/источников, матрица переходов заявки (Q-R2), денежные помощники, валидатор имён и реестр целостности; unit- и integration-тесты metadata. БД не изменялась; закоммичена `c9a76af`.
- [x] **Фаза 2 — локации, источники, каталог, изображения, seed.** Таблицы `locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`; миграция `0002`; идемпотентный seed (1 локация, 8 источников, 6 моделей, 9 единиц с утверждёнными кодами, 6 главных изображений через `storage_key`). Проверено: 217 unit, 25 integration, `alembic check`, downgrade/re-upgrade; закоммичено `75a7ec6`.
- [x] **Фаза 3 — клиенты и администраторы.** Таблицы `clients`, `admin_users`; миграция `0003`; клиент без обязательных контактов; `admin_users` без начальной записи. Проверено: 227 unit, 31 integration, `alembic check`, downgrade `0002`/re-upgrade, `git diff --check`; закоммичено `c3512a1`.
- [x] **Фаза 4 — заявки, черновики, участники, финансы, нумерация, история.** Таблицы `request_number_sequences`, `requests`, `request_drafts`, `enduro_details`, `service_details`, `request_participants`, `request_motorcycles`, `request_price_lines`, `request_finance`, `request_status_history`; миграция `0004`; нумерация `YYYY-NNNNNN`, TTL черновиков 7 дней, лимит участников 1–10 только для Enduro-заявок (Service-заявки не ограничиваются) с защитой от гонок, append-only история. Проверено: 261 unit, 44 integration, `alembic check`, downgrade `0003`/re-upgrade, `git diff --check`; закоммичено `24a8b17`.
- [x] **Фаза 5 — брони, календарь, резервации, история броней.** Таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`; миграция `0005`; четыре статуса, EXCLUDE-ограничение, append-only история, правило `tentative`/`confirmed`/`cancelled`/`completed` (Q-R4, Q-R6). Проверено: 276 unit, 55 integration, `alembic check`, upgrade/downgrade `0004`/re-upgrade, `git diff --check`; закоммичено `df2f1e5`.
- [ ] **Фаза 6 — финансовая модель, платежи, возвраты, чеки, сводный статус (D-088; Этапы 1–2 реализованы и проверены, изменения не закоммичены; Этап 3 — документация выполнен; впереди коммит и Фаза 7).** 7 таблиц: `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`; VIEW `request_payment_summary`. Миграция `0006` — финансовая основа: перенос `total_amount` из `request_finance` в `requests` (nullable), `request_finance_history`, платежи, возвраты, ограничения/триггеры/индексы; downgrade `0006` при `NULL` в `requests.total_amount` обязан отказаться от выполнения. Миграция `0007` — чеки, версии, `receipt_group_history`, VIEW. Правила платежей и полномочий, возвратов (лимит `pending + completed` на уровне PostgreSQL), групп версий чеков, `upload_source`, формул VIEW и `aggregate_status`, append-only и защиты от удаления — по D-088 и `docs/data-model.md`.
  - [x] **Этап 1 — финансовая модель** (реализовано, не закоммичено): миграция `0006`, 5 таблиц (`request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`), ORM, триггеры/ограничения, downgrade guards; unit/integration/race-тесты.
  - [x] **Этап 2 — чеки и VIEW** (реализовано, не закоммичено): миграция `0007`, таблицы `receipts` и `receipt_group_history`, версионирование и история привязки, VIEW `request_payment_summary`, ORM и `integrity.py`; unit/integration/race-тесты. Проверено: 335 unit, 86 integration; Alembic upgrade/check/downgrade/re-upgrade.
  - [x] **Этап 3 — актуализация документации** (2026-12-28): обновлены восемь документов; код, миграции и тесты не изменялись; commit и push не выполнялись.
- [ ] **Фаза 7 — parity, документация, приёмка.** Schema-parity тесты, полный набор unit/integration/race, окончательная актуализация `docs/data-model.md` и `README.md` по факту реализации и приёмка.

Следующий шаг: согласование коммита изменений Этапов 1–2 Phase 6 (на данный момент не закоммичены) и затем отдельное разрешение владельца на Фазу 7 (parity, документация, приёмка). Открытых вопросов D087/D088 нет: Q1, Q2 и Q5 закрыты владельцем; решения Phase 6 согласованы владельцем и зафиксированы в D-088 (см. `DECISIONS.md`). Допустимые значения `upload_source` не утверждены до определения интерфейсов загрузки; enum/CHECK не вводится. Автоматическая проверка доступности, автоподбор техники, Google Calendar, бот, Mini App, веб-панель, авторизация, файловое хранилище, формулы расчёта, FSM, уведомления и отчёты в D087/Phase 6 не входят.

## Технические наблюдения Phase 6 (не исправлялись)

1. **Потенциальный deadlock триггеров условий предоплаты.** `enforce_request_finance_conditions` и `enforce_requests_total_amount_conditions` при одновременном изменении `requests.total_amount` и `request_finance.prepayment_amount` одной заявки могут взаимно блокировать строки. PostgreSQL должен отменить одну из транзакций; данные при этом не повреждаются. Критичность низкая; вынести в отдельную техническую задачу для последующего рассмотрения. Код и миграции не изменялись.
2. **Описательный реестр `IMMUTABLE_COLUMNS` в `src/app/db/integrity.py`** не полностью отражает условную изменяемость некоторых полей, защищённых SQL-триггерами (например, поля подтверждения/аннулирования `payments` и поля загрузки `receipts`). Окончательная защита целостности обеспечивается PostgreSQL-триггерами; Python-реестр не является исчерпывающим описанием всех SQL-правил. `integrity.py` не изменялся; наблюдения не являются исправленными дефектами — вынести в отдельную техническую задачу для последующего рассмотрения.
