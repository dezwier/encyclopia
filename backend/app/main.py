from __future__ import annotations

import lfd_errors
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from lfd_api import RateLimit, Rule, bearer_user
from lfd_app_check import AppCheck

from app.api.v1.router import router
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.core.security import decode_access_token
from app.model_registry import register_models


def create_app() -> FastAPI:
    register_models()
    settings = get_settings()
    configure_logging()
    lfd_errors.init(settings.sentry_dsn, app="encyclopia-api", environment=settings.environment)
    app = FastAPI(title="Adaptive Mastery", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request limits per caller (learnfromdata shared/api/SPEC.md); inside CORS so a 429 keeps its headers.
    app.add_middleware(
        RateLimit,
        default=Rule("", 300, 60),
        rules=[
            Rule("/api/v1/auth/firebase", 30),
            Rule("/api/v1/me/photo", 30),
            Rule("/api/v1/analytics/events", 60),  # batches of events from the phone
        ],
        key=bearer_user(decode_access_token),
    )

    # Firebase App Check (learnfromdata shared/app_check/SPEC.md): every app request is counted
    # (valid, missing, invalid; search "App Check" in the logs). With APP_CHECK_ENFORCE=1 the
    # paths that cost money or store files answer 403 without a valid token.
    prefix = settings.api_v1_prefix
    app.add_middleware(
        AppCheck,
        enforce=[
            f"POST {prefix}/knowledge/focus",  # AI: a new topic map
            f"POST {prefix}/knowledge/nodes/*/content",  # AI: packs and quizzes
            f"POST,PUT {prefix}/knowledge/nodes/*/image",  # AI image, or an upload
            f"POST,PUT {prefix}/knowledge/nodes/*/packs/*/image",
            f"PUT {prefix}/me/photo",  # profile photo upload
        ],
        # Called by something other than the app: the platform's usage charts (own key) and the
        # shared admin pages on the web admin.
        exempt=[f"{prefix}/internal", f"{prefix}/admin/lfd"],
    )

    @app.exception_handler(AppError)
    def app_error(_request: Request, exc: AppError) -> JSONResponse:
        retry_after = exc.details.get("retry_after")
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "details": exc.details},
            headers={"Retry-After": str(retry_after)} if retry_after is not None else None,
        )

    @app.exception_handler(RequestValidationError)
    def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"code": "VALIDATION_ERROR", "message": "Request validation failed", "details": {"errors": exc.errors()}},
        )

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    app.include_router(router, prefix=settings.api_v1_prefix)
    # The shared admin pages, Users and Ops (learnfromdata shared/admin/SPEC.md).
    from app.features.admin.api import router as lfd_admin_router

    app.include_router(lfd_admin_router, prefix=f"{settings.api_v1_prefix}/admin/lfd", tags=["admin"])
    # Daily LLM usage for the learnfromdata platform's charts (LFD_USAGE_KEY).
    from lfd_llm.router import usage_router

    from app.features.platform.llm import get_llm

    app.include_router(usage_router(get_llm().store, app="encyclopia"), prefix=settings.api_v1_prefix)
    return app


app = create_app()
