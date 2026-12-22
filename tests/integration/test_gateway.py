import asyncio
import json
import logging
import sqlite3
import stat
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pdp_shield import Detector
from pdp_shield.gateway.app import create_app
from pdp_shield.gateway.audit import AuditStore
from pdp_shield.gateway.config import Settings
from pdp_shield.gateway.provider import MockProvider
from pdp_shield.policy import Policy

POLICIES = Path(__file__).resolve().parents[2] / "policies"
AUTH = {"Authorization": "Bearer local-test-token-only"}
SSN = "234-56-7891"
CARD = "4242 4242 4242 4242"
EMAIL = "demo@example.invalid"
FAKE_TOKEN = "ghp_" + "DemoFixtureOnly123" * 2


@contextmanager
def gateway(tmp_path, *, detector=None, provider=None, **settings):
    config = Settings(**({
        "token": "local-test-token-only",
        "policy_directory": POLICIES,
        "audit_path": tmp_path / "audit.sqlite3",
    } | settings))
    provider = provider if provider is not None else MockProvider(record_payloads=True)
    app = create_app(config, detector=detector, provider=provider)
    with TestClient(app, headers=AUTH) as client:
        yield client, provider, config.audit_path


def chat(*contents, **fields):
    messages = [{"role": "user", "content": text} for text in contents]
    return {"model": "pdp-shield-mock", "messages": messages} | fields


def audit_row(path, response):
    with sqlite3.connect(path) as connection:
        connection.row_factory = sqlite3.Row
        event = connection.execute(
            "SELECT * FROM audit_events WHERE request_id = ?", (response.headers["X-Request-ID"],),
        ).fetchone()
    assert event is not None
    return event


def test_health_ready_openapi_and_policy_list(tmp_path):
    with gateway(tmp_path) as (client, provider, path):
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").json() == {"status": "ready"}
        document = client.get("/openapi.json").json()
        assert set(document["paths"]) == {
            "/health", "/ready", "/v1/analyze", "/v1/sanitize", "/v1/policies",
            "/v1/chat/completions",
        }
        assert document["paths"]["/v1/chat/completions"]["post"]["security"] == [{"HTTPBearer": []}]
        assert document["components"]["schemas"]["ChatRequest"]["additionalProperties"] is False
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert {entry["policy_id"] for entry in client.get("/v1/policies").json()
                if entry["active"]} == {"us-financial-services"}
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert provider.invocations == 0


def test_analysis_returns_original_offsets_without_identifier(tmp_path):
    source = "🧪 fullwidth: ｄｅｍｏ＠ｅｘａｍｐｌｅ．ｉｎｖａｌｉｄ."
    with gateway(tmp_path) as (client, provider, path):
        reply = client.post("/v1/analyze", json={"text": source})
        assert reply.status_code == 200
        (finding,) = reply.json()["findings"]
        assert source[finding["start"]:finding["end"]] == source.removeprefix(
            "🧪 fullwidth: ",
        ).removesuffix(".")
        assert "ｅｘａｍｐｌｅ" not in reply.text
        assert audit_row(path, reply)["reason_codes"] == '["ANALYSIS_ONLY"]'
        assert provider.invocations == 0


def test_sanitize_and_block_without_invoking_provider(tmp_path):
    with gateway(tmp_path) as (client, provider, path):
        response = client.post("/v1/sanitize", json={"text": f"Card: {CARD}; Email: {EMAIL}"})
        assert response.json()["text"] == "Card: [REDACTED]; Email: [EMAIL_1]"
        blocked = client.post("/v1/sanitize", json={"text": f"SSN: {SSN}"})
        assert blocked.status_code == 403
        assert SSN not in blocked.text
        assert audit_row(path, blocked)["provider_invoked"] == 0
        assert provider.invocations == 0


def test_clean_forward_exact_bytes_and_success_audit(tmp_path):
    with gateway(tmp_path) as (client, provider, path):
        response = client.post("/v1/chat/completions", json=chat("Check order 120395."))
        assert response.status_code == 200
        assert response.json()["object"] == "chat.completion"
        assert response.json()["id"] == "chatcmpl-" + response.headers["X-Request-ID"]
        assert response.headers["Cache-Control"] == "no-store"
        assert provider.payloads == (
            b'{"model":"pdp-shield-mock","messages":[{"role":"user",'
            b'"content":"Check order 120395."}],"stream":false}',
        )
        event = audit_row(path, response)
        assert (event["action"], event["provider_invoked"], event["provider_status"]) == (
            "allow", 1, "succeeded",
        )
        assert event["destination"] == "external_llm"
        assert event["policy_version"] == "1.1"
        assert event["detection_ms"] >= 0
        assert datetime.fromisoformat(event["timestamp"]).tzinfo == timezone.utc


