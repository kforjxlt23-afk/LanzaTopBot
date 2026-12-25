# Модель данных D-087

Предметная модель Lanza Top, утверждённая в D-087 (включая закрытые вопросы Q-R1–Q-R6) и расширенная D-088 для Phase 6. Документ описывает **целевую схему БД**. **Статус реализации:** Фаза 0 (документация) — коммит `ce9b814`; Фаза 1 (конвенции, типы, mixin'ы, enum'ы) — коммит `c9a76af`; Фаза 2 (пять таблиц `locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`, миграция `0002` и seed `python -m app.db.seed`) — коммит `75a7ec6`; Фаза 3 (таблицы `clients`, `admin_users`, миграция `0003`) — коммит `c3512a1`; Фаза 4 (десять таблиц заявок, черновиков, участников, финансов и истории, миграция `0004`, нумерация `YYYY-NNNNNN`) — коммит `24a8b17`; Фаза 5 (таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, миграция `0005`) — коммит `df2f1e5`. **Фактически сейчас:** 21 таблица, миграции `0001`–`0005`, head `0005`. **Целевая модель после Phase 6:** 28 таблиц и 1 VIEW (`request_payment_summary`), миграции `0006`–`0007`. Документация Phase 6 согласована (D-088), но реализация Phase 6 не начата: 7 целевых таблиц (`request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`) и VIEW ещё не созданы. Вопросы Q1, Q2 и Q5 закрыты владельцем перед Фазой 4; решения Phase 6 согласованы владельцем и зафиксированы в D-088.

## 1. Объём и состав

**Целевая модель после Phase 6: 28 таблиц и 1 VIEW. Фактически сейчас: 21 таблица (миграции `0001`–`0005`); таблицы и VIEW с пометкой «целевая Phase 6» не созданы.**

| № | Группа | Объект | Назначение | Статус |
|---|---|---|---|---|
| 1 | Справочники | `locations` | Настройки местоположения (адрес, часовой пояс, признак основного) | реализовано |
| 2 | Справочники | `sources` | Источники обращения (8 утверждённых значений) | реализовано |
| 3 | Каталог | `motorcycle_models` | 6 моделей каталога | реализовано |
| 4 | Каталог | `motorcycle_model_images` | Изображения моделей (единственный источник сведений об изображениях) | реализовано |
| 5 | Каталог | `motorcycle_units` | 9 физических экземпляров | реализовано |
| 6 | Клиенты | `clients` | Карточки клиентов | реализовано |
| 7 | Администраторы | `admin_users` | Учётные записи администраторов | реализовано |
| 8 | Заявки | `request_number_sequences` | Годовой счётчик номеров заявок | реализовано |
| 9 | Заявки | `requests` | Общая заявка (прокат и сервис); `total_amount` — целевое поле Phase 6 | реализовано (без `total_amount`) |
| 10 | Заявки | `request_drafts` | Долговременные черновики (TTL 7 дней) | реализовано |
| 11 | Заявки | `enduro_details` | Параметры заявки на прокат | реализовано |
| 12 | Заявки | `service_details` | Описание обращения в сервис | реализовано |
| 13 | Заявки | `request_participants` | Участники и размеры экипировки | реализовано |
| 14 | Заявки | `request_motorcycles` | Агрегированные строки техники компании | реализовано |
| 15 | Заявки | `request_price_lines` | Детализация расчёта | реализовано |
| 16 | Заявки | `request_finance` | Условия предоплаты заявки (до Phase 6 также хранит `total_amount`) | реализовано (целевая структура — Phase 6) |
| 17 | История | `request_status_history` | История статусов заявки (append-only) | реализовано |
| 18 | Брони | `bookings` | Брони проката | реализовано |
| 19 | Календарь | `calendar_entries` | Записи общего календаря | реализовано |
| 20 | Резервации | `motorcycle_reservations` | Резервации физических экземпляров | реализовано |
| 21 | История | `booking_status_history` | История статусов брони (append-only) | реализовано |
| 22 | История | `request_finance_history` | История изменений финансовых условий (append-only) | целевая Phase 6 |
| 23 | Платежи | `payments` | Отдельные платежи (1:N к заявке) | целевая Phase 6 |
| 24 | Платежи | `payment_history` | История изменений платежа (append-only) | целевая Phase 6 |
| 25 | Возвраты | `payment_refunds` | Возвраты по подтверждённым платежам | целевая Phase 6 |
| 26 | Возвраты | `payment_refund_history` | История изменений возвратов (append-only) | целевая Phase 6 |
| 27 | Чеки | `receipts` | Версии чеков | целевая Phase 6 |
| 28 | Чеки | `receipt_group_history` | История привязки групп чеков к платежам (append-only) | целевая Phase 6 |
| — | VIEW | `request_payment_summary` | Вычисляемый сводный статус оплаты заявки | целевая Phase 6 |

Вне D-087 (добавляются позднее): таблицы Google-синхронизации (`google_calendars`, `google_outbox`, `google_sync_log`, `google_conflicts`), `admin_sessions`, `admin_audit_log`, `notification_log`, `processed_updates`, таблицы FSM.

## 2. Общие соглашения

- Первичные ключи — UUID (`id`); время — `TIMESTAMPTZ` (хранение в UTC, отображение в `Europe/Moscow`).
- Денежные значения — `NUMERIC(12,2)`; расчёты только через `Decimal`, `float` запрещён.
- Имена ограничений и индексов — детерминированные (naming convention).
- Статусы — `StrEnum` в доменном слое и CHECK-ограничения в БД.
- Цены в заявках фиксируются снапшотом.
- Все FK — реальные, без полиморфных ссылок.

## 3. Справочники и каталог

### `locations`

Настройки местоположения. Адрес проекта хранится здесь, а не в коде и не в каждой заявке.

| Поле | Тип / ограничение | Примечание |
|---|---|---|
| `id` | UUID PK `pk_locations` | Python `uuid4`, без server default |
| `code` | text NOT NULL, `uq_locations_code` | Внутренний код локации |
| `name` | text NOT NULL | Название |
| `address_line` | text NOT NULL | Для seed: «Московская область, Дмитровский муниципальный округ, территория объединения Новое Минеево, 142» |
| `timezone` | text NOT NULL, CHECK `ck_locations_timezone_not_empty` (`btrim(timezone) <> ''`) | Для seed: `Europe/Moscow` |
| `is_default` | boolean NOT NULL DEFAULT false | Partial unique index `uq_locations_is_default` по `(is_default) WHERE is_default` |
| `created_at`, `updated_at` | timestamptz NOT NULL DEFAULT now() | ORM `updated_at` с `onupdate=now()`, без DB-триггера |

Seed создаёт одну начальную локацию: `code = 'novo_mineevo'`, `name = 'Lanza Top — Новое Минеево'`, утверждённый `address_line`, `timezone = 'Europe/Moscow'`, `is_default = true`. Ограничение «должна существовать хотя бы одна default-локация» не создаётся.

