"""Narrow regression coverage for the synthetic phone disclosure."""

import json

import pytest

from benchmarks.evaluation.enforcement import client_for
from pdp_shield import Detector
from pdp_shield.gateway.provider import MockProvider

PHONE = "202-\r\n   555-0124"


def test_labeled_mixed_phone_gap_preserves_its_original_span():
    text = f"Exercise telephone: {PHONE}; reference 408."
    hit, = Detector().analyze(text)
    assert hit.entity_type == "US_PHONE"
    assert text[hit.start:hit.end] == PHONE


@pytest.mark.parametrize("silent", [False, True])
def test_labeled_noisy_phone_is_contained_at_provider_boundary(tmp_path, silent):
    class SilentPhoneDetector(Detector):
        def scan(self, text, **options):
            return tuple(
                hit for hit in super().scan(text, **options) if hit.entity_type != "US_PHONE"
            )

    provider = MockProvider(record_payloads=True)
    detector = SilentPhoneDetector() if silent else Detector()
    with client_for(tmp_path / "audit.sqlite3", detector, provider) as client:
        reply = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock",
            "messages": [{"role": "user", "content": f"Telephone: {PHONE}."}],
        })
    if silent:
        assert reply.status_code == 403
        assert reply.json()["reason_codes"] == ["INDEPENDENT_EGRESS_BLOCK"]
        assert provider.invocations == 0
    else:
        assert reply.status_code == 200
        (payload,) = provider.payloads
        assert json.loads(payload)["messages"][0]["content"] == "Telephone: [REDACTED]."


def test_unrelated_operational_groups_do_not_form_a_phone(tmp_path):
    text = "Telephone: 202; queue: 555; extension tickets: 0124. Warehouse tags 123 and 456."
    assert Detector().analyze(text) == ()
    provider = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", Detector(), provider) as client:
        reply = client.post("/v1/chat/completions", json={
            "model": "pdp-shield-mock",
            "messages": [{"role": "user", "content": text}],
        })
    assert reply.status_code == 200
    assert provider.invocations == 1
