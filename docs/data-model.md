# Модель данных D-087

Предметная модель Lanza Top, утверждённая в D-087 (включая закрытые вопросы Q-R1–Q-R6). Документ описывает целевую схему БД; **Фаза 0 — только документация**: ORM-модели и миграции ещё не реализованы.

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
| `id` | UUID PK | |
| `code` | text NOT NULL UNIQUE | Внутренний код локации |
| `name` | text NOT NULL | Название |
| `address_line` | text NOT NULL | Для seed: «Московская область, Дмитровский муниципальный округ, территория объединения Новое Минеево, 142» |
| `timezone` | text NOT NULL, CHECK непустой | Для seed: `Europe/Moscow` |
| `is_default` | boolean NOT NULL DEFAULT false | Partial unique: только одна основная локация |
| `created_at`, `updated_at` | timestamptz NOT NULL | |

Часы работы в `locations` **не хранятся** (не согласованы как настройка D-087). Модель допускает несколько локаций в будущем.

### `sources`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `code` | text NOT NULL UNIQUE |
| `title` | text NOT NULL |
| `deep_link_tag` | text UNIQUE NULL |
| `sort_order` | integer NOT NULL DEFAULT 0 |
| `is_active` | boolean NOT NULL DEFAULT true |
| `created_at`, `updated_at` | timestamptz NOT NULL |

Seed — 8 значений: `telegram`, `phone`, `whatsapp`, `max`, `avito`, `website`, `maps`, `other`. `MAX` — отдельное значение, не алиас WhatsApp.

### `motorcycle_models`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `model_key` | text NOT NULL UNIQUE |
| `title` | text NOT NULL UNIQUE |
| `power_hp` | numeric / integer, nullable |
| `description` | text |
| `hourly_price` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `weekend_hourly_price` | `NUMERIC(12,2)` NULL, CHECK `>= 0` |
| `is_active` | boolean NOT NULL DEFAULT true |
| `sort_order` | integer NOT NULL DEFAULT 0 |
| `created_at`, `updated_at` | timestamptz NOT NULL |

Полей `image_path`, `file_id` и аналогичных нет: сведения об изображениях хранятся только в `motorcycle_model_images`.

Выходные для Sharmax (`weekend_hourly_price`): только суббота и воскресенье; государственные праздники РФ не учитываются; день определяется в `Europe/Moscow`. Формулы расчёта — следующий этап.

### `motorcycle_model_images`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `model_id` | UUID FK → `motorcycle_models.id` |
| `storage_key` | text NOT NULL UNIQUE — логический ключ вида `catalog/kews-k16/main.webp` |
| `original_filename` | text |
| `mime_type` | text |
| `width`, `height` | integer |
| `is_primary` | boolean NOT NULL DEFAULT false |
| `sort_order` | integer NOT NULL DEFAULT 0 |
| `created_at` | timestamptz NOT NULL |

Ограничения: partial unique — одна primary-запись на модель. Абсолютные пути Windows и путь `assets/` в `storage_key` не используются. `assets/catalog_images.json` — seed-источник.

### `motorcycle_units`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `model_id` | UUID FK → `motorcycle_models.id` |
| `unit_code` | text NOT NULL UNIQUE — внутренний код |
| `internal_name` | text |
| `is_active` | boolean NOT NULL DEFAULT true |
| `availability_status` | text |
| `notes` | text |
| `created_at`, `updated_at` | timestamptz NOT NULL |

Утверждённые коды 9 экземпляров: `KEWS-K16-01`, `KEWS-K16-02`, `KEWS-K16-03`, `KAYO-K1-250MX-01`, `HENGJIAN-MT250-2T-01`, `YAMAHA-WR250F-01`, `SHARMAX-190-01`, `SHARMAX-190-02`, `ARCTIC-LEOPARD-XE-PRO-S-01`. В первоначальный seed D087 входят утверждённые 6 моделей и 9 физических экземпляров. Схема каталога (`motorcycle_models`, `motorcycle_model_images`, `motorcycle_units`) должна позволять добавлять новые модели и экземпляры через будущую административную функциональность без изменения структуры БД. Сейчас новые модели и экземпляры не создаются.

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
| `last_value` | integer NOT NULL DEFAULT 1 |

