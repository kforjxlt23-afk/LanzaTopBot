# CHANGELOG D-087

## 2027-01-02 — D-087 Phase 7, Stage 7: финальная runtime-проверка

Выполнена финальная runtime-проверка Phase 7 на изолированной тестовой PostgreSQL; рабочая БД `lanzatop` не использовалась. **Изменения Stage 1–5 по-прежнему не закоммичены**; окончательная приёмка и коммит — по решению владельца.

- Безопасность окружения: `db-test` (`127.0.0.1:5433`), БД `lanzatop_test` с маркером `lanzatop.environment = 'test'`; интеграционные фикстуры создают только временные БД `lanzatop_test_<hex>` и удаляют их. После прогона временные БД отсутствуют.
- Unit-тесты: `.\.venv\Scripts\python.exe -m pytest tests\unit -q` — **342 passed**, failed 0, skipped 0, exit code 0.
- Integration-тесты: `.\.venv\Scripts\python.exe -m pytest tests\integration -q` с `TEST_DATABASE_URL` на `lanzatop_test` — **136 passed**, failed 0, skipped 0, exit code 0; включая все 50 тестов Phase 7 (`0008`–`0011`, TRUNCATE guard, межтабличные инварианты, write-skew, финансовые и резервационные race-сценарии).
- Runtime schema parity: upgrade с пустой БД до head `0011`, `alembic check` без расхождений, 28 таблиц в metadata, VIEW `request_payment_summary` вне `Base.metadata`; отсутствие default/sequence у `request_number_sequences.year` подтверждено.
- Итоговый вердикт: **READY FOR FINAL ACCEPTANCE**.
- В Stage 7 изменены только `TASKS.md` и `CHANGELOG_D087.md`; остальные файлы и исторические записи не изменялись.

## 2027-01-01 — D-087 Phase 7, Stage 1–6: синхронизация документации после технических исправлений

Выполнены Stage 1–6 Phase 7 D-087. **Phase 6 (D-088) реализована и закоммичена `38b9720`**; HEAD на начало Stage 6 — `7eb0d98`. **Phase 7 не завершена:** Stage 1–5 реализованы и проверены, но их изменения находятся в рабочем дереве и **не закоммичены**; Stage 6 — только синхронизация документации; впереди Stage 7 — финальная приёмка. Бизнес-правила D-088 не изменялись; D-089 остаётся утверждённым документально и нереализованным.

### Stage 1–5 (технические изменения; не закоммичены)

- **Stage 1 — baseline audit:** зафиксировано расхождение документации с фактической реализацией (head `0007` против последующих миграций), описаны технические наблюдения Phase 6 и план исправлений.
- **Stage 2 — runtime schema parity и миграция `0008`:** `0008` удаляет server default и sequence у `request_number_sequences.year`; год передаёт приложение.
- **Stage 3 — миграции `0009` и `0010`:** `0009` добавляет TRUNCATE-защиту `request_status_history` и `booking_status_history` (`prevent_status_history_truncate()`, SQLSTATE `check_violation`); `0010` добавляет preflight-проверку существующих данных и межтабличные триггеры для `calendar_entries`/`bookings` и `manual_block`-резервирований.
- **Stage 4 — миграция `0011` и race-condition tests:** `0011` сериализует межтабличные проверки advisory-lock'ами (namespace `1337011` для booking, `1337012` для calendar entry) с фиксированным порядком захвата, повторной проверкой после блокировки и защитой от write skew в `READ COMMITTED`; downgrade восстанавливает тела функций `0010`.
- **Stage 5 — описательный integrity registry:** в `src/app/db/integrity.py` реестр разделён на `IMMUTABLE_COLUMNS`, `CONDITIONALLY_MUTABLE_COLUMNS`, `INTERNAL_TRIGGER_COLUMNS` и `ROW_FROZEN_AFTER_STATUS`; синтетический PK `id` исключён из колонковых реестров соглашением, `request_finance.request_id` сохранён. SQL-функции, триггеры и миграции в рамках C-01 не изменялись; реестр остаётся описательным, окончательная защита — PostgreSQL-триггеры. Deadlock условий предоплаты (`enforce_request_finance_conditions` и `enforce_requests_total_amount_conditions`) оставлен известным принятым ограничением (B-01): на уровне БД не исправляется, будущий service layer должен обеспечивать единый lock order и bounded retry всей транзакции при `40P01`/`40001`.
- **Исторические результаты тестов (отдельные прогоны этапов, не единый итог, не суммировать):** Stage 1 — **432 passed**; Stage 2 — **425 passed**; Stage 3 — **444 passed**; Stage 4 — **472 passed**; Stage 5 — **342 unit passed**.

### Stage 6 — синхронизация документации

- Актуализированы восемь документов: `README.md`, `docs/data-model.md`, `DECISIONS.md`, `TASKS.md`, `AGENTS.md`, `PROJECT_CONTEXT.md`, `ARCHITECTURE.md`, `CHANGELOG_D087.md`. Общий статус: **28 таблиц и 1 VIEW** (`request_payment_summary`), миграции `0001`–`0011`, head `0011`; Phase 6 закоммичена `38b9720`, изменения Stage 1–5 не закоммичены, Phase 7 не завершена.
- Отражены миграции `0008`–`0011`, TRUNCATE-защита, межтабличные инварианты и защита от write skew, исправление реестра `integrity.py`, ограничение по deadlock (B-01), отсутствие изменений бизнес-правил D-088 и сохранение D-089 нереализованным.
- Код, ORM, SQL, миграции `0001`–`0011`, тесты, Docker, зависимости и `.env` в Stage 6 не изменялись; тесты, Alembic и БД в Stage 6 не запускались.
- Старые записи этого файла сохранены без изменений; коммит и push в Stage 6 не выполнялись.

## 2026-12-29 — D-089: документальное закрепление публичного календаря доступности техники

Зафиксировано утверждённое заказчиком и владельцем проекта решение D-089 «Публичный календарь доступности техники и клиентский сценарий бронирования». Изменения только документационные; **реализация D-089 не начиналась**, публикация календаря, единая система доступности, календарь в Telegram Mini App и административный календарь не реализованы. D-088 и ранее утверждённые решения не пересматривались; D-087 Phase 6 и Фаза 7 не затрагивались. Коммит и push не выполнялись.

### Изменённые документы