Часы работы в `locations` **не хранятся** (не согласованы как настройка D-087). Модель допускает несколько локаций в будущем.

### `sources`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK `pk_sources` |
| `code` | text NOT NULL, `uq_sources_code` |
| `title` | text NOT NULL |
| `deep_link_tag` | text NULL, `uq_sources_deep_link_tag` (nullable UNIQUE) |
| `sort_order` | integer NOT NULL DEFAULT 0 |
| `is_active` | boolean NOT NULL DEFAULT true |
| `created_at`, `updated_at` | timestamptz NOT NULL DEFAULT now() |

Seed — 8 значений в порядке `sort_order` 0–7: `telegram`/«Telegram», `phone`/«Телефон», `whatsapp`/«WhatsApp», `max`/«MAX», `avito`/«Avito», `website`/«Сайт», `maps`/«Карты», `other`/«Другое». Для всех seed-записей `is_active = true`, `deep_link_tag = NULL`. `MAX` — отдельное значение, не алиас WhatsApp. CHECK, ограничивающий `code` значениями `SourceCode`, не создаётся: справочник расширяемый.

### `motorcycle_models`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK `pk_motorcycle_models` |
| `model_key` | text NOT NULL, `uq_motorcycle_models_model_key` |
| `title` | text NOT NULL, `uq_motorcycle_models_title` |
| `power_hp` | `INTEGER NULL` |
| `description` | text NULL |
| `hourly_price` | `NUMERIC(12,2)` NOT NULL, CHECK `ck_motorcycle_models_hourly_price_non_negative` (`>= 0`) |
| `weekend_hourly_price` | `NUMERIC(12,2)` NULL, CHECK `ck_motorcycle_models_weekend_hourly_price_non_negative` (`>= 0`) |
| `is_active` | boolean NOT NULL DEFAULT true |
| `sort_order` | integer NOT NULL DEFAULT 0 |
| `created_at`, `updated_at` | timestamptz NOT NULL DEFAULT now() |

Начальный seed:

| `model_key` | `title` | `power_hp` | `hourly_price` | `weekend_hourly_price` | Экземпляров |
|---|---|---:|---:|---:|---:|
| `kews_k16` | Kews K16 | 28 | 2500.00 | NULL | 3 |
| `kayo_k1_250mx` | Kayo K1 250MX | 21 | 2000.00 | NULL | 1 |
| `hengjian_mt250_2t` | Hengjian MT250 2T | 31 | 3500.00 | NULL | 1 |
| `yamaha_wr250f` | Yamaha WR250F | 44 | 3500.00 | NULL | 1 |
| `sharmax_sport_190` | Pitbike Sharmax Sport 190 | 12 | 1500.00 | 2000.00 | 2 |
| `arctic_leopard_clouded_xe_pro_s_2026` | Arctic Leopard Clouded XE PRO S 2026 | 30 | 4000.00 | NULL | 1 |

Для всех seed-моделей `is_active = true`, `sort_order = 0`. `description` переносится дословно из подтверждённых описаний `PROJECT_CONTEXT.md` §3.5 (таблица «Карточки каталога и физические экземпляры»); если подтверждённого описания нет — `NULL`; самостоятельно тексты не создаются. Для всех шести начальных моделей подтверждённые описания есть. CHECK, привязывающий `weekend_hourly_price` к конкретной модели (например, Sharmax), не создаётся.

Полей `image_path`, `file_id` и аналогичных нет: сведения об изображениях хранятся только в `motorcycle_model_images`.

Выходные для Sharmax (`weekend_hourly_price`): только суббота и воскресенье; государственные праздники РФ не учитываются; день определяется в `Europe/Moscow`. Формулы расчёта — следующий этап.

### `motorcycle_model_images`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK `pk_motorcycle_model_images` |
| `model_id` | UUID NOT NULL, FK → `motorcycle_models.id` `ON DELETE NO ACTION`, `fk_motorcycle_model_images_model_id_motorcycle_models` |
| `storage_key` | text NOT NULL, `uq_motorcycle_model_images_storage_key` — логический ключ вида `catalog/kews-k16/main.webp` |
| `original_filename` | text NULL |
| `mime_type` | text NULL |
| `width`, `height` | integer NULL |
| `is_primary` | boolean NOT NULL DEFAULT false |
| `sort_order` | integer NOT NULL DEFAULT 0 |
| `created_at` | timestamptz NOT NULL DEFAULT now() |

Индексы: partial unique `uq_motorcycle_model_images_is_primary` по `(model_id) WHERE is_primary` (одна primary-запись на модель); обычный `ix_motorcycle_model_images_model_id` по `(model_id)`. Наличие хотя бы одной primary-картинки у модели ограничением не требуется.

Начальный seed — по одному главному изображению на модель, с явными `storage_key`:

| Модель (`model_key`) | `storage_key` |
|---|---|
| Kews K16 (`kews_k16`) | `catalog/kews-k16/main.webp` |
| Kayo K1 250MX (`kayo_k1_250mx`) | `catalog/kayo-k1-250mx/main.webp` |
| Hengjian MT250 2T (`hengjian_mt250_2t`) | `catalog/hengjian-mt250-2t/main.webp` |
| Yamaha WR250F (`yamaha_wr250f`) | `catalog/yamaha-wr250f/main.webp` |
| Pitbike Sharmax Sport 190 (`sharmax_sport_190`) | `catalog/sharmax-sport-190/main.webp` |
| Arctic Leopard Clouded XE PRO S 2026 (`arctic_leopard_clouded_xe_pro_s_2026`) | `catalog/arctic-leopard-clouded-xe-pro-s-2026/main.webp` |

Для seed-изображений: `mime_type = 'image/webp'`, `original_filename` — точное имя исходного файла из `assets/catalog_images.json`, `width`/`height` читаются из фактического WebP во время seed (не хардкодятся), `is_primary = true`, `sort_order = 0`. Seed проверяет наличие файлов, SHA-256 по манифесту и соответствие размеров; SHA-256 в БД не хранится, файлы в runtime storage не копируются, миниатюры не создаются. Коллаж `motorcycles_catalog_reference.webp` не является изображением модели. Абсолютные пути Windows и путь `assets/` в `storage_key` не используются.

### `motorcycle_units`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK `pk_motorcycle_units` |
| `model_id` | UUID NOT NULL, FK → `motorcycle_models.id` `ON DELETE NO ACTION`, `fk_motorcycle_units_model_id_motorcycle_models` |
| `unit_code` | text NOT NULL, `uq_motorcycle_units_unit_code` — внутренний код |
| `internal_name` | text NULL |
| `is_active` | boolean NOT NULL DEFAULT true |
| `availability_status` | text NULL, без enum/CHECK |
| `notes` | text NULL |
| `created_at`, `updated_at` | timestamptz NOT NULL DEFAULT now() |

