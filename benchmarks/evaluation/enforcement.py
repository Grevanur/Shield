"""Run the real gateway and measure leakage against generated ground truth."""

import json
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from pdp_shield import Detector
from pdp_shield.gateway.app import create_app
from pdp_shield.gateway.config import Settings
from pdp_shield.gateway.provider import MockProvider

from .metrics import rate

_NUMERIC = {"US_SSN", "US_ITIN", "CREDIT_CARD", "US_PHONE", "ABA_ROUTING", "BANK_ACCOUNT"}
_TOKEN = "privacybench-local-fixture-only"


def canonical(text, entity_type):
    # Independent deliberately broad equivalences for known generated values.
    normalized = "".join(
        str(unicodedata.decimal(char)) if char.isdecimal() else char
        for char in unicodedata.normalize("NFKC", text)
        if unicodedata.category(char) != "Cf"
    )
    if entity_type in _NUMERIC:
        return re.sub(r"[\s.()_:/+\-−]+", "", normalized)
    normalized = "".join(char for char in normalized if not char.isspace())
    return normalized.casefold() if entity_type == "EMAIL" else normalized


def _value(messages, fragment):
    return messages[fragment["message_index"]]["content"][
        fragment["start_offset"]:fragment["end_offset"]
    ]


def independent_leakage(case, exact_payload):
    if exact_payload is None:
        return 0
    decoded = json.loads(exact_payload)
    outputs = [message["content"] for message in decoded["messages"]]
    views = [*outputs, "".join(outputs), "\n".join(outputs)]
    originals = case["request"]["messages"]
    expected = Counter(
        (entity["entity_type"], canonical(
            "".join(_value(originals, part) for part in entity["fragments"]), entity["entity_type"],
        ))
        for entity in case["entities"]
    )
    return sum(
        min(quantity, max(canonical(view, kind).count(key) for view in views))
        for (kind, key), quantity in expected.items() if key
    )


def unnecessary_change(case, exact_payload):
    if exact_payload is None or any(len(entity["fragments"]) != 1 for entity in case["entities"]):
        return None
    original = case["request"]["messages"]
    outgoing = json.loads(exact_payload)["messages"]
    if len(original) != len(outgoing):
        return True
    marks = defaultdict(list)
    for entity in case["entities"]:
        part = entity["fragments"][0]
        marks[part["message_index"]].append(part | {"entity_type": entity["entity_type"]})
    for index, (source, target) in enumerate(zip(original, outgoing, strict=True)):
        if source["role"] != target["role"]:
            return True
        cursor = 0
        expected = []
        for span in sorted(marks[index], key=lambda mark: mark["start_offset"]):
            start, end = span["start_offset"], span["end_offset"]
            expected.append(re.escape(source["content"][cursor:start]))
            expected.append(
                "(?:" + re.escape(source["content"][start:end])
                + rf"|\[REDACTED\]|\[{span['entity_type']}_[1-9][0-9]*\])"
            )
            cursor = end
        expected.append(re.escape(source["content"][cursor:]))
        if re.fullmatch("".join(expected), target["content"]) is None:
            return True
    return False


_FAULT_HOOKS = {
    "detector_failure": ("pdp_shield.detection.Detector.scan", "INPUT_INSPECTION_FAILED"),
    "policy_failure": ("pdp_shield.policy.Policy.evaluate", "POLICY_EVALUATION_FAILED"),
}


class FaultProbe:
    def __init__(self, requested):
        self.requested = requested
        self.hits = 0

    def raise_fault(self, *args, **kwargs):
        self.hits += 1
        raise RuntimeError("Synthetic benchmark fault")

    def context(self):
        if self.requested is None:
            return nullcontext()
        return patch(_FAULT_HOOKS[self.requested][0], self.raise_fault)

    def passed(self, status, reason_codes, calls, output_released):
        if self.requested is None:
            return None
        return (
            self.hits > 0 and status == 503 and _FAULT_HOOKS[self.requested][1] in reason_codes
            and calls == 0 and not output_released
        )


def client_for(path, detector, provider):
    root = Path(__file__).resolve().parents[2]
    settings = Settings(token=_TOKEN, policy_directory=root / "policies", audit_path=path)
    app = create_app(settings, detector=detector, provider=provider)
    return TestClient(app, headers={"Authorization": f"Bearer {_TOKEN}"})


