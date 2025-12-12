"""Background tasks for offer aggregation and state management."""

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.services import offers_service, requests_service
from app.whatsapp_client import get_whatsapp_client

logger = logging.getLogger(__name__)


async def aggregate_offers_task():
    """
    Background task: Periodically find requests with collected offers and aggregate them.

    Flow:
    1. Find requests in COLLECTING_OFFERS status older than 5 minutes with ≥1 pending offer
    2. Collect offers
    3. Format summary (numbered list with price, condition, JYR name)
    4. Send summary to client
    5. Update request status to NEGOTIATING
    6. Schedule JYRs to be notified that client is reviewing

    This task is designed to run periodically (every 1-2 minutes) via APScheduler
    or similar background job handler.

    Returns:
        dict with summary of processed requests.
    """
    db = SessionLocal()
    whatsapp = get_whatsapp_client()
    processed = {"success": 0, "failed": 0}

    try:
        # Find stale COLLECTING_OFFERS requests (>5 minutes old)
        stale_requests = requests_service.get_stale_collecting_offers_requests(db, minutes=5)
        logger.info(f"Found {len(stale_requests)} stale requests for aggregation")

        for request in stale_requests:
            try:
                # Check if there are pending offers
                pending_offers = offers_service.get_pending_offers_for_request(db, request)
                if not pending_offers:
                    logger.debug(f"Request {request.id} has no pending offers, skipping")
                    continue

                logger.info(f"Aggregating {len(pending_offers)} offers for request {request.id}")

                # Build offers summary
                offers_list = "\n".join(
                    [
                        f"• Option {i+1} (ID: {o.id}): ${o.price} {o.currency}\n"
                        f"  From: {o.junkyard_rep.yard_name or 'Junkyard'}\n"
                        f"  Condition: {o.condition or 'not specified'}\n"
                        f"  Mileage: {o.mileage or 'unknown'} miles\n"
                        f"  Warranty: {o.warranty or 'none'}"
                        for i, o in enumerate(pending_offers)
                    ]
                )

                summary_msg = (
                    f"Great news! We found {len(pending_offers)} offer(s) for your part:\n\n"
                    f"{offers_list}\n\n"
                    f"Reply with:\n"
                    f"• 'Option 1' to accept\n"
                    f"• 'Option 1: $200' to counter-offer\n"
                    f"• 'Cancel' to cancel\n"
                    f"• Or ask any questions!"
                )

                # Send to client
                client_wa = request.client.wa_number
                success = await whatsapp.send_text_message(client_wa, summary_msg)
                if success:
                    # Update request status to NEGOTIATING
                    requests_service.update_request_status(db, request, "NEGOTIATING")
                    processed["success"] += 1
                    logger.info(f"Successfully aggregated offers for request {request.id}")
                else:
                    processed["failed"] += 1
                    logger.error(f"Failed to send offer summary to client {client_wa}")

            except Exception as e:
                processed["failed"] += 1
                logger.error(f"Error processing request {request.id}: {e}", exc_info=True)

        logger.info(f"Aggregation task completed: {processed}")
        return processed

    except Exception as e:
        logger.error(f"Error in aggregate_offers_task: {e}", exc_info=True)
        return {"error": str(e)}

    finally:
        db.close()


async def cleanup_stale_requests_task():
    """
    Background task: Cancel requests that have been in COLLECTING_OFFERS for too long (>30 min).

    This prevents zombie requests from lingering indefinitely.

    Returns:
        dict with count of cleaned up requests.
    """
    db = SessionLocal()
    whatsapp = get_whatsapp_client()
    cleaned = 0

    try:
        # Find very old COLLECTING_OFFERS requests (>30 minutes)
        from datetime import timedelta

        threshold = datetime.utcnow() - timedelta(minutes=30)

        stale_requests = (
            db.query(requests_service.Request)
            .filter(
                requests_service.Request.status == "COLLECTING_OFFERS",
                requests_service.Request.created_at <= threshold,
            )
            .all()
        )

        for request in stale_requests:
            try:
                requests_service.update_request_status(db, request, "CANCELLED")
                msg = (
                    "Your request has expired (no offers received).\n"
                    "Feel free to start a new request."
                )
                await whatsapp.send_text_message(request.client.wa_number, msg)
                cleaned += 1
                logger.info(f"Cleaned up request {request.id}")
            except Exception as e:
                logger.error(f"Error cleaning up request {request.id}: {e}")

        logger.info(f"Cleanup task completed: {cleaned} requests cancelled")
        return {"cleaned": cleaned}

    except Exception as e:
        logger.error(f"Error in cleanup_stale_requests_task: {e}", exc_info=True)
        return {"error": str(e)}

    finally:
        db.close()
