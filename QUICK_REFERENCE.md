# Quick Reference Guide

## 🚀 Getting Started (5 Minutes)

```bash
# 1. Install dependencies
uv sync

# 2. Configure environment
cp .env.example .env
# Edit .env with your credentials

# 3. Initialize database
alembic upgrade head

# 4. Run server
uv run uvicorn app.main:app --reload

# 5. Test it
curl http://localhost:8000/health
```

## 📡 API Endpoints at a Glance

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/health` | Health check |
| POST | `/webhook/whatsapp` | Receive WhatsApp messages |
| GET | `/admin/stats` | Statistics |
| POST | `/admin/test-jyr` | Register test JYR |
| GET | `/admin/requests/{id}` | Get request details |

## 🔑 Environment Variables (Copy to .env)

```
DATABASE_URL=postgresql+psycopg://user:password@host:5432/dbname
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-1.5-flash
WHATSAPP_360_API_KEY=your_360_api_key
WHATSAPP_360_BASE_URL=https://api.360messenger.com
WHATSAPP_360_SEND_MESSAGE_PATH=/sendMessage/{api_key}
WEBHOOK_SECRET=optional_secret
DEBUG=true
```

## 📊 Data Flow

### Client Side
```
Message → Webhook → Parse (Gemini) → Create Request → Broadcast to JYRs
                                                              ↓
                                    [5+ min wait]
                                    [Offers collected]
                                              ↓
                                    Send summary to client
                                              ↓
                                    Client: "Option 1" / "Counter $400" / "Cancel"
                                              ↓
                                    Update negotiation state → Send responses
```

### JYR Side
```
Message → Webhook → Classify (Gemini) → Create Offer or Update Negotiation
                                             ↓
                                        Confirm to JYR
                                             ↓
                                        [Wait for client decision]
                                             ↓
                                        Handle counter-offer or accept
```

## 🗂️ Key Files

| File | Purpose |
|------|---------|
| `app/main.py` | FastAPI app entry point |
| `app/config.py` | Environment configuration |
| `app/models.py` | Database models |
| `app/routers/webhook.py` | Message handling logic |
| `app/services/` | Business logic (3 services) |
| `app/llm_client.py` | Gemini integration |
| `app/whatsapp_client.py` | 360Messenger integration |
| `app/background.py` | Background tasks |
| `alembic/versions/001_initial.py` | Database schema |

## 🛠️ Common Commands

```bash
# Database
alembic upgrade head           # Apply migrations
alembic revision --autogenerate -m "desc"  # Create migration
alembic downgrade -1           # Rollback one

# Server
uv run uvicorn app.main:app --reload
uv run uvicorn app.main:app    # No reload

# Testing
curl http://localhost:8000/health
curl http://localhost:8000/admin/stats

# Code quality
uv run black app/              # Format
uv run ruff check app/         # Lint
```

## ⚙️ To Enable Background Tasks

In `app/main.py`, uncomment this in `startup_event()`:

```python
from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler = AsyncIOScheduler()
scheduler.add_job(aggregate_offers_task, "interval", minutes=2)
scheduler.add_job(cleanup_stale_requests_task, "interval", minutes=5)
scheduler.start()
app.state.scheduler = scheduler
logger.info("Background tasks scheduled")
```

And uncomment in `shutdown_event()`:

```python
if hasattr(app.state, "scheduler"):
    app.state.scheduler.shutdown()
```

## 🧪 Manual Testing

```bash
# Register test JYR
curl -X POST http://localhost:8000/admin/test-jyr \
  -G --data-urlencode "wa_number=+1-555-0100" \
  --data-urlencode "name=Test Yard"

# Simulate client message
curl -X POST http://localhost:8000/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -d '{
    "sender_phone": "+1-555-0001",
    "message_text": "Toyota Camry 2010 transmission"
  }'

# Simulate JYR message
curl -X POST http://localhost:8000/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -d '{
    "sender_phone": "+1-555-0100",
    "message_text": "Yes we have it. $450 good condition 120k miles"
  }'

# Get stats
curl http://localhost:8000/admin/stats

# Get request details
curl http://localhost:8000/admin/requests/1
```

## ⚠️ Important TODOs

### High Priority

1. **Verify 360Messenger field names**
   - Edit `app/whatsapp_client.py` line ~80 (phonenumber, message, type)
   - Edit `app/routers/webhook.py` line ~420 (sender_phone, message_text)
   - Test with real 360Messenger API

2. **Enable APScheduler**
   - Uncomment scheduler code in `app/main.py` startup/shutdown
   - Test offer aggregation (wait 5 minutes)

### Medium Priority

3. **Add Payment Integration**
   - Create `app/services/payment_service.py`
   - Call payment provider after Negotiation.status = "AGREED"

4. **Webhook Signature Verification**
   - Use `WEBHOOK_SECRET` environment variable
   - Verify HMAC signature from 360Messenger

### Low Priority

5. **Add Rate Limiting**
6. **Add Admin Dashboard**
7. **Production Deployment**

## 📝 Status Summary

| Component | Status |
|-----------|--------|
| Database setup | ✅ Complete |
| API endpoints | ✅ Complete |
| Client message flow | ✅ Complete |
| JYR message flow | ✅ Complete |
| Negotiation logic | ✅ Complete |
| Gemini integration | ✅ Complete |
| 360Messenger integration | ✅ Complete (TODO: verify fields) |
| Background tasks | ✅ Complete (TODO: enable APScheduler) |
| Logging | ✅ Complete |
| Admin endpoints | ✅ Complete |
| Documentation | ✅ Complete |
| Payment integration | ⏳ TODO |
| Webhook signature verification | ⏳ TODO |
| Production deployment | ⏳ TODO |

## 📚 Documentation Files

- `README.md` - Installation & usage
- `API_DOCUMENTATION.md` - Complete API reference
- `DEVELOPMENT.md` - Architecture & patterns
- `PROJECT_COMPLETION.md` - Detailed summary
- `QUICK_REFERENCE.md` - This file

## 🚨 Troubleshooting

**Database connection error?**
```
Check DATABASE_URL in .env
Format: postgresql+psycopg://user:password@host:port/dbname
```

**Gemini API error?**
```
Check GEMINI_API_KEY is valid
Verify API is enabled in Google Cloud Console
```

**360Messenger webhook not working?**
```
Check field names in app/whatsapp_client.py (phonenumber vs to_number)
Check webhook URL is publicly accessible
Verify HTTPS (not HTTP) for production
```

**Background tasks not running?**
```
APScheduler is commented out by default
Uncomment scheduler setup in app/main.py startup_event()
```

## 🎯 Next Steps

1. Fill in `.env` with real credentials
2. Run `alembic upgrade head`
3. Start server: `uv run uvicorn app.main:app --reload`
4. Test with `curl` or Postman
5. Verify 360Messenger field names
6. Enable APScheduler
7. Deploy to production

## 💡 Pro Tips

- Check logs in `logs/webhook.log` for detailed webhook debugging
- Use `curl` to test webhook messages (see Manual Testing above)
- Database queries are logged (set DEBUG=true to see SQL)
- Gemini timeout is 30s (tuneable in llm_client.py)
- 360Messenger timeout is 30s (tuneable in whatsapp_client.py)

---

**Last Updated**: 2025-12-12
