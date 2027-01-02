from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.core.config import Settings, get_settings
from app.core.rate_limit import RateLimiter
from app.routes import (
    admin,
    auth,
    backtests,
    decisions,
    live,
    macro,
    market,
    positioning,
    studio,
    taxonomy,
)
from app.stores.db import get_engine
from app.stores.migrate import upgrade_to_head

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.auto_migrate:
            upgrade_to_head(get_engine())
        yield

    app = FastAPI(
        lifespan=lifespan,
        title="QuFin API",
        version="0.1.0",
        description=(
            "Research and decision-support data for FX, metals, energy and crypto. "
            "Not investment advice."
        ),
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )
    app.state.settings = settings
    app.state.auth_limiter = RateLimiter(
        settings.auth_rate_limit, settings.auth_rate_window_seconds
    )

    @app.middleware("http")
    async def reject_cross_site_writes(request: Request, call_next):
        # CSRF defence in depth on top of SameSite=Lax cookies and the CORS preflight:
        # a browser always sends Origin on cross-origin writes, so refuse unknown ones.
        origin = request.headers.get("origin")
        if (
            request.method in UNSAFE_METHODS
            and origin is not None
            and origin not in settings.cors_origins
        ):
            return JSONResponse({"detail": "Origin not allowed"}, status_code=403)
        return await call_next(request)

    # The series list is 5 MB of JSON and shrinks to a tenth; the live feed is left as it is.
    app.add_middleware(GZipMiddleware, minimum_size=10_000)

    # Added after the origin check, so it wraps it and the 403s carry CORS headers too.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Last-Event-ID"],  # the live feed's resume
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router)
    app.include_router(market.router)
    app.include_router(macro.router)
    app.include_router(taxonomy.router)
    app.include_router(live.router)
    app.include_router(studio.router)
    app.include_router(positioning.router)
    app.include_router(backtests.router)
    app.include_router(decisions.router)
    app.include_router(admin.router)
    return app


app = create_app()