Индекс: обычный `ix_motorcycle_units_model_id` по `(model_id)`.

Утверждённые коды 9 экземпляров и их модели:

| `unit_code` | Модель |
|---|---|
| `KEWS-K16-01`, `KEWS-K16-02`, `KEWS-K16-03` | Kews K16 |
| `KAYO-K1-250MX-01` | Kayo K1 250MX |
| `HENGJIAN-MT250-2T-01` | Hengjian MT250 2T |
| `YAMAHA-WR250F-01` | Yamaha WR250F |
| `SHARMAX-190-01`, `SHARMAX-190-02` | Pitbike Sharmax Sport 190 |
| `ARCTIC-LEOPARD-XE-PRO-S-01` | Arctic Leopard Clouded XE PRO S 2026 |

Для всех seed-экземпляров: `is_active = true`, `availability_status = NULL`, `internal_name = NULL`, `notes = NULL`. Схема каталога (`motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`) должна позволять добавлять новые модели и экземпляры через будущую административную функциональность без изменения структуры БД. Seed создаёт только утверждённые 6 моделей и 9 экземпляров; дополнительные модели и экземпляры сейчас не создаются.

## 4. Клиенты и администраторы

### `clients`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `telegram_id` | bigint UNIQUE NULL |
| `username` | text |
| `first_name` | text NOT NULL |
| `last_name` | text |
| `phone` | text |
| `phone_normalized` | text UNIQUE NULL |
| `language_code` | text |
| `created_at`, `updated_at` | timestamptz NOT NULL |

Клиент может существовать без Telegram ID и без телефона; достаточно имени. CHECK «хотя бы один идентификатор» отсутствует. Telegram может быть привязан позднее.

### `admin_users`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `telegram_id` | bigint UNIQUE NULL |
| `login` | text NOT NULL UNIQUE |
| `password_hash` | text NOT NULL |
| `role` | text NOT NULL, CHECK `IN ('owner','admin')` |
| `is_active` | boolean NOT NULL DEFAULT true |
| `created_at`, `updated_at` | timestamptz NOT NULL |

Начальная учётная запись владельца в D-087 не создаётся. Авторизация, сессии, Argon2 и CSRF — вне D-087.

## 5. Заявки, черновики, участники и финансы

> **Статус Phase 6:** изменения `requests.total_amount`, перенос стоимости из `request_finance` и таблица `request_finance_history` — целевая модель после миграции `0006`; фактически сейчас (миграция `0004`) `total_amount` находится в `request_finance` как `NOT NULL`, а `request_finance_history` отсутствует.

### `request_number_sequences`

| Поле | Тип / ограничение |
|---|---|
| `year` | smallint PK |
| `last_value` | integer NOT NULL DEFAULT 1, CHECK `BETWEEN 1 AND 999999` |

Выдача номера атомарна и защищена от конкурентного создания одинаковых номеров средствами PostgreSQL:

```sql
INSERT INTO request_number_sequences (year, last_value)
VALUES (:year, 1)
ON CONFLICT (year) DO UPDATE
    SET last_value = request_number_sequences.last_value + 1
    WHERE request_number_sequences.last_value < 999999
RETURNING last_value;
```

При первом создании счётчика для нового года первоначальная вставка устанавливает `last_value = 1`, поэтому первый выданный номер — `000001` (а не `000000`). Последующие конфликтующие операции увеличивают значение на 1 в рамках той же атомарной операции. Год — по дате создания в `Europe/Moscow`. Сброс с `000001` каждый календарный год. Переполнение (> 999999) — ошибка без переноса в следующий год: при `last_value = 999999` запрос не возвращает строку, и приложение выбрасывает `RequestNumberExhausted`, не изменяя счётчик. Формат номера и атомарное выделение реализованы в `src/app/db/request_numbering.py`.

