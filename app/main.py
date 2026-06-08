import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.database import create_tables
from app.routers import auth, menu, orders, tables, reservations, inventory, reports
from app.routers.oauth import router as oauth_router
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ── Rate limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])


# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Restaurant API — creating tables...")
    await create_tables()
    logger.info("Database tables ready.")

    from app.scheduler import reminder_loop
    task = asyncio.create_task(reminder_loop())
    logger.info("Reminder scheduler started.")

    yield

    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    logger.info("Restaurant API shutdown complete.")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Restaurant Management System",
    description="Async REST API with JWT auth, OAuth2 (Google & Microsoft), email notifications, and RBAC.",
    version="4.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# ── Global exception handler ──────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred. Please try again later."},
    )


# ── CORS — must be registered before custom HTTP middleware ───────────────────
# In Starlette, middlewares execute in LIFO registration order. By adding CORS
# first (outermost layer), it handles OPTIONS preflight before any other
# middleware runs, preventing the 400 responses on preflight requests.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Security headers middleware (runs inside CORS layer) ──────────────────────
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    logger.debug("Incoming request: %s %s", request.method, request.url.path)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=()"
    logger.debug("Response: %s %s → %s", request.method, request.url.path, response.status_code)
    return response


# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router,         prefix="/auth",         tags=["Auth"])
app.include_router(oauth_router,        prefix="/auth",         tags=["OAuth2"])
app.include_router(menu.router,         prefix="/menu",         tags=["Menu"])
app.include_router(orders.router,       prefix="/orders",       tags=["Orders"])
app.include_router(tables.router,       prefix="/tables",       tags=["Tables"])
app.include_router(reservations.router, prefix="/reservations", tags=["Reservations"])
app.include_router(inventory.router,    prefix="/inventory",    tags=["Inventory"])
app.include_router(reports.router,      prefix="/reports",      tags=["Reports"])


# ── Serve frontend ────────────────────────────────────────────────────────────
# Serve the single-page frontend at / so it shares the same origin as the API,
# eliminating all CORS issues for the browser.
_FRONTEND = Path(__file__).parent.parent / "frontend" / "index.html"

@app.get("/", tags=["Frontend"])
async def serve_frontend():
    return FileResponse(_FRONTEND)

# Catch-all: return the SPA for any non-API path so client-side routing works
@app.get("/{full_path:path}", tags=["Frontend"], include_in_schema=False)
async def spa_fallback(full_path: str):
    # Don't intercept API or docs paths
    if full_path.startswith(("auth/", "menu/", "orders/", "tables/", "reservations/",
                              "inventory/", "reports/", "docs", "redoc", "openapi.json")):
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    return FileResponse(_FRONTEND)


@app.get("/api/health", tags=["Health"])
async def health_check():
    logger.debug("Health check endpoint called")
    return {"status": "ok", "message": "Restaurant API v4 is running"}
