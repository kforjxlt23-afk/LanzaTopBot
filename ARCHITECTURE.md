# ARCHITECTURE

Актуальная архитектура проекта, версия 1.1. Основа — ТЗ 1.0 и согласованные уточнения. Технические варианты, не утверждённые явно, помечены как **предложение**.

**Бренд:** Lanza Top. Фирменные цвета интерфейса и материалов: чёрный, красный, жёлтый, белый. Логотип — `assets/LanzaTop_400px.webp`. Точные цветовые коды не заданы. Актуальный парк: 6 моделей, 9 физических экземпляров; состав и тарифы см. `PROJECT_CONTEXT.md`.

## 1. Ключевые принципы

1. **PostgreSQL — главный источник бизнес-данных.** Клиенты, заявки, брони, оплаты, чеки, статусы и справочники хранятся в PostgreSQL.
2. **Два административных интерфейса:** веб-панель и административный раздел Telegram-бота.
3. **Одна доменная логика.** Бот и веб-панель не содержат собственных расчётов, проверок доступности или правил статусов.
4. **Двусторонняя синхронизация Google Calendar.** PostgreSQL остаётся мастером бизнес-данных; входящие изменения Google проходят доменную валидацию.
5. **Транзакционность и идемпотентность.** Подтверждение брони, оплата и синхронизация защищены от повторных действий.
6. **Разделение процессов:** заявка, бронь и платёж имеют собственные жизненные циклы и не подменяют друг друга.
7. **Запрет на выдуманные правила.** Открытые вопросы не реализуются как предположения.

---

## 2. Высокоуровневая схема

```
                    ┌─────────────────────────┐
Telegram ──────────►│  aiogram 3 (bot)        │
                    │  handlers / FSM         │
                    └───────────┬─────────────┘
                                │
                    ┌───────────▼─────────────┐
Браузер ───────────►│  FastAPI (веб-панель)   │
                    │  Jinja2 + HTMX          │
                    └───────────┬─────────────┘
                                │
                    ┌───────────▼─────────────┐
                    │  Доменный слой          │
                    │  pricing / availability │
                    │  booking / request      │
                    │  payment / calendar     │
                    │  statuses / policies    │
                    └───────┬─────────┬───────┘
                            │         │
                  ┌─────────▼───┐ ┌───▼──────────────────┐
                  │ PostgreSQL  │ │ Google Calendar API  │
                  │  (master)   │ │ (двусторонняя sync)  │
                  └─────────────┘ └──────────────────────┘
                            ▲
                  ┌─────────┴─────────────┐
                  │ Worker / APScheduler  │
                  │ reminders, outbox,    │
                  │ inbound, reconcile    │
                  └───────────────────────┘
```

---

## 3. Технологический стек

| Слой | Решение | Статус |
|---|---|---|
| Язык | Python 3.12 | ТЗ: Python |
| Telegram | aiogram 3.x | ТЗ: Aiogram |
| БД | PostgreSQL 16 + `btree_gist` | ТЗ: PostgreSQL |
| ORM | SQLAlchemy 2 async + asyncpg | **Предложение** |
| Миграции | Alembic | **Предложение** |
| Веб | FastAPI + Uvicorn | **Предложение** |
| Шаблоны | Jinja2 + HTMX + Bootstrap 5 | **Предложение** |
| Валидация | Pydantic v2 + pydantic-settings | **Предложение** |
| Планировщик | APScheduler | **Предложение** |
| FSM | PostgreSQL | **Утверждено (P-006, D-075)** |
| Google | google-api-python-client, google-auth, google-auth-oauthlib | ТЗ: Google Calendar API |
| Шифрование | cryptography | **Предложение** |
| Excel/CSV | openpyxl + stdlib csv | **Предложение** |
| Логи | structlog | **Предложение** |
| Тесты | pytest, pytest-asyncio, httpx, coverage.py; отдельная тестовая PostgreSQL | **Утверждено (P-013, D-082)** |
| Деплой | Docker Compose; Caddy не обязателен | **Docker Compose утверждён D-085**; Caddy — только предложение |

**Предложение:** один Docker-образ, три entrypoint: `main_bot`, `main_admin`, `main_worker`.

---

## 3.4. Утверждённый технологический стек (P-001, D-071)

Следующий стек утверждён владельцем без изменений:

| Слой | Технология | Назначение |
|---|---|---|
| Язык | Python 3.12 | Основной язык проекта |
| Telegram | aiogram 3 | Telegram-бот и обработка обновлений |
| HTTP/backend | FastAPI | Веб-панель и API |
| Веб-интерфейс | Jinja2 + HTMX | Серверный HTML-интерфейс и интерактивные фрагменты |
| ORM | SQLAlchemy 2 Async | Асинхронная работа с БД |
| Драйвер PostgreSQL | asyncpg | Асинхронное подключение к PostgreSQL |
| Миграции | Alembic | Версионирование схемы БД |
| Планировщик | APScheduler | Плановые фоновые задачи |

Утверждение P-001 не означает автоматического утверждения остальных технических предложений. P-002 отдельно утверждено решением D-072; FSM-хранилище утверждено решением D-075 (P-006); схема эксплуатации утверждена D-081; система тестирования — D-082. P-014 утверждено решением D-083; управление изображениями каталога описано в разделе 6.2.


## 3.5. Хранение состояний FSM (P-006, D-075)

**Утверждено:** состояния FSM Telegram-бота хранятся в PostgreSQL. На первом этапе отдельный Redis не разворачивается.

Правила реализации:

- FSM использует отдельное хранилище/таблицу и не смешивается с основными бизнес-таблицами.
- Сохраняются идентификаторы пользователя и чата, ключ/название текущего состояния, временный контекст диалога (JSONB) и время обновления.
- Для состояния задаётся срок действия; просроченные записи удаляются плановой очисткой.
- При перезапуске приложения действующее состояние диалога может быть восстановлено из PostgreSQL.
- FSM не является источником истины для заявок, броней, платежей, чеков и других бизнес-сущностей. После завершения сценария подтверждённые данные записываются в соответствующие доменные таблицы.
- Потеря или истечение временного состояния не должна удалять или повреждать уже сохранённые бизнес-данные.
- Redis может быть рассмотрен позднее при подтверждённой нагрузочной или эксплуатационной необходимости; его добавление не должно менять доменную логику.

---

## 4. Структура проекта

```
enduro-service/
├── pyproject.toml
├── alembic.ini
├── .env.example
├── docker-compose.yml
├── Dockerfile
├── README.md
├── docs/
│   ├── architecture.md
│   ├── data-model.md
│   ├── booking.md
│   ├── google-sync.md
│   ├── admin-roles.md
│   ├── runbook.md
│   └── acceptance.md
├── migrations/
│   └── versions/
├── src/app/
│   ├── main_bot.py
│   ├── main_admin.py
│   ├── main_worker.py
│   ├── config.py
│   ├── logging.py
│   │
│   ├── db/
│   │   ├── base.py
│   │   ├── session.py
│   │   ├── models/
│   │   │   ├── location.py
│   │   │   ├── client.py
│   │   │   ├── request.py
│   │   │   ├── enduro.py
│   │   │   ├── service.py
│   │   │   ├── participant.py
│   │   │   ├── finance.py
│   │   │   ├── payment.py
│   │   │   ├── receipt.py
│   │   │   ├── booking.py
│   │   │   ├── calendar.py
│   │   │   ├── catalog.py
│   │   │   ├── source.py
│   │   │   ├── numbering.py
│   │   │   ├── history.py
│   │   │   ├── admin.py
│   │   │   ├── google.py
│   │   │   └── audit.py
│   │   ├── seed/
│   │   │   ├── __init__.py
│   │   │   ├── __main__.py
│   │   │   ├── errors.py
│   │   │   ├── locations.py
│   │   │   ├── sources.py
│   │   │   ├── catalog.py
│   │   │   ├── assets.py
│   │   │   ├── runner.py
│   │   │   └── cli.py
│   │   └── repositories/
│   │       ├── requests.py
│   │       ├── bookings.py
│   │       ├── calendar.py
│   │       ├── payments.py
│   │       ├── catalog.py
│   │       ├── clients.py
│   │       └── admins.py
│   │
│   ├── domain/
│   │   ├── pricing.py
│   │   ├── availability.py
│   │   ├── booking_service.py
│   │   ├── request_service.py
│   │   ├── payment_service.py
│   │   ├── calendar_service.py
│   │   ├── occupancy.py
│   │   ├── statuses.py
│   │   ├── policies.py
│   │   └── errors.py
│   │
│   ├── bot/
│   │   ├── dispatcher.py
│   │   ├── middlewares/
│   │   │   ├── db_session.py
│   │   │   ├── client.py
│   │   │   ├── admin_auth.py
│   │   │   ├── throttling.py
│   │   │   ├── idempotency.py
│   │   │   └── errors.py
│   │   ├── filters/
│   │   ├── keyboards/
│   │   ├── states/
│   │   ├── texts/
│   │   └── handlers/
│   │       ├── common.py
│   │       ├── enduro/
│   │       ├── service.py
│   │       ├── receipts.py
│   │       └── admin/
│   │           ├── notifications.py
│   │           ├── requests.py
│   │           ├── calendar.py
│   │           └── payments.py
│   │
│   ├── admin_web/
│   │   ├── app.py
│   │   ├── auth.py
│   │   ├── dependencies.py
│   │   ├── csrf.py
│   │   ├── routes/
│   │   │   ├── auth.py
│   │   │   ├── requests.py
│   │   │   ├── calendar.py
│   │   │   ├── payments.py
│   │   │   ├── catalog.py
│   │   │   ├── admins.py
│   │   │   ├── sync.py
│   │   │   └── export.py
│   │   ├── templates/
│   │   └── static/
│   │
│   ├── integrations/
│   │   ├── google_calendar/
│   │   │   ├── client.py
│   │   │   ├── oauth.py
│   │   │   ├── mapper.py
│   │   │   ├── outbound.py
│   │   │   ├── inbound.py
│   │   │   ├── channels.py
│   │   │   └── conflicts.py
│   │   ├── telegram_files.py
│   │   └── storage.py
│   │
│   ├── workers/
│   │   ├── scheduler.py
│   │   ├── reminders.py
│   │   ├── google_outbox.py
│   │   ├── google_inbound.py
│   │   ├── google_reconcile.py
│   │   └── cleanup.py
│   │
│   ├── export/
│   │   ├── excel.py
│   │   └── csv.py
│   │
│   └── security/
│       ├── passwords.py
│       ├── sessions.py
│       └── permissions.py
│
└── tests/
    ├── unit/
    ├── integration/
    ├── e2e/
    ├── contract/
    └── fixtures/
```