- `DECISIONS.md` — добавлено утверждённое решение D-089 с полным содержанием: точка входа (публичная Telegram-группа, тема «Записаться»), требования к постоянной публикации с календарём, переход в Telegram Mini App по кнопке «Записаться», единый источник доступности и серверная защита от конкурентного бронирования, административный календарь, границы реализации; зафиксировано, что таблицы Phase 5 рассматриваются как основа без вывода о достаточности схемы.
- `PROJECT_CONTEXT.md` — добавлен §7.3 с клиентским сценарием и требованиями D-089, дополнены §2.1, §10.2 (календарь занятости техники) и §16.1 (перечень утверждённых решений); статус проекта дополнен отметкой о документальном закреплении D-089.
- `ARCHITECTURE.md` — добавлен §18 с описанием взаимодействия публичной публикации в теме «Записаться», Telegram Mini App, единой системы доступности и будущего административного календаря, а также границами реализации и защиты от гонок.
- `TASKS.md` — добавлены будущие невыполненные задачи по D-089 (технический анализ достаточности Phase 5, единая доступность, публикация и её обновление, календарь Mini App, серверная проверка и защита от гонок, административный календарь, тесты, неурегулированные параметры); статус и дата обновления дополнены отметкой о D-089.
- `README.md` — добавлен краткий раздел «Публичный календарь доступности техники (D-089, не реализовано)», строка в таблице компонентов и пункт в списке нереализованного; явно указано, что функциональность пока не реализована.
- `CHANGELOG_D087.md` — добавлена эта запись.

### Проверки

- Код, ORM-модели, SQL, миграции `0001`–`0007`, тесты, зависимости и Docker-конфигурация не изменялись; реализация бота, Mini App, API и административного календаря не начиналась.
- Не добавлены неподтверждённые бизнес-правила (шаг временных интервалов, минимальная продолжительность аренды и т.п.); ранее утверждённые D-007, D-063, D-066, D-067, D-077 сохранены.
- `git diff --check` — без ошибок пробелов.
- `git status --short` — изменены только перечисленные документы; коммит и push не выполнялись.

## 2026-12-28 — D-087 Phase 6, Этапы 1–2: финансовая основа, чеки и VIEW `request_payment_summary` (и Этап 3 — документация)

Реализованы Этапы 1 и 2 Phase 6 D-087 по утверждённым правилам D-088. **Изменения находятся в рабочем дереве и не закоммичены; commit и push не выполнялись.** Формально Фаза 6 не объявляется полностью завершённой: впереди коммит изменений и Фаза 7 (parity, документация, приёмка). Бизнес-правила D-088 не изменялись.

### Миграции

- `migrations/versions/0006_financial_core.py` (`revision = '0006'`, `down_revision = '0005'`) — финансовая основа: перенос `total_amount` из `request_finance` в `requests` (nullable, `NULL` — не назначена, `0` — бесплатная), таблицы `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`; CHECK-ограничения, межтабличные триггеры условий предоплаты (`trg_request_finance_conditions`, `trg_requests_total_amount_guard`), триггеры статусов/неизменяемости платежей и возвратов, конкурентная защита лимита возвратов (`FOR UPDATE` платежа), append-only/delete/truncate guards; downgrade guards (отказ при `NULL` в `requests.total_amount`, отсутствии `request_finance`, непустых новых таблицах) и перенос сумм обратно.
- `migrations/versions/0007_receipts_and_payment_summary.py` (`revision = '0007'`, `down_revision = '0006'`) — таблицы `receipts`, `receipt_group_history`, `uq_receipts_current_per_group` (partial unique по `is_current`), версионирование и атомарная замена текущей версии триггером, прямой UPDATE только `NULL → payment_id`, deferred-триггеры согласованности привязки/истории, advisory-lock по группе чеков → `payments FOR SHARE` → строки чеков/истории, append-only/delete/truncate guards; VIEW `request_payment_summary` (все заявки, раздельные агрегаты платежей и возвратов, формулы D-088 и `aggregate_status`); downgrade guards при непустых `receipts`/`receipt_group_history`.
- Миграции `0001`–`0005` не изменялись. `0006`–`0007` — untracked; head — `0007`.
- Границы сохранены: `upload_source` — `TEXT NOT NULL` без CHECK/enum; `receipt_groups` и `uq_receipts_current_per_payment` не создавались; статусы недействительности чеков не вводились; перепривязка/отвязка групп не добавлялась.

### Семь новых таблиц и VIEW

- `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`.
- VIEW `request_payment_summary` — вычисляемый сводный статус оплаты; `net_paid_amount`, `available_refund_amount`, `remaining_amount`, `overpaid_amount`, `aggregate_status` по D-088; включает все заявки и не размножает суммы.

### ORM и `integrity.py`

- Созданы ORM-модели `src/app/db/models/{payment,payment_history,payment_refund,payment_refund_history,receipt,receipt_group_history,request_finance_history}.py` и standalone read-only маппинг VIEW `src/app/db/models/request_payment_summary.py` вне `Base.metadata.tables`; обновлён `src/app/db/models/__init__.py`.
- `Base.metadata.tables` содержит ровно 28 таблиц; VIEW намеренно не входит в `Base.metadata.tables`.
- `src/app/db/integrity.py`: `receipt_group_history` добавлена в append-only и защиту от удаления; `request_id` добавлен в immutable-колонки `receipts`; ошибочного `uq_receipts_current_per_payment` нет. `IMMUTABLE_COLUMNS` остаётся описательным реестром (окончательная защита — SQL-триггеры).

### Тесты и проверки

- Unit-тесты: `.\.venv\Scripts\python.exe -m pytest tests/unit -q` — **335 passed** (включая `tests/unit/test_db_phase6_models.py` и `tests/unit/test_db_phase6_stage2_models.py`).
- Integration-тесты с `TEST_DATABASE_URL` на `127.0.0.1:5433`: **86 passed**, включая `tests/integration/test_phase6_stage2_schema.py` — 8 passed и `tests/integration/test_phase6_stage2_race.py` — 6 passed (плюс `test_phase6_schema.py` и `test_phase6_race.py` Этапа 1).
- Покрыты backfill, финансовые CHECK/переходы/append-only/delete/truncate, downgrade guards и roundtrip, версии чеков, привязка/история, все сценарии VIEW, конкурентные возвраты, конкурентная загрузка версии, конкурентная привязка групп, гонки `void`/binding и отсутствие deadlock с возвратами.
- Alembic на временной БД: `upgrade head` → `0007`, `alembic check` — `No new upgrade operations detected`, `downgrade 0006` → `upgrade 0007` → `downgrade 0005` → `upgrade head`, `alembic current` — `0007 (head)`; временная БД удалена.

### Этап 3 — актуализация документации (2026-12-28)

