import json

import pytest

from benchmarks.evaluation.enforcement import client_for
from pdp_shield import Detector
from pdp_shield.gateway import inspection
from pdp_shield.gateway.audit import AuditStore
from pdp_shield.gateway.provider import MockProvider

SYNTHETIC = "SSN: 234-56-7891"


class Miss(Detector):
    def scan(self, text, **kwargs):
        return ()


@pytest.mark.parametrize("mode", ["disagreement", "egress_fault", "residual_fault", "audit_fault"])
def test_sanitizer_and_chat_fail_closed(tmp_path, monkeypatch, mode):
    class ResidualFault(Miss):
        def scan(self, text, **kwargs):
            if text.startswith(("{\"text\":", "{\"model\":")):
                raise RuntimeError(SYNTHETIC)
            return ()

    def fail(*args, **kwargs):
        raise RuntimeError(SYNTHETIC)

    if mode == "egress_fault":
        monkeypatch.setattr(inspection, "validate_egress", fail)
    if mode == "audit_fault":
        monkeypatch.setattr(AuditStore, "record", fail)
    detector = ResidualFault() if mode == "residual_fault" else Miss()
    mock = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", detector, mock) as client:
        standalone = client.post("/v1/sanitize", json={"text": SYNTHETIC})
        chat = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock",
            "messages": [{"role": "user", "content": SYNTHETIC}],
        })
        reason = {
            "disagreement": "INDEPENDENT_EGRESS_BLOCK",
            "egress_fault": "INDEPENDENT_EGRESS_FAILED",
            "residual_fault": "OUTBOUND_INSPECTION_FAILED",
            "audit_fault": "AUDIT_UNAVAILABLE",
        }[mode]
        for reply in (standalone, chat):
            assert reply.status_code == (403 if mode == "disagreement" else 503)
            assert reply.json()["reason_codes"] == [reason]
            assert "text" not in reply.json() and SYNTHETIC not in reply.text
        assert mock.invocations == 0


def test_sanitizer_checks_equivalent_content_on_the_wire(tmp_path, monkeypatch):
    outgoing = []
    actual = inspection.validate_egress

    def capture(payload, policy):
        outgoing.append(payload)
        return actual(payload, policy)

    monkeypatch.setattr(inspection, "validate_egress", capture)
    mock = MockProvider()
    with client_for(tmp_path / "audit.sqlite3", Detector(), mock) as client:
        response = client.post(
            "/v1/sanitize", json={"text": 'Email: test@example.invalid.\n"Review"'},
        )
    assert response.status_code == 200
    assert json.loads(outgoing[0]) == {"text": response.json()["text"]}
    assert response.json()["text"] == 'Email: [EMAIL_1].\n"Review"'
    assert mock.invocations == 0


@pytest.mark.parametrize(("label", "value", "kind", "action"), [
    ("SSN", "263 -\r\n\t74-8163", "US_SSN", "block"),
    ("ITIN", "957\N{NO-BREAK SPACE}−\u2028\t 81-3479", "US_ITIN", "block"),
    ("Payment card", "4242\n  - 4242-4242-4242", "CREDIT_CARD", "redact"),
])
def test_wrapped_group_exact_span_and_both_paths(tmp_path, label, value, kind, action):
    prefix = f"🧪 {label}: "
    original = prefix + value + ". End of sample."
    detector = Detector()
    assert [(hit.entity_type, hit.start, hit.end) for hit in detector.analyze(original)] == [
        (kind, len(prefix), len(prefix) + len(value)),
    ]
    mock = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", detector, mock) as client:
        standalone = client.post("/v1/sanitize", json={"text": original})
        chat = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock",
            "messages": [{"role": "user", "content": original}],
        })
    if action == "block":
        assert standalone.status_code == chat.status_code == 403
        assert mock.invocations == 0
    else:
        assert standalone.status_code == chat.status_code == 200
        assert mock.invocations == 1
        expected = prefix + "[REDACTED]. End of sample."
        assert standalone.json()["text"] == expected
        assert json.loads(mock.payloads[0])["messages"][0]["content"] == expected


def test_wrapped_number_rows_do_not_join_across_words_or_operational_labels():
    detector = Detector()
    assert detector.analyze("Invoice ID: 4242\n - 4242-4242-4242.") == ()
    assert detector.analyze("ITIN: 957-\n Row 81-3479.") == ()


@pytest.mark.parametrize("path", ["/v1/sanitize", "/v1/chat/completions"])
def test_injected_policy_failure_is_actually_reached(tmp_path, monkeypatch, path):
    from pdp_shield.policy import Policy

    calls = []

    def fail(policy, finding):
        calls.append(finding.entity_type)
        raise RuntimeError("Synthetic policy failure")

    mock = MockProvider(record_payloads=True)
    text = "Email: audit-contract@example.invalid"
    body = {"text": text} if path == "/v1/sanitize" else {
        "model": "pdp-shield-mock", "messages": [{"role": "user", "content": text}],
    }
    monkeypatch.setattr(Policy, "evaluate", fail)
    with client_for(tmp_path / "audit.sqlite3", Detector(), mock) as client:
        response = client.post(path, json=body)
    assert calls == ["EMAIL"]
    assert response.status_code == 503
    assert response.json()["reason_codes"] == ["POLICY_EVALUATION_FAILED"]
    assert mock.invocations == 0


def test_legacy_pending_audit_migrates_without_losing_known_status(tmp_path):
    import sqlite3
    from datetime import datetime, timezone

    from pdp_shield.gateway.audit import _TABLE

    path = tmp_path / "legacy.sqlite3"
    path.touch(mode=0o600)
    with sqlite3.connect(path) as db:
        db.execute(_TABLE.replace("provider_invoked INTEGER", "provider_invoked INTEGER NOT NULL"))
        for key, invoked, status in (("old-pending", 0, "pending"), ("done", 1, "succeeded")):
            db.execute(
                "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (key, datetime.now(timezone.utc).isoformat(), "fixture", "1.0", "[]", "{}",
                 "allow", "[]", 0, "external_llm", invoked, status),
            )
    store = AuditStore(path, 30)
    store.initialize()
    store.initialize()
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT provider_invoked, provider_status FROM audit_events "
                          "ORDER BY request_id").fetchall() == [(1, "succeeded"), (None, "pending")]
