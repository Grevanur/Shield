"""Reproduce published v4 metrics using the archived rc3 evaluator."""

import argparse
from pathlib import Path

from tools.replay_security import replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timing", action="store_true")
    args = parser.parse_args()
    replay("v4", "rc3", args.dataset_dir, args.output_dir, timing=args.timing)


if __name__ == "__main__":
    main()