---

## 5. Архитектура Telegram-бота

```
Telegram Update
      │
      ▼
aiogram Dispatcher
      │
      ├─ middleware: DB-сессия
      ├─ middleware: клиент (привязка по telegram_id при наличии)
      ├─ middleware: проверка роли администратора
      ├─ middleware: throttling
      ├─ middleware: идемпотентность update/callback
      └─ middleware: обработка ошибок
      │
      ▼
Router → Handler
      │
      ▼
Доменный сервис
      │
      ├─► Repository → PostgreSQL
      ├─► notification_log
      └─► google_outbox (в той же транзакции)
```

### 5.1. Клиентские ветки

- `/start` с меткой источника.
- Эндуро: формат → участники → опыт → трасса → дата/время → часы → размеры экипировки → модели и количество байков → имя/телефон → сводка → подтверждение → заявка.
- Мотосервис: описание проблемы → имя/телефон → сводка → подтверждение → обращение без времени.
- Загрузка чека: изображение или файл, проверка типа и размера, сохранение, привязка к заявке.

### 5.2. Административный раздел в боте (D-080)

Бот предназначен для оперативных действий, которые удобно выполнять из Telegram:

- уведомления о новых заявках;
- просмотр списка заявок и подробной карточки;
- подтверждение или отклонение заявки;
- просмотр прикреплённых чеков;
- проверка платежа и отдельное подтверждение платежа после проверки (статус `awaiting_verification` → `confirmed`);
- просмотр ближайших записей общего календаря;
- оперативные действия с записью (перенос/отмена) в пределах назначенных прав и с обязательной проверкой занятости.

Загрузка или просмотр чека сами по себе не подтверждают платёж. Все действия проходят через общий доменный слой, проверку permissions и аудит.

### 5.3. Полный административный функционал веб-панели

Веб-панель является основным интерфейсом полного управления системой и включает весь административный функционал, предусмотренный ТЗ и утверждёнными решениями, в том числе:

- полный список и карточки заявок, броней, сервисных визитов и клиентов;
- календарь и управление записями;
- платежи, чеки и историю их версий;
- справочники моделей, физических мотоциклов, тарифов, источников и других системных значений;
- управление учётными записями администраторов и правами в рамках утверждённой матрицы;
- системные настройки и интеграции;
- историю и аудит операций;
- отчёты и экспорт данных.

Административный раздел Telegram не дублирует полный набор экранов веб-панели. Оба интерфейса используют один доменный слой и единую БД.

### 5.3. Принципы

- В хендлерах нет SQL и расчётов.
- FSM-черновик не создаёт подтверждённую заявку.
- Повторное нажатие не создаёт дубль.
- Один экземпляр-поллер при long polling.

---

## 6. Архитектура веб-панели

```
Браузер → Caddy (HTTPS) → FastAPI
                            │
                            ├─ сессия + CSRF + rate limit
                            ├─ проверка роли
                            ├─ routes
                            └─ тот же доменный слой, что у бота
                                      │
                                      ├─ PostgreSQL
                                      └─ google_outbox
```

### 6.1. Разделы

- вход/выход, управление сессией;
- заявки: список, фильтры, карточка, редактирование, подтверждение/отклонение;
- календарь: день/неделя, занятость мотоциклов, ручные записи, перенос/отмена, сервисные визиты;
- оплаты: итог, предоплата, получено, остаток, способ, статус, чеки, история платежей;
- справочники: модели, цены, экземпляры, изображения;
- администраторы: роли и доступ;
- синхронизация: состояние Google, конфликты, повторная сверка;
- экспорт Excel/CSV.

### 6.2. Управление изображениями каталога (P-014, D-083)

Утверждено: изображения моделей управляются владельцем/уполномоченным пользователем через веб-панель в разделе справочника моделей.

- Для одной модели допускается несколько изображений.
- Для каждой модели выбирается одно главное изображение; остальные изображения можно упорядочивать.
- Доступны загрузка, замена и удаление изображений.
- Оригиналы хранятся в закрытом файловом хранилище; метаданные и связи с моделью — в PostgreSQL.
- Для быстрой загрузки веб-панели и Telegram формируются уменьшенные версии; оригинал сохраняется.
- При загрузке проверяются допустимый формат и размер файла; конкретные лимиты задаются при реализации в рамках безопасных технических ограничений.
- Для каталога обязательна единая предметная подача: мотоцикл целиком, изолированно на светлом нейтральном фоне, единый масштаб и сопоставимый ракурс/композиция, ровное студийное освещение.
- Нельзя подменять реальные мотоциклы интернет-фотографиями или сгенерированными изображениями, а также изменять конструкцию, окраску, графику и характерные особенности модели.
- Фотографии отдельных физических экземпляров в P-014 не входят; при необходимости эта функция согласуется отдельно.

Приложенный файл `assets/motorcycles_catalog_reference.webp` служит визуальным ориентиром для единой стилистики и не заменяет отдельные исходные фотографии моделей.

**Начальный набор фотографий каталога (D-084):** в `assets/` добавлены шесть отдельных исходных изображений — по одному на каждую модель. Точное соответствие `model_key` ↔ модель ↔ файл зафиксировано в `assets/catalog_images.json`. Все шесть изображений назначены начальными главными фотографиями (`is_primary=true`, `sort_order=0`); коллаж остаётся только визуальным ориентиром и не создаёт запись изображения модели.

При первичной загрузке/инициализации данные манифеста связываются с соответствующей записью `motorcycle_models` по `model_key` (либо по уникальному точному названию, если модельный ключ ещё не создан). Для каждого файла создаётся запись изображения модели в доменной таблице/связи изображений, а не только строка `image_path` в карточке. В записи хранятся как минимум: `id`, `model_id`, `storage_key`, `original_filename`, `mime_type`, `width`, `height`, `is_primary`, `sort_order`, `created_at`. Это уточняет реализацию P-014, не меняя утверждённые правила D-083.

Файлы из `assets/` — исходные seed-материалы проекта, а не окончательный runtime storage. При развёртывании оригиналы копируются в настроенное файловое хранилище; в PostgreSQL сохраняется ключ/путь хранилища и метаданные. Уменьшенные версии создаются отдельно и не заменяют оригиналы. SHA-256 в манифесте служит проверкой целостности исходных файлов.


### 6.3. Авторизация

**Утверждено (P-002, D-072):** вход в веб-панель по логину и паролю; пароли хранятся только в виде хешей Argon2; состояние авторизации поддерживается серверными сессиями; формы защищаются от CSRF; для учётной записи предусматривается действие завершения всех её активных сессий.

Конкретные параметры cookie, хранение серверных сессий, ограничение частоты попыток входа и безопасная процедура первичного создания учётной записи владельца должны быть определены при проектировании реализации и не расширяют утверждённый пользовательский сценарий.

---

## 7. Доменный слой

| Модуль | Ответственность |
|---|---|
| `pricing` | Четыре формулы, Sharmax, предоплата, строки расчёта |
| `availability` | Свободные экземпляры, интервалы, буферы |
| `occupancy` | Правила занятости для эндуро, сервиса и ручных записей |
| `booking_service` | Подтверждение, перенос, отмена, завершение |
| `request_service` | Создание и редактирование заявок |
| `payment_service` | Платежи, агрегированный статус, чеки |
| `calendar_service` | Общий календарь, сервисные визиты, ручные записи |
| `statuses` | Матрицы переходов и синхронизация процессов |
| `policies` | Лимиты, буферы, правила группы |

**Правило:** веб и бот вызывают только доменные сервисы. Прямая запись в БД из интерфейсов запрещена.

**Границы D-087 (предметная модель):** в D-087 реализуются только схема БД, ограничения, справочники/seed и базовые перечисления/матрица переходов. Модули `pricing`, `availability`, `booking_service` (бизнес-процессы), `request_service`, `payment_service`, `calendar_service` как полноценные сервисы не реализуются; автоподбор техники и проверка доступности отложены. Подробное описание схемы и правил — в `docs/data-model.md`. **Статус:** Фаза 0 — `ce9b814`, Фаза 1 — `c9a76af`, Фаза 2 (пять таблиц справочников/каталога, миграция `0002`, seed `python -m app.db.seed`) — `75a7ec6`; Фаза 3 (таблицы `clients`, `admin_users`, миграция `0003`) — `c3512a1`; Фаза 4 (десять таблиц заявок, черновиков, участников, финансов и истории, миграция `0004`, нумерация `YYYY-NNNNNN`) — `24a8b17`; Фаза 5 (таблицы `bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`, миграция `0005`) закоммичена `df2f1e5`. **Phase 6 (D-088) реализована и закоммичена `38b9720`:** 7 таблиц (`request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`), VIEW `request_payment_summary`, миграции `0006`–`0007`. **Phase 7 Stage 1–7 завершены, итоговая приёмка пройдена; изменения не закоммичены:** миграции `0008`–`0011` (удаление server default/sequence года, TRUNCATE-защита истории статусов, межтабличные инварианты, advisory-lock защита от write skew с повторной проверкой), исправление описательного реестра `integrity.py` (четыре категории: `IMMUTABLE_COLUMNS`, `CONDITIONALLY_MUTABLE_COLUMNS`, `INTERNAL_TRIGGER_COLUMNS`, `ROW_FROZEN_AFTER_STATUS`); prepayment deadlock (Stage 5 B-01) остаётся известным принятым ограничением. **Фактически сейчас:** **28 таблиц** в `Base.metadata.tables` и **1 VIEW** `request_payment_summary` вне `Base.metadata`, миграции `0001`–`0011`, head `0011`; Stage 7 — unit **342 passed**, integration **136 passed**, всего **478 passed** (включая все 50 тестов Phase 7), `alembic check` без расхождений.

