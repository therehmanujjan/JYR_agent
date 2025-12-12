# API Documentation

## Endpoints

### Health Check

**GET** `/health`

Health check endpoint to verify the server is running.

**Response:**
```json
{
  "status": "ok",
  "debug": false
}
```

---

### WhatsApp Webhook

**POST** `/webhook/whatsapp`

Receive incoming WhatsApp messages from 360Messenger.

**Request Body (TODO: Verify exact 360Messenger field names):**
```json
{
  "sender_phone": "+1234567890",
  "message_text": "Looking for a Toyota Camry 2010 transmission",
  "timestamp": "2025-12-12T10:30:00Z",
  "raw_payload": {}
}
```

**Response:**
```json
{
  "success": true
}
```

**Error Responses:**
```json
{
  "success": false,
  "error": "Missing sender_phone or message_text"
}
```

---

### Admin Endpoints

#### Get Statistics

**GET** `/admin/stats`

Get basic statistics about the system.

**Response:**
```json
{
  "clients": 42,
  "requests": 128,
  "offers": 345,
  "junkyard_reps": 12,
  "negotiations": 67
}
```

#### Register Test Junkyard Rep

**POST** `/admin/test-jyr`

Register a test junkyard representative for development.

**Query Parameters:**
- `wa_number` (required): WhatsApp number
- `name` (optional): Name of the junkyard (default: "Test Junkyard")

**Response:**
```json
{
  "id": 1,
  "wa_number": "+1234567890",
  "yard_name": "Test Junkyard",
  "active": true
}
```

#### Get Request Details

**GET** `/admin/requests/{request_id}`

Get full details of a request including all associated offers.

**Response:**
```json
{
  "request": {
    "id": 42,
    "client_id": 5,
    "car_make": "Toyota",
    "car_model": "Camry",
    "part_description": "Transmission",
    "status": "NEGOTIATING",
    "created_at": "2025-12-12T10:30:00"
  },
  "offers": [
    {
      "id": 123,
      "price": 450.00,
      "currency": "USD",
      "condition": "Good",
      "jyr_name": "ABC Junkyard",
      "status": "PENDING_CLIENT"
    }
  ]
}
```

---

## Message Flow

### 1. Client New Request

```
Client: "Looking for Toyota Camry 2010 transmission"
         ↓ (Webhook received)
         ↓ (Parse with Gemini)
         ↓ (Validate)
         ↓ (Create Request, status: NEW → COLLECTING_OFFERS)
         ↓ (Broadcast to all active JYRs)
JYR1: "Do you have a Toyota Camry 2010 transmission?"
JYR2: "Do you have a Toyota Camry 2010 transmission?"
       ...
Client: "✓ Your request has been received! Searching 8 junkyards..."
```

### 2. JYR Provides Offer

```
JYR: "Yes, we have it. $450, in good condition, 120k miles, 1 year warranty"
       ↓ (Webhook received)
       ↓ (Classify with Gemini: DETAILS)
       ↓ (Create Offer, status: PENDING_CLIENT)
JYR: "✓ Offer received. Thank you!"
```

### 3. Offer Aggregation (Background Task)

```
[After 5+ minutes with ≥1 offer]
       ↓ (Background task finds stale COLLECTING_OFFERS)
       ↓ (Collect offers)
       ↓ (Format summary)
       ↓ (Send to client)
       ↓ (Update Request status: COLLECTING_OFFERS → NEGOTIATING)
Client: "Great news! We found 3 offer(s):
         • Option 1: $450 from ABC Junkyard, Good, 120k miles
         • Option 2: $500 from XYZ Junkyard, Good, 100k miles
         • Option 3: $400 from DEF Junkyard, Fair, 150k miles
         Reply with 'Option 1' to accept or 'Option 1: $400' to counter"
```

### 4. Client Accepts Offer

```
Client: "Option 1"
         ↓ (Webhook received)
         ↓ (Parse with Gemini: ACCEPT_OFFER)
         ↓ (Update Offer status: PENDING_CLIENT → ACCEPTED)
         ↓ (Create Negotiation, status: AGREED)
         ↓ (Update Request status: NEGOTIATING → COMPLETED)
         ↓ (Reject other offers)
Client: "✓ Deal confirmed!
         Price: $450 USD
         Seller: ABC Junkyard
         Next step: Proceed to payment
         Contact: +1-555-0123"
JYR1: "✓ Your offer was accepted by the client!"
JYR2: "✓ Your offer was not selected."  (implicit via status change)
```

### 5. Client Counter-Offers

