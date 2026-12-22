"""Allowlisted dashboard projections of local evidence and audit metadata."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import BaseModel, Field

from ..models import EntityType
from ..policy import Action, Policy

ARTIFACTS = {
    "v1": "v2-v1/metrics.json",
    "v1.1": "v1.1/metrics.json",
    "rc2": "security-v3/metrics.json",
}


class AuditMetadata(BaseModel):
    request_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    timestamp: datetime
    policy_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")
    policy_version: str = Field(pattern=r"^[0-9]+(?:\.[0-9]+){0,3}$")
    entity_types: list[EntityType]
    action: Action
    detection_ms: float = Field(ge=0, allow_inf_nan=False)
    provider_invoked: bool | None
    provider_status: str = Field(pattern=r"^(pending|not_invoked|succeeded|failed)$")


def recent_events(path: Path, retention_days: int) -> list[AuditMetadata]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
    with closing(sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            """
            SELECT request_id, timestamp, policy_id, policy_version, entity_types, action,
                   detection_ms, provider_invoked, provider_status
            FROM audit_events WHERE timestamp >= ?
            ORDER BY timestamp DESC, request_id DESC LIMIT 100
            """,
            (cutoff.isoformat(),),
        ).fetchall()
    return [
        AuditMetadata.model_validate(dict(row) | {"entity_types": json.loads(row["entity_types"])})
        for row in rows
    ]


def policy_view(policy: Policy, active: Policy) -> dict:
    rules = []
    for entity in sorted(policy.enabled_recognizers):
        rule = policy.entities.get(entity)
        action = rule.action if rule else policy.default_action
        rules.append({
            "entity_type": entity,
            "action": action,
            "min_confidence": rule.min_confidence if rule else None,
            "suspicious_action": (rule.suspicious_action or action) if rule else action,
        })
    return {
        "policy_id": policy.policy_id,
        "version": policy.version,
        "destination": policy.destination,
        "default_action": policy.default_action,
        "active": policy is active,
        "rules": rules,
    }


def _ratio(count: int, total: int) -> dict:
    return {"count": count, "total": total, "rate": count / total if total else None}


def _run(data: dict, version: str) -> dict:
    rc2 = version == "rc2"
    tests = {} if rc2 else data["extraction"]["test"]
    extraction = data["extraction"] if rc2 else tests["pdp_shield"]["native"]
    gateway = data["gateway"] if rc2 else data["gateway"]["test"]["overall"]
    noisy = next(
        row for row in extraction["strata"]
        if row["dimension"] == "scenario" and row["value"] == "noisy"
    )
    micro = extraction["micro"]
    tp, fp, fn = (micro[field] for field in ("tp", "fp", "fn"))
    forwarded = gateway["forwarded_restricted_entities"]
    complete = data["disclosure"]["complete"] if rc2 else gateway["leaked_entities"]
    egress = None if rc2 else data["gateway"]["test"].get("no_independent_egress")
    presidio = {"status": data["presidio"]["status"]}
    if presidio["status"] == "measured":
        comparison = data["presidio"]["metrics"] if rc2 else tests["presidio"]["presidio_coverage"]
        presidio["coverage"] = comparison["coverage"]
        presidio["micro"] = _micro(comparison)
    return {
        "version": version,
        "source": f"benchmarks/results/{ARTIFACTS[version]}",
        "text_count": extraction["samples"],
        "gateway_count": gateway["requests"],
        "quality": {
            "precision": _ratio(tp, tp + fp),
            "recall": _ratio(tp, tp + fn),
            "f1": _ratio(2 * tp, 2 * tp + fp + fn),
            "noisy_recall": _ratio(noisy["tp"], noisy["tp"] + noisy["fn"]),
        },
        "enforcement": {
            "complete_leaks": _ratio(complete, forwarded),
            "partial_leaks": _ratio(data["disclosure"]["partial"], forwarded) if rc2 else None,
            "incorrect_blocks": _ratio(gateway["incorrectly_blocked"], gateway["expected_forward"]),
            "unexpected_forwards": _ratio(
                gateway["provider_calls_expected_block"], gateway["expected_block"],
            ),
        },
        "latency": [
            {field: row[field] for field in ("stage", "characters", "p50_ms", "p95_ms")}
            for row in data["latency"] if row["stage"] in {"detector", "gateway_asgi"}
        ],
        "ablations": {
            key: _micro(model["native"])
            for key, model in tests.items() if key.startswith("pdp_no_") or key == "regex"
        },
        "egress_ablation": {key: egress[key] for key in (
            "provider_calls_expected_block", "expected_block",
            "leaked_entities", "forwarded_restricted_entities",
        )} if egress is not None else None,
        "presidio": presidio,
    }


def _micro(extraction: dict) -> dict:
    return {key: extraction["micro"][key] for key in ("precision", "recall", "f1")}


def _v4_run(directory: Path, version: str) -> tuple[str, dict]:
    artifact = f"security-v4/{version}/correctness.json"
    data = json.loads((directory / artifact).read_text(encoding="utf-8"))
    timings = json.loads((directory / f"security-v4/{version}/performance.json").read_text(
        encoding="utf-8",
    ))
    extraction = data["extraction"]
    gateway = data["gateway"]
    noisy = next(row for row in extraction["strata"]
                 if row["dimension"] == "scenario" and row["value"] == "noisy")
    metrics = gateway["denominators"]
    presidio = {"status": data["presidio"]["status"]}
    if presidio["status"] == "measured":
        comparison = data["presidio"]["metrics"]
        presidio.update(coverage=comparison["coverage"], micro=_micro(comparison))
    return data["manifest_sha256"], {
        "version": version,
        "source": f"benchmarks/results/{artifact}",
        "text_count": extraction["samples"],
        "gateway_count": gateway["counts"]["requests"],
        "quality": extraction["denominators"] | {
            "noisy_recall": _ratio(noisy["tp"], noisy["tp"] + noisy["fn"]),
        },
        "enforcement": {
            "complete_leaks": metrics["complete"],
            "partial_leaks": metrics["partial"],
            "unclassified": metrics["unclassified"],
            "incorrect_blocks": metrics["incorrect_blocks"],
            "unexpected_forwards": metrics["unexpected_forwards"],
        },
        "latency": [row for row in timings["latency"]
                    if row["stage"] in {"detector", "gateway_asgi"}],
        "ablations": {},
        "egress_ablation": None,
        "presidio": presidio,
    }


def evaluation_view(directory: Path) -> dict:
    raw = {
        version: json.loads((directory / artifact).read_text(encoding="utf-8"))
        for version, artifact in ARTIFACTS.items()
    }
    if raw["v1"]["dataset"] != raw["v1.1"]["dataset"]:
        raise ValueError("The v2 holdout manifests differ")
    rc2_digest, rc2 = _v4_run(directory, "rc2")
    rc3_digest, rc3 = _v4_run(directory, "rc3")
    if rc2_digest != rc3_digest:
        raise ValueError("The v4 holdout manifests differ")
    return {
        "shared_v2": [_run(raw[version], version) for version in ("v1", "v1.1")],
        "separate_rc2": _run(raw["rc2"], "rc2"),
        "shared_v4": [rc2, rc3],
    }
