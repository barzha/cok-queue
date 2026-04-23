COK Queue Bot — Контекст проекту
Що це
Боти для запису в електронну чергу Центру обслуговування клієнтів АТ "Черкасиобленерго".
Розробник: Бардж'єв Андрій (a.bardzheiev@cherkasyoblenergo.com)
Технічний стек

Python 3.12
aiogram 3.6 — Telegram бот
viberbot — Viber бот
FastAPI — REST API для розробників системи черги
SQLAlchemy 2.x + asyncpg — async ORM
PostgreSQL 18 (локально) / PostgreSQL 16 (Docker на сервері)
Redis — FSM storage для ботів
Alembic — міграції БД
Nginx — reverse proxy
systemd — автозапуск сервісів

Структура проекту
cok-queue-bot/
├── core/                    # Спільне ядро
│   ├── config.py            # Налаштування (pydantic-settings)
│   ├── database.py          # SQLAlchemy async engine
│   ├── redis_client.py      # Redis підключення
│   ├── models/
│   │   ├── user.py          # Модель User
│   │   └── appointment.py   # Модель Appointment
│   ├── services/
│   │   ├── user_service.py          # CRUD користувачів
│   │   ├── appointment_service.py   # Логіка записів
│   │   └── queue_api_client.py      # Клієнт до API черги (заглушка)
│   └── utils/
│       └── phone.py         # Валідація телефону
├── bot_core/                # Спільна логіка ботів
│   ├── states.py            # FSM стани
│   ├── handlers/
│   │   ├── start.py         # /start, мій запис
│   │   └── appointment.py   # Весь флоу запису
│   ├── keyboards/
│   │   └── appointment.py   # Клавіатури
│   └── messages/
│       └── uk.py            # Тексти повідомлень
├── telegram_bot/            # Telegram специфічний код
│   ├── main.py              # Запуск бота
│   ├── bot.py               # Ініціалізація
│   ├── handlers/router.py   # Роутери
│   └── middlewares/
│       └── user_middleware.py  # Авто-реєстрація користувача
├── viber_bot/               # Viber бот (потрібно написати)
│   ├── main.py
│   ├── bot.py
│   ├── webhook.py
│   └── handlers/router.py
├── api/                     # FastAPI для розробників черги
│   ├── main.py
│   ├── dependencies.py
│   └── routers/
│       ├── webhooks.py      # POST /webhooks/booking-status
│       └── appointments.py  # GET /appointments/{id}
├── alembic/                 # Міграції
│   ├── env.py
│   └── versions/
│       └── 001_initial.py   # Таблиці users, appointments
├── scripts/
│   └── check_connections.py
├── .env                     # Локальні змінні (не в git)
├── docker-compose.yml       # PostgreSQL + Redis
└── requirements.txt
Бізнес логіка

Користувач пише боту → передає номер телефону
Вибирає групу послуг → дату → час
Бот створює запис в нашій БД і бронює в системі черги
Ліміт: 1 талон на добу на номер телефону
Після запису користувач отримує номер талону

База даних
Таблиця users

id, telegram_id, viber_id, phone, full_name, is_blocked
Один user може мати і Telegram і Viber акаунт (зв'язок через phone)

Таблиця appointments

id, user_id, phone, service_group_id, service_group_name
appointment_date, appointment_time, ticket_number, queue_booking_id
status: pending/confirmed/cancelled/missed/completed
platform: telegram/viber
UniqueConstraint("phone", "appointment_date") — один запис на добу

Важливі баги що вже виправлені

PostgreSQL enum передавався як UPPERCASE — виправлено через values_callable=lambda x: [e.value for e in x] в моделі
Час 09:00 парсився як 09 через split(":") — виправлено через callback.data[5:]
.env має бути UTF-8 без BOM
state.clear() видаляє всі дані — замінено на state.set_state(None)
"Мій запис" читає phone з БД по user_id, а не з FSM state

Сервер (продакшн)

ОС: Ubuntu Server 24.04 LTS
IP внутрішній: 10.69.1.26
IP зовнішній: 37.55.16.188
Домен: ebot.cherkasyoblenergo.com (працює, HTTPS)
SSL: Wildcard сертифікат Sectigo *.cherkasyoblenergo.com
Docker: PostgreSQL 16 + Redis (docker compose up -d)
Systemd сервіси:

telegram-bot.service — active (running)
cok-api.service — active (running) на порту 8000


Nginx: слухає 80/443, проксує на 8000 (API) і 8001 (Viber)
Код: /home/bardzheiev/cok-queue-bot

GitHub

Репозиторій: https://github.com/barzha/cok-queue-bot (приватний)
Деплой: git pull на сервері + restart systemd сервісів

Що залишилось зробити

Viber бот — написати код (viber_bot/)

Webhook URL: https://ebot.cherkasyoblenergo.com/viber/webhook
Порт: 8001
Nginx вже налаштований для /viber/ → 8001
Потрібен токен від partners.viber.com


systemd для Viber — створити cok-viber.service
queue_api_client.py — замінити заглушки на реальні виклики коли розробники черги нададуть API
Нотифікації — після отримання webhook від черги надсилати повідомлення користувачу в бот

API для розробників черги
Документація: https://ebot.cherkasyoblenergo.com/docs

POST /api/v1/webhooks/booking-status — отримати статус талону
GET /api/v1/appointments/{booking_id} — отримати дані запису
Авторизація: заголовок X-API-Key

Команди для роботи з сервером
bash# Підключитись
ssh bardzheiev@10.69.1.26

# Перезапустити боти
sudo systemctl restart telegram-bot
sudo systemctl restart cok-api

# Логи
sudo journalctl -u telegram-bot -f
sudo journalctl -u cok-api -f

# Оновити код з GitHub
cd ~/cok-queue-bot && git pull
sudo systemctl restart telegram-bot cok-api

# Docker
docker compose ps
docker compose logs

# Міграції
cd ~/cok-queue-bot && python3 -m alembic upgrade head
.env змінні (приклад)
DATABASE_URL=postgresql+asyncpg://cok_user:password@localhost:5432/cok_queue
REDIS_URL=redis://localhost:6379/0
TELEGRAM_BOT_TOKEN=...
VIBER_BOT_TOKEN=...
VIBER_BOT_NAME=ЦОК Черкасиобленерго
VIBER_WEBHOOK_URL=https://ebot.cherkasyoblenergo.com/viber/webhook
QUEUE_API_BASE_URL=https://placeholder/api
QUEUE_API_KEY=placeholder
API_SECRET_KEY=...
QUEUE_SYSTEM_API_KEY=...
ENVIRONMENT=production