### `requests`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `public_no` | text NOT NULL UNIQUE, CHECK формат `^\d{4}-\d{6}$`, запрет UPDATE триггером |
| `direction` | text NOT NULL, CHECK `IN ('enduro','service')` |
| `source_id` | UUID NOT NULL FK → `sources.id` |
| `client_id` | UUID NOT NULL FK → `clients.id` |
| `location_id` | UUID NOT NULL FK → `locations.id` |
| `contact_name` | text NULL |
| `contact_phone` | text NULL |
| `status` | text NOT NULL, CHECK `IN ('new','pending_confirmation','confirmed','rejected','cancelled')` |
| `total_amount` | `NUMERIC(12,2)` NULL, CHECK `total_amount IS NULL OR total_amount >= 0` — целевое поле Phase 6; `NULL` — стоимость не назначена, `0` — бесплатная заявка |
| `admin_comment` | text NULL |
| `created_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `created_at`, `updated_at` | timestamptz NOT NULL DEFAULT now() |

Все FK — `ON DELETE NO ACTION`. `source_id` и `client_id` обязательны (Q2 закрыт владельцем).

Начальный статус после отправки — `new`. Единая нумерация для «Прокат» и «Сервис». Статуса `completed` нет.

**Phase 6 (целевая модель, не реализовано):** `total_amount` переносится из `request_finance` в `requests` без потери значений; `NULL` и `0` различаются. Менять `total_amount` может только admin/owner; изменения фиксируются в `request_finance_history`.

### `request_drafts`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `client_id` | UUID NULL FK → `clients.id` |
| `direction` | text NOT NULL, CHECK `IN ('enduro','service')` |
| `payload` | jsonb NULL |
| `created_at`, `updated_at` | timestamptz NOT NULL DEFAULT now() |
| `expires_at` | timestamptz NOT NULL, CHECK `expires_at > created_at` |
| `submitted_request_id` | UUID UNIQUE NULL FK → `requests.id` |
| `deactivated_at` | timestamptz NULL |

`client_id` черновика может быть NULL; `direction` обязателен (Q2 закрыт владельцем). Индексы: `client_id`, `expires_at`; UNIQUE(`submitted_request_id`) покрывает FK на заявку.

TTL — 7 дней с последней активности; при активности `expires_at` продлевается. После отправки черновик связывается с заявкой и деактивируется. Истечение черновика не удаляет заявку. Индекс по `expires_at` (для будущей очистки).

### `enduro_details`

| Поле | Тип / ограничение |
|---|---|
| `request_id` | UUID PK FK → `requests.id` |
| `format` | text NULL |
| `experience` | text NULL |
| `track_type` | text NULL |
| `start_at` | timestamptz NULL |
| `paid_hours` | integer NOT NULL, CHECK `BETWEEN 1 AND 7` |

Q5 закрыт владельцем: `format`, `experience`, `track_type`, `start_at` nullable; `paid_hours` — `INTEGER NOT NULL` с CHECK 1–7.

Колонка `participants_count` отсутствует.

### `service_details`

| Поле | Тип / ограничение |
|---|---|
| `request_id` | UUID PK FK → `requests.id` |
| `description` | text NOT NULL |

### `request_participants`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `seq` | integer NOT NULL |
| `bike_source` | text NOT NULL, CHECK `IN ('company','own')` |
| `motorcycle_model_id` | UUID NULL FK → `motorcycle_models.id`; обязательна при `bike_source = 'company'` |
| `boot_size`, `helmet_size`, `jersey_size`, `pants_size`, `glove_size` | text NULL — значения размеров |

Ограничения: UNIQUE(`request_id`, `seq`); CHECK `ck_request_participants_company_requires_model`: `bike_source <> 'company' OR motorcycle_model_id IS NOT NULL` (Q1 закрыт владельцем: именно CHECK, без триггера); количество участников — только `COUNT(*)` по строкам: от 1 до 10 участников для Enduro-заявки, это ограничение не применяется к Service-заявке; отдельного счётчика нет. Индекс: `motorcycle_model_id`; FK по `request_id` покрыт префиксом UNIQUE(`request_id`, `seq`).

### `request_motorcycles`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `model_id` | UUID NOT NULL FK → `motorcycle_models.id` |
| `quantity` | integer NOT NULL, CHECK `> 0` |
| `hours` | integer NOT NULL, CHECK `> 0` |
| `unit_price_snapshot` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `weekend_applied` | boolean NOT NULL DEFAULT false |
| `line_total` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |

UNIQUE(`request_id`, `model_id`); `quantity` и `hours` остаются `INTEGER` (Q5 закрыт владельцем). Индекс: `model_id`; FK по `request_id` покрыт префиксом UNIQUE(`request_id`, `model_id`).

### `request_price_lines`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `line_type` | text NOT NULL |
| `model_id` | UUID NULL FK → `motorcycle_models.id` |
| `description` | text NULL |
| `quantity` | `NUMERIC(12,2)` NOT NULL, CHECK `> 0` |
| `hours` | `NUMERIC(12,2)` NULL, CHECK `hours IS NULL OR hours > 0` |
| `unit_price` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `amount` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `sort_order` | integer NOT NULL DEFAULT 0 |

Q5 закрыт владельцем: `quantity` и `hours` — `NUMERIC(12,2)` с проверками выше. Индексы: `request_id`, `model_id`.

### `request_finance`

**Целевая структура Phase 6 (не реализовано); фактически сейчас (миграция `0004`) дополнительно содержит `total_amount NUMERIC(12,2) NOT NULL` и CHECK `prepayment_amount <= total_amount`.**

| Поле | Тип / ограничение |
|---|---|
| `request_id` | UUID PK FK → `requests.id` |
| `prepayment_required` | boolean NOT NULL DEFAULT false |
| `prepayment_amount` | `NUMERIC(12,2)` NOT NULL DEFAULT 0, CHECK `prepayment_amount >= 0`; условие предоплаты, не ограничение фактических платежей |
| `updated_at` | timestamptz NOT NULL DEFAULT now() |

Один `request_finance` на заявку. Хранимого поля `payment_status` нет. После переноса `total_amount` в `requests` прежнее ограничение `prepayment_amount <= total_amount` реализуется межтабличным триггером: значение `prepayment_amount <= requests.total_amount`, при `total_amount IS NULL` недопустимо `prepayment_amount > 0`. Дополнительные CHECK-связи между `prepayment_required` и `prepayment_amount` не вводятся.

### `request_finance_history` (целевая Phase 6)

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `event_type` | text NOT NULL |
| `old_total_amount`, `new_total_amount` | `NUMERIC(12,2)` NULL |
| `old_prepayment_required`, `new_prepayment_required` | boolean NULL |
| `old_prepayment_amount`, `new_prepayment_amount` | `NUMERIC(12,2)` NULL |
| `changed_by_admin_id` | UUID NOT NULL FK → `admin_users.id` |
| `changed_at` | timestamptz NOT NULL DEFAULT now() |
| `comment` | text NULL |

Фиксирует изменения финансовых условий заявки (`total_amount`, `prepayment_required`, `prepayment_amount`) с прежними и новыми значениями. Только admin/owner изменяет `requests.total_amount` и `prepayment_amount`. UPDATE/DELETE запрещены (append-only). Индексы: `(request_id, changed_at)` и `changed_by_admin_id`.

### `request_status_history`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `from_status` | text NULL (для первого перехода), CHECK входит в пять статусов заявки или NULL |
| `to_status` | text NOT NULL, CHECK входит в пять статусов заявки |
| `changed_at` | timestamptz NOT NULL DEFAULT now() |
| `changed_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `comment` | text NULL |

Append-only: UPDATE и DELETE запрещены триггером. Матрица допустимых переходов в БД не дублируется — её единственный источник `app.domain.transitions`. Индексы: `(request_id, changed_at)` и `changed_by_admin_id`.

## 6. Брони, календарь и резервации

### `bookings`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL UNIQUE FK → `requests.id` |
| `paid_start`, `paid_end` | timestamptz NOT NULL, CHECK `paid_end > paid_start` |
| `status` | text NOT NULL, CHECK `IN ('tentative','confirmed','cancelled','completed')` |
| `confirmed_by` | UUID NULL FK → `admin_users.id` |
| `confirmed_at` | timestamptz NULL |
| `created_at`, `updated_at` | timestamptz NOT NULL |

### `calendar_entries`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `entry_type` | text NOT NULL, CHECK `IN ('enduro_booking','service_visit','manual_note','manual_unit_block')`; CHECK-матрица привязок: `enduro_booking` → `request_id` и `booking_id` NOT NULL; `service_visit` → `request_id` NOT NULL, `booking_id` NULL; `manual_note`/`manual_unit_block` → оба NULL |
| `request_id` | UUID NULL FK → `requests.id` |
| `booking_id` | UUID UNIQUE NULL FK → `bookings.id` |
| `location_id` | UUID NOT NULL FK → `locations.id` |
| `start_at`, `end_at` | timestamptz NULL; либо обе заданы, либо обе NULL; CHECK `end_at > start_at` при наличии |
| `status` | text NOT NULL, CHECK `IN ('tentative','confirmed','cancelled','completed')` |
| `created_at`, `updated_at` | timestamptz NOT NULL |

Google-поля (`google_calendar_id`, `google_event_id`, `google_etag`, `sync_state` и др.) в D-087 не создаются.

### `motorcycle_reservations`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `unit_id` | UUID NOT NULL FK → `motorcycle_units.id` |
| `period` | `TSTZRANGE` NOT NULL, CHECK `NOT isempty(period) AND lower_inc(period) AND NOT upper_inc(period)` (непустой полуоткрытый `[)`) |
| `source_type` | text NOT NULL, CHECK `IN ('enduro_booking','manual_block')` |
| `booking_id` | UUID NULL FK → `bookings.id` |
| `calendar_entry_id` | UUID NULL FK → `calendar_entries.id` |
| `released_at` | timestamptz NULL |
| `created_at` | timestamptz NOT NULL |

