"""WhatsApp webhook endpoint for receiving messages from 360Messenger."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.llm_client import get_gemini_client
from app.models import Request as RequestModel
from app.schemas import WebhookMessageIn
from app.services import negotiation_service, offers_service, requests_service
from app.whatsapp_client import get_whatsapp_client

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/whatsapp")
async def webhook_info():
    """
    GET endpoint for webhook verification or information.
    
    Returns:
        Info about the webhook endpoint.
    """
    return {
        "message": "WhatsApp Webhook Endpoint",
        "method": "POST",
        "expected_payload": {
            "sender_phone": "string (WhatsApp number)",
            "message_text": "string (message content)"
        }
    }


async def _distinguish_sender_type(db: Session, wa_number: str) -> str:
    """
    Determine if sender is a JYR or client.

    Args:
        db: Database session.
        wa_number: Sender's WhatsApp number.

    Returns:
        "jyr" if sender is a known junkyard rep, "client" otherwise.
    """
    jyr = offers_service.get_jyr_by_phone(db, wa_number)
    return "jyr" if jyr else "client"


async def _handle_client_new_request(
    db: Session, client_wa: str, message_text: str
) -> bool:
    """
    Handle a message from a client starting a new request.

    Flow:
    1. Parse message with Gemini
    2. Validate (part_description required)
    3. Create Request in DB
    4. Get active JYRs
    5. Broadcast to JYRs
    6. Confirm to client

    Args:
        db: Database session.
        client_wa: Client's WhatsApp number.
        message_text: Message text.

    Returns:
        True if successful, False otherwise.
    """
    llm = get_gemini_client()
    whatsapp = get_whatsapp_client()

    try:
        # Parse request with Gemini
        parsed = await llm.parse_client_request(message_text)
        logger.info(f"Parsed client request: {parsed}")

        # Get or create client
        client = requests_service.get_or_create_client(db, client_wa)

        # Validate and create request
        request = requests_service.create_request_from_parsed(db, client, parsed)
        if not request:
            msg = "I need more details. Please tell me: what part are you looking for?"
            await whatsapp.send_text_message(client_wa, msg)
            return False

        # Update request status to collecting offers
        requests_service.update_request_status(db, request, "COLLECTING_OFFERS")

        # Get active JYRs and broadcast
        active_jyrs = offers_service.get_active_jyrs(db)
        if not active_jyrs:
            logger.warning(f"No active JYRs to broadcast request {request.id}")
            msg = "Sorry, no junkyards are available right now. Please try again later."
            await whatsapp.send_text_message(client_wa, msg)
            return False

        broadcast_msg = (
            f"New request from client:\n"
            f"Car: {parsed.car_make or 'Unknown'} {parsed.car_model or 'Unknown'} ({parsed.year or 'year unknown'})\n"
            f"Part: {parsed.part_description}\n"
            f"Transmission: {parsed.transmission_type or 'Not specified'}\n"
            f"Additional notes: {parsed.extra_notes or 'None'}\n\n"
            f"Reply with YES if you have this part, or provide details (price, condition, mileage, warranty, etc.)"
        )

        for jyr in active_jyrs:
            await whatsapp.send_text_message(jyr.wa_number, broadcast_msg)

        # Confirm to client
        confirm_msg = (
            f"✓ Your request has been received!\n"
            f"Looking for: {parsed.part_description}\n"
            f"Searching {len(active_jyrs)} junkyards...\n\n"
            f"You'll receive offers within a few minutes."
        )
        await whatsapp.send_text_message(client_wa, confirm_msg)
        logger.info(f"Created request {request.id} and broadcast to {len(active_jyrs)} JYRs")
        return True

    except Exception as e:
        logger.error(f"Error handling new client request: {e}", exc_info=True)
        await whatsapp.send_text_message(
            client_wa,
            "Sorry, something went wrong. Please try again.",
        )
        return False


async def _handle_client_negotiation(
    db: Session, client_wa: str, request: RequestModel, message_text: str
) -> bool:
    """
    Handle a message from a client during negotiation phase.

    Flow:
    1. Get all offers for the request
    2. Format offers as summary
    3. Parse client action with Gemini (accept/counter/question/cancel)
    4. Apply negotiation logic
    5. Send responses to JYR and/or client

    Args:
        db: Database session.
        client_wa: Client's WhatsApp number.
        request: Request instance in NEGOTIATING status.
        message_text: Client's message.

    Returns:
        True if successful, False otherwise.
    """
    llm = get_gemini_client()
    whatsapp = get_whatsapp_client()

    try:
        # Get all offers
        offers = offers_service.get_offers_for_request(db, request)
        if not offers:
            logger.error(f"No offers found for request {request.id} in NEGOTIATING state")
            await whatsapp.send_text_message(client_wa, "Error: No offers available.")
            return False

        # Format offers for Gemini context
        offers_summary = "\n".join(
            [
                f"Option {i+1} (ID: {o.id}): ${o.price} from {o.junkyard_rep.yard_name or 'Junkyard'} - "
                f"{o.condition or 'condition not specified'}, Mileage: {o.mileage or 'unknown'}, "
                f"Warranty: {o.warranty or 'none'}"
                for i, o in enumerate(offers)
            ]
        )

        # Parse client action
        parsed_action = await llm.parse_client_negotiation(message_text, offers_summary)
        logger.info(f"Parsed client negotiation action: {parsed_action}")

        action = parsed_action.client_action

        if action == "ACCEPT_OFFER":
            if not parsed_action.chosen_offer_id:
                await whatsapp.send_text_message(
                    client_wa, "Which option do you want? Please specify (e.g., 'Option 1')"
                )
                return False

            offer = offers_service.get_offer_by_id(db, parsed_action.chosen_offer_id)
            if not offer or offer.request_id != request.id:
                await whatsapp.send_text_message(client_wa, "Invalid offer selection.")
                return False

            # Accept offer
            negotiation_service.handle_client_accept_offer(db, offer)
            offers_service.reject_all_other_offers(db, request, offer.id)
            requests_service.update_request_status(db, request, "COMPLETED")

            # Notify client
            client_msg = (
                f"✓ Deal confirmed!\n"
                f"Price: ${offer.price} {offer.currency}\n"
                f"Seller: {offer.junkyard_rep.yard_name or 'Junkyard'}\n\n"
                f"Next step: Proceed to payment.\n"
                f"Contact: {offer.junkyard_rep.wa_number}"
            )
            await whatsapp.send_text_message(client_wa, client_msg)

            # Notify JYR
            jyr_msg = f"✓ Your offer was accepted by the client for request {request.id}!"
            await whatsapp.send_text_message(offer.junkyard_rep.wa_number, jyr_msg)

            logger.info(f"Client accepted offer {offer.id}, request {request.id} completed")
            return True

        elif action == "COUNTER_OFFER":
            if not parsed_action.counter_price:
                await whatsapp.send_text_message(
                    client_wa, "What price are you willing to pay?"
                )
                return False

            # For simplicity, update negotiation with best (most recent) offer
            best_offer = max(offers, key=lambda o: o.created_at)
            negotiation = negotiation_service.get_or_create_negotiation_for_offer(
                db, best_offer
            )
            negotiation_service.handle_client_counter_offer(
                db, best_offer, parsed_action.counter_price
            )

            # Notify JYR of counter-offer
            jyr_msg = (
                f"Client counter-offered ${parsed_action.counter_price} for your offer.\n"
                f"Your offer: ${best_offer.price}\n"
                f"Do you accept? Reply with YES or propose a new price."
            )
            await whatsapp.send_text_message(best_offer.junkyard_rep.wa_number, jyr_msg)

            # Confirm to client
            await whatsapp.send_text_message(
                client_wa,
                f"✓ Counter-offer sent: ${parsed_action.counter_price}\n"
                f"Waiting for junkyard response...",
            )
            logger.info(f"Client made counter-offer for request {request.id}")
            return True

        elif action == "CANCEL":
            requests_service.update_request_status(db, request, "CANCELLED")
            await whatsapp.send_text_message(client_wa, "Request cancelled.")
            logger.info(f"Request {request.id} cancelled by client")
            return True

        else:  # ASK_QUESTION, UNKNOWN
            question = parsed_action.question or message_text
            await whatsapp.send_text_message(
                client_wa,
                f"Thank you for your question. A junkyard will contact you shortly.",
            )
            logger.info(f"Client asked question on request {request.id}")
            return True

    except Exception as e:
        logger.error(f"Error handling client negotiation: {e}", exc_info=True)
        await whatsapp.send_text_message(client_wa, "Sorry, something went wrong.")
        return False


async def _handle_jyr_message(
    db: Session, jyr_wa: str, message_text: str
) -> bool:
    """
    Handle a message from a junkyard rep.

    Flow:
    1. Find JYR by phone
    2. Find relevant Request (latest in COLLECTING_OFFERS or NEGOTIATING)
    3. Classify message with Gemini
    4. Handle based on type (availability, details, negotiation)
    5. Create/update offer or negotiation

    Args:
        db: Database session.
        jyr_wa: JYR's WhatsApp number.
        message_text: JYR's message.

    Returns:
        True if successful, False otherwise.
    """
    llm = get_gemini_client()
    whatsapp = get_whatsapp_client()

    try:
        # Find JYR
        jyr = offers_service.get_jyr_by_phone(db, jyr_wa)
        if not jyr:
            logger.warning(f"JYR {jyr_wa} not found in database")
            return False

        # TODO: Find relevant request (for MVP, assume latest COLLECTING_OFFERS)
        # In production, JYRs might reference request ID or use context
        from sqlalchemy import desc

        request = (
            db.query(RequestModel)
            .filter(RequestModel.status.in_(["COLLECTING_OFFERS", "NEGOTIATING"]))
            .order_by(desc(RequestModel.created_at))
            .first()
        )
        if not request:
            logger.warning(f"No active request found for JYR {jyr_wa}")
            await whatsapp.send_text_message(jyr_wa, "No active requests at this time.")
            return False

        # Classify message
        classified = await llm.classify_jyr_message(message_text)
        logger.info(f"Classified JYR message: {classified}")

        msg_type = classified.message_type

        if msg_type == "YES_NO_AVAILABILITY":
            if classified.availability is False:
                msg = "Thank you. Please let us know when you have this part."
                await whatsapp.send_text_message(jyr_wa, msg)
                return True
            elif classified.availability is True:
                if classified.price:
                    # Create offer immediately
                    offer = offers_service.create_offer_from_jyr_message(
                        db, request, jyr, classified
                    )
                    if offer:
                        msg = "✓ Offer received. Thank you!"
                        await whatsapp.send_text_message(jyr_wa, msg)
                        logger.info(f"Created offer {offer.id} from JYR {jyr.id}")
                        return True
                else:
                    msg = "Great! Please provide details: price, condition, mileage, warranty (if any)."
                    await whatsapp.send_text_message(jyr_wa, msg)
                    return True

        elif msg_type == "DETAILS":
            offer = offers_service.create_offer_from_jyr_message(db, request, jyr, classified)
            if offer:
                msg = "✓ Offer received. Thank you!"
                await whatsapp.send_text_message(jyr_wa, msg)
                logger.info(f"Created offer {offer.id} from JYR {jyr.id}")
                return True
            else:
                msg = "Could not parse offer details. Please try again."
                await whatsapp.send_text_message(jyr_wa, msg)
                return False

        elif msg_type == "NEGOTIATION_REPLY":
            # Find the offer this JYR previously made (latest for this request)
            offer = (
                db.query(RequestModel)
                .filter(RequestModel.id == request.id)
                .first()
            )
            if offer:
                negotiation = negotiation_service.get_or_create_negotiation_for_offer(
                    db, offer
                )
                if classified.counter_price:
                    negotiation_service.handle_jyr_counter_offer(
                        db, negotiation, classified.counter_price
                    )
                    # TODO: Notify client of new JYR counter-offer
                elif classified.accept_offer:
                    # TODO: Handle JYR accepting client's counter-offer
                    pass
            return True

        else:
            logger.warning(f"Unknown message type: {msg_type}")
            return False

    except Exception as e:
        logger.error(f"Error handling JYR message: {e}", exc_info=True)
        await whatsapp.send_text_message(jyr_wa, "Error processing your message.")
        return False


@router.post("/whatsapp")
async def receive_message(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Webhook endpoint for 360Messenger to send incoming WhatsApp messages.

    TODO: Verify the exact structure of 360Messenger webhook payload.
    Expected fields (placeholder):
    - sender_phone: str (phone number of sender)
    - message_text: str (text content)
    - timestamp: optional datetime
    - raw payload as JSON

    Args:
        request: FastAPI request object.
        db: Database session dependency.

    Returns:
        JSON response indicating receipt.
    """
    try:
        # Parse incoming webhook JSON
        body = await request.body()
        if not body:
            logger.warning("Received empty request body")
            return {"success": False, "error": "Empty request body. Send JSON with sender_phone and message_text"}
        
        payload = await request.json()
        logger.info(f"Received webhook payload: {payload}")

        # TODO: Replace with actual 360Messenger field names
        sender_phone = payload.get("sender_phone") or payload.get("from")
        message_text = payload.get("message_text") or payload.get("message") or payload.get("text")

        if not sender_phone or not message_text:
            logger.warning(f"Missing required fields in webhook payload: {payload}")
            return {"success": False, "error": "Missing sender_phone or message_text"}

        # Determine sender type
        sender_type = await _distinguish_sender_type(db, sender_phone)
        logger.info(f"Webhook received from {sender_type} {sender_phone}: {message_text}")

        if sender_type == "client":
            # Check if client has active request
            client = requests_service.get_or_create_client(db, sender_phone)
            active_request = requests_service.get_active_request_for_client(db, client)

            if not active_request:
                # New request
                await _handle_client_new_request(db, sender_phone, message_text)
            elif active_request.status == "NEGOTIATING":
                # Existing request in negotiation
                await _handle_client_negotiation(db, sender_phone, active_request, message_text)
            else:
                # Request in COLLECTING_OFFERS, ignore (client shouldn't message during this)
                pass

        elif sender_type == "jyr":
            # JYR responding to request
            await _handle_jyr_message(db, sender_phone, message_text)

        return {"success": True}

    except ValueError as e:
        logger.error(f"Webhook validation error: {e}")
        return {"success": False, "error": str(e)}
    except Exception as e:
        logger.error(f"Unexpected error in webhook: {e}", exc_info=True)
        return {"success": False, "error": "Internal server error"}
