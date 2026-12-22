"""Replay archived v1 and v1.1 code against the unchanged v2 benchmark."""

import argparse
import subprocess
import sys
from pathlib import Path

from benchmarks.output import checked_output, new_run_dir

from .frozen_source import ROOT, frozen_source


def replay(version, output, skip_latency):
    destination = checked_output(output / version)
    with frozen_source(version) as source:
        arguments = [
            sys.executable, "-I", "-c",
            "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); "
            "runpy.run_module('benchmarks.evaluation.run', run_name='__main__')",
            str(source), "--dataset-dir", str(ROOT / "benchmarks/datasets/v2"),
            "--output-dir", str(destination), "--seed", "20270119",
        ]
        if version == "v1":
            arguments.extend(["--splits", "test"])
        if skip_latency:
            arguments.append("--skip-latency")
        subprocess.run(arguments, cwd=source, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="New results directory")
    parser.add_argument("--skip-latency", action="store_true")
    args = parser.parse_args()
    output = new_run_dir(args.output_dir)
    for version in ("v1", "v1.1"):
        replay(version, output, args.skip_latency)


if __name__ == "__main__":
    main()
