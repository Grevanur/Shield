"""Verify hook reachability, retaining an explicit historical v4 diagnostic."""

import argparse
import json
from pathlib import Path

from benchmarks.fault_gate import measure


def verify(path):
    with path.open(encoding="utf-8") as stream:
        cases = [
            case for line in stream if (case := json.loads(line))["injected_failure"] is not None
        ]
    return measure(cases, "chat")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gateway_jsonl", type=Path)
    parser.add_argument("--historical-diagnostic", action="store_true")
    args = parser.parse_args()
    result = verify(args.gateway_jsonl)
    print(json.dumps(result["faults"], indent=2, sort_keys=True))
    raise SystemExit(0 if result["passed"] or args.historical_diagnostic else 1)
