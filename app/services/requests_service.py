"""Service for managing auto part requests."""

import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import Client, Request
from app.schemas import ParsedClientRequest, RequestCreate

logger = logging.getLogger(__name__)


def get_or_create_client(db: Session, wa_number: str, name: Optional[str] = None) -> Client:
    """
    Get an existing client by WhatsApp number or create a new one.

    Args:
        db: Database session.
        wa_number: Client's WhatsApp phone number.
        name: Client's name (optional, used for new clients).

    Returns:
        Client instance (new or existing).
    """
    client = db.query(Client).filter(Client.wa_number == wa_number).first()
    if client:
        return client

    client = Client(wa_number=wa_number, name=name)
    db.add(client)
    db.commit()
    db.refresh(client)
    logger.info(f"Created new client: {client.id} ({wa_number})")
    return client


def create_request_from_parsed(
    db: Session, client: Client, parsed: ParsedClientRequest
) -> Optional[Request]:
    """
    Create a Request from a parsed client message.

    Validates that at least car_model and part_description are present.

    Args:
        db: Database session.
        client: Client instance.
        parsed: Parsed request data from LLM.

    Returns:
        Created Request instance, or None if validation fails.
    """
    # Minimal validation: part_description should be present
    if not parsed.part_description:
        logger.warning(f"Parsed request missing part_description for client {client.id}")
        return None

    request = Request(
        client_id=client.id,
        car_make=parsed.car_make,
        car_model=parsed.car_model,
        year=parsed.year,
        part_description=parsed.part_description,
        transmission_type=parsed.transmission_type,
        extra_notes=parsed.extra_notes,
        status="NEW",
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    logger.info(f"Created new request: {request.id} for client {client.id}")
    return request


def get_active_request_for_client(db: Session, client: Client) -> Optional[Request]:
    """
    Get the most recent active request for a client.

    Active statuses: NEW, COLLECTING_OFFERS, NEGOTIATING.

    Args:
        db: Database session.
        client: Client instance.

    Returns:
        Most recent active Request, or None if no active request.
    """
    active_statuses = ["NEW", "COLLECTING_OFFERS", "NEGOTIATING"]
    request = (
        db.query(Request)
        .filter(Request.client_id == client.id, Request.status.in_(active_statuses))
        .order_by(desc(Request.created_at))
        .first()
    )
    return request


def get_request_by_id(db: Session, request_id: int) -> Optional[Request]:
    """Get a request by ID."""
    return db.query(Request).filter(Request.id == request_id).first()


def update_request_status(db: Session, request: Request, new_status: str) -> Request:
    """
    Update request status.

    Args:
        db: Database session.
        request: Request instance.
        new_status: New status value.

    Returns:
        Updated Request instance.
    """
    valid_statuses = ["NEW", "COLLECTING_OFFERS", "NEGOTIATING", "COMPLETED", "CANCELLED"]
    if new_status not in valid_statuses:
        raise ValueError(f"Invalid status: {new_status}")

    request.status = new_status
    db.commit()
    db.refresh(request)
    logger.info(f"Updated request {request.id} status to {new_status}")
    return request


def get_stale_collecting_offers_requests(db: Session, minutes: int = 5) -> list[Request]:
    """
    Get requests in COLLECTING_OFFERS status that have been open for more than N minutes.

    Used by the background task to decide when to aggregate and send offers.

    Args:
        db: Database session.
        minutes: Threshold in minutes (default 5).

    Returns:
        List of stale requests.
    """
    threshold = datetime.utcnow() - timedelta(minutes=minutes)
    requests = (
        db.query(Request)
        .filter(
            Request.status == "COLLECTING_OFFERS",
            Request.created_at <= threshold,
        )
        .all()
    )
    return requests