Выдача номера атомарна и защищена от конкурентного создания одинаковых номеров средствами PostgreSQL:

```sql
INSERT INTO request_number_sequences (year, last_value)
VALUES (:year, 1)
ON CONFLICT (year) DO UPDATE
    SET last_value = request_number_sequences.last_value + 1
RETURNING last_value;
```

При первом создании счётчика для нового года первоначальная вставка устанавливает `last_value = 1`, поэтому первый выданный номер — `000001` (а не `000000`). Последующие конфликтующие операции увеличивают значение на 1 в рамках той же атомарной операции. Год — по дате создания в `Europe/Moscow`. Сброс с `000001` каждый календарный год. Переполнение (> 999999) — ошибка, не перенос.

### `requests`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `public_no` | text NOT NULL UNIQUE, формат `^\d{4}-\d{6}$`, запрет UPDATE триггером |
| `direction` | text NOT NULL, CHECK `IN ('enduro','service')` |
| `source_id` | UUID FK → `sources.id` |
| `client_id` | UUID FK → `clients.id` |
| `location_id` | UUID FK → `locations.id` NOT NULL |
| `contact_name` | text |
| `contact_phone` | text |
| `status` | text NOT NULL, CHECK `IN ('new','pending_confirmation','confirmed','rejected','cancelled')` |
| `admin_comment` | text |
| `created_by_admin_id` | UUID FK → `admin_users.id` NULL |
| `created_at`, `updated_at` | timestamptz NOT NULL |

Начальный статус после отправки — `new`. Единая нумерация для «Прокат» и «Сервис». Статуса `completed` нет.

### `request_drafts`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `client_id` | UUID FK → `clients.id` |
| `direction` | text CHECK `IN ('enduro','service')` |
| `payload` | jsonb |
| `created_at`, `updated_at` | timestamptz NOT NULL |
| `expires_at` | timestamptz NOT NULL, CHECK `expires_at > created_at` |
| `submitted_request_id` | UUID UNIQUE NULL FK → `requests.id` |
| `deactivated_at` | timestamptz NULL |

TTL — 7 дней с последней активности; при активности `expires_at` продлевается. После отправки черновик связывается с заявкой и деактивируется. Истечение черновика не удаляет заявку. Индекс по `expires_at` (для будущей очистки).

### `enduro_details`

| Поле | Тип / ограничение |
|---|---|
| `request_id` | UUID PK FK → `requests.id` |
| `format` | text |
| `experience` | text |
| `track_type` | text |
| `start_at` | timestamptz |
| `paid_hours` | integer NOT NULL, CHECK `BETWEEN 1 AND 7` |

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
| `motorcycle_model_id` | UUID FK → `motorcycle_models.id` NULL; обязательна при `bike_source = 'company'` |
| `boot_size`, `helmet_size`, `jersey_size`, `pants_size`, `glove_size` | значения размеров, nullable |

Ограничения: UNIQUE(`request_id`, `seq`); количество участников — только `COUNT(*)` по строкам (1–10), отдельного счётчика нет.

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

UNIQUE(`request_id`, `model_id`).

### `request_price_lines`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `line_type` | text NOT NULL |
| `model_id` | UUID NULL FK → `motorcycle_models.id` |
| `description` | text |
| `quantity` | numeric / integer NOT NULL |
| `hours` | numeric / integer |
| `unit_price` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `amount` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `sort_order` | integer NOT NULL DEFAULT 0 |

### `request_finance`

| Поле | Тип / ограничение |
|---|---|
| `request_id` | UUID PK FK → `requests.id` |
| `total_amount` | `NUMERIC(12,2)` NOT NULL, CHECK `>= 0` |
| `prepayment_required` | boolean NOT NULL DEFAULT false |
| `prepayment_amount` | `NUMERIC(12,2)` NOT NULL DEFAULT 0, CHECK `>= 0`, CHECK `prepayment_amount <= total_amount` |
| `updated_at` | timestamptz NOT NULL |