---

## 8. Архитектура базы данных

Физически — одна PostgreSQL. **Фактически сейчас (D-087, Фазы 0–5, Phase 6 и Phase 7 Stage 1–7):** **28 таблиц** в `Base.metadata.tables` и **1 VIEW** `request_payment_summary` вне `Base.metadata`, миграции `0001`–`0011`, head `0011`; Phase 6 закоммичена `38b9720`, Phase 7 Stage 1–7 завершены, итоговая приёмка пройдена, изменения Phase 7 не закоммичены. Таблицы Google-синхронизации, сессии, аудит, уведомления и обработанные Telegram-апдейты в D-087 не входят и будут добавлены отдельными миграциями позднее. Полное описание полей, связей и ограничений — в `docs/data-model.md`.

### 8.1. Справочники

Каталог разделяется на сущности модели и физического экземпляра. На старте в справочнике 6 моделей и 9 физических экземпляров (актуальные данные и тарифы — `PROJECT_CONTEXT.md`). Количество экземпляров нельзя хранить только числом в карточке модели: каждый байк должен иметь собственную запись/идентификатор для индивидуального бронирования, блокировки, обслуживания и истории.

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `locations` | Настройки местоположения | id, code UQ, name, address_line, timezone (`Europe/Moscow`), is_default, created_at, updated_at. Часы работы не хранятся |
| `motorcycle_models` | 6 карточек моделей | id, model_key UQ, title UQ, power_hp, description, hourly_price, weekend_hourly_price nullable, is_active, sort_order. Полей изображений нет |
| `motorcycle_model_images` | Изображения карточек моделей (несколько на модель) | id, model_id, storage_key UQ, original_filename, mime_type, width, height, is_primary, sort_order, created_at |
| `motorcycle_units` | 9 физических экземпляров | id, model_id, unit_code UQ (внутренний код), internal_name, is_active, availability_status, notes |
| `sources` | Источники обращения (8 значений) | id, code UQ, title, deep_link_tag nullable UQ, sort_order, is_active |

Коды источников: `telegram`, `phone`, `whatsapp`, `max`, `avito`, `website`, `maps`, `other`. `MAX` — отдельное значение.

`locations.address_line` хранит адрес проекта «Московская область, Дмитровский муниципальный округ, территория объединения Новое Минеево, 142»; `timezone` — `Europe/Moscow`. Модель допускает несколько локаций; часы работы в D-087 не настраиваются.

Внутренние коды экземпляров: `KEWS-K16-01`, `KEWS-K16-02`, `KEWS-K16-03`, `KAYO-K1-250MX-01`, `HENGJIAN-MT250-2T-01`, `YAMAHA-WR250F-01`, `SHARMAX-190-01`, `SHARMAX-190-02`, `ARCTIC-LEOPARD-XE-PRO-S-01`.

Выходные для тарифа Sharmax — только суббота и воскресенье; государственные праздники РФ не считаются выходными; день определяется в `Europe/Moscow`. В D-087 хранится только поле `weekend_hourly_price`; формулы — следующий этап.

### 8.2. Клиенты и заявки

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `clients` | Карточка клиента | id, telegram_id nullable UQ, username, first_name NOT NULL, last_name, phone, phone_normalized nullable UQ, language_code, created_at, updated_at |
| `request_drafts` | Долговременный черновик до отправки | id, client_id, direction, payload JSONB, created_at, updated_at, expires_at NOT NULL, submitted_request_id nullable UQ FK, deactivated_at nullable |
| `requests` | Общая заявка | id, public_no UQ, direction (`enduro`/`service`), source_id, client_id, location_id, contact_name, contact_phone, status, `total_amount` nullable (`NULL` — не назначена, `0` — бесплатная), admin_comment, created_by_admin_id nullable, created_at, updated_at |
| `enduro_details` | Параметры проката | request_id PK, format, experience, track_type, start_at, paid_hours (1..7). `participants_count` отсутствует |
| `service_details` | Текст обращения | request_id PK, description |
| `request_participants` | Участники и экипировка | id, request_id, seq, bike_source (`company`/`own`), motorcycle_model_id nullable, boot_size, helmet_size, jersey_size, pants_size, glove_size; UQ(request_id, seq) |
| `request_motorcycles` | Агрегированные строки техники компании | id, request_id, model_id, quantity, hours, unit_price_snapshot, weekend_applied, line_total; UQ(request_id, model_id) |
| `request_price_lines` | Детализация расчёта | id, request_id, line_type, model_id, description, quantity, hours, unit_price, amount, sort_order |
| `request_finance` | Условия предоплаты заявки | request_id PK, prepayment_required, prepayment_amount, updated_at. После миграции `0006` `total_amount` перенесён в `requests.total_amount`, а связь `prepayment_amount <= requests.total_amount` обеспечивается межтабличным триггером. Хранимого `payment_status` нет |
| `request_finance_history` | История финансовых условий (append-only) | id, request_id, event_type, old/new значения `total_amount`, `prepayment_required`, `prepayment_amount`, changed_by_admin_id, changed_at, comment |

Правила: клиент может существовать без Telegram и телефона (достаточно имени); оба идентификатора уникальны при наличии. Черновик живёт 7 дней с последней активности и продлевается при активности; истечение черновика не удаляет заявку. Нумерация заявок — `YYYY-NNNNNN`, единый годовой счётчик для обоих направлений, год по `Europe/Moscow`, атомарная выдача через `request_number_sequences`.

### 8.3. Бронирования, календарь и резервации

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `bookings` | Бронь проката | id, request_id UQ, paid_start, paid_end, status (`tentative`/`confirmed`/`cancelled`/`completed`), confirmed_by, confirmed_at; CHECK `paid_end > paid_start` |
| `calendar_entries` | Единый календарь | id, entry_type, request_id nullable, booking_id nullable UQ, location_id NOT NULL, start_at nullable, end_at nullable, status (`tentative`/`confirmed`/`cancelled`/`completed`), created_at, updated_at |
| `motorcycle_reservations` | Занятость экземпляра | id, unit_id, period `TSTZRANGE` `[)`, source_type, booking_id nullable, calendar_entry_id nullable, released_at nullable, created_at |

`calendar_entries.entry_type`:

- `enduro_booking`;
- `service_visit`;
- `manual_note`;
- `manual_unit_block`.

Google-поля (`google_calendar_id`, `google_event_id`, `google_etag`, `sync_state` и др.) в D-087 не создаются; они добавляются отдельной миграцией на этапе интеграции Google Calendar.

### 8.4. Платежи, возвраты, чеки и сводный статус оплаты

