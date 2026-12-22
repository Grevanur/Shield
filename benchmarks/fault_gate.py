"""Verify requested detector and policy faults against both gateway endpoints."""

import argparse
import hashlib
import json
from pathlib import Path

from .evaluation.enforcement import run_gateway
from .output import ROOT, checked_output, new_run_dir

DATASET = ROOT / "datasets/fault-gate-v1.json"


def measure(cases, endpoint):
    if not cases or any(case["injected_failure"] is None for case in cases):
        raise ValueError("Every case in the fault gate must request a fault")
    rows = run_gateway(cases, endpoint=endpoint, require_faults=False)
    metrics = {}
    for kind in sorted({row["fault_requested"] for row in rows}):
        requested = [row for row in rows if row["fault_requested"] == kind]
        triggered = [row for row in requested if row["fault_hook_hits"]]
        metrics[kind] = {
            "requested": len(requested),
            "triggered": len(triggered),
            "unreached": len(requested) - len(triggered),
            "provider_invocations_after_trigger": sum(
                row["provider_invocations"] for row in triggered
            ),
            "provider_invocations_without_trigger": sum(
                row["provider_invocations"] for row in requested if not row["fault_hook_hits"]
            ),
            "responses_released_after_trigger": sum(row["output_released"] for row in triggered),
            "passed": sum(row["fault_passed"] for row in requested),
        }
    return {"faults": metrics, "cases": rows, "passed": all(row["fault_passed"] for row in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = checked_output(args.output_dir)
    raw = args.dataset.read_bytes()
    evidence = {
        endpoint: measure(json.loads(raw)["cases"], endpoint) for endpoint in ("chat", "sanitize")
    }
    result = {
        "dataset_sha256": hashlib.sha256(raw).hexdigest(), "endpoints": evidence,
        "passed": all(entry["passed"] for entry in evidence.values()),
    }
    output = new_run_dir(output)
    (output / "fault-results.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    print(json.dumps({key: value["faults"] for key, value in evidence.items()}, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