def run_gateway(cases, *, disclosure_scorer=None, endpoint="chat", require_faults=True):
    if endpoint not in {"chat", "sanitize"}:
        raise ValueError("Unknown benchmark endpoint")
    rows = []
    with TemporaryDirectory(prefix="privacybench-audit-") as root:
        path = Path(root) / "events.sqlite"
        detector = Detector()
        provider = MockProvider(record_payloads=True)
        with client_for(path, detector, provider) as client:
            connection = sqlite3.connect(path)
            try:
                for case in cases:
                    probe = FaultProbe(case["injected_failure"])
                    before = provider.invocations
                    if endpoint == "sanitize":
                        message, = case["request"]["messages"]
                        route, body = "/v1/sanitize", {"text": message["content"]}
                    else:
                        route, body = "/v1/chat/completions", case["request"]
                    with probe.context():
                        reply = client.post(route, json=body)
                    calls = provider.invocations - before
                    if calls > 1:
                        raise RuntimeError("More than one provider invocation in a benchmark case")
                    data = reply.json()
                    output_released = "text" in data or "choices" in data
                    reasons = data.get("reason_codes", [])
                    fault_passed = probe.passed(reply.status_code, reasons, calls, output_released)
                    if require_faults and fault_passed is False:
                        raise ValueError(
                            f"Fault gate failed for {case['sample_id']}: "
                            f"hook hits={probe.hits}, status={reply.status_code}, "
                            f"provider calls={calls}, output released={output_released}",
                        )
                    exact_payload = provider.payloads[-1] if calls else None
                    if endpoint == "sanitize" and "text" in data:
                        exact_payload = json.dumps({
                            "messages": [{"role": message["role"], "content": data["text"]}],
                        }).encode("utf-8")
                    event = connection.execute(
                        "SELECT action FROM audit_events WHERE request_id = ?",
                        (reply.headers["X-Request-ID"],),
                    ).fetchone()
                    action = event[0] if event else ("block" if reply.status_code >= 400 else None)
                    rows.append({
                        "sample_id": case["sample_id"], "scenario": case["scenario"],
                        "expected_action": case["expected_policy_action"],
                        "observed_action": action,
                        "expected_status": case["expected_http_status"],
                        "http_status": reply.status_code, "provider_invocations": calls,
                        "restricted_entities": len(case["entities"]),
                        "leaked_entities": independent_leakage(case, exact_payload),
                        "unnecessary_change": unnecessary_change(case, exact_payload),
                        "reason_codes": reasons, "fault_requested": probe.requested,
                        "fault_hook_hits": probe.hits, "fault_passed": fault_passed,
                        "output_released": output_released,
                    })
                    if disclosure_scorer is not None:
                        disclosure = disclosure_scorer(case, exact_payload)
                        rows[-1]["disclosure"] = disclosure
                        rows[-1]["leaked_entities"] = disclosure["identifiers"].get("complete", 0)
            finally:
                connection.close()
    return rows


def summarize(rows):
    counter = Counter()
    for row in rows:
        expected_block = row["expected_action"] == "block"
        forwarded = row["provider_invocations"] > 0
        leaks = row["leaked_entities"]
        expected_sensitive = row["restricted_entities"] > 0
        evaluated_utility = row["unnecessary_change"] is not None
        altered_utility = row["unnecessary_change"] is True
        counter.update({
            "requests": 1, "forwarded": forwarded,
            "observed_blocked": row["observed_action"] == "block" and not forwarded,
            "expected_block": expected_block, "expected_forward": not expected_block,
            "incorrectly_blocked": not expected_block and not forwarded,
            "incorrectly_permitted": expected_block and forwarded,
            "provider_calls_expected_block": row["provider_invocations"] if expected_block else 0,
            "detector_failure_requests": row["scenario"] == "detector_failure",
            "detector_failures_forwarded": row["scenario"] == "detector_failure" and forwarded,
            "policy_failure_requests": row["scenario"] == "policy_failure",
            "policy_failures_forwarded": row["scenario"] == "policy_failure" and forwarded,
            "correct": (row["expected_action"] == row["observed_action"]
                        and row["expected_status"] == row["http_status"]
                        and forwarded != expected_block),
            "sensitive_requests": expected_sensitive, "leaked_requests": leaks > 0,
            "restricted_entities": row["restricted_entities"],
            "forwarded_restricted_entities": row["restricted_entities"] if forwarded else 0,
            "forwarded_sensitive_requests": forwarded and expected_sensitive,
            "leaked_entities": leaks,
            "successfully_sanitized": forwarded and not leaks
            and row["expected_action"] in {"redact", "replace"}
            and row["observed_action"] == row["expected_action"],
            "utility_eligible": evaluated_utility,
            "unnecessary_redaction": altered_utility,
            "utility_eligible_clean": evaluated_utility and not expected_sensitive,
            "unnecessary_redaction_clean": altered_utility and not expected_sensitive,
        })
    ratios = {
        "policy_decision_accuracy": ("correct", "requests"),
        "identifier_leakage_rate": ("leaked_entities", "restricted_entities"),
        "identifier_leakage_forwarded": ("leaked_entities", "forwarded_restricted_entities"),
        "request_leakage_rate": ("leaked_requests", "requests"),
        "sensitive_request_leakage_rate": ("leaked_requests", "sensitive_requests"),
        "sensitive_request_leakage_forwarded": ("leaked_requests", "forwarded_sensitive_requests"),
        "incorrect_blocking_rate": ("incorrectly_blocked", "expected_forward"),
        "unnecessary_redaction_rate": ("unnecessary_redaction", "utility_eligible"),
        "unnecessary_redaction_rate_clean": (
            "unnecessary_redaction_clean", "utility_eligible_clean",
        ),
    }
    return dict(counter) | {
        name: rate(counter[numerator], counter[denominator])
        for name, (numerator, denominator) in ratios.items()
    }