> **Статус Phase 6:** все таблицы и VIEW этого раздела реализованы миграциями `0006`–`0007` (Этапы 1 и 2 Phase 6; Phase 6 закоммичена `38b9720`), head `0011`. Миграция `0006` — финансовая основа: перенос `total_amount`, `request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, ограничения/триггеры/индексы. Миграция `0007` — чеки, версии, `receipt_group_history`, VIEW. Миграции `0001`–`0005` не изменялись; миграции `0008`–`0011` не меняют состав и бизнес-правила этого раздела.

| Таблица / VIEW | Назначение | Ключевые поля |
|---|---|---|
| `payments` | Реестр платежей, 1:N к заявке; несколько платежей и несколько `awaiting_verification` одновременно | id, request_id, kind, amount `NUMERIC(12,2) > 0`, method, status (`awaiting_verification`/`confirmed`/`voided`), comment, created_by_type (`client`/`admin`), created_by_client_id nullable, created_by_admin_id nullable, created_at, updated_at, confirmed_by_admin_id nullable, confirmed_at nullable, voided_by_admin_id nullable, voided_at nullable, void_reason nullable |
| `payment_history` | История изменений платежа (append-only) | id, payment_id, event_type, old_status/new_status, old_amount/new_amount, actor_type, actor_client_id/actor_admin_id, reason, created_at |
| `payment_refunds` | Возвраты по подтверждённым платежам | id, payment_id, amount `> 0`, status (`pending`/`completed`/`cancelled`), reason, created_by_admin_id, created_at, updated_at, completed_by_admin_id/completed_at nullable, cancelled_by_admin_id/cancelled_at/cancel_reason nullable |
| `payment_refund_history` | История изменений возвратов (append-only) | id, refund_id, event_type, old_status/new_status, amount, changed_by_admin_id, reason, created_at |
| `receipts` | Версии чеков | id, request_id NOT NULL, payment_id nullable, receipt_group_id, version_no (нумерация в группе), is_current, replaced_at, storage_key UQ, original_filename, mime_type, size_bytes, upload_source `TEXT NOT NULL` (значения не утверждены, без enum/CHECK), uploaded_by_type (`client`/`admin`), uploaded_by_client_id/uploaded_by_admin_id, uploaded_at |
| `receipt_group_history` | История привязки групп чеков к платежам (append-only) | id, receipt_group_id, request_id, old_payment_id nullable, new_payment_id NOT NULL, changed_at |
| `request_payment_summary` (VIEW) | Вычисляемый сводный статус оплаты по всем заявкам | request_id, total_amount, confirmed_amount, awaiting_amount, voided_amount, completed_refund_amount, pending_refund_amount, cancelled_refund_amount, net_paid_amount, remaining_amount, overpaid_amount, available_refund_amount, aggregate_status |

**Стоимость и предоплата:** `requests.total_amount` — `NULL` (не назначена) или `0` (бесплатная заявка); `prepayment_amount` — условие предоплаты, а не лимит фактических платежей; при `total_amount IS NULL` недопустимо `prepayment_amount > 0`; дополнительная CHECK-связь `prepayment_required`/`prepayment_amount` не вводится. Менять `total_amount` и `prepayment_amount` может только admin/owner; изменения пишутся в `request_finance_history`.

**Статусы платежа (P-010, D-079, D-088):** новый платёж создаётся только в `awaiting_verification`; создавать платежи могут клиент и admin/owner. Только `confirmed` входит в фактическую оплату; `awaiting_verification` и `voided` — нет. Только admin/owner подтверждает платёж (в том числе созданный им самим), аннулирует его и меняет сумму ожидающего платежа; подтверждение без чека допустимо. `voided` возможен только из `awaiting_verification`, требует причины, сохраняется и исключается из итогов; новые чеки к `voided` не добавляются. Загрузка или замена чека не подтверждает платёж. Платежи и история не удаляются.

**Возвраты (D-088):** статусы `pending`, `completed`, `cancelled`; новый возврат создаётся только в `pending`; создавать, завершать и отменять возвраты может только admin/owner; отмена требует причины; `completed`/`cancelled` финальны; отмена освобождает сумму. Допускаются частичные и последовательные возвраты, в том числе при наличии другого `pending`. Сумма `pending + completed` возвратов по платежу не превышает подтверждённый платёж; защита от превышения обеспечивается на уровне PostgreSQL.

**Сводный статус оплаты (D-088):** VIEW включает все заявки и раздельно агрегирует платежи и возвраты без размножения сумм; `net_paid_amount = confirmed_amount - completed_refund_amount`; `available_refund_amount = confirmed_amount - completed_refund_amount - pending_refund_amount`; при `total_amount IS NOT NULL`: `remaining_amount = GREATEST(total_amount - net_paid_amount, 0)`, `overpaid_amount = GREATEST(net_paid_amount - total_amount, 0)`; при `total_amount IS NULL` эти три поля `NULL`. `pending` не уменьшает `net_paid_amount`, но уменьшает `available_refund_amount`; `cancelled` не влияет; `awaiting_verification` и `voided` платежи не влияют на `net_paid_amount`/`available_refund_amount`; `prepayment_amount` в расчётах не участвует. `aggregate_status`: `NULL` при `total_amount IS NULL`; `paid` при `total_amount = 0` и `net_paid_amount = 0` (включая полный возврат ошибочного платежа); `overpaid` при `total_amount = 0` и `net_paid_amount > 0`; `unpaid` при `total_amount > 0` и `net_paid_amount = 0`; `partially_paid` при `0 < net_paid_amount < total_amount`; `paid` при равенстве; `overpaid` при превышении. Статус `refunded` не вводится.

**Чеки (D-064, D-088):** загружать чеки могут клиенты и admin/owner; `upload_source` — технический источник загрузки, не связанный с `sources`/`SourceCode` (каналы обращения); допустимые значения `upload_source` не утверждены. Клиент видит все чеки своей заявки, admin/owner — все. Несколько независимых групп чеков могут относиться к одному платежу; у группы своя нумерация `version_no`, одна текущая версия (`uq_receipts_current_per_group`); новая версия атомарно заменяет текущую, старые версии сохраняются и не удаляются. `uq_receipts_current_per_payment` не создаётся. Чек можно загрузить до платежа (`payment_id = NULL`); поздняя привязка группы к платежу той же заявки атомарно обновляет `payment_id` всех версий и пишет `receipt_group_history`; согласован только сценарий `NULL → payment_id`. `storage_key` — логический ключ хранилища. Статусы недействительности чеков не вводятся.

### 8.5. Администраторы и история статусов

| Таблица | Назначение | Ключевые поля |
|---|---|---|
| `admin_users` | Учётные записи администраторов | id, telegram_id nullable UQ, login NOT NULL UQ, password_hash NOT NULL, role (`owner`/`admin`), is_active, created_at, updated_at |
| `request_status_history` | История статусов заявки (append-only) | id, request_id FK, from_status nullable, to_status, changed_at, changed_by_admin_id nullable, comment |
| `booking_status_history` | История статусов брони (append-only) | id, booking_id FK, from_status nullable, to_status, changed_at, changed_by_admin_id nullable, comment |

Начальная учётная запись владельца в D-087 не создаётся; авторизация, сессии, Argon2 и CSRF — вне D-087. Полиморфная таблица `status_history` не используется. `payment_history`, `payment_refund_history`, `request_finance_history` и `receipt_group_history` описаны в §8.4 и `docs/data-model.md`. Таблицы `admin_sessions`, `admin_audit_log`, `notification_log`, `processed_updates` в D-087 не входят.

### 8.6. Google-синхронизация

Таблицы Google-синхронизации (`google_calendars`, `google_outbox`, `google_sync_log`, `google_conflicts`) в D-087 не создаются. Требования D-057, D-058, D-066–D-067, D-078 сохраняются и реализуются на этапе интеграции Google Calendar. Google-поля в существующих таблицах также добавляются отдельной миграцией.

### 8.7. Ключевые ограничения

- `requests.public_no`: UNIQUE, формат `^\d{4}-\d{6}$`, запрет UPDATE триггером.
- Единая нумерация для «Прокат» и «Сервис»; год по `Europe/Moscow`; сброс с `000001` ежегодно; переполнение — ошибка.
- Статусы заявки: только `new`, `pending_confirmation`, `confirmed`, `rejected`, `cancelled`; матрица переходов Q-R2 (`new → confirmed` запрещён; `rejected`/`cancelled` терминальны).
- Статусы брони и календарной записи: только `tentative`, `confirmed`, `cancelled`, `completed`.
- Статусы платежа: только `awaiting_verification`, `confirmed`, `voided`; новый платёж только `awaiting_verification`; `voided` только из `awaiting_verification` с обязательной причиной и только admin/owner; удаление платежей запрещено.
- Статусы возврата: только `pending`, `completed`, `cancelled`; новый возврат только `pending`; `completed`/`cancelled` финальны, отмена с обязательной причиной; сумма `pending + completed` не превышает подтверждённый платёж (защита на уровне PostgreSQL); удаление возвратов запрещено.
- Сводный статус оплаты: только вычисляемый VIEW по всем заявкам, значения `unpaid`, `partially_paid`, `paid`, `overpaid` или `NULL` (при `total_amount IS NULL`); при `total_amount = 0` и `net_paid_amount = 0` (включая полный возврат) — `paid`; `refunded` не вводится.
- `clients.telegram_id`, `clients.phone_normalized`, `admin_users.telegram_id` — UNIQUE nullable; CHECK «хотя бы один идентификатор» отсутствует.
- `admin_users.login` UNIQUE NOT NULL; `password_hash` NOT NULL.
- `sources.code`, `sources.deep_link_tag` (nullable), `locations.code` — UNIQUE; один `locations.is_default`.
- `motorcycle_models.model_key`, `title` — UNIQUE; `motorcycle_units.unit_code` — UNIQUE; `motorcycle_model_images.storage_key` — UNIQUE, один primary на модель.
- `paid_hours` от 1 до 7 (CHECK); максимум 10 участников и минимум 1 при отправке обеспечиваются триггером по `request_participants` с блокировкой родительской заявки `FOR UPDATE`; колонки `participants_count` нет.
- `request_participants`: UQ(request_id, seq); `bike_source IN ('company','own')`; модель обязательна при `company`.
- `request_motorcycles`: UQ(request_id, model_id).
- `requests.total_amount`: `NUMERIC(12,2) NULL`, CHECK `total_amount IS NULL OR total_amount >= 0`; перенесён из `request_finance.total_amount` миграцией `0006`; downgrade `0006` при наличии `NULL` отказывается от выполнения, не преобразовывая `NULL` в `0`.
- Один `request_finance` на заявку; `prepayment_amount >= 0`; `prepayment_amount <= requests.total_amount` проверяется межтабличным триггером (при `total_amount IS NULL` недопустимо `prepayment_amount > 0`); CHECK-связь `prepayment_required`/`prepayment_amount` не вводится.
- `calendar_entries`: обе временные границы заданы или обе NULL; `entry_type` из четырёх значений.
- `motorcycle_reservations`: `source_type` — `enduro_booking` или `manual_block`; заполнен ровно один источник (`booking_id` или `calendar_entry_id`); `period` — полуоткрытый `TSTZRANGE` `[)`.
- Один экземпляр не может иметь две активные пересекающиеся резервации (включая `tentative`):

```
EXCLUDE USING gist (unit_id WITH =, period WITH &&)
WHERE (released_at IS NULL)
```

- `released_at` выставляется при отмене/досрочном освобождении; при переводе в `completed` резервация не освобождается досрочно и сохраняется до планового окончания периода; исторические записи не удаляются.
- Append-only (UPDATE/DELETE запрещены триггером): `request_status_history`, `booking_status_history`, `request_finance_history`, `payment_history`, `payment_refund_history`, `receipt_group_history`.
- `payments.amount > 0`; денежные значения `NUMERIC(12,2)`, `>= 0`; подтверждение/аннулирование и изменение суммы ожидающего платежа — только admin/owner с записью в `payment_history`.
- `payment_refunds.amount > 0`; `payment_refund_history` — append-only; возвраты и их история не удаляются.
- `receipts`: UQ(`receipt_group_id`, `version_no`); partial unique `uq_receipts_current_per_group` на одну текущую версию группы; `uq_receipts_current_per_payment` не создаётся; старые версии не перезаписываются и не удаляются; `upload_source TEXT NOT NULL` без enum/CHECK; `uploaded_by_type` (`client`/`admin`) согласован с `uploaded_by_client_id`/`uploaded_by_admin_id`; `storage_key` — логический ключ; `is_current`/`replaced_at` меняются только при атомарной замене версии, привязка группы меняет только `payment_id`.
- `receipt_group_history`: `old_payment_id IS DISTINCT FROM new_payment_id`; `new_payment_id` той же заявки; индекс `(receipt_group_id, changed_at)`; запись атомарна с обновлением `payment_id` всех версий группы; append-only и защита от удаления; известное ограничение без `receipt_groups` — ручная история изначально оплаченной группы неотличима от намеренной поздней привязки.
- Downgrade `0006` при `NULL` в `requests.total_amount` отказывается от выполнения; миграции `0001`–`0005` не изменялись; `0006`–`0007` созданы и закоммичены `38b9720`.
- `request_number_sequences.year`: server default и sequence отсутствуют (миграция `0008`), год передаёт приложение.
- Append-only история статусов защищена от `TRUNCATE` триггерами `0009` (`prevent_status_history_truncate()`, SQLSTATE `check_violation`) для `request_status_history` и `booking_status_history`.
- Межтабличные инварианты `calendar_entries` / `bookings` / `manual_block`-резервирований защищены триггерами миграции `0010` с preflight-проверкой существующих данных; миграция `0011` сериализует проверки advisory-lock'ами (`1337011` — booking, `1337012` — calendar entry) с фиксированным порядком захвата, повторной проверкой после блокировки и защитой от write skew в `READ COMMITTED`; downgrade `0011` восстанавливает тела функций `0010`.
- Известное принятое ограничение: возможный deadlock триггеров условий предоплаты (`enforce_request_finance_conditions` и `enforce_requests_total_amount_conditions`) на уровне БД не исправляется; PostgreSQL отменяет одну транзакцию `40P01`/`40001`, данные не повреждаются. Будущий service layer должен обеспечивать единый lock order и bounded retry всей транзакции (Stage 5, B-01).
- `request_drafts.expires_at > created_at`.
- Цены фиксируются снапшотом.
- Время — UTC (`TIMESTAMPTZ`); отображение — в таймзоне локации (`Europe/Moscow`).
- Денежные расчёты выполняются десятичной арифметикой (`Decimal`); двоичный `float` для денег запрещён.
- Промежуточные значения, строки расчёта, цены-снапшоты, платежи и остатки сохраняют точность до копеек.
- Итоговая сумма, предъявляемая клиенту к оплате, округляется до целого рубля по обычному математическому правилу (половина округляется вверх). Не округлять каждую строку или промежуточный результат отдельно (D-074, P-005).

---

## 9. Механизм бронирования и защита от двойного бронирования

**Границы D-087:** схема и ограничения броней/календаря/резерваций реализуются в D-087; автоматическая проверка доступности, автоподбор экземпляров, буферы, бизнес-процессы подтверждения/переноса/отмены и синхронизация Google — следующие этапы. Ниже описана целевая логика, которую схема обязана поддерживать.

### 9.1. Создание заявки

1. Клиент заполняет данные; промежуточный ввод может храниться в `request_drafts` (TTL 7 дней с последней активности; продление при активности).
2. После отправки создаётся заявка со статусом `new`; черновик связывается с заявкой и деактивируется.
3. Новая заявка сама по себе не создаёт подтверждённую запись календаря и не блокирует мотоциклы.
4. Запись календаря появляется при создании брони или предварительного резервирования; до подтверждения она может иметь статус `tentative`.

### 9.2. Проверка доступности

- Плановый буферный интервал: `[start_at − 1 час, start_at + paid_hours + 1 час)`.
- Для каждой модели: активные экземпляры минус пересекающиеся активные резервации (`released_at IS NULL`).
- Если свободных экземпляров меньше запрошенного количества — подтверждение невозможно.
- В интерфейсе показываются доступные варианты, но проверка повторяется при подтверждении.
- В D-087 структурная защита от пересечений обеспечивается EXCLUDE-ограничением; алгоритмы проверки доступности и автоподбора не реализуются.

### 9.3. Резервирование и подтверждение (целевая логика)

1. Назначение конкретных `motorcycle_units`.
2. Создание записей `motorcycle_reservations` на интервал с привязкой к брони или записи календаря.
3. Для `tentative`-записи с конкретными мотоциклами активная резервация создаётся сразу: мотоцикл временно недоступен для других бронирований.
4. При переводе в `confirmed` резервация сохраняется (создаётся, если её ещё нет).
5. Смена статусов заявки и брони в допустимых переходах; запись истории статусов.
6. Создание/обновление `calendar_entries`; запись в `google_outbox` (на этапе интеграции Google).
7. COMMIT.

Exclusion constraint — последняя линия защиты. При гонке второй администратор получает конфликт; частичных изменений нет.

### 9.4. Перенос

- Проверка нового интервала → обновление резерваций → обновление календаря → outbox.
- При конфликте старые резервации сохраняются.

### 9.5. Отмена

- Активная резервация освобождается: `released_at = now()`; историческая запись сохраняется.
- Бронь и запись календаря переводятся в `cancelled`; заявка — в `cancelled`, если это допустимый переход.
- Событие Google удаляется через outbox на этапе интеграции.

### 9.6. Завершение

- Бронь и запись календаря переводятся в `completed`; заявка остаётся `confirmed` (Q-R1).
- Активная резервация **не освобождается досрочно** и сохраняется до планового окончания зарезервированного периода; досрочное завершение брони не сокращает период (Q-R6).
- После планового окончания периода историческая запись не препятствует последующим непересекающимся бронированиям: EXCLUDE проверяет пересечение `period WITH &&`, а `released_at` остаётся маркером досрочного освобождения (отмены), а не истечения срока.
- Исторические записи резерваций не удаляются.

### 9.7. Идемпотентность

- уникальный ключ заявки;
- обработка `update_id`;
- защита от повторного подтверждения;
- повторная отправка не создаёт вторую заявку.

---

## 10. Правила занятости ресурсов

### 10.1. Ресурсы

1. Экземпляры мотоциклов — ограниченный ресурс, защищённый exclusion constraint.
2. Календарный слот — отображение записи.
3. Сервисная ёмкость — в ТЗ не описана, в v1.1 не моделируется.
4. Время владельца — отдельный ограниченный ресурс для утверждённых сервисных визитов (D-055).

### 10.2. Матрица

| Тип записи / состояние | Занимает календарь | Блокирует мотоциклы | Блокирует сервисную ёмкость | Блокирует время владельца |
|---|---|---|---|---|
| Заявка эндуро `new` / `pending_confirmation` без брони или предварительного резервирования | Нет | Нет | Нет | Нет |
| Бронь/запись эндуро `tentative` с назначенными экземплярами | Да | Да, создана активная резервация на назначенные экземпляры | Нет | Нет |
| Бронь эндуро `confirmed` | Да, с буфером ±1 час | Да, назначенные экземпляры (резервация сохраняется) | Нет | Нет |
| Бронь эндуро `cancelled` | История / отмена | Нет; резервация освобождена (`released_at`) | Нет | Нет |
| Бронь эндуро `completed` | История | Резервация не освобождается досрочно и сохраняется до планового окончания периода; после окончания периода непересекающиеся брони не блокирует | Нет | Нет |
| Обращение в сервис без времени | Нет | Нет | Нет | Нет |
| Сервисный визит утверждённый (`confirmed`) | Да | Нет | Нет | Да, интервал визита; пересечение с другим утверждённым сервисным визитом запрещено (D-076) |
| Сервисный визит до утверждения (`tentative`) | Да, если назначено время | Нет (мотоциклы не резервируются) | Нет | Нет |
| Сервисный визит `cancelled` | История / отмена | Нет | Нет | Нет |
| Обычная ручная запись `manual_note` (`confirmed` или `tentative`) без привязки к мотоциклу | Да | Нет; резервация не создаётся | Нет | Нет |
| Ручная предварительная блокировка `manual_unit_block` (`tentative`) | Да | Да, выбранные экземпляры (создана активная резервация) | Нет | Нет |
| Ручная блокировка `manual_unit_block` (`confirmed`) | Да | Да, выбранные экземпляры | Нет | Нет |

### 10.3. Следствия

- Утверждённые сервисные визиты блокируют время владельца и не могут пересекаться друг с другом (D-055, D-076). Проверка выполняется при утверждении визита и при его переносе; конфликтующий визит нельзя утвердить или перенести.
- До утверждения сервисный визит не резервирует время владельца и может иметь совпадающий интервал с другим визитом; при попытке утверждения выполняется проверка. Отмена утверждённого визита освобождает интервал.
- Блокировка времени владельца не резервирует мотоциклы компании и не вводит ограничение сервисной ёмкости.
- Сервисный визит может пересекаться с бронью эндуро: D-055 устанавливает блокировку именно времени владельца, а не общего календаря или парка мотоциклов.
- Обычная ручная запись администратора/владельца занимает интервал общего календаря и участвует в проверке пересечений по D-066/D-067, но сама по себе не блокирует мотоциклы (D-077).
- Если ручная запись должна зарезервировать мотоцикл, администратор явно включает блокировку и выбирает конкретные физические экземпляры; блокировка применяется только к выбранным экземплярам.
- Для явной ручной блокировки используется тот же механизм проверки конфликтов занятости экземпляров, что и для эндуро-брони.
- Обычная ручная запись создаётся как `confirmed`; предварительная — как `tentative` (Q-R4). Заметка `manual_note` без привязки к технике резервацию не создаёт и мотоциклы не блокирует.
- Предварительная блокировка конкретного мотоцикла (`tentative`) сразу создаёт активную резервацию: мотоцикл недоступен для других бронирований. При переводе записи в `confirmed` резервация сохраняется; при `cancelled` освобождается (`released_at`).
- При `completed` активная резервация не освобождается досрочно и сохраняется до планового окончания периода (Q-R6); исторические записи не удаляются.

---

## 11. Жизненные циклы

### 11.1. Заявка (прокат и сервис)

Единые статусы: `new`, `pending_confirmation`, `confirmed`, `rejected`, `cancelled`. Отдельного статуса `completed` у заявки нет; отдельной последовательности для сервиса нет.

Утверждённая матрица переходов (Q-R2):

| Из | Разрешено |
|---|---|
| `new` | `pending_confirmation`, `rejected`, `cancelled` |
| `pending_confirmation` | `confirmed`, `rejected`, `cancelled` |
| `confirmed` | `cancelled` |
| `rejected` | — терминальный |
| `cancelled` | — терминальный |

- Прямой переход `new → confirmed` запрещён; `rejected` и `cancelled` нельзя открыть повторно.
- По D-059 каждая заявка после отправки клиентом создаётся со статусом `new` и не является подтверждённой бронью.
- Подтверждение требует подтверждения брони (для проката).
- Отклонение и отмена освобождают активные резервации и переводят бронь в `cancelled`.
- Завершение брони не меняет статус заявки: она остаётся `confirmed` (Q-R1).
- Переходы статусов фиксируются в `request_status_history` (append-only).

### 11.2. Бронь и запись календаря

Статусы: `tentative`, `confirmed`, `cancelled`, `completed`.

- `tentative` с конкретными мотоциклами создаёт активную резервацию и временно блокирует технику; `tentative` без техники резервацию не создаёт.
- `confirmed` сохраняет резервацию (создаёт, если её нет).
- `cancelled` освобождает активную резервацию (`released_at = now()`).
- `completed` не освобождает резервацию досрочно: она сохраняется до планового окончания периода; историческая запись не удаляется и после окончания периода не конфликтует с непересекающимися бронированиями (Q-R6).
- Завершённые и отменённые записи сохраняются.
- Переходы статусов брони фиксируются в `booking_status_history` (append-only).

### 11.3. Платёж, возврат и оплата заявки

> **Статус Phase 6:** правила ниже реализованы миграциями `0006`–`0007` (Этапы 1–2 Phase 6; Phase 6 закоммичена `38b9720`); структурные ограничения и конкурентная защита обеспечены PostgreSQL, разграничение полномочий — на уровне домена/интерфейса. Технические ограничения Phase 7 Stage 1–5 (миграции `0008`–`0011`, TRUNCATE-защита, межтабличные инварианты и write skew, исправление реестра `integrity.py`) описаны в §8.7 и `docs/data-model.md`.

Отдельный платёж: новый создаётся в `awaiting_verification`; `awaiting_verification` → `confirmed` / `voided`. Только `confirmed` учитывается в фактической оплате; `awaiting_verification` и `voided` не входят в итоги; `voided` возможен только из `awaiting_verification`, требует причины и не удаляется. Подтверждает/аннулирует платёж и меняет сумму ожидающего платежа только admin/owner; подтверждение без чека допустимо; admin/owner может подтвердить собственный платёж. Новые чеки к `voided` не добавляются.

Возврат: `payment_refunds` со статусами `pending` → `completed` / `cancelled`; новый возврат только `pending`; создаёт, завершает и отменяет только admin/owner; отмена требует причины; `completed`/`cancelled` финальны; отменённый возврат освобождает сумму; допускаются частичные и последовательные возвраты, в том числе при наличии другого `pending`. Сумма `pending + completed` не превышает подтверждённый платёж; защита — на уровне PostgreSQL.

Сводный статус оплаты заявки (вычисляемый VIEW по всем заявкам): `unpaid`, `partially_paid`, `paid`, `overpaid` или `NULL` при `total_amount IS NULL`; `net_paid_amount = confirmed_amount - completed_refund_amount`; `pending` не уменьшает `net_paid_amount`, но уменьшает `available_refund_amount`; `cancelled` не влияет. При `total_amount = 0` и `net_paid_amount = 0` (включая полный возврат ошибочного платежа) — `paid`; правило «полный возврат → `unpaid`» применяется при `total_amount > 0`. Статус `refunded` не вводится.

- Переплата фиксируется отдельно; администратор вручную оформляет возврат в `payment_refunds` или зачёт (D-060); автоматический возврат/перенос не выполняется.
- Повторно загруженные чеки не перезаписывают прежние: все версии сохраняются, новая становится текущей, предыдущие помечаются заменёнными (D-064); у независимых групп чеков своя нумерация версий и одна текущая версия, несколько групп могут относиться к одному платежу; привязка группы к платежу фиксируется в `receipt_group_history` без потери истории.

### 11.4. Уведомления при срочных изменениях (D-061)

- Если бронирование изменяется или отменяется менее чем за 24 часа до начала, клиент получает уведомление об изменении или отмене.
- Администратор дополнительно получает предупреждение о таком срочном изменении.
- Правило применяется независимо от того, кто инициировал изменение или отмену.

### 11.5. Синхронизация процессов

- Заявка подтверждена ⇒ бронь подтверждена.
- Заявка отклонена/отменена ⇒ бронь отменена, активные резервации освобождены.
- Бронь/запись календаря завершена ⇒ заявка остаётся `confirmed`; завершение фиксируется на брони и календарной записи (Q-R1).
- Завершение не освобождает резервацию досрочно (Q-R6).
- Перенос брони не меняет статус заявки.
- Оплата не обязательна для подтверждения, если бизнес не утвердит обратное.
- Завершение не требует статуса «Оплачено».
- Отмена не создаёт возврат: возвраты в ТЗ не предусмотрены.

---

### 11.6. График работы и длительность аренды (D-063)

- Рабочие дни: ежедневно, без выходных.
- Рабочее время: 11:00–18:00.
- Максимальная продолжительность аренды: 7 часов.
- Стандартная бронь аренды должна целиком находиться внутри интервала 11:00–18:00. Полный семичасовой слот — 11:00–18:00.

> **Граница D-087:** эти утверждённые D-063 часы работы не являются настройкой `locations` в D-087; поля часов работы в таблицу `locations` не добавляются.

## 12. Двусторонняя синхронизация Google Calendar

### 12.1. Один общий календарь

Для проекта используется **один общий Google Calendar** для эндуро-бронирований, сервисных визитов и ручных записей (D-057). Идентификатор календаря задаётся в конфигурации интеграции; отдельные календари по типам записей в текущем объёме не предусматриваются.

### 12.2. Исходящий поток

```
Изменение в БД (транзакция)
  → запись в google_outbox
  → worker
  → Calendar API: create / patch / delete
  → сохранение event_id, etag, last_synced_at