- Обновлены восемь документов: `DECISIONS.md` (статус Phase 6 и D-088, 28 таблиц, 1 VIEW, `0006`–`0007`, head `0007`, Этапы 1–2 реализованы, не закоммичены), `docs/data-model.md` (сняты пометки «целевая/не реализовано», исправлено описание `is_current`/`replaced_at`, зафиксированы разграничение полномочий на уровне домена/интерфейса, известное ограничение без `receipt_groups` и два технических наблюдения), `TASKS.md`, `ARCHITECTURE.md`, `PROJECT_CONTEXT.md`, `AGENTS.md`, `README.md`, `CHANGELOG_D087.md`.
- Код, миграции `0001`–`0007`, тесты, Docker и зависимости при Этапе 3 не изменялись; commit и push не выполнялись.
- Технические наблюдения (не исправлялись, не являются исправленными дефектами): потенциальный deadlock между `enforce_request_finance_conditions` и `enforce_requests_total_amount_conditions` при одновременном изменении `total_amount` и `prepayment_amount` одной заявки (PostgreSQL отменяет одну транзакцию, данные не повреждаются; критичность низкая); описательный реестр `IMMUTABLE_COLUMNS` в `integrity.py` не полностью отражает условную изменяемость полей, защищённых SQL-триггерами (окончательная защита — PostgreSQL-триггеры).

## 2026-12-25 — D-088: согласование документации Phase 6 (без реализации)

Согласованы и отражены в восьми документах решения D-088 для Phase 6 D-087: финансовая модель, платежи, возвраты, чеки, `receipt_group_history` и VIEW `request_payment_summary`. **Реализация Phase 6 не выполнялась:** фактически сейчас 21 таблица, миграции `0001`–`0005`, head `0005`; целевая модель — 28 таблиц и 1 VIEW, миграции `0006`–`0007`; 7 целевых таблиц (`request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`) и VIEW не созданы. Код, ORM-модели, миграции, тесты, Docker и `.env*` не изменялись; коммит не выполнялся.

### Изменённые документы

- `DECISIONS.md` — добавлено решение D-088; уточнены D-087 (статус, состав 21 текущей / 28 целевых таблиц, §15), D-060, D-064, D-079, D-028/D-039.
- `docs/data-model.md` — целевая схема 28 таблиц и 1 VIEW с пометками current/planned; перенос `total_amount` в `requests`, `request_finance_history`, новые таблицы платежей/возвратов/чеков/`receipt_group_history`, `upload_source`, формулы VIEW, ограничения/триггеры/индексы; убрано правило `uq_receipts_current_per_payment`.
- `ARCHITECTURE.md` — обновлены статус D-087/D-088, §8.2, §8.4, §8.5, §8.7, §11.3, §16: текущее состояние 21 таблица (`0001`–`0005`) отделено от целевой Phase 6 (28 таблиц + VIEW, `0006`–`0007`).
- `PROJECT_CONTEXT.md` — статус, §9/§9.1/§9.2, статусы §13, раздел D-087/D-088: правила D-088 и разделение фактического и целевого состояния.
- `TASKS.md` — актуализированы текущий этап, статус Фазы 5 (закоммичена `df2f1e5`), состав Phase 6 (7 таблиц, VIEW, миграции `0006`–`0007`), чек-лист и следующий шаг; добавлена запись о документационном согласовании D-088.
- `AGENTS.md` — §7 и блок обязательных правил D-087/D-088: 21 текущая vs 28 целевых таблиц, 7 целевых таблиц, правила платежей/возвратов/чеков/VIEW/истории, границы и миграции Phase 6.
- `README.md` — фактическое состояние 21 таблицы и `0001`–`0005` (Фаза 5 закоммичена `df2f1e5`), добавлено описание планируемых миграций `0006`–`0007`.
- `CHANGELOG_D087.md` — добавлена эта запись.

### Проверки

- `git diff --check` — без ошибок пробелов.
- Изменены только 8 разрешённых документов; код, ORM-модели, миграции, тесты, Docker и `.env*` не изменялись.
- Сверено разделение current/planned: 21 таблица и миграции `0001`–`0005` (head `0005`) сейчас; 28 таблиц, 1 VIEW, 7 новых таблиц и миграции `0006`–`0007` — цель Phase 6.
- Проверено отсутствие утверждений о реализованной Phase 6, единый перечень 7 целевых таблиц, включение `receipt_group_history` в append-only и защиту от удаления, формулы VIEW и `aggregate_status`, полномочия, версии чеков, `upload_source`, downgrade guard `0006`.
- Реализация Phase 6 не начиналась; решения D-088 согласованы, отдельные бизнес-вопросы закрыты, значения `upload_source` остаются открытым техническим вопросом.

## 2026-12-24 — Фаза 5: брони, календарь, резервации, история броней

Выполнена только Фаза 5 D-087. Добавлены четыре таблицы предметной модели броней, календаря, резерваций и истории статусов броней, миграция `0005`, ORM-модели и unit/integration/race-тесты. Авторизация, Telegram-бот, Mini App, административная панель, Google Calendar, платёжные интеграции, файловое хранилище, сервисы бизнес-логики, проверка доступности и бизнес-процессы не реализовывались. `Dockerfile`, `docker-compose.yml`, `.env*`, `src/app/db/seed/**`, зависимости, миграции `0001`–`0004`, существующие модели Фаз 2–4 и API не изменялись. Изменения находились в рабочем дереве и не были закоммичены на момент выполнения; впоследствии закоммичены `df2f1e5` (`D087: complete phase 5 bookings and reservations`). Фаза 6 не начиналась.

### Созданные файлы

- `src/app/db/models/booking.py` — ORM-модель `Booking` (`bookings`) с уникальным `request_id`, FK на `requests`/`admin_users` `ON DELETE NO ACTION`, CHECK `paid_end > paid_start` и статусами брони.
- `src/app/db/models/calendar.py` — ORM-модель `CalendarEntry` (`calendar_entries`) с CHECK типов `enduro_booking`/`service_visit`/`manual_note`/`manual_unit_block`, матрицей привязок, парными границами и `end_at > start_at` при наличии, а также индексами `ix_calendar_entries_request_id`, `ix_calendar_entries_location_id_start_at`.
- `src/app/db/models/reservation.py` — ORM-модель `MotorcycleReservation` (`motorcycle_reservations`) с `TSTZRANGE`, CHECK `NOT isempty(period) AND lower_inc(period) AND NOT upper_inc(period)`, ровно одним источником и EXCLUDE `ex_motorcycle_reservations_unit_period` `USING gist (unit_id WITH =, period WITH &&) WHERE released_at IS NULL`; индексы `ix_motorcycle_reservations_unit_id`, частичные `ix_motorcycle_reservations_booking_id` и `ix_motorcycle_reservations_calendar_entry_id`.
- `src/app/db/models/booking_history.py` — ORM-модель `BookingStatusHistory` (`booking_status_history`) с FK `ON DELETE NO ACTION`, CHECK статусов без матрицы переходов и индексами `ix_booking_status_history_booking_id_changed_at`, `ix_booking_status_history_changed_by_admin_id`.
- `migrations/versions/0005_bookings_calendar_reservations.py` — ревизия `0005` (`down_revision = '0004'`): четыре таблицы, ограничения, семь дополнительных индексов, функция `prevent_booking_status_history_mutation()` и триггер `trg_booking_status_history_append_only` (`BEFORE UPDATE OR DELETE`, SQLSTATE `check_violation`, текст `booking_status_history is append-only`); `downgrade` удаляет триггер, функцию, индексы и таблицы в обратном порядке без `CASCADE` и без удаления `btree_gist`.
- `tests/unit/test_db_phase5_models.py` — 15 unit-тестов моделей, ограничений, EXCLUDE, индексов, FK `NO ACTION`, типов и timestamps.
- `tests/integration/test_phase5_schema.py` — проверки PostgreSQL: таблицы/колонки/типы/defaults, ограничения/индексы/триггер/функция, пустые таблицы; CHECK/UNIQUE/FK и запрет удаления родителей; матрица `calendar_entries` и `motorcycle_reservations`; период `[)`; EXCLUDE для одного/разных экземпляров и соприкасающихся интервалов; освобождение по `released_at` и сохранение резервации при `completed`; append-only UPDATE/DELETE и допустимость INSERT; конкурентные пересекающиеся и соседние резервации; downgrade `0005 → 0004` с сохранением данных Фаз 2–4 и `btree_gist`, повторный upgrade.