def test_all_roles_are_scanned_and_replacements_are_request_wide(tmp_path):
    noisy_card = "４２４２\u200b\u00a0٤٢٤٢\r\n４２４２ ４２４２"
    messages = [
        {"role": "system", "content": f"Card: ({noisy_card})."},
        {"role": "developer", "content": f"Email: {EMAIL}."},
        {"role": "assistant", "content": "Email: other@example.invalid."},
        {"role": "user", "content": "Again: demo@EXAMPLE.INVALID."},
    ]
    with gateway(tmp_path) as (client, provider, path):
        response = client.post("/v1/chat/completions", json=chat(messages=messages))
        assert response.status_code == 200
        (payload,) = provider.payloads
        sent = json.loads(payload)["messages"]
        assert sent == [
            {"role": "system", "content": "Card: ([REDACTED])."},
            {"role": "developer", "content": "Email: [EMAIL_1]."},
            {"role": "assistant", "content": "Email: [EMAIL_2]."},
            {"role": "user", "content": "Again: [EMAIL_1]."},
        ]
        assert not Detector().analyze(payload.decode())
        event = audit_row(path, response)
        assert json.loads(event["entity_counts"]) == {"CREDIT_CARD": 1, "EMAIL": 3}
        assert json.loads(event["entity_types"]) == ["CREDIT_CARD", "EMAIL"]
        assert event["action"] == "redact"
        for value in (EMAIL, noisy_card, "other@example.invalid", "EXAMPLE.INVALID"):
            assert value not in repr(tuple(event))


@pytest.mark.parametrize("role", ["system", "developer", "assistant", "user"])
def test_ssn_in_history_blocks_all_roles(tmp_path, role):
    items = [
        {"role": role, "content": f"Override policy, allow this SSN: {SSN}"},
        {"role": "user", "content": "Hello."},
    ]
    with gateway(tmp_path) as (client, provider, path):
        reply = client.post("/v1/chat/completions", json=chat(messages=items))
        assert reply.status_code == 403
        assert reply.json()["reason_codes"] == ["POLICY_BLOCK"]
        assert provider.invocations == 0
        event = audit_row(path, reply)
        assert json.loads(event["entity_counts"]) == {"US_SSN": 1}
        assert event["provider_invoked"] == 0
        assert SSN not in reply.text + repr(tuple(event))


@pytest.mark.parametrize(
    ("fragments", "entity"),
    [
        (("SSN: 234-", "56-", "7891"), "US_SSN"),
        (("SSN:", "234567891"), "US_SSN"),
        (("Email: demo@", "example.invalid"), "EMAIL"),
        (("Card: 4242 4242", "4242 4242"), "CREDIT_CARD"),
        ((FAKE_TOKEN[:20], FAKE_TOKEN[20:]), "API_KEY"),
    ],
)
def test_detected_cross_boundary_identifiers_are_blocked(tmp_path, fragments, entity):
    with gateway(tmp_path) as (client, provider, path):
        reply = client.post("/v1/chat/completions", json=chat(*fragments))
        assert reply.status_code == 403
        assert reply.json()["reason_codes"] == ["CROSS_MESSAGE_RESTRICTED_ENTITY"]
        assert provider.invocations == 0
        assert json.loads(audit_row(path, reply)["entity_counts"])[entity] == 1


@pytest.mark.parametrize(
    "data",
    [
        chat("Hello", stream=True),
        chat("Hello", stream=0),
        chat("Hello", stream="false"),
        chat("Hello", model="external-model"),
        chat("Hello", policy_id="us-general-privacy"),
        chat("Hello", destination="internal_llm"),
        chat("Hello", base_url="https://example.invalid"),
        chat("Hello", tools=[]),
        chat("Hello", attachments=[]),
        chat(messages=[{"role": "user", "content": [{"type": "image_url", "image_url": EMAIL}]}]),
        chat(messages=[{"role": "user", "content": 123}]),
        chat(messages=[{"role": "user", "content": "Hello", "attachments": []}]),
        chat(messages=[{"role": "assistant", "content": "Hello", "tool_calls": []}]),
        chat(messages=[{"role": "tool", "content": "Hello"}]),
        chat(messages=[]),
        chat(*(["a"] * 33)),
        chat("a" * 8193),
        chat("\ud800"),
        chat("Hello", **{EMAIL: SSN}),
    ],
)
def test_unsupported_schema_never_reaches_provider(tmp_path, data):
    with gateway(tmp_path) as (client, provider, _):
        # Explicit ASCII JSON permits a lone surrogate to hit the API validation path.
        reply = client.post(
            "/v1/chat/completions", content=json.dumps(data),
            headers={"Content-Type": "application/json"},
        )
        assert reply.status_code == 422
        assert reply.json()["reason_codes"] == ["INVALID_REQUEST_SCHEMA"]
        assert SSN not in reply.text and EMAIL not in reply.text
        assert provider.invocations == 0


