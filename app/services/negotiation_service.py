"""Service for managing negotiations between clients and JYRs."""

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Negotiation, Offer

logger = logging.getLogger(__name__)


def get_or_create_negotiation_for_offer(db: Session, offer: Offer) -> Negotiation:
    """
    Get an existing negotiation for an offer or create a new one.

    Args:
        db: Database session.
        offer: Offer instance.

    Returns:
        Negotiation instance (new or existing).
    """
    negotiation = (
        db.query(Negotiation).filter(Negotiation.offer_id == offer.id).first()
    )
    if negotiation:
        return negotiation

    negotiation = Negotiation(
        offer_id=offer.id,
        status="ONGOING",
    )
    db.add(negotiation)
    db.commit()
    db.refresh(negotiation)
    logger.info(f"Created new negotiation: {negotiation.id} for offer {offer.id}")
    return negotiation


def handle_client_accept_offer(db: Session, offer: Offer) -> Offer:
    """
    Handle client accepting an offer (no negotiation needed).

    Args:
        db: Database session.
        offer: Offer instance to accept.

    Returns:
        Updated Offer instance.
    """
    offer.status = "ACCEPTED"
    negotiation = get_or_create_negotiation_for_offer(db, offer)
    negotiation.status = "AGREED"
    negotiation.final_price = offer.price
    db.commit()
    db.refresh(offer)
    logger.info(f"Client accepted offer {offer.id} at price {offer.price}")
    return offer


def handle_client_counter_offer(
    db: Session, offer: Offer, counter_price: float
) -> Negotiation:
    """
    Handle client making a counter-offer.

    Args:
        db: Database session.
        offer: Offer instance being negotiated.
        counter_price: Client's proposed counter-price.

    Returns:
        Updated Negotiation instance.
    """
    negotiation = get_or_create_negotiation_for_offer(db, offer)
    negotiation.client_last_offer = counter_price
    negotiation.status = "ONGOING"
    db.commit()
    db.refresh(negotiation)
    logger.info(f"Client counter-offered {counter_price} for offer {offer.id}")
    return negotiation


def handle_jyr_counter_offer(
    db: Session, negotiation: Negotiation, counter_price: float
) -> Negotiation:
    """
    Handle JYR making a counter-offer.

    Args:
        db: Database session.
        negotiation: Negotiation instance.
        counter_price: JYR's proposed counter-price.

    Returns:
        Updated Negotiation instance.
    """
    negotiation.jyr_last_offer = counter_price
    negotiation.status = "ONGOING"
    db.commit()
    db.refresh(negotiation)
    logger.info(f"JYR counter-offered {counter_price} for negotiation {negotiation.id}")
    return negotiation


def handle_jyr_accept_counter_offer(
    db: Session, negotiation: Negotiation, agreed_price: float
) -> Negotiation:
    """
    Handle JYR accepting (or meeting) client's counter-offer.

    Args:
        db: Database session.
        negotiation: Negotiation instance.
        agreed_price: Final agreed price.

    Returns:
        Updated Negotiation instance.
    """
    negotiation.final_price = agreed_price
    negotiation.status = "AGREED"
    negotiation.offer.status = "ACCEPTED"
    db.commit()
    db.refresh(negotiation)
    logger.info(f"JYR accepted counter-offer. Negotiation {negotiation.id} AGREED at {agreed_price}")
    return negotiation


def handle_negotiation_cancelled(db: Session, negotiation: Negotiation) -> Negotiation:
    """
    Handle cancellation of a negotiation.

    Args:
        db: Database session.
        negotiation: Negotiation instance.

    Returns:
        Updated Negotiation instance.
    """
    negotiation.status = "CANCELLED"
    negotiation.offer.status = "REJECTED"
    db.commit()
    db.refresh(negotiation)
    logger.info(f"Negotiation {negotiation.id} cancelled")
    return negotiation


def get_negotiation_by_id(db: Session, negotiation_id: int) -> Optional[Negotiation]:
    """Get a negotiation by ID."""
    return db.query(Negotiation).filter(Negotiation.id == negotiation_id).first()


def get_negotiation_by_offer(db: Session, offer: Offer) -> Optional[Negotiation]:
    """Get negotiation for a specific offer."""
    return db.query(Negotiation).filter(Negotiation.offer_id == offer.id).first()
