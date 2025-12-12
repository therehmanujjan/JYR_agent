"""FastAPI application entry point."""

import logging

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.routers import webhook, admin
from app.llm_client import close_gemini_client
from app.whatsapp_client import close_whatsapp_client
from app.background import aggregate_offers_task, cleanup_stale_requests_task
from app.logging_config import configure_logging

# Configure logging
configure_logging()
logger = logging.getLogger(__name__)

# Load settings
settings = get_settings()

app = FastAPI(
    title="WhatsApp Auto Parts Broker",
    description="AI-powered WhatsApp broker for auto parts matching",
    version="0.1.0",
)


@app.on_event("startup")
async def startup_event():
    """Initialize on application startup."""
    logger.info("Application starting up...")
    logger.info(f"Debug mode: {settings.DEBUG}")
    logger.info(f"Database: {settings.DATABASE_URL.split('@')[1] if '@' in settings.DATABASE_URL else 'unknown'}")
    
    # TODO: Initialize APScheduler for background tasks
    # from apscheduler.schedulers.asyncio import AsyncIOScheduler
    # scheduler = AsyncIOScheduler()
    # scheduler.add_job(aggregate_offers_task, "interval", minutes=2)
    # scheduler.add_job(cleanup_stale_requests_task, "interval", minutes=5)
    # scheduler.start()
    # app.state.scheduler = scheduler
    # logger.info("Background tasks scheduled")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on application shutdown."""
    logger.info("Application shutting down...")
    await close_gemini_client()
    await close_whatsapp_client()
    
    # TODO: Shutdown scheduler if enabled
    # if hasattr(app.state, "scheduler"):
    #     app.state.scheduler.shutdown()
    #     logger.info("Background tasks stopped")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "debug": settings.DEBUG}


# Include routers
app.include_router(webhook.router, prefix="/webhook", tags=["webhook"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