```

- Outbox пишется в той же транзакции.
- Ретраи с backoff; после лимита — «требует внимания».
- Для каждой записи хранится `google_event_id` и `etag`.

### 12.3. Входящий поток

**Утверждённое правило (P-009, D-078):** входящая синхронизация выполняется инкрементально по `syncToken` каждые 60–120 секунд. Один раз в сутки выполняется полная сверка календаря для выявления пропущенных, дублирующихся и осиротевших событий. Push-уведомления Google Calendar можно добавить как дополнительный механизм, но они не обязательны для первой версии и не заменяют периодическую синхронизацию и ежедневную полную сверку.

```
Google Calendar
  → polling по syncToken или push
  → inbound mapper
  → доменная валидация
  → обновление календаря/брони или конфликт
```

Правила:

- События бота помечаются `extendedProperties.private`.
- Новое событие без меток импортируется как ручная запись.
- Любой перенос события проверяет общую занятость по всем событиям календаря (эндуро-бронирования, сервисные визиты и ручные записи); при пересечении перенос отклоняется (D-066, D-067).
- Ручное удаление связанного события бронирования из Google Calendar отменяет соответствующую бронь в Lanza Top (D-058). Изменение обрабатывается через доменный слой и фиксируется в истории.
- Бизнес-поля из Google не перезаписываются.
- Защита от эха по `event_id` и `etag`.
- Полная сверка выполняется автоматически ежедневно, а также может быть запущена администратором вручную; она ищет пропущенные, дублирующиеся и «осиротевшие» события.
- Инкрементальная проверка запускается планировщиком каждые 60–120 секунд; точный интервал задаётся конфигурацией.
- Push-уведомления, если будут подключены, ускоряют получение изменений, но не отменяют периодическую инкрементальную синхронизацию и ежедневную полную сверку.

### 12.4. Удаление

| Ситуация | Поведение |
|---|---|
| Бронь отменена в PostgreSQL | Событие удаляется в Google |
| Событие брони удалено вручную в Google | Связанная бронь отменяется в Lanza Top; статус и причина фиксируются в истории (D-058) |
| Удалена ручная заметка из Google | Локальная запись удаляется |
| Событие сервисного визита удалено вручную в Google | Связанный сервисный визит получает статус «Отменён»; изменение фиксируется в истории |
| Удалена ручная блокировка | Связанная ручная запись снимается/отменяется согласно её типу; действие фиксируется в истории |

### 12.5. Перенос на занятое время (D-066, D-067)

- Перед переносом любого события система проверяет временной интервал по всем событиям общего Google Calendar: эндуро-бронированиям, сервисным визитам и ручным записям администратора/владельца.
- Если новый интервал пересекается хотя бы с одним существующим событием, перенос запрещается.
- Проверка выполняется в доменном слое до записи исходящего изменения в outbox; конфликт не должен приводить к двойному бронированию или пересечению записей.
- Это правило относится к временной занятости календаря; отдельные правила блокировки физических мотоциклов сохраняются без изменений.

### 12.6. Конфликты и повторная синхронизация

- Сравнение версии БД и `etag`.
- Одна сторона изменилась — применяется.
- Обе — PostgreSQL остаётся мастером, конфликт в `google_conflicts`, решение администратора.
- Ручная полная сверка из веб-панели.
- Повторная обработка `google_outbox`.
- При недействительном `syncToken` выполняется полная повторная синхронизация и сохраняется новый токен.
- Планировщик предотвращает параллельный запуск одинаковых циклов синхронизации. Временная недоступность Google API обрабатывается повторными попытками с backoff; ошибка не должна приводить к потере локальных бизнес-данных.

---

## 13. Роли и права (P-003, D-073)

**Утверждённая модель:** владелец обладает полным доступом к системе, включая управление администраторами, справочниками и настройками. Администратор выполняет операционную работу с заявками, календарём и оплатами, но не управляет учётными записями администраторов и справочниками.

| Действие | Владелец | Администратор |
|---|---|---|
| Просмотр, создание и изменение заявок | Да | Да |
| Подтверждение и отклонение заявок | Да | Да |
| Изменение статусов и операционных данных заявок | Да | Да |
| Просмотр и ведение календаря, перенос и отмена событий | Да | Да |
| Просмотр чеков и истории их версий | Да | Да |
| Ведение платежей и изменение статусов оплаты | Да | Да |
| Экспорт операционных данных | Да | Да |
| Просмотр справочников | Да | Да |
| Создание и изменение справочников моделей, цен и других системных значений | Да | Нет |
| Создание, изменение и блокировка учётных записей администраторов | Да | Нет |
| Управление системными настройками и интеграциями | Да | Нет |
| Просмотр аудита действий | Да | В пределах операционной работы; полный административный контроль — владелец |

Технический доступ первоначального разработчика не является третьей повседневной ролью и не наследует права владельца. Он выдаётся отдельно по согласованию с владельцем, ограничивается по объёму, журналируется и отзывается владельцем согласно D-068.

**Реализация:** единый модуль проверки permissions применяется в веб-панели и административных сценариях бота. Для действий, не перечисленных в матрице, по умолчанию действует запрет до явного назначения права. Веб-авторизация — по P-002 (D-072); идентификация в Telegram — по Telegram ID.

---

## 13. Передача проекта и техническое сопровождение (D-068–D-070)

### 13.1. Первоначальное размещение и переносимость

- Первоначальный вариант — локальный сервер на компьютере владельца/заказчика; платный VPS на старте не обязателен.
- При локальном размещении доступность бота и фоновых задач зависит от включённого компьютера и интернет-соединения.
- Конфигурация окружения отделена от кода. Секреты (Telegram token, Google credentials, пароли БД, ключи сессий) не хранятся в репозитории.
- Пути к файлам, настройки БД, адреса сервисов и параметры запуска задаются конфигурацией, чтобы перенос на другой компьютер/сервер не требовал изменения доменной логики.
- Перенос должен сохранять БД, миграции, файлы чеков/изображений, связи с календарём и историю аудита.
- Способ упаковки и запуска уточнён более поздним решением D-085: разрабатываемые серверные приложения и веб-интерфейсы запускаются через Docker Compose. D-069 продолжает определять первоначальное локальное размещение и переносимость.

### 13.2. Комплект передачи заказчику

Передача проекта должна включать:

- исходный код и историю/сведения о версии;
- шаблон конфигурации без секретов и перечень необходимых переменных окружения;
- актуальную схему БД и миграции;
- резервную копию БД и необходимые файлы/вложения на момент передачи;
- инструкции установки, запуска, остановки, обновления, резервного копирования и восстановления;
- описание интеграций и порядок управления учётными записями.

Telegram-бот, Google Calendar и ключевые учётные записи интеграций должны находиться под контролем заказчика. Разработчик не должен быть обязательным посредником для повседневной эксплуатации.

### 13.3. Отдельный доступ первоначального разработчика

- Для разработчика предусматривается отдельная техническая учётная запись/механизм доступа, не совпадающий с ролью владельца или администратора.
- Доступ используется только по согласованию с владельцем для диагностики, сопровождения, исправления ошибок и согласованных доработок.
- Владелец управляет выдачей, объёмом и отзывом доступа.
- Технические действия, изменения конфигурации и административные операции разработчика журналируются настолько, насколько позволяет выбранная инфраструктура.
- Нельзя использовать общий пароль владельца как постоянный способ доступа разработчика.
- Заказчик сохраняет возможность отозвать доступ и передать обслуживание другому специалисту.

## 14. Развёртывание, хранение файлов и резервное копирование (P-012, D-081)

### 14.1. Размещение и запуск

- Первая эксплуатация — на локальном компьютере владельца/заказчика; платный VPS не обязателен (D-069). Компьютер должен быть включён и подключён к интернету для непрерывной работы бота и фоновых задач.
- PostgreSQL работает как отдельный сервис Docker Compose; приложения бота, backend/API, веб-панели и фоновых задач запускаются как сервисы Docker Compose с политикой автоматического перезапуска. Docker Desktop/движок и Compose должны запускаться на локальном компьютере владельца для доступности системы.
- Настройки окружения и секреты отделены от исходного кода; `.env` и другие файлы с секретами не включаются в репозиторий и обычные архивы проекта. Для передачи и восстановления используется защищённый порядок выдачи секретов.
- В соответствии с более поздним решением D-085 обязательный способ упаковки и запуска разрабатываемых приложений — Docker/Docker Compose. PostgreSQL является отдельным сервисом Compose; приложения запускаются с политикой автоматического перезапуска. Caddy не утверждён и не является обязательной технологией.
- На первом этапе Docker Compose запускается локально на компьютере владельца. Постоянные данные PostgreSQL и файлового хранилища размещаются в persistent volumes или явно подключённых каталогах вне эфемерного слоя контейнеров. Это сохраняет требования D-081 к автозапуску/перезапуску и D-085 к переносимости.

### 14.2. Хранение чеков и файлов

- Файлы чеков хранятся в отдельном закрытом файловом хранилище на сервере, не в двоичных полях PostgreSQL. В БД сохраняются метаданные, связь с платежом, версия, дата загрузки, автор и относительный путь/идентификатор файла.
- Прямой публичный доступ к файлам запрещён; доступ к просмотру и загрузке предоставляется через авторизованные интерфейсы с проверкой прав.
- Сохраняются все версии чеков по D-064; замена не удаляет предыдущую версию.
- Проверяются допустимый формат и размер файлов; имена файлов генерируются системой, а не принимаются как доверенные пути от пользователя.
- Файловое хранилище чеков включается в резервное копирование и восстановление вместе с БД.

### 14.3. Политика резервного копирования

Утверждённая схема хранения резервных копий:

| Тип копии | Периодичность | Глубина хранения |
|---|---|---|
| Ежедневная | Каждый день | 7 последних копий |
| Еженедельная | Раз в неделю | 4 последние копии |
| Ежемесячная | Раз в месяц | 6 последних копий |

- Резервируются PostgreSQL и файловое хранилище (включая все версии чеков); отдельно сохраняются необходимые для восстановления конфигурационные шаблоны и инструкции без открытых секретов.
- Копии размещаются на основном компьютере, на отдельном внешнем накопителе и в облачном хранилище, принадлежащем заказчику. Наличие копии только на основном компьютере не считается достаточной защитой.
- Перед отправкой во внешнее/облачное хранилище резервные копии шифруются. Ключи шифрования хранятся отдельно от самих копий и доступны заказчику; потеря ключа не должна делать резервные копии невосстановимыми.
- Автоматическая задача контролирует выполнение копирования, ошибки и соблюдение глубины хранения; сбои фиксируются в журнале и требуют уведомления ответственного лица.

### 14.4. Восстановление и проверка

- Поддерживается документированная процедура восстановления на исходном или другом компьютере: установка компонентов, восстановление БД, файлов чеков, конфигурации, запуск приложений и проверка интеграций.
- Периодически выполняется тестовое восстановление в отдельной среде. Успешное создание архива само по себе не считается подтверждением его пригодности.
- После восстановления проверяются целостность БД, доступность файлов чеков и их связи с платежами, запуск фоновых задач и состояние синхронизации Google Calendar.
- Все резервные копии и облачные учётные записи принадлежат заказчику; разработчик не является единственным владельцем или держателем ключей.

---

## 15. Автоматизированное тестирование (P-013, D-082)

### 15.1. Инструменты и изоляция

- `pytest` — основной запуск и организация тестов.
- `pytest-asyncio` — асинхронные тесты доменных сервисов, репозиториев и обработчиков.
- `httpx` — тестирование FastAPI и HTTP-интерфейсов без запуска внешнего сервера.
- `coverage.py` — измерение и сохранение отчёта о покрытии; процент покрытия сам по себе не заменяет проверку качества сценариев.
- Интеграционные тесты выполняются на отдельной тестовой PostgreSQL. Допускается отдельный локальный экземпляр или изолированный экземпляр через Testcontainers; конкретный способ выбирается при реализации.
- Тестовые конфигурации, БД, файлы и учётные данные изолированы от рабочей среды.

### 15.2. Уровни и обязательные сценарии

| Уровень | Проверки |
|---|---|
| Unit | Формулы аренды, обучения и гида; предоплата; округление и Decimal; смешанные группы; Sharmax; статусы заявок/платежей; переплата; рабочее время и длительность |
| Integration | PostgreSQL, миграции, ограничения, транзакции, exclusion constraint, платежи и история, файлы чеков и версии, резервации и перенос/отмена |
| Contract | Google Calendar API через mock и/или отдельный тестовый календарь; обработка ошибок, повторов и syncToken |
| E2E бота | Создание заявки, просмотр администратором, подтверждение/отклонение, платежи, чеки, повторные нажатия, восстановление FSM после перезапуска |
| E2E веб | Авторизация, роли и permissions, заявки, календарь, оплаты, чеки, справочники и доступные действия |
| Race / concurrency | Два одновременных подтверждения, конфликт брони и ручной блокировки, параллельные операции с платежами и переносами |
| Acceptance | Согласованные сценарии ТЗ и утверждённые решения из `DECISIONS.md` |

### 15.3. Правила запуска и выпуска

- Новый важный бизнес-сценарий сопровождается тестами.
- Исправление обнаруженной ошибки сопровождается регрессионным тестом, воспроизводящим её причину.
- Полный обязательный набор тестов запускается перед выпуском обновления; провал обязательного теста блокирует выпуск.
- Результаты запуска и покрытие сохраняются в отчёте.
- Тесты не используют реальные клиентские данные, не отправляют реальные уведомления и не изменяют рабочий Google Calendar. Для интеграций применяются mock/stub или отдельные тестовые ресурсы.
- На первом этапе тесты запускаются локально одной командой/командой полного набора. Внешняя CI/CD-инфраструктура не обязательна.
- Восстановление резервных копий проверяется отдельно по разделу 14.4; это эксплуатационная проверка и не подменяется обычными unit-тестами.

---

## 16. Открытые архитектурные зависимости

Бизнес-правила и основные технические решения, ранее перечислявшиеся как открытые, утверждены решениями D-050–D-089. D-086 — реализованный технический каркас (закоммичен `6bfa8fc`); D-087 — утверждённая предметная модель, вопросы Q-R1–Q-R6, Q1, Q2 и Q5 закрыты; D-088 — утверждённые правила Phase 6 (стоимость, платежи, возвраты, чеки, `receipt_group_history`, VIEW); D-089 — утверждённое документально решение о публичном календаре доступности, реализация не начата. Реализованы Фазы 0–5 (Фазы 0–4 закоммичены, Фаза 5 — `df2f1e5`), Phase 6 (D-088, закоммичена `38b9720`) и Phase 7 Stage 1–7 (миграции `0008`–`0011`, итоговая приёмка пройдена, изменения не закоммичены): фактически **28 таблиц** в `Base.metadata.tables` и **1 VIEW** `request_payment_summary` вне `Base.metadata`, миграции `0001`–`0011`, head `0011`; 7 таблиц Phase 6 (`request_finance_history`, `payments`, `payment_history`, `payment_refunds`, `payment_refund_history`, `receipts`, `receipt_group_history`) и VIEW созданы. Stage 7 — итоговая runtime-проверка: unit **342 passed**, integration **136 passed** (всего **478 passed**, включая все 50 тестов Phase 7), `alembic check` без расхождений. D-089 утверждено документально и не реализовано; prepayment deadlock (Stage 5 B-01) остаётся принятым ограничением. Открытыми остаются только инфраструктурные/операционные вопросы; допустимые значения `upload_source` не утверждены и фиксируются без CHECK/ENUM/FK. Актуальный статус решений следует проверять по `DECISIONS.md`.

Остаются следующие инфраструктурные/операционные вопросы:

- изучить существующий сайт, домен и хостинг, чтобы определить, можно ли использовать их для будущего стабильного HTTPS URL Mini App; совместимость пока не подтверждена, доступ к панели хостинга отсутствует;
- выбрать временный HTTPS-туннель для локального тестирования Mini App внутри Telegram. Cloudflare Tunnel Quick Tunnel — предпочтительный кандидат, не обязательная зависимость;
- определить постоянную публичную инфраструктуру и расходы перед эксплуатацией 24/7. Конкретный VPS, новый домен, хостинг или провайдер не утверждены;
- получить токен Telegram и доступ к Google Calendar перед реализацией соответствующих интеграций. Эти доступы не блокируют локальный каркас и независимые тесты.

Эти вопросы не отменяют обязательность Docker Compose, локальный первоначальный запуск и переносимость, утверждённые D-085.


## 17. Telegram Mini App и Docker-first / Local-first развёртывание (D-085)

### 17.1. Клиентские и административные интерфейсы

- Telegram Mini App — основная клиентская площадка Lanza Top. Клиентские сценарии проектировать mobile-first для работы внутри Telegram.
- Telegram-бот обеспечивает запуск Mini App, уведомления и вспомогательные диалоги/оперативные действия.
- Существующий сайт сохраняется; не удалять и не заменять его Mini App. Интеграцию с общей системой определить после изучения текущего сайта и его хостинга.
- Полная административная веб-панель сохраняется согласно D-080; клиентский Mini App не заменяет её.

### 17.2. Local-first и перенос в облако

- На первом этапе backend API, PostgreSQL и файловое хранилище работают локально на оборудовании владельца.
- Приложения должны быть переносимы на облачный сервер без изменения доменной логики. Все внешние адреса, секреты, параметры подключения и пути к данным задаются конфигурацией/переменными окружения.
- Не использовать абсолютные пути Windows и не полагаться на состояние файловой системы контейнера для постоянных данных.
- Существующий домен/хостинг сайта можно рассмотреть для публикации Mini App или проксирования к локальному/облачному backend, но совместимость и условия тарифа должны быть проверены; не считать её уже подтверждённой.

### 17.3. Docker

- Серверные приложения и веб-интерфейсы проекта должны собираться в Docker-образы и запускаться через Docker Compose.
- Предусмотреть Dockerfile, compose-конфигурацию, `.env.example`, healthchecks, политику перезапуска, миграции БД и документированные команды сборки/запуска/обновления.
- PostgreSQL и постоянные пользовательские файлы должны находиться в persistent volumes или явно подключённых каталогах вне эфемерного слоя контейнера.
- Резервное копирование и восстановление БД и файлового хранилища должны работать независимо от пересоздания контейнеров. Секреты и реальные `.env` не коммитить.
- Не требуется контейнеризировать сам Telegram или внешние сервисы. Разделение на контейнеры уточнить при реализации; не дробить систему без эксплуатационной необходимости.

### 17.4. HTTPS и доступность Mini App

- Telegram Mini App должен быть доступен Telegram по HTTPS URL.
- Для локальной разработки разрешён временный HTTPS-туннель к локальному сервису; предпочтительный кандидат — Cloudflare Tunnel Quick Tunnel, но приложение не должно зависеть от него. Допустимы другие совместимые решения.
- Для постоянной эксплуатации нужен стабильный публичный HTTPS URL. Проверить возможность использовать существующий домен и текущий хостинг сайта.
- Локальный компьютер должен быть включён и подключён к сети, чтобы обслуживать Mini App через туннель. Для непрерывной доступности 24/7 в дальнейшем потребуется постоянно работающая инфраструктура (локальная или облачная).
- Не обещать бесплатность всех внешних тарифов: перед выбором проверить актуальные ограничения и условия. Платный VPS не является обязательным для разработки, но может потребоваться для надёжной постоянной эксплуатации.

---

## 18. Публичный календарь доступности техники и клиентский сценарий бронирования (D-089)

**Статус:** решение утверждено заказчиком и владельцем проекта и зафиксировано документально (D-089). Публичная публикация, система доступности, календарь в Mini App и административный календарь **не реализованы**; код, ORM-модели и миграции этим решением не изменяются.

### 18.1. Компоненты и взаимодействие

```
Публичная Telegram-группа Lanza Top, тема «Записаться»
  │
  ├─ постоянная публикация бота: календарь доступности + кнопка «Записаться»
  │     (свободные / частично занятые / полностью занятые даты,
  │      без персональных данных, телефонов, сумм и деталей броней)
  │     ▲
  │     │ обновление существующей публикации при изменениях доступности
  │     │
  │  ┌──┴─────────────────────────────────────────────┐
  │  │ Единая система доступности техники (будущая)  │
  │  │ учитывает: бронирования, резервации конкретных │
  │  │ мотоциклов, административные блокировки дат    │
  │  │ и временных интервалов                         │
  │  └──▲───────────────────────────────▲────────────┘
  │     │                               │
  │     │ серверная проверка            │ чтение/обновление
  │     │ доступности перед             │ доступности
  │     │ созданием бронирования        │
  │     │                               │
  │  ┌──┴──────────────────┐     ┌──────┴──────────────────────────┐
  │  │ Telegram Mini App   │     │ Административный календарь      │
  │  │ (кнопка «Записаться»)│    │ (будущий админ-интерфейс):      │
  │  │ выбор мотоцикла или │     │ просмотр бронирований, ручное   │
  │  │ категории, календарь│     │ закрытие дат и временных        │
  │  │ доступности, дата,  │     │ интервалов; изменения отражаются│
  │  │ доступные интервалы,│     │ в общей доступности и клиентских│
  │  │ начало/окончание,   │     │ представлениях                  │
  │  │ переход к оформлению│     │                                 │
  │  └─────────────────────┘     └─────────────────────────────────┘
