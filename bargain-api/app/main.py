from dotenv import load_dotenv
load_dotenv()  # export .env into os.environ for os.getenv callers (cron secret, scrape gates)

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.routers import media
from app.routers import auth, messages, standing, warehouse, watchlist, waitlist, arbitrage, subscriptions, coupons, notifications, affiliate, community, gamification, seller, referrals, resale, newsletter, pinterest, properties, contact, listings, dashboard, ai, crm, feedback, dropship, dropship_ai, price_alerts, extension, marketplace, marketplace_orders, marketplace_auctions
from app.routers.alerts import router as alerts_router, scheduler_router

# WebAuthn (passkeys) is optional — requires python-webauthn package
try:
    from app.routers import webauthn
    _HAS_WEBAUTHN = True
except ImportError:
    _HAS_WEBAUTHN = False
from app.services.scheduler import scheduler
from app.core.config import settings

import asyncio
import os
app = FastAPI(
    title="BargainHuntrs API",
    description="Arbitrage intelligence platform API",
    version="0.1.0",
    # Disable docs in production to reduce attack surface
    docs_url=None if os.getenv("ENVIRONMENT", "production") == "production" else "/docs",
    redoc_url=None if os.getenv("ENVIRONMENT", "production") == "production" else "/redoc",
    openapi_url=None if os.getenv("ENVIRONMENT", "production") == "production" else "/openapi.json",
)

# Add CORS middleware — fail fast if ALLOWED_ORIGINS is misconfigured (no wildcard fallback)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security headers on all responses
@app.middleware("HTTP")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response

