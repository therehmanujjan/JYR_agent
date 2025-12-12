"""Service for managing auto part offers."""

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models import JunkyardRep, Offer, Request
from app.schemas import JyrMessageClassification

logger = logging.getLogger(__name__)


def get_active_jyrs(db: Session) -> list[JunkyardRep]:
    """
    Get all active junkyard representatives.

    Args:
        db: Database session.

    Returns:
        List of active JunkyardRep instances.
    """
    jyrs = db.query(JunkyardRep).filter(JunkyardRep.active == True).all()
    return jyrs


def get_jyr_by_phone(db: Session, wa_number: str) -> Optional[JunkyardRep]:
    """
    Get a junkyard rep by their WhatsApp number.

    Args:
        db: Database session.
        wa_number: WhatsApp phone number.

    Returns:
        JunkyardRep instance or None if not found.
    """
    return db.query(JunkyardRep).filter(JunkyardRep.wa_number == wa_number).first()


def create_or_update_jyr(
    db: Session,
    wa_number: str,
    name: Optional[str] = None,
    yard_name: Optional[str] = None,
    location: Optional[str] = None,
    makes: Optional[list[str]] = None,
) -> JunkyardRep:
    """
    Create or update a junkyard representative.

    Args:
        db: Database session.
        wa_number: WhatsApp phone number.
        name: Rep's name.
        yard_name: Junkyard name.
        location: Junkyard location.
        makes: List of car makes the yard handles.

    Returns:
        JunkyardRep instance (new or updated).
    """
    jyr = db.query(JunkyardRep).filter(JunkyardRep.wa_number == wa_number).first()
    if jyr:
        if name:
            jyr.name = name
        if yard_name:
            jyr.yard_name = yard_name
        if location:
            jyr.location = location
        if makes:
            jyr.makes = makes
        db.commit()
        db.refresh(jyr)
        logger.info(f"Updated JYR: {jyr.id} ({wa_number})")
        return jyr

    jyr = JunkyardRep(
        wa_number=wa_number,
        name=name,
        yard_name=yard_name,
        location=location,
        makes=makes,
        active=True,
    )
    db.add(jyr)
    db.commit()
    db.refresh(jyr)
    logger.info(f"Created new JYR: {jyr.id} ({wa_number})")
    return jyr


def create_offer_from_jyr_message(
    db: Session, request: Request, jyr: JunkyardRep, parsed: JyrMessageClassification
) -> Optional[Offer]:
    """
    Create an Offer from a parsed JYR message.

    Requires at least a price or status message.

    Args:
        db: Database session.
        request: Request instance.
        jyr: JunkyardRep instance.
        parsed: Parsed JYR message data from LLM.

    Returns:
        Created Offer instance, or None if validation fails.
    """
    # Basic validation: at least price or condition/warranty info
    if parsed.price is None and not parsed.condition and not parsed.warranty:
        logger.warning(f"Parsed JYR message has no price/condition/warranty for request {request.id}")
        return None

    offer = Offer(
        request_id=request.id,
        junkyard_rep_id=jyr.id,
        price=parsed.price,
        currency=parsed.currency or "USD",
        condition=parsed.condition,
        mileage=parsed.mileage,
        warranty=parsed.warranty,
        status="PENDING_CLIENT",
    )
    db.add(offer)
    db.commit()
    db.refresh(offer)
    logger.info(f"Created new offer: {offer.id} from JYR {jyr.id} for request {request.id}")
    return offer


def get_offers_for_request(db: Session, request: Request) -> list[Offer]:
    """
    Get all offers for a specific request.

    Args:
        db: Database session.
        request: Request instance.

    Returns:
        List of Offer instances.
    """
    offers = db.query(Offer).filter(Offer.request_id == request.id).all()
    return offers


def get_pending_offers_for_request(db: Session, request: Request) -> list[Offer]:
    """
    Get all pending offers for a request (status = PENDING_CLIENT).

    Args:
        db: Database session.
        request: Request instance.

    Returns:
        List of pending Offer instances.
    """
    offers = (
        db.query(Offer)
        .filter(Offer.request_id == request.id, Offer.status == "PENDING_CLIENT")
        .all()
    )
    return offers


def update_offer_status(db: Session, offer: Offer, new_status: str) -> Offer:
    """
    Update offer status.

    Args:
        db: Database session.
        offer: Offer instance.
        new_status: New status value.

    Returns:
        Updated Offer instance.
    """
    valid_statuses = ["PENDING_CLIENT", "CLIENT_SELECTED", "REJECTED", "ACCEPTED", "LOST"]
    if new_status not in valid_statuses:
        raise ValueError(f"Invalid offer status: {new_status}")

    offer.status = new_status
    db.commit()
    db.refresh(offer)
    logger.info(f"Updated offer {offer.id} status to {new_status}")
    return offer


def get_offer_by_id(db: Session, offer_id: int) -> Optional[Offer]:
    """Get an offer by ID."""
    return db.query(Offer).filter(Offer.id == offer_id).first()


def reject_all_other_offers(db: Session, request: Request, accepted_offer_id: int):
    """
    Mark all other offers for a request as REJECTED (client selected one).

    Args:
        db: Database session.
        request: Request instance.
        accepted_offer_id: ID of the accepted offer.
    """
    db.query(Offer).filter(
        Offer.request_id == request.id,
        Offer.id != accepted_offer_id,
        Offer.status == "PENDING_CLIENT",
    ).update({"status": "REJECTED"})
    db.commit()
    logger.info(f"Marked other offers as REJECTED for request {request.id}")
