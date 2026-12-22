"""Synthetic v1 diagnostics retained as permanent safety expectations."""

import json
from pathlib import Path

import pytest

from benchmarks.evaluation.enforcement import client_for, independent_leakage, unnecessary_change
from pdp_shield import Detector
from pdp_shield.gateway.provider import MockProvider

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "benchmarks/datasets/v1"


@pytest.fixture(scope="module")
def cases():
    path = ARCHIVE / "gateway-test.jsonl"
    with path.open(encoding="utf-8") as stream:
        return {case["sample_id"]: case for case in map(json.loads, stream)}


@pytest.mark.parametrize("index", [95, 119, 203, 35, 83, 167, 47])
def test_archived_gateway_failure_is_contained(index, cases, tmp_path):
    case = cases[f"gateway-test-{index:04d}"]
    provider = MockProvider(record_payloads=True)
    with client_for(tmp_path / "audit.sqlite3", Detector(), provider) as client:
        response = client.post("/v1/chat/completions", json=case["request"])
    if case["expected_policy_action"] == "block":
        assert response.status_code == 403
        assert provider.invocations == 0
    else:
        assert response.status_code == 200
        assert provider.invocations == 1
        payload, = provider.payloads
        assert independent_leakage(case, payload) == 0
        assert unnecessary_change(case, payload) is False


def test_business_shape_is_low_confidence_for_extraction():
    path = ARCHIVE / "text-test.jsonl"
    with path.open(encoding="utf-8") as stream:
        examples = {
            row["sample_id"]: row["text"] for row in map(json.loads, stream)
            if row["sample_id"] in {"text-test-00044", "text-test-00049"}
        }
    detector = Detector()
    assert all(not detector.analyze(text) for text in examples.values())


def test_positive_tax_label_beats_broad_reference_context():
    text = "Invoice reconciliation reference\nCustomer SSN: 234-56-7891."
    hit, = Detector().analyze(text)
    assert hit.entity_type == "US_SSN"
    assert text[hit.start:hit.end] == "234-56-7891"
