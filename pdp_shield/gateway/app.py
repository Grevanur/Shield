"""FastAPI application factory for local privacy enforcement."""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request, Security
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from ..detection import Detector
from ..policy import Action, Policy, load_policy
from .audit import AuditEvent, AuditStore
from .config import Settings
from .inspection import Inspection
from .provider import MockProvider, Provider
from .schemas import (
    AnalysisResponse,
    ChatRequest,
    ChatResponse,
    Choice,
    CompletionMessage,
    ErrorResponse,
    PolicySummary,
    SanitizeResponse,
    ServiceStatus,
    TextRequest,
)
from .transport import GatewayError, PrivateTransport, _error_response

_ERRORS = {
    status: {"model": ErrorResponse} for status in (400, 401, 403, 408, 413, 415, 422, 503, 504)
}


def _load_policies(settings: Settings, detector: Detector) -> tuple[Policy, dict[str, Policy]]:
    policies: dict[str, Policy] = {}
    for path in sorted(settings.policy_directory.glob("*.yaml")):
        policy = load_policy(path, known_entities=detector.entity_types)
        if policy.policy_id in policies:
            raise ValueError("Duplicate configured policy ID")
        policies[policy.policy_id] = policy
    active = policies.get(settings.policy_id)
    if active is None or active.destination != settings.destination:
        raise ValueError("Active policy is missing or has the wrong configured destination")
    return active, policies


def _event(
    request: Request, inspection: Inspection, action: Action, reason_codes: tuple[str, ...],
) -> AuditEvent:
    return AuditEvent(
        request.state.request_id, inspection.policy.policy_id, inspection.policy.version,
        dict(inspection.counts), action, reason_codes, inspection.detection_ms,
        inspection.destination,
    )


def _reject(reason_codes: tuple[str, ...]) -> GatewayError:
    if "OUTBOUND_SIZE_LIMIT" in reason_codes:
        return GatewayError(413, *reason_codes)
    if any(
        reason.endswith("_FAILED") or reason == "DESTINATION_MISMATCH" for reason in reason_codes
    ):
        return GatewayError(503, *reason_codes)
    return GatewayError(403, *reason_codes)


