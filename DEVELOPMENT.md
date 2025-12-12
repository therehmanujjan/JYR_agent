# Development Notes

## Architecture Overview

This is a **FastAPI-based microservice** for managing WhatsApp-based auto parts brokerage. The architecture follows these principles:

1. **Separation of Concerns**: Routers → Services → Models → DB
2. **Async/Await**: All I/O operations use async (httpx, FastAPI)
3. **Declarative Configuration**: Environment-based via Pydantic
4. **Event-Driven**: Webhook-based message processing + background tasks

## Data Model

### Core Entities

- **Client**: WhatsApp user requesting parts
- **JunkyardRep**: WhatsApp user providing parts
- **Request**: Part request with vehicle details and lifecycle status
- **Offer**: Price quote from a JYR for a specific request
- **Negotiation**: Negotiation state (counter-offers) for an accepted offer

### Status Transitions

```
Request: NEW → COLLECTING_OFFERS → NEGOTIATING → COMPLETED/CANCELLED
Offer: PENDING_CLIENT → (CLIENT_SELECTED) → ACCEPTED/REJECTED/LOST
Negotiation: ONGOING → AGREED/CANCELLED
```

## Code Organization

### Services (`app/services/`)

Business logic lives here, separate from HTTP layer:

- **requests_service.py**: Create requests, manage lifecycle, find stale requests
- **offers_service.py**: Manage offers, find JYRs, create offers from messages
- **negotiation_service.py**: State transitions, handle accept/counter-offer/cancel

Benefits:
- Testable independently
- Reusable from background tasks
- Clear business logic intent

### Routers (`app/routers/`)

HTTP endpoints:

- **webhook.py**: Receives 360Messenger messages, routes to handlers
  - `_handle_client_new_request()`: Client → New Request → Broadcast
  - `_handle_client_negotiation()`: Client → Accept/Counter/Cancel
  - `_handle_jyr_message()`: JYR → Classify → Create Offer / Update Negotiation
- **admin.py**: Test/monitoring endpoints

### External Integrations

- **llm_client.py**: Gemini API wrapper
  - Prompts designed to extract JSON from free-text
  - Graceful error handling (returns defaults on failure)
  - Async httpx client

- **whatsapp_client.py**: 360Messenger API wrapper
  - TODO comments mark field names requiring verification
  - Extensible for media messages
  - Error logging

## Common Patterns

### Get or Create Pattern

```python
# In requests_service.py
client = db.query(Client).filter(Client.wa_number == wa_number).first()
if not client:
    client = Client(wa_number=wa_number)
    db.add(client)
    db.commit()
    db.refresh(client)
return client
```

### LLM JSON Extraction

1. Send prompt to Gemini with explicit JSON structure
2. Extract text from response
3. Strip markdown if present (`json...`)
4. Parse JSON
5. Instantiate Pydantic schema (validates)
6. Return or handle error gracefully

```python
# In llm_client.py
response_text = await self._call_generate_content(prompt)
json_str = response_text.strip()
if json_str.startswith("```json"):
    json_str = json_str[7:-3]
data = json.loads(json_str)
return ParsedClientRequest(**data)
```

### Dependency Injection

FastAPI's `Depends()` provides:

```python
@router.post("/webhook")
async def handler(db: Session = Depends(get_db)):
    # db is injected, auto-closed after request
    pass
```

## Workflow Examples

### New Client Request

```
1. Client sends WhatsApp message
2. Webhook receives payload
3. Determine sender type (client vs JYR)
4. If client with no active request:
   a. Parse message → Gemini extracts structured request
   b. Validate (part_description required)
   c. Create Request(status="NEW")
   d. Update to status="COLLECTING_OFFERS"
   e. Get all active JYRs
   f. Broadcast message to each JYR
   g. Confirm to client
5. If parsing fails:
   a. Ask client for clarification
   b. Return early
```

### JYR Responds with Offer

```
1. JYR sends WhatsApp message
2. Webhook receives payload
3. Find JYR in database
4. Find relevant Request (latest COLLECTING_OFFERS or NEGOTIATING)
5. Classify message with Gemini
6. If DETAILS type and has price:
   a. Create Offer(request_id, jyr_id, price, condition, ...)
   b. Confirm to JYR
7. If YES_NO without price:
   a. Ask JYR for details
8. If NEGOTIATION_REPLY:
   a. Find existing negotiation
   b. Update counter-price
   c. Notify client
```

### Client Accepts Offer

```
1. Client sends "Option 1"
2. Parse with Gemini → client_action = "ACCEPT_OFFER", chosen_offer_id = 1
3. Load Offer(id=1)
4. Call negotiation_service.handle_client_accept_offer()
   a. Mark Offer.status = "ACCEPTED"
   b. Create/Update Negotiation.status = "AGREED"
5. Reject other offers (status = "REJECTED")
6. Update Request.status = "COMPLETED"
7. Send success message to client with payment next steps
8. Notify selected JYR
9. Implicitly reject other JYRs (no message, but status changed)
```

### Offer Aggregation (Background Task)

```
Every 2 minutes:
1. Find requests in COLLECTING_OFFERS created >5 minutes ago
2. For each such request:
   a. Get all pending offers
   b. Format numbered list with price, JYR name, condition, mileage
   c. Send summary to client with instructions
   d. Update request.status = "NEGOTIATING"
