# Модель данных D-087

Предметная модель Lanza Top, утверждённая в D-087 (включая закрытые вопросы Q-R1–Q-R6). Документ описывает целевую схему БД. **Статус реализации:** Фаза 0 (документация) — коммит `ce9b814`; Фаза 1 (конвенции, типы, mixin'ы, enum'ы) — коммит `c9a76af`; Фаза 2 (пять таблиц `locations`, `sources`, `motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`, миграция `0002` и seed `python -m app.db.seed`) — коммит `75a7ec6`; Фаза 3 (таблицы `clients`, `admin_users`, миграция `0003`) — коммит `c3512a1`; Фаза 4 (десять таблиц заявок, черновиков, участников, финансов и истории, миграция `0004`, нумерация `YYYY-NNNNNN`) — коммит `24a8b17`. Фаза 5 (таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, миграция `0005`) реализована и проверена в рабочем дереве без коммита; реализована 21 из 24 таблиц. Оставшиеся 3 таблицы (`payments`, `payment_history`, `receipts`) и VIEW `request_payment_summary` D-087 ещё не реализованы; вопросы Q1, Q2 и Q5 закрыты владельцем перед Фазой 4.

## 1. Объём и состав

**Итого: 24 таблицы и 1 VIEW.**

| № | Группа | Объект | Назначение |
|---|---|---|---|
| 1 | Справочники | `locations` | Настройки местоположения (адрес, часовой пояс, признак основного) |
| 2 | Справочники | `sources` | Источники обращения (8 утверждённых значений) |
| 3 | Каталог | `motorcycle_models` | 6 моделей каталога |
| 4 | Каталог | `motorcycle_model_images` | Изображения моделей (единственный источник сведений об изображениях) |
| 5 | Каталог | `motorcycle_units` | 9 физических экземпляров |
| 6 | Клиенты | `clients` | Карточки клиентов |
| 7 | Администраторы | `admin_users` | Учётные записи администраторов |
| 8 | Заявки | `request_number_sequences` | Годовой счётчик номеров заявок |
| 9 | Заявки | `requests` | Общая заявка (прокат и сервис) |
| 10 | Заявки | `request_drafts` | Долговременные черновики (TTL 7 дней) |
| 11 | Заявки | `enduro_details` | Параметры заявки на прокат |
| 12 | Заявки | `service_details` | Описание обращения в сервис |
| 13 | Заявки | `request_participants` | Участники и размеры экипировки |
| 14 | Заявки | `request_motorcycles` | Агрегированные строки техники компании |
| 15 | Заявки | `request_price_lines` | Детализация расчёта |
| 16 | Заявки | `request_finance` | Финансовый итог заявки |
| 17 | История | `request_status_history` | История статусов заявки (append-only) |
| 18 | Брони | `bookings` | Брони проката |
| 19 | Календарь | `calendar_entries` | Записи общего календаря |
| 20 | Резервации | `motorcycle_reservations` | Резервации физических экземпляров |
| 21 | История | `booking_status_history` | История статусов брони (append-only) |
| 22 | Платежи | `payments` | Отдельные платежи (1:N к заявке) |
| 23 | Платежи | `payment_history` | История изменений платежа (append-only) |
| 24 | Чеки | `receipts` | Версии чеков |
| — | VIEW | `request_payment_summary` | Вычисляемый сводный статус оплаты заявки |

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
| `admin_comment` | text NULL |
| `created_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `created_at`, `updated_at` | timestamptz NOT NULL DEFAULT now() |

Все FK — `ON DELETE NO ACTION`. `source_id` и `client_id` обязательны (Q2 закрыт владельцем).

Начальный статус после отправки — `new`. Единая нумерация для «Прокат» и «Сервис». Статуса `completed` нет.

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

| Поле | Тип / ограничение |
|---|---|
| `request_id` | UUID PK FK → `requests.id` |
| `total_amount` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `prepayment_required` | boolean NOT NULL DEFAULT false |
| `prepayment_amount` | `NUMERIC(12,2)` NOT NULL DEFAULT 0, CHECK `prepayment_amount >= 0 AND prepayment_amount <= total_amount` |
| `updated_at` | timestamptz NOT NULL DEFAULT now() |

Один `request_finance` на заявку. Хранимого поля `payment_status` нет.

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

## 7. Платежи, чеки и сводный статус

### `payments`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `kind` | text |
| `amount` | `NUMERIC(12,2)` NOT NULL, CHECK `> 0` |
| `method` | text (справочник способов) |
| `status` | text NOT NULL, CHECK `IN ('awaiting_verification','confirmed','voided')` |
| `comment` | text |
| `created_by` | UUID NULL FK → `admin_users.id` |
| `created_at` | timestamptz NOT NULL |
| `confirmed_by` | UUID NULL FK → `admin_users.id` |
| `confirmed_at` | timestamptz NULL |
| `voided_at` | timestamptz NULL |

`awaiting_verification` и `voided` не входят в оплаченную сумму. `voided` не удаляется.

### `payment_history`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `payment_id` | UUID NOT NULL FK → `payments.id` |
| `event_type` | text NOT NULL |
| `old_values` | jsonb |
| `new_values` | jsonb |
| `admin_id` | UUID NULL FK → `admin_users.id` |
| `created_at` | timestamptz NOT NULL |

Append-only: UPDATE и DELETE запрещены триггером.

### `receipts`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `payment_id` | UUID NULL FK → `payments.id` |
| `receipt_group_id` | UUID NOT NULL — группа версий одного чека |
| `version_no` | integer NOT NULL, CHECK `> 0` |
| `is_current` | boolean NOT NULL DEFAULT true |
| `replaced_at` | timestamptz NULL |
| `storage_key` | text NOT NULL UNIQUE — логический ключ хранилища |
| `original_filename` | text |
| `mime_type` | text |
| `size_bytes` | bigint |
| `uploaded_by` | UUID NULL FK → `admin_users.id` |
| `uploaded_at` | timestamptz NOT NULL |

Ограничения:
- UNIQUE(`receipt_group_id`, `version_no`);
- partial unique: одна текущая версия на группу (`WHERE is_current`);
- partial unique: одна текущая версия на платёж (`WHERE is_current AND payment_id IS NOT NULL`);
- ключевые поля (`storage_key`, `version_no`, `receipt_group_id`) неизменяемы; старые версии не удаляются (триггеры).

При создании платежа `payment_id` проставляется всем версиям группы без потери истории. `request_id` остаётся обязательным.

### VIEW `request_payment_summary`

Вычисляемый (не хранимое поле) сводный статус оплаты заявки. Учитываются только платежи `confirmed`; `awaiting_verification` и `voided` не учитываются.

| Колонка | Смысл |
|---|---|
| `request_id` | Заявка |
| `total_amount` | Итог из `request_finance` |
| `confirmed_amount` | Сумма подтверждённых платежей |
| `remaining_amount` | Остаток к оплате |
| `overpaid_amount` | Переплата (0, если нет) |
| `aggregate_status` | `unpaid` / `partially_paid` / `paid` / `overpaid` |

Правила `aggregate_status`:
1. подтверждённых платежей нет (сумма 0) → `unpaid`, в том числе при `total_amount = 0`;
2. `0 < confirmed_amount < total_amount` → `partially_paid`;
3. `confirmed_amount = total_amount` при `total_amount > 0` → `paid`;
4. `confirmed_amount > total_amount` → `overpaid`.

Новые статусы не вводятся; правило `total_amount = 0 → paid` не применяется.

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

### Триггеры

| Объект | Правило |
|---|---|
| `request_participants` | BEFORE INSERT/UPDATE/DELETE: блокировка родительской заявки `FOR UPDATE` (при переносе — обеих в детерминированном порядке `ORDER BY id`), подсчёт строк, запрет 11-го участника для Enduro-заявки; к Service-заявке ограничение не применяется |
| `requests` / `request_participants` | DEFERRABLE INITIALLY DEFERRED constraint trigger: на COMMIT у Enduro-заявки от 1 до 10 участников; к Service-заявке это ограничение не применяется |
| `request_status_history`, `booking_status_history`, `payment_history` | UPDATE/DELETE запрещены |
| `requests.public_no` | UPDATE запрещён |
| `receipts` | запрет изменения `storage_key`/`version_no`/`receipt_group_id` и запрет DELETE версий |

### CHECK и уникальность

- `requests.public_no` UNIQUE + формат `^\d{4}-\d{6}$`.
- `requests.direction IN ('enduro','service')`; `requests.status` — 5 значений.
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
- `request_finance`: CHECK `total_amount >= 0`, CHECK `prepayment_amount >= 0 AND prepayment_amount <= total_amount`.
- `request_status_history`: CHECK `to_status` входит в 5 статусов заявки; CHECK `from_status IS NULL OR from_status` входит в те же 5 статусов.
- `bookings.request_id` UNIQUE; `calendar_entries.booking_id` UNIQUE.
- `calendar_entries.entry_type` — 4 значения; `status` — 4 значения; обе временные границы или обе NULL; `end_at > start_at` при наличии; CHECK-матрица привязок по `entry_type`.
- `booking_status_history.from_status` NULL или одно из 4 значений статуса брони; `to_status` — одно из 4 значений; матрица переходов не дублируется.
- `payments.amount > 0`; `status` — 3 значения; денежные `NUMERIC(12,2) >= 0`; `prepayment_amount <= total_amount`.
- `receipts` UNIQUE(`receipt_group_id`, `version_no`), partial unique текущей версии группы и платежа.
- `request_drafts.expires_at > created_at`; `direction IN ('enduro','service')`; `requests.direction` и `request_drafts.direction` независимы от наличия строки `enduro_details`/`service_details` — соответствие обеспечивает приложение без DB-триггеров/CHECK.
- `motorcycle_reservations`: `source_type IN ('enduro_booking','manual_block')`; ровно один источник (`enduro_booking` → `booking_id` NOT NULL, `calendar_entry_id` NULL; `manual_block` → `calendar_entry_id` NOT NULL, `booking_id` NULL); CHECK непустого полуоткрытого периода `[)`; EXCLUDE по активным резервациям.

## 10. Связи

```
locations 1─N requests            locations 1─N calendar_entries
clients   1─N requests            clients   1─N request_drafts
sources   1─N requests
admin_users 1─N requests (created_by_admin_id)
admin_users 1─N request_status_history / booking_status_history / payments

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
requests 1─N payments
requests 1─N receipts

request_drafts 0..1─1 requests (submitted_request_id)
bookings 1─N booking_status_history
bookings 1─N motorcycle_reservations
motorcycle_units 1─N motorcycle_reservations
calendar_entries 1─N motorcycle_reservations
calendar_entries 0..1─1 bookings (booking_id UNIQUE)
payments 1─N payment_history
payments 1─N receipts
```

## 11. Отложено на следующие этапы

Авторизация и сессии, Telegram-бот, Mini App, административная веб-панель, Google Calendar (OAuth, outbox, inbound, конфликты, сверка), платёжные интеграции, OCR чеков, файловое хранилище, проверка доступности и автоподбор техники, бизнес-процессы подтверждения/переноса/отмены/завершения, формулы расчёта и weekend-логика, FSM, уведомления, отчёты, экспорт, `admin_audit_log`, управление каталогом и изображениями через UI.
