import hashlib
import json
import tarfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pdp_shield.dashboard.app import create_dashboard_app
from pdp_shield.gateway.config import Settings
from pdp_shield.gateway.provider import MockProvider

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "benchmarks/results"
TOKEN = "dashboard-local-fixture-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


def configured(tmp_path, provider=None, *, results_dir=RESULTS):
    settings = Settings(
        token=TOKEN, policy_directory=ROOT / "policies", audit_path=tmp_path / "journal.sqlite",
    )
    return (
        TestClient(
            create_dashboard_app(settings, results_dir=results_dir, provider=provider),
            base_url="http://127.0.0.1",
        ),
        settings,
    )


def raw_results(name):
    return json.loads((RESULTS / name / "metrics.json").read_text(encoding="utf-8"))


def test_shell_local_assets_and_strict_transport(tmp_path):
    client, _ = configured(tmp_path)
    with client:
        page = client.get("/dashboard")
        assert client.get("/").url.path == "/dashboard"
        assert page.status_code == 200
        assert "default-src 'none'" in page.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
        assert page.headers["cache-control"] == "no-store"
        assert TOKEN not in page.text
        for title in (
            "Privacy Playground", "Evaluation Lab", "Policy Explorer",
            "Audit Trail", "Regulatory Control Mapping",
        ):
            assert title in page.text
        for asset in ("app.js", "style.css", "offsets.mjs", "shield.png"):
            assert client.get(f"/dashboard/assets/{asset}").status_code == 200
        assert client.get("/dashboard/assets/index.html").status_code == 404
        assert client.get("/docs").status_code == client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 200
        assert client.get(
            "/dashboard", headers={"Host": "example.invalid"},
        ).status_code == 400


@pytest.mark.parametrize("endpoint", ["policies", "evaluation", "audit"])
def test_dashboard_data_requires_bearer_credentials(tmp_path, endpoint):
    client, _ = configured(tmp_path)
    url = f"/v1/dashboard/{endpoint}"
    with client:
        assert client.get(url).status_code == 401
        assert client.get(url, headers={"Authorization": "Bearer incorrect"}).status_code == 401
        assert client.get(url, headers=list(AUTH.items()) * 2).status_code == 401
        assert client.get(url, headers=AUTH).status_code == 200
        assert client.get(f"{url}?policy=allow", headers=AUTH).status_code == 400
        assert client.post(url, headers=AUTH, json={}).status_code == 405


def test_dashboard_refuses_unauthenticated_gateway_settings():
    with pytest.raises(ValueError, match="requires PDP_SHIELD_TOKEN"):
        create_dashboard_app(Settings(allow_unauthenticated=True))


def test_policy_explorer_shows_trusted_rules_without_overrides(tmp_path):
    client, _ = configured(tmp_path)
    with client:
        policies = client.get("/v1/dashboard/policies", headers=AUTH).json()
        active, = [item for item in policies if item["active"]]
        assert active["policy_id"] == "us-financial-services"
        assert active["version"] == "1.1"
        assert {row["entity_type"] for row in active["rules"]} >= {"US_SSN", "EMAIL", "US_PHONE"}
        rule = next(rule for rule in active["rules"] if rule["entity_type"] == "US_SSN")
        assert rule["action"] == rule["suspicious_action"] == "block"
        assert len(policies) == 2
        invalid = client.post("/v1/sanitize", headers=AUTH, json={
            "text": "Synthetic SSN: 234-56-7891", "policy": "us-general-privacy",
        })
        assert invalid.status_code == 422


@pytest.mark.parametrize(("text", "status", "action", "output"), [
    ("Summarize the training checklist.", 200, "allow", "Summarize the training checklist."),
    ("🧪 Email: taylor@example.invalid", 200, "replace", "🧪 Email: [EMAIL_1]"),
    ("Card: 4242 4242 4242 4242", 200, "redact", "Card: [REDACTED]"),
    ("SSN: 234-56-7891", 403, "block", None),
])
def test_playground_uses_frozen_routes_and_audit(tmp_path, text, status, action, output):
    provider = MockProvider(record_payloads=True)
    client, settings = configured(tmp_path, provider)
    with client:
        analysis = client.post("/v1/analyze", headers=AUTH, json={"text": text})
        assert analysis.status_code == 200
        if action != "allow":
            hit, = analysis.json()["findings"]
            assert hit["reason_codes"] and hit["confidence"] > 0
            if action == "replace":
                assert text[hit["start"]:hit["end"]] == "taylor@example.invalid"
        result = client.post("/v1/sanitize", headers=AUTH, json={"text": text})
        assert result.status_code == status
        assert result.json().get("text") == output
        trail = client.get("/v1/dashboard/audit", headers=AUTH)
        request_id = result.json()["request_id"]
        event = next(row for row in trail.json() if row["request_id"] == request_id)
        assert event["action"] == action
        assert event["provider_status"] == "not_invoked"
        assert event["detection_ms"] >= 0
        assert not event["provider_invoked"]
        assert text not in trail.text
        assert text.encode() not in settings.audit_path.read_bytes()
    assert provider.invocations == 0