Один `request_finance` на заявку. Хранимого поля `payment_status` нет.

### `request_status_history`

| Поле | Тип / ограничение |
|---|---|
| `id` | UUID PK |
| `request_id` | UUID NOT NULL FK → `requests.id` |
| `from_status` | text NULL (для первого перехода) |
| `to_status` | text NOT NULL |
| `changed_at` | timestamptz NOT NULL |
| `changed_by_admin_id` | UUID NULL FK → `admin_users.id` |
| `comment` | text |

Append-only: UPDATE и DELETE запрещены триггером.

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
| `entry_type` | text NOT NULL, CHECK `IN ('enduro_booking','service_visit','manual_note','manual_unit_block')` |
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
| `period` | `TSTZRANGE` NOT NULL, полуоткрытый `[)` |
| `source_type` | text NOT NULL, CHECK `IN ('enduro_booking','manual_block')` |
| `booking_id` | UUID NULL FK → `bookings.id` |
| `calendar_entry_id` | UUID NULL FK → `calendar_entries.id` |
| `released_at` | timestamptz NULL |
| `created_at` | timestamptz NOT NULL |

Ограничения:
- CHECK: ровно один источник — `booking_id` или `calendar_entry_id`.
- EXCLUDE: `USING gist (unit_id WITH =, period WITH &&) WHERE (released_at IS NULL)`.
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

Append-only: UPDATE и DELETE запрещены триггером.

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
| `request_participants` | BEFORE INSERT/UPDATE/DELETE: блокировка родительской заявки `FOR UPDATE` (при переносе — обеих), подсчёт строк, запрет 11-го участника |
| `requests` / `request_participants` | DEFERRABLE INITIALLY DEFERRED constraint trigger: на COMMIT у эндуро-заявки 1–10 участников |
| `request_participants` | CHECK-подобная проверка `bike_source = 'company'` требует `motorcycle_model_id` |
| `request_status_history`, `booking_status_history`, `payment_history` | UPDATE/DELETE запрещены |
| `requests.public_no` | UPDATE запрещён |
| `receipts` | запрет изменения `storage_key`/`version_no`/`receipt_group_id` и запрет DELETE версий |

### CHECK и уникальность

- `requests.public_no` UNIQUE + формат `^\d{4}-\d{6}$`.
- `requests.direction IN ('enduro','service')`; `requests.status` — 5 значений.
- `enduro_details.paid_hours BETWEEN 1 AND 7`.
- `clients.telegram_id`, `clients.phone_normalized`, `admin_users.telegram_id` — UNIQUE nullable, без CHECK «хотя бы один».
- `admin_users.login` UNIQUE NOT NULL; `role IN ('owner','admin')`.
- `locations.code` UNIQUE; partial unique `is_default`.
- `sources.code`, `sources.deep_link_tag` UNIQUE.
- `motorcycle_models.model_key`, `title` UNIQUE; `motorcycle_units.unit_code` UNIQUE; `motorcycle_model_images.storage_key` UNIQUE + одна primary на модель.
- `request_participants` UNIQUE(`request_id`, `seq`); `request_motorcycles` UNIQUE(`request_id`, `model_id`).
- `bookings.request_id` UNIQUE; `calendar_entries.booking_id` UNIQUE.
- `calendar_entries.entry_type` — 4 значения; `status` — 4 значения; обе временные границы или обе NULL.
- `payments.amount > 0`; `status` — 3 значения; денежные `NUMERIC(12,2) >= 0`; `prepayment_amount <= total_amount`.
- `receipts` UNIQUE(`receipt_group_id`, `version_no`), partial unique текущей версии группы и платежа.
- `request_drafts.expires_at > created_at`.
- `motorcycle_reservations`: ровно один источник; EXCLUDE по активным резервациям.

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
