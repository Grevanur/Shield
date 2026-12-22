"""Check v2 extraction misses with the unchanged v1.1 synthetic gateway."""

import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _records(source):
    benchmark = ROOT / "benchmarks"
    snapshot = json.loads((benchmark / "snapshots/v1.1.json").read_text(encoding="utf-8"))
    for filename, sha in snapshot["files"].items():
        if filename.startswith(("pdp_shield/", "policies/")) or filename == (
            "benchmarks/evaluation/enforcement.py"
        ):
            if _sha(source / filename) != sha:
                raise SystemExit("The diagnostic requires the frozen v1.1 scoring and gateway code")
    dataset = benchmark / "datasets/v2"
    manifest_path = dataset / "manifest.json"
    if _sha(manifest_path) != snapshot["v2_manifest_sha256"]:
        raise SystemExit("v2 manifest differs from the frozen snapshot")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    path = dataset / "text-test.jsonl"
    if _sha(path) != manifest["files"][path.name]["sha256"]:
        raise SystemExit("v2 dataset digest mismatch")
    with path.open(encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def diagnostic(source):
    from benchmarks.evaluation.enforcement import client_for, independent_leakage
    from benchmarks.evaluation.metrics import spans
    from pdp_shield import Detector
    from pdp_shield.gateway.provider import MockProvider

    detector = Detector()
    provider = MockProvider(record_payloads=True)
    outcomes = defaultdict(Counter)
    totals = Counter()
    reasons = Counter()
    for name in ("requests", "mock_invocations", "expected_block_requests",
                 "expected_block_invocations", "expected_redact_requests"):
        totals[name] = 0
    with TemporaryDirectory(prefix="pdp-release-audit-") as directory:
        with client_for(Path(directory) / "audit.sqlite3", detector, provider) as client:
            for row in _records(source):
                found = {(hit.entity_type, hit.start, hit.end)
                         for hit in detector.analyze(row["text"])}
                missing = set(spans(row["entities"])) - found
                if not missing:
                    continue

                totals["requests"] += 1
                action = row["expected_policy_action"]
                totals[f"expected_{action}_requests"] += 1
                body = {"model": "pdp-shield-mock", "messages": [
                    {"role": "user", "content": row["text"]},
                ]}
                previous = provider.invocations
                reply = client.post("/v1/chat/completions", json=body)
                calls = provider.invocations - previous
                totals["mock_invocations"] += calls
                if action == "block":
                    totals["expected_block_invocations"] += calls
                payload = provider.payloads[-1] if calls else None
                reasons.update(reply.json().get("reason_codes", []))
                for kind, start, end in missing:
                    case = {"request": body, "entities": [{"entity_type": kind, "fragments": [
                        {"message_index": 0, "start_offset": start, "end_offset": end},
                    ]}]}
                    if payload is None:
                        outcome = "blocked"
                    elif independent_leakage(case, payload):
                        outcome = "complete_identifier_forwarded"
                    else:
                        outcome = "forwarded_without_complete_identifier"
                    outcomes[kind][outcome] += 1
    return {
        "dataset": "PrivacyBench-US v2 held-out extraction subset, diagnostic replay",
        "partial_identifier_leakage": "not measured",
        "requests": dict(totals),
        "entities": {kind: dict(results) for kind, results in outcomes.items()},
        "reason_codes": dict(reasons),
    }


if __name__ == "__main__":
    from tools.frozen_source import frozen_source

    with frozen_source("v1.1") as source:
        subprocess.run([
            sys.executable, "-I", "-c",
            "import json, runpy, sys; from pathlib import Path; "
            "sys.path.insert(0, sys.argv[1]); "
            "diagnostic = runpy.run_path(sys.argv[2])['diagnostic']; "
            "print(json.dumps(diagnostic(Path(sys.argv[1])), indent=2, sort_keys=True))",
            str(source), str(Path(__file__).resolve()),
        ], cwd=source, check=True)
