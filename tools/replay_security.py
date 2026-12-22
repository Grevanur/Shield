"""Replay v3/v4 with verified archived engines and scorers in a new directory."""

import argparse
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path

from benchmarks.output import checked_output

from .frozen_source import frozen_source

_ENTRY = """
import sys
from pathlib import Path

engine, scorer, dataset, output, track, version, timing = sys.argv[1:]
sys.path.insert(0, engine)
import pdp_shield
sys.path.insert(0, scorer)
if track == "v3":
    from benchmarks.evaluation.security_holdout import evaluate_holdout
    evaluate_holdout(Path(dataset), Path(output), latency=timing == "True")
else:
    from benchmarks.evaluation.security_v4 import evaluate_dataset
    mode = "rc2" if version == "rc2" else "candidate"
    evaluate_dataset(Path(dataset), Path(output), mode=mode, timing=timing == "True")
"""


def replay(track, version, dataset, output, *, timing=False):
    output = checked_output(output)
    with ExitStack() as stack:
        rc3 = stack.enter_context(frozen_source("1.1.0rc3-replay")) if track == "v4" else None
        engine = stack.enter_context(frozen_source("1.1.0rc2")) if version == "rc2" else rc3
        subprocess.run(
            [sys.executable, "-I", "-c", _ENTRY, str(engine), str(rc3 or engine),
             str(dataset.resolve()), str(output), track, version, str(timing)],
            cwd=engine, check=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--track", required=True, choices=("v3", "v4"))
    parser.add_argument("--engine", choices=("rc2", "rc3"), default="rc2")
    parser.add_argument("--timing", action="store_true")
    args = parser.parse_args()
    if args.track == "v3" and args.engine != "rc2":
        parser.error("v3 reproduction uses the rc2 snapshot")
    replay(args.track, args.engine, args.dataset_dir, args.output_dir, timing=args.timing)


if __name__ == "__main__":
    main()