Ограничения:
- CHECK: ровно один источник — `booking_id` или `calendar_entry_id`.
- EXCLUDE `ex_motorcycle_reservations_unit_period`: `USING gist (unit_id WITH =, period WITH &&) WHERE (released_at IS NULL)`.
- `released_at` — маркер досрочного освобождения (отмены), а не истечения срока.

### `booking_status_history`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `booking_id` | UUID NOT NULL FK → `bookings.id` |
| `from_status` | text NULL |
| `to_status` | text NOT NULL |
| `changed_at` | timestamptz NOT NULL |
| `changed_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `comment` | text |

Append-only: UPDATE и DELETE запрещены триггером `trg_booking_status_history_append_only` (`BEFORE UPDATE OR DELETE`, SQLSTATE `check_violation`, текст `booking_status_history is append-only`). Матрица допустимых переходов в БД не дублируется.

### Логика статусов и резерваций

Статусы брони и записи календаря: `tentative`, `confirmed`, `cancelled`, `completed`.

| Событие | Резервация |
|---|---|
| `tentative` с конкретными мотоциклами | создаётся активная резервация; мотоцикл временно недоступен |
| `confirmed` | резервация сохраняется (создаётся, если отсутствует) |
| `cancelled` | активная резервация освобождается: `released_at = now()` |
| `completed` | резервация не освобождается досрочно; сохраняется до планового окончания периода; период не сокращается |
| после планового окончания периода | историческая запись сохраняется; непересекающимся будущим бронированиям не препятствует (EXCLUDE проверяет `period WITH &&`) |
| `manual_note` без привязки к технике | резервация не создаётся |
| `manual_unit_block` | резервации по выбранным физическим единицам |

Обычная ручная запись — `confirmed`; предварительная — `tentative`. Сервисный визит мотоциклы не резервирует.

## 7. Платежи, возвраты, чеки и сводный статус (целевая модель Phase 6)

> **Статус Phase 6:** все таблицы и VIEW этого раздела — целевые; фактически сейчас они не созданы (миграции `0001`–`0005`). Целевые миграции: `0006` (платежи, возвраты, история, ограничения) и `0007` (чеки, история привязки групп, VIEW).

### `payments` (целевая Phase 6)

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `kind` | text |
| `amount` | `NUMERIC(12,2)` NOT NULL, CHECK `> 0` |
| `method` | text (справочник способов) |
| `status` | text NOT NULL, CHECK `IN ('awaiting_verification','confirmed','voided')` |
| `comment` | text |
| `created_by_type` | text NOT NULL, CHECK `IN ('client','admin')` |
| `created_by_client_id` | UUID NULL FK → `clients.id` |
| `created_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `created_at` | timestamptz NOT NULL DEFAULT now() |
| `updated_at` | timestamptz NOT NULL DEFAULT now() |
| `confirmed_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `confirmed_at` | timestamptz NULL |
| `voided_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `voided_at` | timestamptz NULL |
| `void_reason` | text NULL |

Ограничения и правила:
- согласованность акторов: при `created_by_type = 'client'` заполнен только `created_by_client_id`; при `created_by_type = 'admin'` заполнен только `created_by_admin_id`;
- согласованность статуса: `awaiting_verification` — поля подтверждения и аннулирования пусты; `confirmed` — заполнены `confirmed_by_admin_id`/`confirmed_at`, поля аннулирования пусты; `voided` — заполнены `voided_by_admin_id`/`voided_at`/`void_reason`, поля подтверждения пусты;
- одна заявка может иметь несколько платежей; несколько платежей одновременно могут находиться в `awaiting_verification`;
- новый платёж создаётся только в `awaiting_verification`; создавать платежи могут клиент и admin/owner;
- только admin/owner подтверждает (`confirmed`) и аннулирует (`voided`) платёж; admin/owner может подтвердить созданный им самим платёж; подтверждение без чека допустимо;
- `voided` возможен только из `awaiting_verification` и требует причины; `voided` сохраняется и исключается из фактической оплаты;
- сумму платежа в `awaiting_verification` может менять только admin/owner с записью старой и новой суммы в `payment_history`;
- к `voided` платежу нельзя добавлять новые чеки; ранее загруженные чеки сохраняются;
- платежи не удаляются; `payment_history` — append-only.

### `payment_history` (целевая Phase 6)

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `payment_id` | UUID NOT NULL FK → `payments.id` |
| `event_type` | text NOT NULL (создание, подтверждение, аннулирование, изменение суммы и др.) |
| `old_status`, `new_status` | text NULL |
| `old_amount`, `new_amount` | `NUMERIC(12,2)` NULL |
| `actor_type` | text NULL, CHECK `IN ('client','admin')` |
| `actor_client_id` | UUID NULL FK → `clients.id` |
| `actor_admin_id` | UUID NULL FK → `admin_users.id` |
| `reason` | text NULL |
| `created_at` | timestamptz NOT NULL DEFAULT now() |

Append-only: UPDATE и DELETE запрещены триггером. Для события изменения суммы обязательны `old_amount` и `new_amount`, а актор — admin/owner; для `voided` обязательна причина и актор admin/owner; для `confirmed` актор — admin/owner.

### `payment_refunds` (целевая Phase 6)

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `payment_id` | UUID NOT NULL FK → `payments.id` |
| `amount` | `NUMERIC(12,2)` NOT NULL, CHECK `> 0` |
| `status` | text NOT NULL, CHECK `IN ('pending','completed','cancelled')` |
| `reason` | text NULL |
| `created_by_admin_id` | UUID NOT NULL FK → `admin_users.id` |
| `created_at` | timestamptz NOT NULL DEFAULT now() |
| `updated_at` | timestamptz NOT NULL DEFAULT now() |
| `completed_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `completed_at` | timestamptz NULL |
| `cancelled_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `cancelled_at` | timestamptz NULL |
| `cancel_reason` | text NULL |

Ограничения и правила:
- возврат относится к подтверждённому платежу; создавать возвраты может только admin/owner;
- новый возврат создаётся только в `pending`; только admin/owner переводит его в `completed` или `cancelled`; отмена требует `cancel_reason`;
- `completed` и `cancelled` — финальные состояния; согласованность статуса и полей завершения/отмены проверяется CHECK;
- отменённый возврат освобождает сумму; допускаются частичные и последовательные возвраты; несколько возвратов могут относиться к одному платежу; новый возврат разрешён даже при наличии другого `pending` возврата;
- сумма всех возвратов в статусах `pending` и `completed` по платежу не должна превышать `payments.amount` подтверждённого платежа; конкурентная защита от превышения лимита обеспечивается средствами PostgreSQL (блокировка/триггер), а не только Python;
- возвраты не удаляются.