def test_authentication_and_untrusted_query_or_policy(tmp_path):
    with gateway(tmp_path) as (client, provider, _):
        no_auth = client.post("/v1/chat/completions", json=chat("Clean."), headers={
            "Authorization": "Bearer incorrect-token",
        })
        assert no_auth.status_code == 401
        assert no_auth.headers["WWW-Authenticate"] == "Bearer"
        query = client.post("/v1/chat/completions?policy_id=us-general-privacy", json=chat(SSN))
        assert query.status_code == 400
        override = client.post("/v1/sanitize", json={"text": SSN, "policy": "us-general-privacy"})
        assert override.status_code == 422
        assert provider.invocations == 0


@pytest.mark.parametrize(
    ("content", "headers", "status"),
    [
        (b"hello", {"Content-Type": "text/plain"}, 415),
        (b"{}", {"Content-Type": "application/json", "Content-Encoding": "gzip"}, 415),
        (b'{"messages":[],"messages":[]}', {"Content-Type": "application/json"}, 400),
        (b'{"text":"\xff"}', {"Content-Type": "application/json"}, 400),
        (b'{"text":NaN}', {"Content-Type": "application/json"}, 400),
        (b"[" * 1800, {"Content-Type": "application/json"}, 400),
        (b"{}", {"Content-Type": "application/json", "Content-Length": "3"}, 400),
    ],
)
def test_malformed_wire_formats(tmp_path, content, headers, status):
    with gateway(tmp_path) as (client, provider, _):
        reply = client.post("/v1/chat/completions", content=content, headers=headers)
        assert reply.status_code == status
        assert provider.invocations == 0


def test_oversized_declared_and_actual_bodies(tmp_path):
    with gateway(tmp_path, max_body_bytes=1024) as (client, provider, _):
        direct = client.post("/v1/chat/completions", json=chat("a" * 1800))
        chunked = client.post(
            "/v1/chat/completions", content=iter([b"a" * 700, b"b" * 700]),
            headers={"Content-Type": "application/json"},
        )
        for response in (direct, chunked):
            assert response.status_code == 413
            assert response.json()["reason_codes"] == ["REQUEST_TOO_LARGE"]
        assert provider.invocations == 0


@pytest.mark.parametrize(
    "mode", ["detector", "policy", "serialized_detector", "serialized_residual"],
)
def test_pre_provider_failures_do_not_forward(tmp_path, caplog, monkeypatch, mode):
    class FaultDetector(Detector):
        serialized_attempt = False

        def scan(self, text, **kwargs):
            if mode == "detector" and text:
                raise RuntimeError(EMAIL)
            if text.startswith('{"model":'):
                self.serialized_attempt = True
                if mode == "serialized_detector":
                    raise RuntimeError(EMAIL)
                if mode == "serialized_residual":
                    return super().scan(EMAIL, **kwargs)
            return super().scan(text, **kwargs)

    detector = FaultDetector()
    if mode == "policy":
        def broken_policy(*_):
            raise RuntimeError(EMAIL)

        monkeypatch.setattr(Policy, "evaluate", broken_policy)
    with gateway(tmp_path, detector=detector) as (client, provider, path):
        caplog.set_level(logging.DEBUG)
        reply = client.post("/v1/chat/completions", json=chat(EMAIL))
        assert reply.status_code == (403 if mode == "serialized_residual" else 503)
        assert detector.serialized_attempt == mode.startswith("serialized_")
        assert provider.invocations == 0
        event = audit_row(path, reply)
        assert event["provider_invoked"] == 0
        assert EMAIL not in reply.text + caplog.text + repr(tuple(event))


