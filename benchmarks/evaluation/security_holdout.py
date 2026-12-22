"""Score a frozen detector and independent disclosure oracle on the security holdout."""

import argparse
import hashlib
import json
import platform
from collections import Counter
from importlib.metadata import version
from itertools import cycle
from pathlib import Path

from benchmarks.baselines.detectors import PRESIDIO_TYPES, PDP, Presidio, PresidioUnavailable
from benchmarks.output import new_run_dir

from .disclosure import score_disclosure
from .enforcement import run_gateway, summarize
from .metrics import evaluate
from .performance import run_performance, time_calls

ROOT = Path(__file__).resolve().parents[2]


def _rows(directory, name):
    with (directory / f"{name}.jsonl").open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def evaluate_holdout(dataset, output, *, latency=True):
    output = new_run_dir(output)
    text, gateway = _rows(dataset, "text"), _rows(dataset, "gateway")
    detector = PDP()
    predictions = [detector(item["text"]) for item in text]
    extraction = evaluate(text, predictions, detector.types, seed=267843)
    shared = evaluate(text, predictions, PRESIDIO_TYPES, seed=267843)

    presidio = {"status": "unavailable", "coverage": sorted(PRESIDIO_TYPES)}
    try:
        baseline = Presidio()
    except (PresidioUnavailable, ImportError, OSError) as error:
        presidio["reason"] = str(error)
    else:
        hits = [baseline(item["text"]) for item in text]
        presidio.update(
            status="measured", metrics=evaluate(text, hits, baseline.types, seed=267843),
        )
        prompts = cycle(item["text"] for item in text)
        if latency:
            presidio["latency"] = time_calls(lambda: baseline(next(prompts)),
                                             warmup=12, repetitions=30, batches=3)

    records = run_gateway(gateway, disclosure_scorer=score_disclosure)
    counts = Counter(dict.fromkeys((
        "complete", "partial", "redacted", "approved_mask", "blocked", "unclassified",
        "complete_requests", "partial_requests", "eligible_for_utility", "unnecessary_edits",
    ), 0))
    for record in records:
        old = record["disclosure"]
        counts.update(old["identifiers"])
        counts["complete_requests"] += bool(old["identifiers"].get("complete"))
        counts["partial_requests"] += bool(old["identifiers"].get("partial"))
        if record["provider_invocations"]:
            counts["eligible_for_utility"] += 1
            counts["unnecessary_edits"] += bool(old["unnecessary_edit"])
    observed = summarize(records)
    results = {
        "seed": 267843,
        "dataset_sha256": {name: hashlib.sha256((dataset / name).read_bytes()).hexdigest()
                           for name in ("text.jsonl", "gateway.jsonl")},
        "extraction": extraction, "shared_classes": shared,
        "gateway": observed, "disclosure": dict(counts),
        "presidio": presidio, "latency": run_performance((100, 1000)) if latency else [],
        "python": platform.python_version(),
        "dependencies": {name: version(name) for name in (
            "pdp-shield", "fastapi", "starlette", "httpx", "pydantic", "PyYAML",
        )},
    }
    (output / "metrics.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    (output / "gateway.jsonl").write_text("".join(json.dumps(row) + "\n" for row in records))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset-dir", type=Path, default=ROOT / "benchmarks/datasets/security-v3",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--skip-latency", action="store_true")
    args = parser.parse_args()
    evaluate_holdout(args.dataset_dir, args.output_dir, latency=not args.skip_latency)