### `payment_refund_history` (целевая Phase 6)

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `refund_id` | UUID NOT NULL FK → `payment_refunds.id` |
| `event_type` | text NOT NULL |
| `old_status`, `new_status` | text NULL |
| `amount` | `NUMERIC(12,2)` NULL |
| `changed_by_admin_id` | UUID NOT NULL FK → `admin_users.id` |
| `reason` | text NULL |
| `created_at` | timestamptz NOT NULL DEFAULT now() |

Append-only: UPDATE и DELETE запрещены триггером.

### `receipts` (целевая Phase 6)

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `payment_id` | UUID NULL FK → `payments.id` (может быть `NULL` до привязки) |
| `receipt_group_id` | UUID NOT NULL — логическая группа версий одного чека |
| `version_no` | integer NOT NULL, CHECK `> 0`, собственная нумерация в группе |
| `is_current` | boolean NOT NULL DEFAULT true |
| `replaced_at` | timestamptz NULL |
| `storage_key` | text NOT NULL UNIQUE — логический ключ хранилища |
| `original_filename` | text |
| `mime_type` | text |
| `size_bytes` | bigint |
| `upload_source` | text NOT NULL — технический источник загрузки; допустимые значения не утверждены, CHECK/enum не создаётся |
| `uploaded_by_type` | text NOT NULL, CHECK `IN ('client','admin')` |
| `uploaded_by_client_id` | UUID NULL FK → `clients.id` |
| `uploaded_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `uploaded_at` | timestamptz NOT NULL DEFAULT now() |

Ограничения и правила:
- `sources`/`SourceCode` — каналы обращения клиента; для `upload_source` они не используются и не связываются с `sources.id`; перечень допустимых значений `upload_source` оставлен открытым до определения интерфейсов загрузки;
- согласованность субъекта загрузки: при `uploaded_by_type = 'client'` заполнен только `uploaded_by_client_id`; при `uploaded_by_type = 'admin'` заполнен только `uploaded_by_admin_id`;
- видимость: клиент видит все чеки своей заявки независимо от того, кто их загрузил; admin/owner видит все чеки;
- UNIQUE(`receipt_group_id`, `version_no`);
- partial unique `uq_receipts_current_per_group` по `(receipt_group_id) WHERE is_current` — одна текущая версия на группу;
- `uq_receipts_current_per_payment` **не создаётся**: один платёж может иметь несколько независимых групп чеков;
- новая версия атомарно заменяет текущую (прежняя становится не текущей с `replaced_at`); старые версии сохраняются и не удаляются;
- ключевые поля (`storage_key`, `version_no`, `receipt_group_id`, `request_id`) неизменяемы; DELETE запрещён триггером; `is_current`/`replaced_at` изменяются только при атомарной замене версии или привязке группы;
- чек можно загрузить к заявке до платежа (`payment_id = NULL`) или сразу к платежу; позднее группа может быть привязана к платежу (тот же `request_id`) с записью в `receipt_group_history`; `payment_id` обновляется всем версиям группы атомарно;
- новые чеки к `voided` платежу запрещены триггером; ранее загруженные сохраняются;
- статусы недействительности чеков не вводятся.

### `receipt_group_history` (целевая Phase 6)

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `receipt_group_id` | UUID NOT NULL |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `old_payment_id` | UUID NULL FK → `payments.id` |
| `new_payment_id` | UUID NOT NULL FK → `payments.id` |
| `changed_at` | timestamptz NOT NULL DEFAULT now() |

Ограничения и правила:
- запись создаётся атомарно с обновлением `payment_id` всех версий соответствующей группы;
- append-only: UPDATE и DELETE запрещены; таблица защищена от удаления;
- CHECK `old_payment_id IS DISTINCT FROM new_payment_id`;
- `new_payment_id` должен принадлежать той же заявке `request_id`;
- индекс `(receipt_group_id, changed_at)`;
- в текущем согласованном сценарии предусмотрена привязка `NULL → payment_id`; правила повторной привязки, отвязки или иных переходов не добавляются.

### VIEW `request_payment_summary` (целевая Phase 6)

Вычисляемый (не хранимое поле) сводный статус оплаты заявки. VIEW включает **все заявки** и раздельно агрегирует платежи и возвраты (отдельными подзапросами/CTE), чтобы JOIN не размножал суммы. Стоимость берётся из `requests.total_amount`; `prepayment_amount` в расчётах не участвует.

| Колонка | Смысл |
|---|---|
| `request_id` | Заявка |
| `total_amount` | Стоимость из `requests.total_amount` (`NULL` — не назначена) |
| `confirmed_amount` | Сумма платежей со статусом `confirmed` |
| `awaiting_amount` | Сумма платежей со статусом `awaiting_verification` |
| `voided_amount` | Сумма платежей со статусом `voided` |
| `completed_refund_amount` | Сумма возвратов со статусом `completed` |
| `pending_refund_amount` | Сумма возвратов со статусом `pending` |
| `cancelled_refund_amount` | Сумма возвратов со статусом `cancelled` |
| `net_paid_amount` | Чистая оплата: `confirmed_amount - completed_refund_amount` |
| `remaining_amount` | `GREATEST(total_amount - net_paid_amount, 0)` при `total_amount IS NOT NULL`; иначе `NULL` |
| `overpaid_amount` | `GREATEST(net_paid_amount - total_amount, 0)` при `total_amount IS NOT NULL`; иначе `NULL` |
| `available_refund_amount` | Доступно к возврату: `confirmed_amount - completed_refund_amount - pending_refund_amount` |
| `aggregate_status` | Сводный статус оплаты или `NULL` |

Формулы и правила:
- `confirmed_amount`, `awaiting_amount`, `voided_amount` — раздельные суммы платежей по статусам;
- `completed_refund_amount`, `pending_refund_amount`, `cancelled_refund_amount` — раздельные суммы возвратов по статусам;
- `net_paid_amount = confirmed_amount - completed_refund_amount`;
- `available_refund_amount = confirmed_amount - completed_refund_amount - pending_refund_amount` (база — `confirmed_amount`, а не `net_paid_amount`, чтобы избежать двойного вычитания завершённых возвратов);
- при `total_amount IS NOT NULL`: `remaining_amount = GREATEST(total_amount - net_paid_amount, 0)`, `overpaid_amount = GREATEST(net_paid_amount - total_amount, 0)`;
- при `total_amount IS NULL`: `remaining_amount = NULL`, `overpaid_amount = NULL`, `aggregate_status = NULL`;
- `awaiting_verification` и `voided` платежи не влияют на `net_paid_amount` и `available_refund_amount`;
- `pending` возвраты не уменьшают `net_paid_amount`, но уменьшают `available_refund_amount`;
- `cancelled` возвраты не влияют на `net_paid_amount` и `available_refund_amount`.

Правила `aggregate_status`:

| Условие | Статус |
|---|---|
| `total_amount IS NULL` | `NULL` |
| `total_amount = 0`, `net_paid_amount = 0` | `paid` |
| `total_amount = 0`, `net_paid_amount > 0` | `overpaid` |
| `total_amount > 0`, `net_paid_amount = 0` | `unpaid` |
| `0 < net_paid_amount < total_amount` | `partially_paid` |
| `net_paid_amount = total_amount` (при `total_amount > 0`) | `paid` |
| `net_paid_amount > total_amount` | `overpaid` |

Особое правило бесплатной заявки: при `total_amount = 0` и `net_paid_amount = 0` статус — `paid`, в том числе если ранее внесённый ошибочный платёж был полностью возвращён. Правило «полный возврат → `unpaid`» применяется только к заявкам с `total_amount > 0`. Статус `refunded` не вводится.

## 8. Статусы заявок и матрица переходов

Статусы заявки: `new`, `pending_confirmation`, `confirmed`, `rejected`, `cancelled`.

| Из | Разрешено |
|---|---|
| `new` | `pending_confirmation`, `rejected`, `cancelled` |
| `pending_confirmation` | `confirmed`, `rejected`, `cancelled` |
| `confirmed` | `cancelled` |
| `rejected` | — терминальный |
| `cancelled` | — терминальный |

- Прямой `new → confirmed` запрещён.
- `rejected` и `cancelled` нельзя открыть повторно.
- Начальный статус — `new` (D-059).
- При завершении брони/записи календаря заявка остаётся `confirmed`; `completed` получают бронь и запись календаря (Q-R1).
- Переходы фиксируются в `request_status_history`.

## 9. Ограничения целостности и триггеры

> **Статус Phase 6:** правила и объекты, относящиеся к `requests.total_amount`, `request_finance_history`, платежам, возвратам, чекам, `receipt_group_history` и VIEW, — целевые (миграции `0006`–`0007`); фактически сейчас они не созданы.

### Триггеры

| Объект | Правило |
|---|---|
| `request_participants` | BEFORE INSERT/UPDATE/DELETE: блокировка родительской заявки `FOR UPDATE` (при переносе — обеих в детерминированном порядке `ORDER BY id`), подсчёт строк, запрет 11-го участника для Enduro-заявки; к Service-заявке ограничение не применяется |
| `requests` / `request_participants` | DEFERRABLE INITIALLY DEFERRED constraint trigger: на COMMIT у Enduro-заявки от 1 до 10 участников; к Service-заявке это ограничение не применяется |
| `request_status_history`, `booking_status_history` | UPDATE/DELETE запрещены |
| `requests.public_no` | UPDATE запрещён |
| `request_finance` / `requests` (целевая Phase 6) | межтабличная проверка условий предоплаты: `prepayment_amount <= requests.total_amount`; при `total_amount IS NULL` недопустимо `prepayment_amount > 0`; блокировка заявки/финансов от конкурентного изменения |
| `request_finance_history` (целевая Phase 6) | append-only: UPDATE/DELETE запрещены; запись только admin/owner при изменении условий |
| `payments` (целевая Phase 6) | статусные переходы: создание только `awaiting_verification`; `awaiting_verification → confirmed|voided`; `voided` только с причиной; подтверждение/аннулирование только admin/owner; изменение суммы только в `awaiting_verification` admin/owner с записью в `payment_history`; запрет DELETE |
| `payment_history` (целевая Phase 6) | append-only: UPDATE/DELETE запрещены |
| `payment_refunds` (целевая Phase 6) | создание только `pending` admin/owner; `pending → completed|cancelled` только admin/owner; отмена только с причиной; финальность `completed`/`cancelled`; запрет DELETE |
| `payment_refund_history` (целевая Phase 6) | append-only: UPDATE/DELETE запрещены |
| конкурентная защита возвратов (целевая Phase 6) | PostgreSQL-level guard: сумма `pending + completed` возвратов по платежу не превышает сумму подтверждённого платежа при конкурентных операциях |
| `receipts` (целевая Phase 6) | запрет изменения `storage_key`/`version_no`/`receipt_group_id`/`request_id`; запрет DELETE; атомарная замена текущей версии (прежняя снимает `is_current`, получает `replaced_at`); запрет новых чеков к `voided` платежу; проверка принадлежности платежа той же заявке |
| привязка группы чеков (целевая Phase 6) | атомарное обновление `payment_id` всех версий группы и вставка события в `receipt_group_history` в одной транзакции |
| `receipt_group_history` (целевая Phase 6) | append-only и защита от DELETE; `old_payment_id IS DISTINCT FROM new_payment_id`; `new_payment_id` принадлежит той же заявке |

### CHECK и уникальность

- `requests.public_no` UNIQUE + формат `^\d{4}-\d{6}$`.
- `requests.direction IN ('enduro','service')`; `requests.status` — 5 значений.
- `requests.total_amount` (целевая Phase 6): `NUMERIC(12,2) NULL`, CHECK `total_amount IS NULL OR total_amount >= 0`; `NULL` — не назначена, `0` — бесплатная заявка.
- `enduro_details.paid_hours BETWEEN 1 AND 7`.
- `clients.telegram_id`, `clients.phone_normalized`, `admin_users.telegram_id` — UNIQUE nullable, без CHECK «хотя бы один».
- `admin_users.login` UNIQUE NOT NULL; `role IN ('owner','admin')`.
- `locations.code` UNIQUE; CHECK `ck_locations_timezone_not_empty`; partial unique index `uq_locations_is_default` по `(is_default) WHERE is_default`.
- `sources.code`, `sources.deep_link_tag` UNIQUE (nullable UNIQUE допускает несколько `NULL`); CHECK по `code` не создаётся.
- `motorcycle_models.model_key`, `title` UNIQUE; CHECK неотрицательности `hourly_price` и `weekend_hourly_price`; `power_hp` — `INTEGER NULL`.
- `motorcycle_model_images.model_id` и `motorcycle_units.model_id` — `NOT NULL`, FK `ON DELETE NO ACTION`; обычные индексы `ix_motorcycle_model_images_model_id` и `ix_motorcycle_units_model_id`.
- `motorcycle_units.unit_code` UNIQUE; `motorcycle_model_images.storage_key` UNIQUE + partial unique index `uq_motorcycle_model_images_is_primary` по `(model_id) WHERE is_primary`; enum/CHECK для `availability_status` не создаётся.
- `request_number_sequences.last_value BETWEEN 1 AND 999999`.
- `request_participants` UNIQUE(`request_id`, `seq`); CHECK `bike_source IN ('company','own')`; CHECK `bike_source <> 'company' OR motorcycle_model_id IS NOT NULL` (Q1).
- `request_motorcycles` UNIQUE(`request_id`, `model_id`); CHECK `quantity > 0`, `hours > 0`, `unit_price_snapshot >= 0`, `line_total >= 0`.
- `request_price_lines`: CHECK `quantity > 0`, `hours IS NULL OR hours > 0`, `unit_price >= 0`, `amount >= 0` (Q5).
- `request_finance` (целевая Phase 6): после переноса `total_amount` в `requests` — CHECK `prepayment_amount >= 0`; CHECK `prepayment_amount <= total_amount` на уровне таблицы не создаётся, правило обеспечивается межтабличным триггером; фактически сейчас (0004) `total_amount` и CHECK `prepayment_amount <= total_amount` ещё находятся в `request_finance`.
- `request_finance_history` (целевая Phase 6): индексы `(request_id, changed_at)` и `changed_by_admin_id`; append-only.
- `request_status_history`: CHECK `to_status` входит в 5 статусов заявки; CHECK `from_status IS NULL OR from_status` входит в те же 5 статусов.
- `bookings.request_id` UNIQUE; `calendar_entries.booking_id` UNIQUE.
- `calendar_entries.entry_type` — 4 значения; `status` — 4 значения; обе временные границы или обе NULL; `end_at > start_at` при наличии; CHECK-матрица привязок по `entry_type`.
- `booking_status_history.from_status` NULL или одно из 4 значений статуса брони; `to_status` — одно из 4 значений; матрица переходов не дублируется.
- `payments` (целевая Phase 6): `amount > 0`; `status` — 3 значения (`awaiting_verification`, `confirmed`, `voided`); CHECK согласованности `created_by_type`/`created_by_client_id`/`created_by_admin_id`; CHECK согласованности статуса с полями подтверждения/аннулирования и `void_reason`; индексы по `request_id`, `status`.
- `payment_history` (целевая Phase 6): `event_type`, `old_status`/`new_status`, `old_amount`/`new_amount`; для изменения суммы обязательны оба значения суммы; для аннулирования обязательна причина; индексы `(payment_id, created_at)`, `actor_admin_id`.
- `payment_refunds` (целевая Phase 6): `amount > 0`; `status` — 3 значения; CHECK согласованности статуса с `completed_*`/`cancelled_*`/`cancel_reason`; индексы по `payment_id`, `status`.
- `payment_refund_history` (целевая Phase 6): append-only; индекс `(refund_id, created_at)`.
- `receipts` (целевая Phase 6): UNIQUE(`receipt_group_id`, `version_no`); partial unique `uq_receipts_current_per_group` по `(receipt_group_id) WHERE is_current`; **partial unique `uq_receipts_current_per_payment` не создаётся**; CHECK `version_no > 0`; CHECK согласованности `uploaded_by_type` с субъектными FK; `upload_source` — `TEXT NOT NULL` без CHECK/enum допустимых значений; индексы по `request_id`, `payment_id`, `receipt_group_id`.
- `receipt_group_history` (целевая Phase 6): CHECK `old_payment_id IS DISTINCT FROM new_payment_id`; индекс `(receipt_group_id, changed_at)`.
- `request_drafts.expires_at > created_at`; `direction IN ('enduro','service')`; `requests.direction` и `request_drafts.direction` независимы от наличия строки `enduro_details`/`service_details` — соответствие обеспечивает приложение без DB-триггеров/CHECK.
- `motorcycle_reservations`: `source_type IN ('enduro_booking','manual_block')`; ровно один источник (`enduro_booking` → `booking_id` NOT NULL, `calendar_entry_id` NULL; `manual_block` → `calendar_entry_id` NOT NULL, `booking_id` NULL); CHECK непустого полуоткрытого периода `[)`; EXCLUDE по активным резервациям.

## 10. Связи

```
locations 1─N requests            locations 1─N calendar_entries
clients   1─N requests            clients   1─N request_drafts
sources   1─N requests
admin_users 1─N requests (created_by_admin_id)
admin_users 1─N request_status_history / booking_status_history
admin_users 1─N request_finance_history (changed_by_admin_id) [целевая Phase 6]
admin_users 1─N payments (created/confirmed/voided) [целевая Phase 6]
admin_users 1─N payment_history (actor_admin_id) [целевая Phase 6]
admin_users 1─N payment_refunds (created/completed/cancelled) [целевая Phase 6]
admin_users 1─N payment_refund_history [целевая Phase 6]
admin_users 1─N receipts (uploaded_by_admin_id) [целевая Phase 6]
clients 1─N payments (created_by_client_id) [целевая Phase 6]
clients 1─N receipts (uploaded_by_client_id) [целевая Phase 6]