# Request body size limit (1MB) for non-file-upload endpoints
@app.middleware("HTTP")
async def limit_request_size(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH"):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > 1_000_000:  # 1MB
            return JSONResponse(status_code=413, content={"detail": "Request too large"})
    return await call_next(request)

app.include_router(auth.router)
if _HAS_WEBAUTHN:
    app.include_router(webauthn.router)
app.include_router(watchlist.router)
app.include_router(waitlist.router)
app.include_router(arbitrage.router)
app.include_router(subscriptions.router)
app.include_router(coupons.router)
app.include_router(notifications.router)
app.include_router(affiliate.router)
app.include_router(alerts_router)
app.include_router(scheduler_router)
app.include_router(community.router)
app.include_router(gamification.router)
app.include_router(seller.router)
app.include_router(media.router)
app.include_router(referrals.router)
app.include_router(resale.router)
app.include_router(newsletter.router)
app.include_router(pinterest.router)
app.include_router(properties.router)
app.include_router(listings.router)
app.include_router(dashboard.router)
app.include_router(contact.router)
app.include_router(ai.router)
app.include_router(crm.router)
app.include_router(marketplace.router)
app.include_router(marketplace_orders.router)
app.include_router(marketplace_auctions.router)
app.include_router(messages.router)
app.include_router(standing.router)
app.include_router(warehouse.router)
app.include_router(feedback.router)
app.include_router(dropship.router)
app.include_router(dropship_ai.router)
app.include_router(price_alerts.router)
app.include_router(extension.pairing_router)
app.include_router(extension.router)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch unhandled exceptions, log them, and return a JSON 500 with CORS headers."""
    import logging
    import traceback
    logging.error("Unhandled exception: %s", exc)
    logging.error(traceback.format_exc())

    # Ensure CORS headers are present so the browser can read the error response
    # instead of surfacing a generic CORS/network failure.
    origin = request.headers.get("origin", "")
    headers: dict[str, str] = {}
    if origin in settings.ALLOWED_ORIGINS:
        headers["access-control-allow-origin"] = origin
        headers["access-control-allow-credentials"] = "true"
        headers["vary"] = "Origin"

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
        headers=headers,
    )


async def _self_ping_loop():
    """Ping our own public /health URL on an interval.

    Render's free plan spins a service down after ~15 min without inbound
    traffic; the next request then hits a ~50-90s cold start and short-timeout
    health probes report 000/"down" even though the service is fine. An inbound
    request through the public URL resets the idle timer, so this keeps the
    service warm. Runs only on Render (RENDER env var auto-set) — never in
    local dev or tests. Disable by setting SELF_PING_URL="".
    """
    import asyncio
    import httpx

    interval = max(1, settings.SELF_PING_INTERVAL_MINUTES) * 60
    url = settings.SELF_PING_URL
    while True:
        try:
            await asyncio.sleep(interval)
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(url)
                print(f"[KeepAlive] self-ping {url} -> {resp.status_code}")
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[KeepAlive] self-ping failed: {e}")


@app.on_event("startup")
async def startup_event():
    """Start the background scanner on app startup if AUTO_SCAN is enabled."""
    # Security: fail fast if SECRET_KEY is missing or too short (skip in test mode)
    if os.getenv("ENVIRONMENT") != "test" and os.getenv("PYTEST_CURRENT_TEST") is None:
        if not settings.SECRET_KEY or len(settings.SECRET_KEY) < 32:
            raise RuntimeError(
                "SECRET_KEY must be set to a strong random value (>=32 chars) "
                "via environment variable. Generate with: "
                "python -c \"import secrets; print(secrets.token_urlsafe(64))\""
            )

    # Privacy schema patch: users.nickname column + backfill, plus scrub of
    # any email addresses already stored in public author_name fields.
    # Must run before serving requests — User model maps the column.
    try:
        from app.db.session import SessionLocal, ensure_privacy_schema, ensure_auth_session_schema, ensure_password_reset_schema, ensure_alert_indexes, ensure_push_device_schema, ensure_webauthn_schema, ensure_price_drop_schema, ensure_store_watch_schema, ensure_extension_schema, ensure_bolo_schema, ensure_marketplace_schema, ensure_marketplace_orders_schema, ensure_auction_schema
        with SessionLocal() as _db:
            ensure_privacy_schema(_db)
            ensure_auth_session_schema(_db)
            ensure_password_reset_schema(_db)
            ensure_alert_indexes(_db)
            ensure_push_device_schema(_db)
            ensure_webauthn_schema(_db)
            ensure_price_drop_schema(_db)
            ensure_store_watch_schema(_db)
            ensure_extension_schema(_db)
            ensure_marketplace_schema(_db)
            ensure_marketplace_orders_schema(_db)
            ensure_auction_schema(_db)
            ensure_bolo_schema(_db)
        print("[Startup] privacy schema patch applied (users.nickname + author_name scrub)")
    except Exception as e:
        print(f"[Startup] privacy schema patch failed (non-fatal): {e}")

    # The scheduler is single-instance by design: the oracle box is the prod
    # worker (scrapes, Buffer posts, digests). The Render service serves the
    # same DB but must never double-fire — two schedulers would duplicate
    # scraper traffic AND double-post to Buffer. On Render the scheduler
    # stays off unless explicitly opted back in via SCHEDULER_ON_RENDER=true.
    if settings.AUTO_SCAN and (
        not os.getenv("RENDER") or os.getenv("SCHEDULER_ON_RENDER") == "true"
    ):
        scheduler.start()
        print(f"[Startup] Auto-scan enabled — scheduler started (interval: {settings.SCAN_INTERVAL_MINUTES}min)")
    else:
        print("[Startup] Auto-scan disabled — scheduler not started")

    if os.getenv("RENDER") and settings.SELF_PING_URL:
        app.state._keepalive_task = asyncio.create_task(_self_ping_loop())
        print(f"[Startup] Keep-alive self-ping enabled (every {settings.SELF_PING_INTERVAL_MINUTES}min -> {settings.SELF_PING_URL})")


@app.on_event("shutdown")
async def shutdown_event():
    """Stop the background scanner on app shutdown."""
    task = getattr(app.state, "_keepalive_task", None)
    if task and not task.done():
        task.cancel()
    if scheduler.is_running:
        scheduler.stop()
        print("[Shutdown] Scheduler stopped")


@app.get("/")
async def root():
    return {
        "message": "BargainHuntrs API",
        "version": "0.2.0",
        "status": "operational",
        "deploy_id": "bcrypt-fix-2026-07-08"
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