```
Client: "Option 1: $400" (lower than $450)
         ↓ (Webhook received)
         ↓ (Parse with Gemini: COUNTER_OFFER)
         ↓ (Create/Update Negotiation with client_last_offer: 400)
JYR: "Client counter-offered $400 for your offer ($450).
      Do you accept? Reply with YES or propose a new price."
Client: "Waiting for junkyard response..."
```

### 6. JYR Accepts/Counter-Counter-Offers

```
JYR: "Yes, we accept $400"
      ↓ (Webhook received)
      ↓ (Classify with Gemini: NEGOTIATION_REPLY)
      ↓ (Update Negotiation: jyr_last_offer: null, status: AGREED, final_price: 400)
Client: "✓ Deal confirmed at $400!"
        Proceed to payment...
```

---

## Error Handling

All endpoints return `{"success": false, "error": "..."}` on error.

### Common Errors:

- **Missing fields**: Webhook payload missing `sender_phone` or `message_text`
- **Validation failures**: Client message doesn't contain enough details
- **No active JYRs**: No junkyards available to broadcast to
- **Invalid offer ID**: Client tries to accept an offer that doesn't exist
- **API failures**: Gemini or 360Messenger API timeouts/errors

All errors are logged to `logs/app.log` and `logs/webhook.log` for debugging.

---

## 360Messenger Integration TODO

The following field names and structures are placeholders and must be verified against the actual 360Messenger API documentation:

### Send Message Request

**Current placeholder:**
```json
{
  "phonenumber": "+1234567890",
  "message": "Message text",
  "type": "text"
}
```

**TODO: Verify:**
- Field names (`phonenumber`, `message`, `type`, etc.)
- Required fields
- Optional fields (session_token, sender_id, etc.)
- Media message structure
- Webhook payload structure

### Mark as Read (TODO: Implement if supported)

Check 360Messenger API for endpoint and field names.

---

## Gemini Integration

### Current Implementation

All Gemini calls use REST API:
- **Endpoint**: `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`
- **Auth**: API key in query parameter `?key=...`
- **Model**: Configurable, default `gemini-1.5-flash`

### Prompt Engineering

Gemini is prompted to:
1. Extract JSON from free-text
2. Return valid JSON only (no markdown)
3. Use null for unknown fields
4. Extract specific entities per message type

Example prompts are in `app/llm_client.py`.

---

## Deployment & Production Checklist

- [ ] Set `DEBUG=false` in `.env`
- [ ] Use strong `WEBHOOK_SECRET` and verify webhook signatures
- [ ] Configure proper database backups (Neon PostgreSQL)
- [ ] Enable APScheduler for background tasks (commented in `app/main.py`)
- [ ] Set up monitoring/alerting on logs
- [ ] Implement payment integration post-negotiation
- [ ] Add rate limiting on webhook endpoint
- [ ] Add request/response logging for debugging
- [ ] Test with real WhatsApp numbers and 360Messenger webhook
- [ ] Verify all TODO comments are addressed
- [ ] Load test with expected volume of messages
- [ ] Set up CI/CD pipeline for deployments

---

## Local Testing

### 1. Register a Test JYR

```bash
curl -X POST http://localhost:8000/admin/test-jyr \
  -G --data-urlencode "wa_number=+1-555-0100" \
  --data-urlencode "name=Test Junkyard"
```

### 2. Simulate Client Request

```bash
curl -X POST http://localhost:8000/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -d '{
    "sender_phone": "+1-555-0001",
    "message_text": "Looking for Toyota Camry 2010 transmission"
  }'
```

### 3. Simulate JYR Response

```bash
curl -X POST http://localhost:8000/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -d '{
    "sender_phone": "+1-555-0100",
    "message_text": "Yes we have it. $450, good condition, 120k miles, 1 year warranty"
  }'
```

### 4. View Stats

```bash
curl http://localhost:8000/admin/stats
```

---

## Next Steps

1. **Verify 360Messenger Webhook Structure**: Check their documentation and update field names in `app/routers/webhook.py`
2. **Implement APScheduler**: Uncomment scheduler setup in `app/main.py` and test background tasks
3. **Add Payment Integration**: Create `app/services/payment_service.py` for handling payment after AGREED status
4. **Enhance Error Handling**: Add exponential backoff for failed API calls
5. **Implement Webhook Signature Verification**: Validate incoming requests from 360Messenger
6. **Add Admin Dashboard**: Optional web UI for stats and request management
7. **Production Deployment**: Deploy to Render, Railway, or similar platform