def test_actual_provider_status_and_blocked_requests(tmp_path):
    provider = MockProvider(record_payloads=True)
    client, settings = configured(tmp_path, provider)
    with client:
        for text, expected in (
            ("Email: taylor@example.invalid", 200), ("SSN: 234-56-7891", 403),
        ):
            result = client.post("/v1/chat/completions", headers=AUTH, json={
                "model": "pdp-shield-mock", "messages": [{"role": "user", "content": text}],
            })
            assert result.status_code == expected
        trail = client.get("/v1/dashboard/audit", headers=AUTH)
        assert {event["provider_status"] for event in trail.json()} == {"succeeded", "not_invoked"}
        assert "taylor@example.invalid" not in trail.text
        assert "234-56-7891" not in trail.text
        audit_bytes = settings.audit_path.read_bytes()
        assert b"taylor@example.invalid" not in audit_bytes
        assert b"234-56-7891" not in audit_bytes
        assert provider.invocations == 1
        assert b"[EMAIL_1]" in provider.payloads[0]


def test_evaluation_keeps_scopes_and_denominators_from_artifacts(tmp_path):
    client, _ = configured(tmp_path)
    with client:
        result = client.get("/v1/dashboard/evaluation", headers=AUTH)
        assert result.status_code == 200
    report = result.json()
    for run, version in zip(report["shared_v2"], ("v2-v1", "v1.1"), strict=True):
        raw = raw_results(version)
        expected = raw["extraction"]["test"]["pdp_shield"]["native"]
        assert run["text_count"] == expected["samples"]
        for name in ("precision", "recall", "f1"):
            assert run["quality"][name]["rate"] == expected["micro"][name]
        assert run["presidio"]["status"] == "unavailable"
        assert run["enforcement"]["partial_leaks"] is None
        assert run["latency"][0]["p95_ms"] == raw["latency"][0]["p95_ms"]
        assert run["ablations"]["pdp_no_card_luhn"]["f1"] == (
            raw["extraction"]["test"]["pdp_no_card_luhn"]["native"]["micro"]["f1"]
        )
    rc2 = report["separate_rc2"]
    rc2_artifact = raw_results("security-v3")
    assert rc2["text_count"] == rc2_artifact["extraction"]["samples"]
    assert rc2["gateway_count"] == rc2_artifact["gateway"]["requests"]
    assert rc2["enforcement"]["partial_leaks"] == {
        "count": rc2_artifact["disclosure"]["partial"],
        "total": rc2_artifact["gateway"]["forwarded_restricted_entities"],
        "rate": 0.0,
    }
    assert rc2["presidio"]["status"] == "unavailable"


def test_missing_evidence_does_not_look_like_zero_leakage(tmp_path):
    client, _ = configured(tmp_path, results_dir=tmp_path / "missing")
    with client:
        response = client.get("/v1/dashboard/evaluation", headers=AUTH)
        assert response.status_code == 503
        assert response.json()["reason_codes"] == ["EVALUATION_ARTIFACTS_UNAVAILABLE"]
        assert str(tmp_path) not in response.text


def test_frozen_rc2_snapshot_contains_manifested_gateway_and_policies():
    frozen = json.loads((ROOT / "benchmarks/snapshots/1.1.0rc2.json").read_text())
    archive = ROOT / frozen["snapshot"]
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == frozen["snapshot_sha256"]
    with tarfile.open(archive) as source:
        for path, digest in frozen["files"].items():
            member = source.extractfile(path)
            assert member is not None
            assert hashlib.sha256(member.read()).hexdigest() == digest


def test_audit_finalize_failure_exposes_an_unknown_invocation_flag(tmp_path, monkeypatch):
    from pdp_shield.gateway.audit import AuditStore

    def fail(*args, **kwargs):
        raise OSError("Synthetic audit finalization failure")

    provider = MockProvider(record_payloads=True)
    client, _ = configured(tmp_path, provider)
    monkeypatch.setattr(AuditStore, "finish_provider", fail)
    with client:
        response = client.post("/v1/chat/completions", headers=AUTH, json={
            "model": "pdp-shield-mock",
            "messages": [{"role": "user", "content": "Email: taylor@example.invalid"}],
        })
        assert response.status_code == 503
        assert response.json()["reason_codes"] == ["AUDIT_UNAVAILABLE"]
        trail = client.get("/v1/dashboard/audit", headers=AUTH).json()
    assert provider.invocations == 1 and b"[EMAIL_1]" in provider.payloads[0]
    assert trail[0]["provider_invoked"] is None and trail[0]["provider_status"] == "pending"


def test_dashboard_v4_metrics_keep_artifact_denominators_and_scope(tmp_path):
    client, _ = configured(tmp_path)
    with client:
        data = client.get("/v1/dashboard/evaluation", headers=AUTH).json()
    for run in data["shared_v4"]:
        results = RESULTS / f"security-v4/{run['version']}"
        artifact = json.loads((results / "correctness.json").read_text())
        gateway = artifact["gateway"]["denominators"]
        assert run["enforcement"]["complete_leaks"] == gateway["complete"]
        assert run["enforcement"]["partial_leaks"] == gateway["partial"]
        assert run["enforcement"]["unclassified"] == gateway["unclassified"]
        assert run["enforcement"]["unexpected_forwards"] == gateway["unexpected_forwards"]
        noisy = next(row for row in artifact["extraction"]["strata"]
                     if row["dimension"] == "scenario" and row["value"] == "noisy")
        assert run["quality"]["noisy_recall"]["total"] == noisy["tp"] + noisy["fn"] == 336
        assert run["gateway_count"] == 624
        assert run["text_count"] == 552
