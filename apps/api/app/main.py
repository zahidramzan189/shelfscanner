from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import admin, assistant, auth, books, discovery, library, notifications, scanner, system, users
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.models import ApiRequestLog

settings = get_settings()
settings.check_production()
configure_logging(settings.log_level, settings.log_json)
log = logging.getLogger("app.request")

app = FastAPI(
    title="ShelfScanner API",
    version="1.0.0",
    description="AI-powered book recognition, discovery and personal library API.",
    docs_url=f"{settings.api_prefix}/docs",
    redoc_url=f"{settings.api_prefix}/redoc",
    openapi_url=f"{settings.api_prefix}/openapi.json",
)
install_error_handlers(app)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Content-Type", "X-CSRF-Token"])


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    t0 = time.perf_counter()
    response = await call_next(request)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.cookie_secure:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    if path and not path.startswith(settings.api_prefix):
        path = settings.api_prefix + path  # route templates may be router-relative
    if path and not path.endswith(("/health", "/health/ready")) and "/files/" not in path:
        try:  # API usage statistics (route templates only — never raw paths with IDs or query strings)
            with SessionLocal() as db:
                db.add(ApiRequestLog(method=request.method, route=path[:160], status_code=response.status_code,
                                     latency_ms=ms, user_id=getattr(request.state, "user_id", None)))
                db.commit()
        except Exception:
            log.debug("could not record api usage", exc_info=True)
    log.info("%s %s %s %.1fms", request.method, path or request.url.path, response.status_code, ms,
             extra={"request_id": request.state.request_id, "status": response.status_code, "ms": ms})
    return response


for r in (system, auth, users, books, scanner, library, discovery, assistant, notifications, admin):
    app.include_router(r.router, prefix=settings.api_prefix)

if settings.environment == "test" and settings.email_backend == "memory":
    from app.api.v1 import testing
    app.include_router(testing.router, prefix=settings.api_prefix)
