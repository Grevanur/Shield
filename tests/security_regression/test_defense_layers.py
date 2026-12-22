from pathlib import Path

import pytest

from benchmarks.evaluation.enforcement import client_for
from pdp_shield import Detector
from pdp_shield.gateway.provider import MockProvider
from pdp_shield.models import Disposition
from pdp_shield.policy import Action, Destination, load_policy
from pdp_shield.sanitization import enforce

POLICY = Path(__file__).resolve().parents[2] / "policies/us-financial-services.yaml"


def test_uncertain_extraction_still_triggers_strict_policy():
    detector = Detector()
    source = "Invoice reference 234-56-7891"
    assert detector.analyze(source) == ()
    hit, = detector.scan(source)
    assert hit.disposition == Disposition.SUSPICIOUS
    decision = load_policy(POLICY).evaluate(hit)
    assert decision.action == Action.BLOCK
    assert decision.reason_code == "SUSPICIOUS_ENTITY_RULE"


def test_label_local_numeric_checks_do_not_join_adjacent_fields():
    source = "Bank account: 123; task count: 456; order 789. Tracking number 235-33-1234"
    detector = Detector()
    assert detector.analyze(source) == ()
    assert not any(hit.entity_type == "BANK_ACCOUNT" for hit in detector.scan(source))


def test_mixed_unicode_multiline_reconstruction_preserves_both_spans():
    values = ("４２４２:٤٢٤٢\r\n４２４２ ４２４２", "demo·qa@example.invalid")
    text = f"🧪 Card: ({values[0]}); Email: {values[1]}."
    detector = Detector()
    hits = detector.analyze(text)
    assert [hit.entity_type for hit in hits] == ["CREDIT_CARD", "EMAIL"]
    assert [text[hit.start:hit.end] for hit in hits] == list(values)
    result = enforce(
        text, detector=detector, policy=load_policy(POLICY), destination=Destination.EXTERNAL_LLM,
    )
    assert result.text == "🧪 Card: ([REDACTED]); Email: [EMAIL_1]."


def test_independent_egress_blocks_when_primary_detector_is_silent(tmp_path):
    class SilentDetector(Detector):
        def scan(self, text, **kwargs):
            return ()

    mock = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", SilentDetector(), mock) as client:
        response = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock", "messages": [
                {"role": "assistant", "content": "SSN: 234-56-7891"},
                {"role": "user", "content": "Summarize the training exercise."},
            ],
        })
    assert response.status_code == 403
    assert response.json()["reason_codes"] == ["INDEPENDENT_EGRESS_BLOCK"]
    assert mock.invocations == 0


def test_independent_egress_receives_exact_sent_bytes(tmp_path, monkeypatch):
    from pdp_shield.gateway import inspection

    checked = []
    real_check = inspection.validate_egress

    def record(payload, policy):
        checked.append(payload)
        return real_check(payload, policy)

    monkeypatch.setattr(inspection, "validate_egress", record)
    mock = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", Detector(), mock) as client:
        response = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock",
            "messages": [{"role": "user", "content": "Card: 4242 4242 4242 4242."}],
        })
    assert response.status_code == 200
    assert tuple(checked) == mock.payloads
    assert b"[REDACTED]" in checked[0]


@pytest.mark.parametrize("outcome", ["refused", "failed"])
def test_egress_rejection_and_inspection_error_are_fail_closed(tmp_path, monkeypatch, outcome):
    from pdp_shield.gateway import inspection

    def validate(*_):
        if outcome == "failed":
            raise RuntimeError("Synthetic internal fixture")
        return False

    monkeypatch.setattr(inspection, "validate_egress", validate)
    mock = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", Detector(), mock) as client:
        response = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock", "messages": [{"role": "user", "content": "Check ticket."}],
        })
    assert response.status_code == (503 if outcome == "failed" else 403)
    assert mock.invocations == 0


def test_full_cross_message_entity_wins_over_a_plausible_partial_match(tmp_path):
    mock = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", Detector(), mock) as client:
        response = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock",
            "messages": [
                {"role": "assistant", "content": "Email: demo."},
                {"role": "user", "content": "contact@example.invalid"},
            ],
        })
    assert response.status_code == 403
    assert response.json()["reason_codes"] == ["CROSS_MESSAGE_RESTRICTED_ENTITY"]
    assert mock.invocations == 0
