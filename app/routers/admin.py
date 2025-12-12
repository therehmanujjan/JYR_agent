"""Optional admin endpoints for testing and management."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Client, JunkyardRep, Request, Offer, Negotiation

router = APIRouter()


@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """
    Get basic statistics (for testing and monitoring).

    Returns:
        JSON with counts of clients, requests, offers, JYRs.
    """
    clients_count = db.query(Client).count()
    requests_count = db.query(Request).count()
    offers_count = db.query(Offer).count()
    jyrs_count = db.query(JunkyardRep).count()
    negotiations_count = db.query(Negotiation).count()

    return {
        "clients": clients_count,
        "requests": requests_count,
        "offers": offers_count,
        "junkyard_reps": jyrs_count,
        "negotiations": negotiations_count,
    }


@router.post("/test-jyr")
async def register_test_jyr(
    wa_number: str,
    name: str = "Test Junkyard",
    db: Session = Depends(get_db),
):
    """
    Register a test junkyard rep (for development only).

    Args:
        wa_number: WhatsApp number for testing.
        name: Name of the junkyard.
        db: Database session.

    Returns:
        Created JunkyardRep object.
    """
    from app.services import offers_service

    jyr = offers_service.create_or_update_jyr(
        db, wa_number=wa_number, yard_name=name, name=name
    )
    return {
        "id": jyr.id,
        "wa_number": jyr.wa_number,
        "yard_name": jyr.yard_name,
        "active": jyr.active,
    }


@router.get("/requests/{request_id}")
async def get_request_details(request_id: int, db: Session = Depends(get_db)):
    """
    Get full details of a request with offers (for testing).

    Args:
        request_id: Request ID.
        db: Database session.

    Returns:
        Request with associated offers and negotiations.
    """
    from app.services import requests_service, offers_service

    request = requests_service.get_request_by_id(db, request_id)
    if not request:
        return {"error": "Request not found"}

    offers = offers_service.get_offers_for_request(db, request)
    return {
        "request": {
            "id": request.id,
            "client_id": request.client_id,
            "car_make": request.car_make,
            "car_model": request.car_model,
            "part_description": request.part_description,
            "status": request.status,
            "created_at": request.created_at.isoformat(),
        },
        "offers": [
            {
                "id": o.id,
                "price": float(o.price) if o.price else None,
                "currency": o.currency,
                "condition": o.condition,
                "jyr_name": o.junkyard_rep.yard_name,
                "status": o.status,
            }
            for o in offers
        ],
    }


# TODO: Add more admin endpoints as needed:
# - GET /clients/{client_id} - Get client details
# - GET /offers/{offer_id} - Get offer details
# - POST /admin/reset - Reset database (dev only)
# - DELETE /requests/{request_id} - Delete request (admin only)