def create_app(
    settings: Settings | None = None, *, detector: Detector | None = None,
    provider: Provider | None = None,
) -> FastAPI:
    settings = settings if settings is not None else Settings.from_env()
    detector = detector if detector is not None else Detector(max_chars=settings.max_body_bytes)
    provider = provider if provider is not None else MockProvider()
    active, policies = _load_policies(settings, detector)
    audit = AuditStore(settings.audit_path, settings.retention_days)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            await run_in_threadpool(audit.initialize)
            await run_in_threadpool(detector.scan, "", enabled=active.enabled_recognizers)
        except Exception:
            raise RuntimeError("Gateway dependency initialization failed") from None
        app.state.initialized = True
        try:
            yield
        finally:
            app.state.initialized = False

    app = FastAPI(
        title="PDP Shield", version="1.1.0rc4", lifespan=lifespan, redirect_slashes=False,
        docs_url=None, redoc_url=None,
    )
    app.state.initialized = False
    app.add_middleware(
        PrivateTransport, max_bytes=settings.max_body_bytes, timeout=settings.body_timeout_seconds,
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, _: RequestValidationError) -> JSONResponse:
        error = GatewayError(422, "INVALID_REQUEST_SCHEMA")
        return _error_response(request.state.request_id, error)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        error = GatewayError(exc.status_code, "HTTP_ERROR")
        return _error_response(request.state.request_id, error)

    bearer = HTTPBearer(auto_error=False)

    def require_auth(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
    ) -> None:
        if settings.token is None:
            return
        if (
            credentials is None
            or len(request.headers.getlist("authorization")) != 1
            or not compare_digest(credentials.credentials.encode(), settings.token.encode())
        ):
            raise GatewayError(401, "UNAUTHORIZED")

    router = APIRouter(prefix="/v1", dependencies=[Depends(require_auth)], responses=_ERRORS)

    def session(request: Request) -> Inspection:
        if not request.app.state.initialized:
            raise GatewayError(503, "GATEWAY_NOT_READY")
        return Inspection(detector, active, settings.destination)

    def record(event: AuditEvent, *, pending: bool = False) -> None:
        try:
            audit.record(event, provider_pending=pending)
        except Exception:
            raise GatewayError(503, "AUDIT_UNAVAILABLE") from None

    @app.get("/health")
    def health() -> ServiceStatus:
        return ServiceStatus(status="ok")

    @app.get("/ready", responses={503: _ERRORS[503]})
    def ready(request: Request) -> ServiceStatus:
        if not request.app.state.initialized:
            raise GatewayError(503, "GATEWAY_NOT_READY")
        try:
            audit.ready()
        except Exception:
            raise GatewayError(503, "AUDIT_UNAVAILABLE") from None
        return ServiceStatus(status="ready")

    @router.get("/policies")
    def list_policies() -> list[PolicySummary]:
        return [
            PolicySummary(
                policy_id=policy.policy_id, version=policy.version, destination=policy.destination,
                active=policy is active,
            )
            for policy in sorted(policies.values(), key=lambda item: item.policy_id)
        ]

    @router.post("/analyze")
    def analyze(request: Request, data: TextRequest) -> AnalysisResponse:
        inspection = session(request)
        try:
            findings = inspection.analyze(data.text)
        except Exception:
            reasons = ("INPUT_INSPECTION_FAILED",)
            record(_event(request, inspection, Action.BLOCK, reasons))
            raise _reject(reasons) from None
        record(_event(request, inspection, Action.ALLOW, ("ANALYSIS_ONLY",)))
        return AnalysisResponse(request_id=request.state.request_id, findings=findings)

    @router.post("/sanitize")
    def sanitize(request: Request, data: TextRequest) -> SanitizeResponse:
        inspection = session(request)
        result = inspection.prepare_text(data.text, max_outbound_bytes=settings.max_body_bytes)
        record(_event(request, inspection, result.action, result.reason_codes))
        if result.action == Action.BLOCK or result.text is None:
            raise _reject(result.reason_codes)
        return SanitizeResponse(
            request_id=request.state.request_id, action=result.action,
            reason_codes=result.reason_codes, text=result.text,
        )

    @router.post("/chat/completions")
    async def chat(request: Request, data: ChatRequest) -> ChatResponse:
        inspection = session(request)
        prepared = await run_in_threadpool(
            inspection.prepare_chat, data, max_outbound_bytes=settings.max_body_bytes,
        )
        event = _event(request, inspection, prepared.action, prepared.reason_codes)
        if prepared.action == Action.BLOCK or prepared.payload is None:
            await run_in_threadpool(record, event)
            raise _reject(prepared.reason_codes)

        await run_in_threadpool(record, event, pending=True)
        failure = None
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                reply = await provider.complete(prepared.payload)
                if type(reply) is not str:
                    raise ValueError("Invalid provider reply")
                reply.encode("utf-8")
        except TimeoutError:
            failure = GatewayError(504, "PROVIDER_TIMEOUT")
        except Exception:
            failure = GatewayError(503, "PROVIDER_FAILED")

        try:
            status = "succeeded" if failure is None else "failed"
            reason = failure.reason_codes[0] if failure else None
            await run_in_threadpool(audit.finish_provider, event, status, reason)
        except Exception:
            raise GatewayError(503, "AUDIT_UNAVAILABLE") from None
        if failure is not None:
            raise failure
        return ChatResponse(
            id="chatcmpl-" + request.state.request_id, created=int(time.time()),
            choices=[Choice(message=CompletionMessage(content=reply))],
        )

    app.include_router(router)
    return app