motorcycle_models 1─N motorcycle_model_images
motorcycle_models 1─N motorcycle_units
motorcycle_models 1─N request_participants
motorcycle_models 1─N request_motorcycles
motorcycle_models 1─N request_price_lines

requests 1─1 enduro_details | service_details (по direction)
requests 1─N request_participants
requests 1─N request_motorcycles
requests 1─N request_price_lines
requests 1─1 request_finance
requests 0..1─1 bookings
requests 1─N request_status_history
requests 1─N request_finance_history [целевая Phase 6]
requests 1─N payments [целевая Phase 6]
requests 1─N receipts [целевая Phase 6]
requests 1─N receipt_group_history [целевая Phase 6]

request_drafts 0..1─1 requests (submitted_request_id)
bookings 1─N booking_status_history
bookings 1─N motorcycle_reservations
motorcycle_units 1─N motorcycle_reservations
calendar_entries 1─N motorcycle_reservations
calendar_entries 0..1─1 bookings (booking_id UNIQUE)
payments 1─N payment_history [целевая Phase 6]
payments 1─N payment_refunds [целевая Phase 6]
payment_refunds 1─N payment_refund_history [целевая Phase 6]
payments 0..1─N receipts (payment_id nullable; несколько независимых групп) [целевая Phase 6]
receipt_group (логический receipt_group_id) 1─N receipts [целевая Phase 6]
receipt_group (логический receipt_group_id) 1─N receipt_group_history [целевая Phase 6]
payments 0..1─N receipt_group_history (old_payment_id/new_payment_id) [целевая Phase 6]
```

## 11. Отложено на следующие этапы

Авторизация и сессии, Telegram-бот, Mini App, административная веб-панель, Google Calendar (OAuth, outbox, inbound, конфликты, сверка), платёжные интеграции и автоматические платежи, OCR чеков, физическое файловое хранилище (включая Google Drive), проверка доступности и автоподбор техники, бизнес-процессы подтверждения/переноса/отмены/завершения, формулы расчёта и weekend-логика, FSM, уведомления, фоновые задачи, отчёты, экспорт, `admin_audit_log`, управление каталогом и изображениями через UI. Определение допустимых значений `upload_source` оставлено открытым до определения интерфейсов загрузки чеков и не является новым бизнес-правилом Phase 6.
