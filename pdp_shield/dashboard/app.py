"""Serve the optional dashboard without changing the frozen API factory."""

import sqlite3
from hmac import compare_digest
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request, Security
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..detection import Detector
from ..gateway.app import _load_policies, create_app
from ..gateway.config import Settings
from ..gateway.provider import Provider
from ..gateway.transport import GatewayError
from .evidence import AuditMetadata, evaluation_view, policy_view, recent_events

STATIC = Path(__file__).with_name("static")
ASSETS = frozenset({"app.js", "offsets.mjs", "style.css", "shield.png"})
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; img-src 'self'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'self'"
)


def create_dashboard_app(
    settings: Settings | None = None, *, results_dir: Path | None = None,
    provider: Provider | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    if settings.token is None:
        raise ValueError("A dashboard session requires PDP_SHIELD_TOKEN.")
    token = settings.token.encode()
    results_dir = results_dir or Path("benchmarks/results")
    detector = Detector(max_chars=settings.max_body_bytes)
    app = create_app(settings, detector=detector, provider=provider)
    active, policies = _load_policies(settings, detector)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    bearer = HTTPBearer(auto_error=False)

    def require_auth(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
    ) -> None:
        if (
            credentials is None
            or len(request.headers.getlist("authorization")) != 1
            or not compare_digest(credentials.credentials.encode(), token)
        ):
            raise GatewayError(401, "UNAUTHORIZED")

    router = APIRouter(prefix="/v1/dashboard", dependencies=[Depends(require_auth)])

    @router.get("/policies")
    def policy_details() -> list[dict]:
        return [policy_view(policy, active) for _, policy in sorted(policies.items())]

    @router.get("/evaluation")
    def evaluation() -> dict:
        try:
            return evaluation_view(results_dir)
        except (OSError, ValueError, KeyError, TypeError, StopIteration):
            raise GatewayError(503, "EVALUATION_ARTIFACTS_UNAVAILABLE") from None

    @router.get("/audit")
    def audit() -> list[AuditMetadata]:
        try:
            return recent_events(settings.audit_path, settings.retention_days)
        except (OSError, ValueError, sqlite3.Error):
            raise GatewayError(503, "AUDIT_UNAVAILABLE") from None

    @app.get("/", include_in_schema=False)
    def dashboard_root() -> RedirectResponse:
        return RedirectResponse("/dashboard", status_code=307)

    @app.get("/dashboard", include_in_schema=False)
    def dashboard_shell() -> FileResponse:
        return FileResponse(STATIC / "index.html", headers={
            "Content-Security-Policy": CSP,
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
        })

    @app.get("/dashboard/assets/{asset}", include_in_schema=False)
    def dashboard_asset(asset: str) -> FileResponse:
        if asset not in ASSETS:
            raise GatewayError(404, "HTTP_ERROR")
        return FileResponse(STATIC / asset, headers={"X-Content-Type-Options": "nosniff"})

    app.include_router(router)
    return app
