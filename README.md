# Queue Bot

Telegram and Viber bots that let clients book appointments in an electronic queue system. A FastAPI server exposes a webhook endpoint so the queue system can push real-time status updates back to users.

## What it does

1. User starts the bot and shares their phone number.
2. Bot fetches available service groups, dates, and time slots from the external queue API.
3. User selects a service → date → time. Bot creates a record in the local database and books a slot in the queue system, returning a ticket number.
4. One booking per phone number per day is enforced.
5. When the queue system processes the appointment it calls our webhook, and the bot forwards a status update to the user.

## Requirements

| Requirement | Version |
|---|---|
| Python | 3.12+ |
| PostgreSQL | 16+ |
| Redis | 7+ |
| Docker (optional) | 24+ |

Python dependencies are listed in `requirements.txt`.

## Setup

### 1. Clone and create a virtual environment

```bash
git clone <repo-url>
cd cok-queue-bot
python3.12 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in every `YOUR_*` placeholder. Key variables:

| Variable | Description |
|---|---|
| `DATABASE_URL` | Async PostgreSQL URL (`postgresql+asyncpg://user:pass@host/db`) |
| `REDIS_URL` | Redis connection URL |
| `TELEGRAM_BOT_TOKEN` | Token from [@BotFather](https://t.me/BotFather) |
| `VIBER_BOT_TOKEN` | Auth token from [partners.viber.com](https://partners.viber.com) |
| `VIBER_WEBHOOK_URL` | Public HTTPS URL for Viber webhooks |
| `QUEUE_API_BASE_URL` | Base URL of the external queue management API |
| `QUEUE_API_HOST` | Host header override for queue API requests (leave blank if not needed) |
| `QUEUE_TERMINAL_KEY` | Terminal key issued by the queue system |
| `QUEUE_COK_NAME` | Service center name sent in booking payloads |
| `QUEUE_COK_ADDRESS` | Service center address sent in booking payloads |
| `API_SECRET_KEY` | Random secret for HMAC webhook signature verification |
| `QUEUE_SYSTEM_API_KEY` | API key expected in `X-API-Key` header from the queue system |

See `.env.example` for all variables with descriptions.

### 3. Start PostgreSQL and Redis (Docker)

```bash
docker compose up -d
```

> **Important:** Set a strong password in `docker-compose.yml` (replace `YOUR_PASSWORD`) before running in production, and update `DATABASE_URL` in `.env` to match.

### 4. Run database migrations

```bash
python -m alembic upgrade head
```

### 5. Generate an API key (optional)

```bash
python scripts/generate_api_key.py
```

Copy the output into `QUEUE_SYSTEM_API_KEY` in `.env`.

## How to run

Each component runs as a separate process:

```bash
# Telegram bot
python -m telegram_bot.main

# Viber bot (registers webhook on startup)
python -m viber_bot.main

# FastAPI server (webhooks + REST API for the queue system)
python -m api.main
```

### Production (systemd)

Create a systemd unit file for each service, e.g. `/etc/systemd/system/telegram-bot.service`:

```ini
[Unit]
Description=Queue Telegram Bot
After=network.target

[Service]
User=YOUR_USER
WorkingDirectory=/home/YOUR_USER/cok-queue-bot
EnvironmentFile=/home/YOUR_USER/cok-queue-bot/.env
ExecStart=/home/YOUR_USER/cok-queue-bot/.venv/bin/python -m telegram_bot.main
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now telegram-bot
```

### Nginx

The API server should sit behind Nginx. Minimal config snippet:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
}

location /viber/ {
    proxy_pass http://127.0.0.1:8001;
}
```

## API reference

Interactive docs are available at `https://YOUR_DOMAIN/docs` once the API server is running.

| Endpoint | Method | Description |
|---|---|---|
| `/api/v1/webhooks/booking-status` | POST | Receives appointment status updates from the queue system |
| `/api/v1/appointments/{booking_id}` | GET | Returns appointment details |

All endpoints require `X-API-Key` header.

## Project structure

```
cok-queue-bot/
├── core/               # Shared core (config, DB, models, services)
├── bot_core/           # Shared bot logic (states, handlers, keyboards, messages)
├── telegram_bot/       # Telegram-specific entry point and middleware
├── viber_bot/          # Viber-specific entry point
├── api/                # FastAPI application
├── alembic/            # Database migrations
└── scripts/            # Utility scripts
```

## Customising bot messages

All user-facing Ukrainian text is in `bot_core/messages/uk.py`. Edit that file to change the welcome message, button labels, and notifications to match your organisation.