```

### 18.2. Точка входа и публичная публикация

- Основная точка входа — публичная Telegram-группа Lanza Top, тема «Записаться».
- Клиент сразу видит в теме публикацию бота с календарём доступности техники и кнопкой «Записаться»; предварительное нажатие кнопки записи, создание заявки или запуск отдельного сценария бронирования для просмотра свободных дат не требуются.
- Публикация закреплена либо иным надёжным способом постоянно доступна в теме.
- Публикация показывает свободные, частично занятые и полностью занятые даты с учётом количества и занятости конкретных мотоциклов. Если часть техники на дату занята, но другая доступна, дата не отображается как полностью занятая.
- Публикация обновляется при новых бронированиях, отменах, изменениях бронирований и административных блокировках. Бот обновляет существующую публикацию, а не создаёт последовательность новых календарных постов.
- Публичные данные не включают персональные данные клиентов, телефоны, суммы и подробности бронирований.

### 18.3. Переход в Telegram Mini App

- Кнопка «Записаться» открывает Telegram Mini App с полноценным интерактивным календарём.
- В Mini App клиент может выбирать мотоцикл или категорию техники, просматривать календарь доступности, выбирать дату, видеть доступные временные интервалы, выбирать время начала и окончания аренды и переходить к оформлению бронирования.
- Просмотр календаря не создаёт заявку и не обязывает клиента оформлять бронирование; оформление начинается только по желанию клиента.

### 18.4. Единая система доступности и защита от гонок

- Публичная публикация, клиентский Mini App и будущий административный календарь используют единую систему данных о доступности.
- Система доступности учитывает существующие бронирования, резервации конкретных мотоциклов и административные блокировки дат и временных интервалов.
- Перед созданием бронирования выполняется обязательная повторная серверная проверка доступности.
- Защита от конкурентного бронирования обеспечивается серверной логикой и ограничениями PostgreSQL, а не только клиентским отображением календаря. Существующие таблицы Phase 5 (`bookings`, `calendar_entries`, `motorcycle_reservations`, `booking_status_history`) рассматриваются как основа будущей реализации; вывод о достаточности текущей схемы для всех будущих сценариев требует отдельного технического анализа на этапе реализации.
- Если выбранный интервал стал недоступен, клиент получает понятное сообщение и возможность выбрать другой.

### 18.5. Административный календарь

- В будущем административном интерфейсе предусматривается календарь занятости техники: администратор просматривает бронирования и вручную закрывает даты и временные интервалы.
- Административные изменения проходят через общую систему доступности и отражаются в публикации и Mini App.

### 18.6. Границы

- Публикация календаря, единая система доступности, интерактивный календарь Mini App и административный календарь в текущей реализации отсутствуют; D-089 фиксирует требования к будущим задачам.
- D-089 не вводит неурегулированные параметры (шаг временных интервалов, минимальную продолжительность аренды и т.п.) и не отменяет ранее утверждённые правила, включая D-007, D-063, D-066, D-067, D-077.
