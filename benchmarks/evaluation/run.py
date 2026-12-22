"""Reproduce PrivacyBench-US results from verified local dataset files."""

import argparse
import csv
import hashlib
import json
import platform
import resource
import subprocess
import sys
from collections import defaultdict
from importlib.metadata import distributions
from pathlib import Path
from unittest.mock import patch

from benchmarks.output import checked_output, new_run_dir

from ..baselines.detectors import (
    PDP,
    PRESIDIO_MODEL_VERSION,
    PRESIDIO_TYPES,
    PRESIDIO_VERSION,
    SPACY_VERSION,
    Presidio,
    PresidioUnavailable,
    regex_only,
)
from ..generators.corpus import SIZES
from ..generators.v2 import SEED, build_v2
from .enforcement import run_gateway, summarize
from .errors import extraction_errors
from .metrics import evaluate
from .performance import LENGTHS, run_performance

ROOT = Path(__file__).resolve().parents[2]


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(directory, manifest, name):
    path = directory / name
    expected = manifest["files"][name]
    if _hash(path) != expected["sha256"]:
        raise ValueError(f"Dataset digest mismatch for {name}")
    with path.open(encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle]
    if len(rows) != expected["count"]:
        raise ValueError(f"Dataset count mismatch for {name}")
    return rows


def _csv(path, rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
                    encoding="utf-8")


def _hardware():
    result = {"architecture": platform.machine(), "os": platform.system(),
              "release": platform.release()}
    if platform.system() == "Darwin":
        try:
            completed = subprocess.run(
                ["system_profiler", "SPHardwareDataType", "-json"],
                capture_output=True, check=True, text=True, timeout=5,
            )
            hardware = json.loads(completed.stdout)["SPHardwareDataType"][0]
            for key in ("chip_type", "machine_name", "number_processors", "physical_memory"):
                result[key] = hardware.get(key)
        except (OSError, subprocess.SubprocessError, KeyError, IndexError, ValueError):
            result["hardware_profiler"] = "unavailable"
    return result


def _sources():
    files = [
        *ROOT.joinpath("pdp_shield").rglob("*.py"), *ROOT.joinpath("benchmarks").rglob("*.py"),
        ROOT / "policies/us-financial-services.yaml",
    ]
    return {str(path.relative_to(ROOT)): _hash(path) for path in sorted(files)}


def _experiment_models():
    system = PDP()
    models = {
        "regex": (regex_only, system.types),
        "pdp_shield": (system, system.types),
        "pdp_no_normalization": (system.without_normalization, system.types),
        "pdp_no_card_luhn": (system.without_card_luhn, system.types),
        "pdp_no_reconstruction": (PDP(reconstruction=False), system.types),
        "pdp_no_context_disposition": (PDP(contextual_classification=False), system.types),
    }
    status = {"configured_version": PRESIDIO_VERSION, "model_version": PRESIDIO_MODEL_VERSION,
              "spacy_version": SPACY_VERSION,
              "intended_coverage": sorted(PRESIDIO_TYPES)}
    try:
        presidio = Presidio()
    except (PresidioUnavailable, ImportError, OSError) as error:
        status["status"] = "unavailable"
        status["reason"] = str(error)
    else:
        models["presidio"] = (presidio, presidio.types)
        status["status"] = "measured"
    return models, status