### Изменённые файлы

- `src/app/db/models/__init__.py` — регистрация четырёх моделей Фазы 5, всего 21 таблица.
- `tests/unit/test_db_naming.py`, `tests/unit/test_db_mixins_types.py`, `tests/unit/test_db_phase2_models.py`, `tests/unit/test_db_phase3_models.py`, `tests/unit/test_db_phase4_models.py` — ожидания exact-set 21 таблицы.
- `tests/integration/test_metadata.py` — 21 таблица, ревизии `0005`–`0001`, head `0005`.
- `tests/integration/test_phase2_schema.py`, `tests/integration/test_phase3_schema.py`, `tests/integration/test_phase4_schema.py` — учёт таблиц Фазы 5 в полном списке таблиц БД; downgrade-тест Фазы 4 явно использует ревизию `0004`.
- `AGENTS.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `PROJECT_CONTEXT.md`, `README.md`, `TASKS.md`, `docs/data-model.md`, `CHANGELOG_D087.md` — синхронизация фактического статуса Фаз 4–5, состава 21 таблицы из 24 и оставшихся `payments`, `payment_history`, `receipts`, VIEW `request_payment_summary`.

### Проверки

- Unit-тесты: `.\.venv\Scripts\python.exe -m pytest tests/unit -q` — **276 passed**.
- Integration-тесты на Windows с `TEST_DATABASE_URL` (PostgreSQL `db-test`, `127.0.0.1:5433`, маркер `lanzatop.environment = 'test'`): `.\.venv\Scripts\python.exe -m pytest -m integration -q` — **55 passed**.
- `alembic upgrade head` — `0005`; `alembic check` — `No new upgrade operations detected.`; `alembic downgrade 0004` — `0004`; повторный `alembic upgrade head` — `0005`; повторный `alembic check` — `No new upgrade operations detected.`
- Integration-тест downgrade `0005 → 0004` и повторный upgrade `head`: успешно; таблицы Фазы 5, функция и триггер удалены, данные Фаз 2–4 и расширение `btree_gist` сохранены, после повторного upgrade таблицы Фазы 5 пусты.
- `git diff --check` — без ошибок пробелов; на момент выполнения рабочее дерево не коммитилось; впоследствии изменения закоммичены `df2f1e5` (`D087: complete phase 5 bookings and reservations`).

## 2026-12-23 — Фаза 4: заявки, черновики, участники, финансы, нумерация, история

Выполнена только Фаза 4 D-087. Добавлены десять таблиц предметной модели заявок, миграция `0004`, ORM-модели, модуль атомарной нумерации и unit/integration/race-тесты. Авторизация, Telegram-бот, Mini App, административная панель, Google Calendar, платёжные интеграции, файловое хранилище, FSM, проверка доступности, автоподбор техники и бизнес-процессы не реализовывались. `Dockerfile`, `docker-compose.yml`, `.env*`, `src/app/db/seed/**`, миграции `0001`–`0003`, существующие модели Фаз 2–3 и API не изменялись. На момент выполнения изменения находились в рабочем дереве и не были закоммичены; впоследствии закоммичены `24a8b17` (`D087: complete phase 4 requests`).

### Закрытые вопросы Q1, Q2, Q5

- **Q1:** правило `bike_source = 'company'` требует `motorcycle_model_id`; закрыто обязательным CHECK `bike_source <> 'company' OR motorcycle_model_id IS NOT NULL` в ORM, миграции и тестах (без триггера).
- **Q2:** `requests.source_id` и `requests.client_id` — `NOT NULL`; `request_drafts.client_id` — nullable; `request_drafts.direction` — `NOT NULL`.
- **Q5:** `request_price_lines.quantity` — `NUMERIC(12,2) NOT NULL CHECK (quantity > 0)`; `request_price_lines.hours` — `NUMERIC(12,2) NULL CHECK (hours IS NULL OR hours > 0)`; `enduro_details.format`/`experience`/`track_type` — `TEXT NULL`, `start_at` — `TIMESTAMPTZ NULL`, `paid_hours` — `INTEGER NOT NULL CHECK BETWEEN 1 AND 7`; размеры участников — `TEXT NULL`; `request_motorcycles.quantity`/`hours` остаются `INTEGER`.

### Созданные файлы

- `src/app/db/models/request.py` — ORM-модели `RequestNumberSequence`, `Request`, `RequestDraft`.
- `src/app/db/models/request_details.py` — ORM-модели `EnduroDetails`, `ServiceDetails`.
- `src/app/db/models/request_items.py` — ORM-модели `RequestParticipant`, `RequestMotorcycle`, `RequestPriceLine`.
- `src/app/db/models/request_finance.py` — ORM-модель `RequestFinance`.
- `src/app/db/models/request_history.py` — ORM-модель `RequestStatusHistory`.
- `src/app/db/request_numbering.py` — формат `YYYY-NNNNNN`, год по `Europe/Moscow`, атомарный upsert с `WHERE request_number_sequences.last_value < 999999 RETURNING last_value` и `RequestNumberExhausted` при исчерпании без переноса.
- `migrations/versions/0004_requests.py` — ревизия `0004` (`down_revision = '0003'`): десять таблиц, PK/UNIQUE/CHECK/FK, индексы, триггеры и функции неизменяемости `requests.public_no`, append-only `request_status_history`, блокировки/лимита участников и отложенной проверки 1–10 для эндуро; `downgrade` удаляет триггеры, функции, индексы и таблицы в обратном порядке.
- `tests/unit/test_db_phase4_models.py` — exact-set 17 таблиц, колонки, типы, nullable, defaults, имена/состав ограничений, индексы, FK `NO ACTION`, отсутствие дублирующих индексов и счётчика участников, денежные типы `Decimal`.
- `tests/unit/test_request_numbering.py` — формат и валидация, граница года `Europe/Moscow`, атомарный SQL, форматирование результата и ошибка исчерпания.
- `tests/integration/test_phase4_schema.py` — проверки схемы PostgreSQL: таблицы/колонки/defaults, ограничения, индексы, триггеры/функции, пустые таблицы; CHECK/UNIQUE/FK; неизменяемость `public_no`; append-only история; черновики и JSONB; детали и финансы; участники 0/1/10/11 и сервис без лимита; конкурентная нумерация и исчерпание; конкурентные вставки и перенос участников без deadlock; downgrade `0004 → 0003` с сохранением данных Фаз 2–3 и `btree_gist` и повторный upgrade.

### Изменённые файлы

- `src/app/db/models/__init__.py` — регистрация десяти моделей Фазы 4, всего 17 таблиц.
- `src/app/db/integrity.py` — механизм Q1 зафиксирован как CHECK `ck_request_participants_company_requires_model`.
- `pyproject.toml` — добавлена зависимость `tzdata==2026.6` для IANA-зоны `Europe/Moscow`.
- `tests/unit/test_db_integrity.py` — проверка закрытого механизма Q1.
- `tests/unit/test_db_naming.py`, `tests/unit/test_db_mixins_types.py`, `tests/unit/test_db_phase2_models.py`, `tests/unit/test_db_phase3_models.py` — ожидания exact-set 17 таблиц.
- `tests/integration/test_metadata.py` — 17 таблиц, ревизии `0004`–`0001`, head `0004`; явный импорт `app.db.models` для изолированного запуска.
- `tests/integration/test_phase2_schema.py`, `tests/integration/test_phase3_schema.py` — учёт таблиц Фазы 4 в полном списке таблиц БД.
- `AGENTS.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `PROJECT_CONTEXT.md`, `README.md`, `TASKS.md`, `docs/data-model.md`, `CHANGELOG_D087.md` — синхронизация фактического статуса Фаз 3–4, закрытых Q1/Q2/Q5, состава 17 таблиц и деталей схемы.

### Проверки

- Unit-тесты: `.\.venv\Scripts\python.exe -m pytest -q tests/unit` — **261 passed**.
- Integration-тесты на Windows с `TEST_DATABASE_URL` (PostgreSQL `db-test`, `127.0.0.1:5433`, маркер `lanzatop.environment = 'test'`): **44 passed**.
- Integration-тест `alembic check` — `No new upgrade operations detected.`
- Integration-тест downgrade `0004 → 0003` и повторный upgrade `head`: успешно; таблицы Фазы 4 и их функции удалены, данные `clients`/`admin_users` и расширение `btree_gist` сохранены, после повторного upgrade таблицы Фазы 4 пусты.
- `git diff --check` — без ошибок пробелов; на момент выполнения рабочее дерево не коммитилось; впоследствии Фаза 4 закоммичена `24a8b17` (`D087: complete phase 4 requests`).

## 2026-12-23 — Фаза 3: клиенты и администраторы

Выполнена только Фаза 3 D-087 строго по согласованному плану. Добавлены таблицы `clients` и `admin_users`, миграция `0003`, ORM-модели и тесты. Авторизация, аутентификация, сессии, Argon2, CSRF, API, Telegram-бот, Mini App, административная панель, seed клиентов/администраторов, нормализация телефона и начальная учётная запись владельца не реализовывались. `src/app/db/seed/**`, миграции `0001`/`0002`, существующие модели Фазы 2, `Dockerfile`, `docker-compose.yml`, `.env*` и API не изменялись. На момент выполнения изменения не были закоммичены; впоследствии закоммичены `c3512a1` (`D087: implement phase 3 clients and admin users`).

### Созданные файлы

- `src/app/db/models/client.py` — ORM-модель `Client` (`clients`).
- `src/app/db/models/admin_user.py` — ORM-модель `AdminUser` (`admin_users`).
- `migrations/versions/0003_clients_admin_users.py` — ревизия `0003` (`down_revision = '0002'`): таблицы `clients` и `admin_users` с типами, nullable/defaults и ограничениями `pk_clients`, `uq_clients_telegram_id`, `uq_clients_phone_normalized`, `pk_admin_users`, `uq_admin_users_telegram_id`, `uq_admin_users_login`, `ck_admin_users_role`; без FK, лишних CHECK, индексов и seed; `downgrade` удаляет `admin_users` и `clients`.
- `tests/unit/test_db_phase3_models.py` — состав metadata из 7 таблиц, колонки, типы, nullable, defaults, имена и состав ограничений, CHECK роли, отсутствие лишних CHECK/FK/индексов.
- `tests/integration/test_phase3_schema.py` — проверки реальной схемы PostgreSQL: колонки, типы, nullable, defaults, ограничения, индексы, отсутствие FK/лишних CHECK, пустые таблицы после миграции, вставка клиента только с `first_name`, несколько NULL в nullable unique, привязка `telegram_id` позднее, дубликаты и обязательные поля, роли `owner`/`admin`, недопустимая роль.

### Изменённые файлы

- `src/app/db/models/__init__.py` — регистрация `Client` и `AdminUser`.
- `tests/unit/test_db_naming.py`, `tests/unit/test_db_mixins_types.py`, `tests/unit/test_db_phase2_models.py` — учёт двух таблиц Фазы 3 в проверках полного состава metadata с сохранением проверок Фаз 1–2.
- `tests/integration/test_metadata.py` — ожидания: 7 таблиц, ревизии `0003`/`0002`/`0001`, head `0003`.
- `tests/integration/test_phase2_schema.py` — учёт таблиц Фазы 3 в проверке полного списка таблиц БД.
- `tests/integration/test_migrations.py` — integration-тест downgrade `0003 → 0002` с сохранением таблиц Фазы 2 и `btree_gist` и повторным `upgrade head`.
- `TASKS.md`, `CHANGELOG_D087.md`, `AGENTS.md`, `DECISIONS.md`, `ARCHITECTURE.md`, `docs/data-model.md`, `PROJECT_CONTEXT.md`, `README.md` — синхронизация фактического статуса Фаз 2–3.
- `CHANGELOG_D087.md` — добавлен настоящий раздел.

### Проверки

- Unit-тесты: `.\.venv\Scripts\python.exe -m pytest -q tests/unit` — **227 passed**.
- Integration-тесты на Windows с `TEST_DATABASE_URL` (PostgreSQL `db-test`, `127.0.0.1:5433`): **31 passed**.
- `python -m alembic upgrade head` на отдельной временной БД: `0003 (head)`.
- `python -m alembic check`: `No new upgrade operations detected.`
- `python -m alembic downgrade 0002` — `0002`; повторный `python -m alembic upgrade head` — `0003 (head)`; integration-тест подтверждает удаление `clients`/`admin_users`, сохранение таблиц Фазы 2, данных `locations` и расширения `btree_gist`.
- `git diff --check` — без замечаний; Docker-файлы, seed и миграции `0001`/`0002` не изменялись.

### Открытые вопросы

- **Q1:** механизм правила `bike_source = 'company'` требует `motorcycle_model_id` (CHECK или триггер) — не решён, срок — до Фазы 4.
- **Q2:** nullability `requests.source_id`/`client_id`, `request_drafts.client_id`/`direction` — не решён, срок — до Фазы 4.
- **Q5:** в части Фазы 2 тип `power_hp` определён как `INTEGER NULL`; оставшиеся типы `quantity`/`hours`, `enduro_details` — не решены, срок — до Фазы 4.

На момент завершения Фазы 3 Фаза 4 не начиналась; впоследствии выполнена в рабочем дереве (см. раздел Фазы 4 выше), а Q1, Q2 и Q5 закрыты владельцем.

## 2026-12-22 — Фаза 2: локации, источники, каталог, изображения, seed

Выполнена только Фаза 2 D-087. Добавлены пять таблиц (`locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`), миграция `0002` и отдельная идемпотентная seed-команда `python -m app.db.seed`. API, Telegram-бот, Mini App, административная панель, бизнес-логика бронирования/расчёта цен, deep-link, runtime-хранилище и миниатюры не реализовывались. `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.env*`, `assets/` и `migrations/versions/0001_enable_btree_gist.py` не изменялись. На момент выполнения изменения не были закоммичены; впоследствии закоммичены `75a7ec6` (`D087: implement phase 2 catalog and seed`).

### Созданные файлы

- `src/app/db/models/location.py` — ORM-модель `Location`.
- `src/app/db/models/source.py` — ORM-модель `Source`.
- `src/app/db/models/catalog.py` — ORM-модели `MotorcycleModel`, `MotorcycleModelImage`, `MotorcycleUnit`.
- `migrations/versions/0002_locations_sources_catalog.py` — ревизия `0002` (`down_revision = '0001'`): пять таблиц, PK/UNIQUE/CHECK/FK, partial unique `uq_locations_is_default` и `uq_motorcycle_model_images_is_primary`, обычные индексы `ix_motorcycle_model_images_model_id` и `ix_motorcycle_units_model_id`; все FK — `ON DELETE NO ACTION`; `downgrade` удаляет объекты в обратном порядке.
- `src/app/db/seed/errors.py` — `SeedConflictError`.
- `src/app/db/seed/locations.py` — утверждённая начальная локация `novo_mineevo`.
- `src/app/db/seed/sources.py` — 8 утверждённых источников.
- `src/app/db/seed/catalog.py` — 6 моделей (включая дословные описания из `PROJECT_CONTEXT.md` §3.5), 6 главных изображений с логическими `storage_key` и 9 экземпляров.
- `src/app/db/seed/assets.py` — чтение `assets/catalog_images.json` относительно корня проекта через `pathlib`, проверка SHA-256 и разбор размеров WebP (`VP8X`, `VP8 `, `VP8L`) стандартной библиотекой без Pillow.
- `src/app/db/seed/runner.py` — seed в одной транзакции: создаёт отсутствующие строки, пропускает совпадающие, не перезаписывает существующие; при расхождении значимых полей или конфликте unique constraints выбрасывает `SeedConflictError` с полным откатом.
- `src/app/db/seed/cli.py`, `src/app/db/seed/__init__.py`, `src/app/db/seed/__main__.py` — CLI `python -m app.db.seed`, использующий `DatabaseSettings.from_env()`/`create_db_engine()`/`create_session_factory()`; `.env` автоматически не загружается; при ошибке печатается `Seed failed: ...` и возвращается код 1.
- `tests/unit/test_db_phase2_models.py` — состав metadata Phase 2, колонки, ограничения и индексы ORM.
- `tests/unit/test_seed_data.py` — константы seed, сверка шести описаний с §3.5 `PROJECT_CONTEXT.md`, проверка ассетов и размеров WebP.
- `tests/integration/test_phase2_schema.py` — проверки колонок, ограничений, индексов, FK `NO ACTION`, CHECK/UNIQUE/partial unique и запрета удаления модели с зависимостями.
- `tests/integration/test_phase2_seed.py` — первый и повторный seed, отсутствие перезаписи, конфликты по полям/`title`/`storage_key`/`unit_code`/partial unique, полный rollback и запуск CLI из корня проекта на Windows.

### Изменённые файлы

- `src/app/db/models/__init__.py` — регистрация пяти ORM-моделей Phase 2.
- `tests/unit/test_db_naming.py`, `tests/unit/test_db_mixins_types.py` — учёт пяти таблиц Phase 2 в проверках metadata.
- `tests/integration/test_metadata.py` — ожидания Phase 2: 5 таблиц и ревизии `0002`/`0001`.
- `tests/integration/test_migrations.py` — integration-тест downgrade `0002 → 0001` с сохранением `btree_gist` и повторным upgrade.
- `docs/data-model.md`, `ARCHITECTURE.md`, `PROJECT_CONTEXT.md`, `AGENTS.md`, `DECISIONS.md`, `TASKS.md`, `README.md` — синхронизация фактического состояния и деталей Phase 2.
- `CHANGELOG_D087.md` — добавлен настоящий раздел.

### Проверки

- Unit-тесты: `.\.venv\Scripts\python.exe -m pytest -q tests/unit` — **217 passed**.
- Integration-тесты на Windows с `TEST_DATABASE_URL` (PostgreSQL `db-test`, `127.0.0.1:5433`): **25 passed**.
- `python -m alembic upgrade head` на отдельной временной БД: успешно; `alembic current` — `0002 (head)`.
- `python -m alembic check`: `No new upgrade operations detected.`
- `python -m alembic downgrade 0001` и повторный `upgrade head`: успешно; integration-тест подтверждает удаление пяти таблиц и сохранение расширения `btree_gist`.
- Проверка изображений: все 6 WebP-файлов валидны, фактические размеры — `1400×1000`, SHA-256 совпадают с `assets/catalog_images.json`.
- `git diff --check` — без замечаний; Docker-файлы не изменялись.

### Открытые вопросы

- **Q1:** механизм правила `bike_source = 'company'` требует `motorcycle_model_id` (CHECK или триггер) — не решён, срок — до Фазы 4.
- **Q2:** nullability `requests.source_id`/`client_id`, `request_drafts.client_id`/`direction` — не решён, срок — до Фазы 4.
- **Q5:** в части Phase 2 тип `power_hp` определён как `INTEGER NULL`; оставшиеся типы `quantity`/`hours`, `enduro_details` — не решены, срок — до Фазы 4.

На момент завершения Фазы 2 Фаза 3 не начиналась.

## 2026-12-22 — Фаза 1: конвенции схемы, enum'ы, матрица переходов

Выполнена только Фаза 1 D-087 строго по согласованному плану. Бизнес-таблицы, миграции, seed, структура и данные БД не создавались и не изменялись; `Dockerfile`, `docker-compose.yml`, `.env*`, `config.py`, `session.py`, `main_api.py`, `api/**`, `assets/` и существующие тесты не изменялись. Изменения на момент выполнения не были закоммичены; впоследствии закоммичены `c9a76af` (`D087: implement phase 1 foundation`).

### Созданные файлы

- `src/app/domain/__init__.py` — инициализация доменного пакета.
- `src/app/domain/errors.py` — `DomainError`, `InvalidStatusTransition`.
- `src/app/domain/statuses.py` — утверждённые `StrEnum`: `RequestStatus`, `RequestDirection`, `BookingStatus` (общий для `bookings` и `calendar_entries`), `CalendarEntryType`, `PaymentStatus`, `PaymentAggregateStatus` (только значения VIEW), `BikeSource`, `AdminRole`, `SourceCode` (8 seed-кодов; справочник `sources` остаётся расширяемым).
- `src/app/domain/transitions.py` — матрица переходов заявки Q-R2, `TERMINAL_REQUEST_STATUSES`, `INITIAL_REQUEST_STATUS`, `can_transition()`, `ensure_transition()`.
- `src/app/domain/money.py` — помощники на `Decimal`: `as_decimal()`, `quantize_kopecks()`, `round_for_client()` (`ROUND_HALF_UP` до целого рубля по D-074); `float` и `bool` отклоняются.
- `src/app/db/types.py` — фабрики типов PostgreSQL: UUID, `TIMESTAMPTZ`, `NUMERIC(12,2)` с `Decimal`, `JSONB`, `TSTZRANGE`.
- `src/app/db/mixins.py` — `UuidPkMixin` (Python `uuid.uuid4`, Q7), `CreatedAtMixin`, `UpdatedAtMixin`, `TimestampMixin(CreatedAtMixin, UpdatedAtMixin)` без повторного объявления `created_at`; `server_default=func.now()` и `onupdate=func.now()` без DB-триггера (Q6).
- `src/app/db/constraints.py` — `MAX_IDENTIFIER_BYTES = 63`, `ensure_identifier()` (формат SQL-идентификатора и лимит 63 байта UTF-8), `check_name()`, `exclude_name()`, `check_in()` с валидацией `column`, полного имени `ck_<table>_<rule>` и значений enum, `validate_metadata_identifiers()` для таблиц, колонок, PK, FK, UNIQUE, индексов, CHECK и EXCLUDE.
- `src/app/db/integrity.py` — реестр только утверждённых правил `docs/data-model.md` §6/§9: append-only таблицы, неизменяемые колонки, защита версий чеков от удаления, лимит участников 1–10 с `FOR UPDATE`, правило `bike_source` с открытым механизмом (Q1), partial unique правила, EXCLUDE активных резерваций.
- `src/app/db/models/__init__.py` — заготовка пакета ORM-моделей; бизнес-таблицы в Фазе 1 не объявлены.
- `tests/unit/test_domain_statuses.py` — сверка значений всех `StrEnum`.
- `tests/unit/test_domain_transitions.py` — полная матрица переходов Q-R2, запрет `new → confirmed`, терминальность, запрет самопереходов.
- `tests/unit/test_domain_money.py` — `Decimal`-арифметика, отклонение `float`/`bool`, округление до копеек и до целого рубля.
- `tests/unit/test_domain_layering.py` — запрет импортов БД/транспорта из доменного слоя.
- `tests/unit/test_db_naming.py` — naming convention, `check_in()`, защита от подстановки SQL, 63 байта UTF-8, проверка имён всех типов объектов, дубликаты имён.
- `tests/unit/test_db_mixins_types.py` — состав и отсутствие дублирования mixin'ов, DDL типов PostgreSQL, отсутствие загрязнения глобального `Base.metadata`.
- `tests/unit/test_db_integrity.py` — соответствие реестра утверждённым правилам и корректность имён.
- `tests/integration/test_metadata.py` — пустой `Base.metadata` в Фазе 1, `alembic check`, единственная ревизия `0001`.

### Изменённые файлы

- `src/app/db/base.py` — `NAMING_CONVENTION` и `MetaData(naming_convention=...)`; CHECK-имена передаются полностью (`"ck": "%(constraint_name)s"`).
- `migrations/env.py` — импорт `app.db.models`, вызов `validate_metadata_identifiers(Base.metadata)` до `context.configure`, `compare_type=True`.
- `TASKS.md` — отражены фактические работы Фазы 1, проверки, незакоммиченный статус и открытые вопросы Q1, Q2, Q5.
- `CHANGELOG_D087.md` — добавлен настоящий раздел.

### Проверки

- Baseline до изменений: 47 unit passed; 10 integration skipped (`TEST_DATABASE_URL` не задан, PostgreSQL локально недоступен, Docker не запускался).
- Итоговый прогон unit: **193 passed, 0 failed**.
- Итоговый прогон integration: **2 passed, 11 skipped** (10 существующих + 1 новый `alembic check` пропущены: `TEST_DATABASE_URL` не задан, PostgreSQL недоступен; 2 новых теста metadata/ревизий прошли без БД). Интеграционные тесты против реальной PostgreSQL не выполнялись; обход через изменение архитектуры или запуск Docker не применялся.
- `python -m alembic upgrade head --sql` — offline-генерация содержит только `0001` (`CREATE EXTENSION IF NOT EXISTS btree_gist`), новых миграций нет.
- `alembic history` / `alembic heads` — единственная ревизия `0001`; `migrations/versions/0001_enable_btree_gist.py` не изменялся.
- `Base.metadata.tables` — пуст; `validate_metadata_identifiers(Base.metadata)` проходит.
- `git diff --check` — без замечаний.
- `git status --short` — только файлы, перечисленные в разделах «Созданные файлы» и «Изменённые файлы»; рабочее дерево не коммитилось.

### Открытые вопросы

- **Q1:** механизм правила `bike_source = 'company'` требует `motorcycle_model_id` (CHECK или триггер) — не решён, срок — до Фазы 4.
- **Q2:** nullability `requests.source_id`/`client_id`, `request_drafts.client_id`/`direction` — не решён, срок — до Фазы 4.
- **Q5:** типы `power_hp`, `quantity`/`hours`, `enduro_details` — не решён, срок — до Фаз 2/4.

Решения по Q1, Q2, Q5 самостоятельно не принимались. Фаза 2 не начиналась.

## 2026-12-22 — Фаза 0: синхронизация проектной документации

Выполнена только Фаза 0 D-087. Рабочий код D-086, тесты, миграции, БД, Docker и docker-compose не изменялись. ORM-модели и миграции D-087 не создавались. Исторические `CHANGELOG_D068.md`–`CHANGELOG_D085.md` не изменялись.

### Зафиксированные решения D-087

- **Состав БД:** 24 таблицы и 1 VIEW (`request_payment_summary`).
- **Клиенты:** могут существовать без Telegram ID и без телефона; достаточно имени; `telegram_id` и телефон необязательны и уникальны при наличии; обязательного контактного идентификатора нет; Telegram можно привязать позднее.
- **Локация:** адрес проекта «Московская область, Дмитровский муниципальный округ, территория объединения Новое Минеево, 142» и `timezone = Europe/Moscow` хранятся в `locations`; часы работы в `locations` не хранятся; предусматривается несколько локаций.
- **Sharmax:** выходные — только суббота и воскресенье; государственные праздники РФ не учитываются; день определяется в `Europe/Moscow`.
- **Направления:** отображаемые названия «Прокат» и «Сервис»; внутренние коды `enduro`/`service`.
- **Заявки:** единые статусы `new`, `pending_confirmation`, `confirmed`, `rejected`, `cancelled`; матрица Q-R2; `rejected` и `cancelled` терминальны, повторное открытие запрещено; `new → confirmed` запрещён.
- **Календарь и бронь:** `tentative`, `confirmed`, `cancelled`, `completed`.
- **Источники:** Telegram, Телефон, WhatsApp, MAX, Avito, Сайт, Карты, Другое; `MAX` — отдельное значение.
- **Нумерация:** `YYYY-NNNNNN`, единый годовой счётчик, год по `Europe/Moscow`, сброс с `000001`, атомарная выдача в PostgreSQL, номер неизменяем.
- **Черновики:** `request_drafts`, TTL 7 дней с последней активности, продление при активности, деактивация после отправки; истечение не удаляет заявку.
- **Администраторы:** `admin_users`; `telegram_id` необязателен; `login` и `password_hash` обязательны; роль `owner`/`admin`; начальная учётная запись не создаётся; авторизация и сессии вне D-087.
- **Парк:** в первоначальный seed D087 входят утверждённые 9 физических единиц с кодами и 6 моделей; схема каталога должна позволять добавлять новые модели и экземпляры через будущую административную функциональность без изменения структуры БД; сейчас новые модели и экземпляры не создаются.
- **Изображения:** только логические `storage_key` вида `catalog/kews-k16/main.webp`; единственный источник — `motorcycle_model_images`; поля `image_path`/`file_id` в модели не создаются; `assets/` и `assets/catalog_images.json` — seed-источник.
- **История статусов:** раздельные append-only таблицы `request_status_history` и `booking_status_history` с реальными FK; полиморфной таблицы нет.
- **Участники:** 1–10 на заявку; единственный источник количества — строки `request_participants`; триггер с блокировкой заявки `FOR UPDATE`; минимум один участник при отправке; колонки-счётчика нет.
- **Платежи:** статусы `awaiting_verification`, `confirmed`, `voided`; сводный статус — VIEW только по `confirmed`: `unpaid`, `partially_paid`, `paid`, `overpaid`; `voided` сохраняется.
- **Чеки:** версионируются (`receipt_group_id`, `version_no`, `is_current`, `replaced_at`); старые версии не перезаписываются и не удаляются; привязка к платежу проставляется с сохранением истории.
- **Резервации:** `period TSTZRANGE [)`, `unit_id`, ровно один источник (`booking_id` или `calendar_entry_id`), `released_at`; EXCLUDE `(unit_id WITH =, period WITH &&) WHERE (released_at IS NULL)`.
  - `tentative` с конкретным мотоциклом сразу создаёт активную резервацию; `confirmed` сохраняет; `cancelled` освобождает.
  - Ручная заметка без привязки к технике резервацию не создаёт; `manual_unit_block` создаёт резервацию.
  - Обычная ручная запись — `confirmed`; предварительная — `tentative`.

### Закрытые вопросы

- **Q-R1:** заявка остаётся `confirmed`; `completed` получают бронь и запись календаря.
- **Q-R2:** утверждённая матрица переходов заявки; отклонённые и отменённые заявки не открываются повторно.
- **Q-R3:** EXCLUDE-ограничение входит в D-087; автоподбор и проверка доступности — нет.
- **Q-R4:** ручные записи: обычная — `confirmed`, предварительная — `tentative`; блокировка мотоцикла создаёт связанную резервацию; заметка без техники не блокирует.
- **Q-R5:** при `total_amount = 0` и отсутствии подтверждённых платежей сводный статус — `unpaid`; `awaiting_verification` не учитываются; новые статусы не вводятся.
- **Q-R6:** при `completed` активная резервация не освобождается досрочно и сохраняется до планового окончания периода; период не сокращается; после окончания периода не препятствует непересекающимся бронированиям; историческая запись не удаляется.

### Изменённые файлы

- `DECISIONS.md` — добавлены D-086 и D-087; уточнения к D-038, D-059, D-075, D-079, D-084.
- `ARCHITECTURE.md` — актуализированы структура проекта, доменный слой, §8 (24 таблицы и 1 VIEW, поля, связи, ограничения), §9–§11 (бронирование, занятость, жизненные циклы), §16.
- `PROJECT_CONTEXT.md` — актуализированы статус проекта, каталог и изображения, Sharmax, клиенты, направления, календарь, оплаты, источники, статусы, критерии приёмки; добавлен раздел D-086/D-087.
- `TASKS.md` — исправлен устаревший статус D-086 (закоммичен `6bfa8fc`), добавлены выполненные работы Фазы 0 и план фаз D-087.
- `AGENTS.md` — обновлено текущее состояние, добавлен раздел обязательных правил D-087.
- `docs/data-model.md` — создан: полное описание 24 таблиц и 1 VIEW, статусов, связей, ограничений и логики резерваций.
- `CHANGELOG_D087.md` — создан.

### Проверки

- `git diff --check` — без замечаний.
- `git status --short` — изменены только перечисленные документы; рабочих изменений кода, тестов, миграций и Docker нет.