3. Log results
```

## Testing

### Manual Testing

```bash
# Register test JYR
curl -X POST http://localhost:8000/admin/test-jyr \
  -G --data-urlencode "wa_number=+1-555-0100" \
  --data-urlencode "name=Test Yard"

# Simulate client request
curl -X POST http://localhost:8000/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -d '{"sender_phone":"+1-555-0001","message_text":"Toyota Camry transmission"}'

# Simulate JYR offer
curl -X POST http://localhost:8000/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -d '{"sender_phone":"+1-555-0100","message_text":"Yes $450 good condition"}'

# Check stats
curl http://localhost:8000/admin/stats

# Get request details
curl http://localhost:8000/admin/requests/1
```

### Unit Test Example

```python
# tests/test_requests_service.py
from app.services import requests_service
from app.schemas import ParsedClientRequest

def test_create_request_valid(db):
    client = requests_service.get_or_create_client(db, "+1-555-0001")
    parsed = ParsedClientRequest(
        car_make="Toyota",
        part_description="Transmission"
    )
    request = requests_service.create_request_from_parsed(db, client, parsed)
    assert request.id is not None
    assert request.status == "NEW"

def test_create_request_missing_part_description(db):
    client = requests_service.get_or_create_client(db, "+1-555-0001")
    parsed = ParsedClientRequest(car_make="Toyota")
    request = requests_service.create_request_from_parsed(db, client, parsed)
    assert request is None  # Validation fails
```

## Known Issues & TODOs

### 360Messenger Integration

Field names are placeholders:
- `phonenumber` vs `to_number` vs `recipient`
- `message` vs `body` vs `text`
- `type: "text"` vs other values
- Webhook payload structure

**Action**: Check 360Messenger API docs and update field names in:
- `app/whatsapp_client.py` (send_text_message payload)
- `app/routers/webhook.py` (payload parsing)

### LLM Prompting

Gemini's responses are sometimes imperfect. Robustness improvements:
- Retry with different prompts on parse failure
- Use confidence thresholds
- Fallback to asking user for clarification more aggressively

### Background Tasks

APScheduler code is commented out by default. Enable in production by uncommenting in `app/main.py`.

### Error Handling

Current approach is basic logging + fallback messages to client. Production needs:
- Exponential backoff for failed API calls
- Circuit breaker for cascading failures
- Detailed error codes for client-facing messages

### Payment Integration

No payment system integrated. After Negotiation reaches "AGREED" status, workflow stops.

**Action**: Create `app/services/payment_service.py` to:
- Accept payment method
- Call payment provider API
- Update Negotiation/Request status
- Send payment confirmation

## Performance Considerations

### Database

- Neon PostgreSQL with connection pooling
- Current: `NullPool` (suitable for serverless)
- For high-concurrency: Switch to `QueuePool` with `pool_size=20`

### API Calls

- Gemini: 30s timeout (tuneable in `llm_client.py`)
- 360Messenger: 30s timeout (tuneable in `whatsapp_client.py`)
- Add retries/circuit breaker in production

### Scaling

- **Horizontal**: Services are stateless, can deploy multiple instances
- **Vertical**: Increase dyno/replica size for more memory
- **Database**: Neon auto-scaling, add read replicas for load

## Security

### Current

- Environment variables for secrets (DATABASE_URL, API keys)
- `.env` excluded from git via `.gitignore`

### TODO

- Webhook signature verification (verify `WEBHOOK_SECRET` from 360Messenger)
- Rate limiting on webhook endpoint
- Input validation/sanitization (Pydantic helps, but sanitize text fields)
- CORS configuration if frontend included

### Production Checklist

- [ ] `DEBUG=false`
- [ ] Strong database password (Neon)
- [ ] Strong API keys (rotate regularly)
- [ ] HTTPS only (handled by platform)
- [ ] Webhook signature verification
- [ ] Rate limiting
- [ ] Request logging/monitoring
- [ ] Error tracking (Sentry, etc.)

## Logging

Configured in `app/logging_config.py`:

- **Console**: INFO level (prod) or DEBUG (dev)
- **File**: DEBUG level, rotates at 10MB
- **Webhook-specific**: Separate `logs/webhook.log` for detailed tracking

**Usage**:
```python
import logging
logger = logging.getLogger(__name__)
logger.info("Something happened")
logger.error("Something failed", exc_info=True)
```

## Useful Commands

```bash
# Install dependencies
uv sync

# Run server with auto-reload
uv run uvicorn app.main:app --reload

# Run without reload
uv run uvicorn app.main:app

# Format code
uv run black app/

# Lint code
uv run ruff check app/

# Run migrations
alembic upgrade head

# Create new migration
alembic revision --autogenerate -m "description"

# View migration history
alembic history

# Rollback one migration
alembic downgrade -1

# Database shell (if using psycopg3 CLI)
psql postgresql://user:pass@host:port/dbname
```

## Resources

- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [SQLAlchemy 2.0 Docs](https://docs.sqlalchemy.org/20/)
- [Pydantic Docs](https://docs.pydantic.dev/)
- [Alembic Docs](https://alembic.sqlalchemy.org/)
- [Google Generative Language API](https://ai.google.dev/gemini-api)
- [360Messenger API](https://docs.360messenger.com/) (TODO: add actual link)

---

**Last Updated**: 2025-12-12