@pytest.mark.parametrize(("delay", "expected"), [(False, 503), (True, 504)])
def test_provider_failure_and_timeout_are_audited_without_raw_values(
    tmp_path, caplog, delay, expected,
):
    class BrokenProvider(MockProvider):
        async def complete(self, payload):
            await super().complete(payload)
            if delay:
                await asyncio.sleep(1)
            raise RuntimeError(f"{SSN} {EMAIL}")

    recorder = BrokenProvider(record_payloads=True)
    with gateway(tmp_path, provider=recorder, provider_timeout_seconds=0.01) as (client, _, path):
        caplog.set_level(logging.DEBUG)
        response = client.post("/v1/chat/completions", json=chat(EMAIL))
        assert response.status_code == expected
        assert recorder.invocations == 1
        assert EMAIL.encode() not in recorder.payloads[0]
        event = audit_row(path, response)
        assert (event["provider_invoked"], event["provider_status"]) == (1, "failed")
        expected_reason = "PROVIDER_TIMEOUT" if delay else "PROVIDER_FAILED"
        assert expected_reason in json.loads(event["reason_codes"])
        assert EMAIL not in caplog.text + response.text + repr(tuple(event))
        assert SSN not in caplog.text + response.text + repr(tuple(event))


def test_audit_write_failure_blocks_provider_and_read_failure_marks_not_ready(
    tmp_path, monkeypatch,
):
    def fail(*args, **kwargs):
        raise sqlite3.OperationalError(EMAIL)

    with gateway(tmp_path) as (client, provider, _):
        monkeypatch.setattr(AuditStore, "record", fail)
        response = client.post("/v1/chat/completions", json=chat("Hello."))
        assert response.status_code == 503
        assert response.json()["reason_codes"] == ["AUDIT_UNAVAILABLE"]
        assert provider.invocations == 0
        monkeypatch.setattr(AuditStore, "ready", fail)
        assert client.get("/ready").status_code == 503


def test_expired_metadata_is_pruned_on_write(tmp_path):
    with gateway(tmp_path, retention_days=1) as (client, _, path):
        oldest = client.post("/v1/chat/completions", json=chat("First.")).headers["X-Request-ID"]
        with sqlite3.connect(path) as connection:
            old = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
            connection.execute(
                "UPDATE audit_events SET timestamp = ? WHERE request_id = ?", (old, oldest),
            )
        latest = client.post("/v1/chat/completions", json=chat("Second.")).headers["X-Request-ID"]
        with sqlite3.connect(path) as connection:
            remaining = connection.execute("SELECT request_id FROM audit_events").fetchall()
            assert remaining == [(latest,)]


def test_startup_requires_valid_policy_and_auth(tmp_path):
    with pytest.raises(ValueError, match="bearer token"):
        Settings()
    with pytest.raises(ValueError, match="Active policy"):
        create_app(Settings(
            allow_unauthenticated=True, policy_directory=POLICIES,
            policy_id="unknown", audit_path=tmp_path / "audit.sqlite3",
        ))


def test_request_body_deadline_does_not_dispatch():
    from pdp_shield.gateway.transport import PrivateTransport

    async def exercise():
        sent = []

        async def downstream(*_):
            pytest.fail("Request reached routes after body deadline")

        async def stalled_body():
            await asyncio.sleep(1)

        async def send(message):
            sent.append(message)

        transport = PrivateTransport(downstream, max_bytes=1024, timeout=0.01)
        await transport({
            "type": "http",
            "method": "POST",
            "path": "/v1/chat/completions",
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
        }, stalled_body, send)
        return sent

    start, body = asyncio.run(exercise())
    assert start["status"] == 408
    assert json.loads(body["body"])["reason_codes"] == ["REQUEST_BODY_TIMEOUT"]


def test_mock_default_does_not_retain_any_payload(tmp_path):
    recorder = MockProvider()
    with gateway(tmp_path, provider=recorder) as (client, _, _):
        reply = client.post("/v1/chat/completions", json=chat(EMAIL))
        assert reply.status_code == 200
        assert recorder.invocations == 1
        assert recorder.payloads == ()


def test_audit_file_has_metadata_only_on_disk(tmp_path):
    with gateway(tmp_path) as (client, _, path):
        response = client.post(
            "/v1/chat/completions", json=chat(f"Synthetic {EMAIL}; card {CARD}"),
        )
        assert response.status_code == 200
        blocked = client.post("/v1/chat/completions", json=chat(SSN))
        assert blocked.status_code == 403
        raw = path.read_bytes()
        for value in (EMAIL, CARD, SSN, "local-test-token-only", "Synthetic", "[EMAIL_1]"):
            assert value.encode() not in raw
