# WhatsApp Auto Parts Broker - Backend

An AI-powered backend for matching customers with junkyards for auto parts via WhatsApp.

## Tech Stack

- **Language**: Python 3.11+
- **Package Manager**: uv
- **Framework**: FastAPI
- **Database**: PostgreSQL (Neon) via SQLAlchemy + Alembic
- **HTTP Client**: httpx
- **LLM**: Google Gemini (gemini-1.5-flash)
- **WhatsApp Transport**: 360Messenger HTTP API

## Features

- Receive WhatsApp messages from clients and junkyard reps (JYRs)
- Parse free-text requests into structured data using Gemini
- Broadcast part requests to available junkyards
- Aggregate and present offers to clients
- Manage negotiation cycles (offers → counter-offers → accept/reject)
- Store all state in Neon Postgres
- Send WhatsApp responses via 360Messenger

## Project Structure

```
.
├── pyproject.toml                  # Project config + dependencies
├── .env.example                    # Example environment variables
├── README.md                       # This file
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app entry point
│   ├── config.py                  # Settings via Pydantic
│   ├── db.py                      # SQLAlchemy setup
│   ├── models.py                  # ORM models
│   ├── schemas.py                 # Pydantic schemas
│   ├── repositories.py            # Data access layer (optional)
│   ├── llm_client.py              # Gemini integration
│   ├── whatsapp_client.py         # 360Messenger integration
│   ├── background.py              # Background tasks
│   ├── services/
│   │   ├── __init__.py
│   │   ├── requests_service.py    # Request lifecycle
│   │   ├── offers_service.py      # Offer management
│   │   └── negotiation_service.py # Negotiation logic
│   └── routers/
│       ├── __init__.py
│       ├── webhook.py              # WhatsApp webhook entry point
│       └── admin.py                # Admin endpoints (optional)
└── alembic/
    ├── alembic.ini
    ├── env.py
    ├── script.py.mako
    └── versions/
        └── (migration files)
```

## Installation & Setup

### 1. Install Dependencies

```bash
uv sync
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

Required variables:
- `DATABASE_URL` - Neon PostgreSQL connection string
- `GEMINI_API_KEY` - Google Generative Language API key
- `GEMINI_MODEL` - LLM model (default: `gemini-1.5-flash`)
- `WHATSAPP_360_API_KEY` - 360Messenger API key
- `WHATSAPP_360_BASE_URL` - 360Messenger base URL
- `WHATSAPP_360_SEND_MESSAGE_PATH` - Path template for sending messages

### 3. Initialize Database

Run Alembic migrations to create tables:

```bash
alembic upgrade head
```

### 4. Run the Server

```bash
uv run uvicorn app.main:app --reload
```

The server will start on `http://localhost:8000`.

### Health Check

```bash
curl http://localhost:8000/health
```

## API Endpoints

- `POST /webhook/whatsapp` - Webhook for 360Messenger to send incoming messages
- `GET /health` - Health check
- `GET/POST /admin/*` - Admin endpoints (optional)

## Database Migrations

### Create a new migration

```bash
alembic revision --autogenerate -m "description of changes"
```

### Apply migrations

```bash
alembic upgrade head
```

### Rollback migrations

```bash
alembic downgrade -1
```

## Development

### Format Code

```bash
uv run black app/
```

### Lint Code

```bash
uv run ruff check app/
```

### Run Tests

```bash
uv run pytest
```

## Workflow Overview

1. **Client sends request** → WhatsApp message → Webhook receives
2. **Parse with Gemini** → Extract car_make, car_model, year, part_description, etc.
3. **Create request in DB** → Status: `NEW` → `COLLECTING_OFFERS`
4. **Broadcast to JYRs** → Active junkyards receive query
5. **JYRs respond** → Parse with Gemini → Create offers in DB
6. **Aggregate offers** → Send numbered list to client → Status: `NEGOTIATING`
7. **Client selects/negotiates** → Gemini parses action → Update negotiation state
8. **JYR replies** → Adjust offers → Present to client
9. **Deal agreed** → Status: `COMPLETED` → Notify for payment

## Environment Variables (.env)

```
# Database
DATABASE_URL=postgresql+psycopg://user:password@host:port/dbname

# Gemini LLM
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-1.5-flash

# 360Messenger WhatsApp
WHATSAPP_360_API_KEY=your_360_api_key
WHATSAPP_360_BASE_URL=https://api.360messenger.com
WHATSAPP_360_SEND_MESSAGE_PATH=/sendMessage/{api_key}

# Security
WEBHOOK_SECRET=optional_webhook_secret_key

# Server
DEBUG=true
```

## Next Steps

- Implement full webhook validation and retry logic
- Add payment integration after negotiation closes
- Implement media upload (photos, PDFs)
- Add admin dashboard for analytics
- Set up monitoring and logging
- Deploy to production (e.g., Render, Railway, Vercel)

## File Structure Summary

