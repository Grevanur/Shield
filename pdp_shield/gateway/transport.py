"""Bounded JSON transport and privacy-safe ASGI error handling."""

import asyncio
import json
import re
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_LENGTH = re.compile(r"[0-9]{1,20}")


class GatewayError(Exception):
    def __init__(self, status: int, *reason_codes: str) -> None:
        super().__init__()
        self.status = status
        self.reason_codes = reason_codes


def _error_response(request_id: str, error: GatewayError) -> JSONResponse:
    headers = {"Cache-Control": "no-store", "X-Request-ID": request_id}
    if error.status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    return JSONResponse(
        {"request_id": request_id, "reason_codes": list(error.reason_codes)},
        status_code=error.status, headers=headers,
    )


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise ValueError("Non-finite JSON number")


class PrivateTransport:
    def __init__(self, app: ASGIApp, *, max_bytes: int, timeout: float) -> None:
        self._app = app
        self._max_bytes = max_bytes
        self._timeout = timeout

    async def _read(self, headers: Headers, receive: Receive) -> bytes | None:
        content_type = headers.getlist("content-type")
        if len(content_type) != 1 or content_type[0].split(";", 1)[0].strip() != "application/json":
            raise GatewayError(415, "JSON_REQUIRED")
        encodings = headers.getlist("content-encoding")
        if encodings and encodings != ["identity"]:
            raise GatewayError(415, "CONTENT_ENCODING_UNSUPPORTED")

        lengths = headers.getlist("content-length")
        declared = None
        if lengths:
            if len(lengths) != 1 or not _LENGTH.fullmatch(lengths[0]):
                raise GatewayError(400, "INVALID_CONTENT_LENGTH")
            declared = int(lengths[0])
            if declared > self._max_bytes:
                raise GatewayError(413, "REQUEST_TOO_LARGE")

        body = bytearray()
        try:
            async with asyncio.timeout(self._timeout):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return None
                    chunk = message.get("body", b"")
                    if len(body) + len(chunk) > self._max_bytes:
                        raise GatewayError(413, "REQUEST_TOO_LARGE")
                    body.extend(chunk)
                    if not message.get("more_body", False):
                        break
        except TimeoutError:
            raise GatewayError(408, "REQUEST_BODY_TIMEOUT") from None

        if declared is not None and declared != len(body):
            raise GatewayError(400, "INVALID_CONTENT_LENGTH")
        try:
            json.loads(
                body.decode("utf-8"), object_pairs_hook=_unique_keys,
                parse_constant=_reject_constant,
            )
        except (ValueError, RecursionError):
            raise GatewayError(400, "INVALID_JSON") from None
        return bytes(body)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        request_id = uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = False

        async def private_send(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["Cache-Control"] = "no-store"
            await send(message)

        try:
            downstream = receive
            if scope["path"].startswith("/v1/"):
                if scope["query_string"]:
                    raise GatewayError(400, "QUERY_PARAMETERS_UNSUPPORTED")
                if scope["method"] == "POST":
                    body = await self._read(Headers(scope=scope), receive)
                    if body is None:
                        return

                    async def replay() -> Message:
                        nonlocal body
                        if body is None:
                            return await receive()
                        message = {"type": "http.request", "body": body, "more_body": False}
                        body = None
                        return message

                    downstream = replay
            await self._app(scope, downstream, private_send)
        except Exception as exc:
            if not started:
                error = (
                    exc if isinstance(exc, GatewayError) else GatewayError(503, "GATEWAY_FAILED")
                )
                await _error_response(request_id, error)(scope, receive, send)