def run(dataset, output, *, seed, splits, replicates, latency):
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
    if manifest["seed"] != seed:
        raise ValueError("Seed does not match stored dataset manifest")
    output = new_run_dir(output)
    models, presidio_status = _experiment_models()
    result = {
        "dataset": manifest, "host": _hardware(), "python": platform.python_version(),
        "dependencies": {dist.metadata["Name"]: dist.version for dist in distributions()},
        "source_hashes": _sources(), "presidio": presidio_status, "extraction": {},
        "gateway": {}, "configuration": {"seed": seed, "splits": splits,
                                        "bootstrap_replicates": replicates},
    }
    errors = {"extraction_native": {}, "gateway": {}}
    metrics_csv = []
    per_entity_csv = []
    requests_csv = []
    for split in splits:
        rows = read_rows(dataset, manifest, f"text-{split}.jsonl")
        rules = {}
        errors["extraction_native"][split] = {}
        for name, (detector, coverage) in models.items():
            predictions = [detector(row["text"]) for row in rows]
            tracks = {"native": coverage}
            if name in {"regex", "pdp_shield", "presidio"}:
                tracks["presidio_coverage"] = coverage & PRESIDIO_TYPES
            rules[name] = {}
            for track, included in tracks.items():
                measured = evaluate(rows, predictions, included, seed=seed, replicates=replicates)
                rules[name][track] = measured
                tag = {"split": split, "system": name, "track": track}
                metrics_csv.append(tag | measured["micro"] | {
                    f"macro_{metric}": value for metric, value in measured["macro"].items()
                } | {"records": measured["samples"],
                     "negative_fpr": measured["false_positive_negative"]["rate"]})
                per_entity_csv.extend(
                    tag | {"entity_type": kind} | data
                    for kind, data in measured["per_entity"].items()
                )
            errors["extraction_native"][split][name] = extraction_errors(
                rows, predictions, coverage,
            )
        result["extraction"][split] = rules

        cases = read_rows(dataset, manifest, f"gateway-{split}.jsonl")
        assessed = run_gateway(cases)
        requests_csv.extend(assessed)
        scenarios = defaultdict(list)
        for row in assessed:
            scenarios[row["scenario"]].append(row)
        with patch("pdp_shield.gateway.inspection.validate_egress", return_value=True):
            without_egress = summarize(run_gateway(cases))
        result["gateway"][split] = {
            "no_independent_egress": without_egress,
            "overall": summarize(assessed), "scenarios": {
            name: summarize(group) for name, group in scenarios.items()
        }}
        failures = [
            row for row in assessed if (
                row["expected_action"] != row["observed_action"]
                or row["expected_status"] != row["http_status"] or row["leaked_entities"]
                or row["unnecessary_change"]
                or (row["expected_action"] == "block" and row["provider_invocations"])
            )
        ]
        errors["gateway"][split] = sorted(
            failures, key=lambda row: (
                -(row["expected_action"] == "block" and bool(row["provider_invocations"])),
                -row["leaked_entities"], row["sample_id"],
            ),
        )
        print(f"{split}: evaluated {len(rows)} extraction records and {len(cases)} gateway cases")
    timings = run_performance(LENGTHS) if latency else []
    result["latency"] = timings
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform in {"darwin", "linux"}:
        result["process_peak_rss_bytes"] = rss if sys.platform == "darwin" else rss * 1024
    _json(output / "metrics.json", result)
    _json(output / "error_analysis.json", errors)
    _csv(output / "metrics.csv", metrics_csv)
    _csv(output / "per_entity_results.csv", per_entity_csv)
    _csv(output / "latency_results.csv", timings)
    _csv(output / "gateway_results.csv", requests_csv)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=ROOT / "benchmarks/datasets/v2")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--splits", nargs="+", choices=list(SIZES), default=list(SIZES))
    parser.add_argument("--bootstrap", type=int, default=1000)
    parser.add_argument("--generate", action="store_true", help="regenerate the versioned JSONL")
    parser.add_argument("--skip-latency", action="store_true")
    args = parser.parse_args()
    if args.bootstrap < 1 or len(set(args.splits)) != len(args.splits):
        parser.error("Bootstrap must be positive and splits must be unique")
    checked_output(args.output_dir)
    if args.generate:
        build_v2(args.dataset_dir, seed=args.seed)
    run(args.dataset_dir, args.output_dir, seed=args.seed, splits=args.splits,
        replicates=args.bootstrap, latency=not args.skip_latency)


if __name__ == "__main__":
    main()