```
app/
├── main.py                 # FastAPI app with startup/shutdown, routes
├── config.py              # Pydantic Settings for environment config
├── db.py                  # SQLAlchemy engine, SessionLocal, get_db()
├── models.py              # ORM models: Client, JunkyardRep, Request, Offer, Negotiation
├── schemas.py             # Pydantic schemas for API requests/responses + LLM types
├── repositories.py        # Optional data access layer (stub)
├── llm_client.py          # Gemini API client: parse_client_request, classify_jyr_message, parse_client_negotiation
├── whatsapp_client.py     # 360Messenger API client: send_text_message, send_message_with_media
├── background.py          # Background tasks: aggregate_offers_task, cleanup_stale_requests_task
├── logging_config.py      # Logging configuration (file + console handlers)
├── services/
│   ├── __init__.py
│   ├── requests_service.py      # Client & Request lifecycle management
│   ├── offers_service.py         # Offer management & JYR operations
│   └── negotiation_service.py    # Negotiation state transitions
└── routers/
    ├── __init__.py
    ├── webhook.py               # POST /webhook/whatsapp - main entry point
    └── admin.py                 # Admin endpoints for testing & stats

alembic/
├── alembic.ini             # Alembic config
├── env.py                  # Alembic environment
├── script.py.mako          # Migration template
└── versions/
    └── 001_initial.py      # Initial migration (create all tables)

pyproject.toml              # Project metadata + dependencies
.env.example                # Environment variables template
.gitignore                  # Git ignore rules
README.md                   # This file
API_DOCUMENTATION.md        # Complete API documentation
```

## Key Components

### 1. Request Lifecycle

```
NEW → COLLECTING_OFFERS → NEGOTIATING → COMPLETED/CANCELLED
```

### 2. Offer States

```
PENDING_CLIENT → ACCEPTED/REJECTED
             → CLIENT_SELECTED
             → LOST (if other offer accepted)
```

### 3. Negotiation States

```
ONGOING → AGREED → (Request transitions to COMPLETED)
       → CANCELLED (client/JYR cancels)
```

### 4. Message Processing Flow

```
Webhook Received
  ├─ Client Message
  │   ├─ New Request: Parse → Validate → Create Request → Broadcast to JYRs
  │   └─ Existing Request: Parse Action → Update Negotiation State → Send Responses
  └─ JYR Message
      ├─ Classify (YES_NO, DETAILS, NEGOTIATION)
      └─ Create Offer or Update Negotiation
```

### 5. Background Tasks (APScheduler)

```
Every 2 minutes:
  - aggregate_offers_task(): Find stale COLLECTING_OFFERS with pending offers → Send summary → Transition to NEGOTIATING

Every 5 minutes:
  - cleanup_stale_requests_task(): Find 30+ min old COLLECTING_OFFERS → Cancel → Notify client
```

## Troubleshooting

### Database Connection Failed

**Error**: `sqlalchemy.exc.OperationalError`

**Solution**: Verify `DATABASE_URL` in `.env`:
```
DATABASE_URL=postgresql+psycopg://user:password@host:port/database_name
```

### Gemini API Errors

**Error**: `401 Unauthorized` or `403 Forbidden`

**Solution**: Check `GEMINI_API_KEY` is valid and enabled in Google Cloud Console.

### 360Messenger Webhook Not Receiving

**Error**: Webhook endpoint not receiving messages

**Solution**:
1. Verify webhook URL is publicly accessible (check ngrok/tunnel if local)
2. Check 360Messenger webhook configuration (URL must be HTTPS in production)
3. Verify field names in webhook payload match actual 360Messenger API
4. Check logs in `logs/webhook.log` for error details

### Background Tasks Not Running

**Error**: Aggregation not happening after 5 minutes

**Solution**: APScheduler is commented out by default. Uncomment in `app/main.py`:
```python
# Uncomment these lines in startup_event():
scheduler = AsyncIOScheduler()
scheduler.add_job(aggregate_offers_task, "interval", minutes=2)
scheduler.add_job(cleanup_stale_requests_task, "interval", minutes=5)
scheduler.start()
app.state.scheduler = scheduler
```

## Production Deployment

### 1. Environment Setup

Copy `.env.example` → `.env` and fill in:
- Real Neon PostgreSQL connection string
- Real Gemini API key
- Real 360Messenger credentials
- Set `DEBUG=false`

### 2. Database Migrations

```bash
alembic upgrade head
```

### 3. Enable Background Tasks

Uncomment APScheduler code in `app/main.py`.

### 4. Deploy to Platform

Examples:
- **Render**: Push to GitHub, connect repo, auto-deploy
- **Railway**: `railway up`
- **Vercel/AWS Lambda**: Use serverless adapter (requires additional setup)

### 5. Set Webhook URL

In 360Messenger dashboard, set webhook URL to:
```
https://your-domain.com/webhook/whatsapp
```

### 6. Monitor Logs

Check logs in production:
- `logs/app.log` - Application logs
- `logs/webhook.log` - Webhook-specific logs

## License

Proprietary - All Rights Reserved
