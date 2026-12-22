import json
import subprocess
from pathlib import Path

import pytest

from benchmarks.generators.security_v4 import DEV_SEED, HOLDOUT_SEED, contamination, write
from tools.frozen_source import frozen_source
from tools.replay_security import replay

ROOT = Path(__file__).resolve().parents[2]


def test_v4_reproduces_frozen_jsonl_and_tracks_perturbations(tmp_path):
    frozen_root = ROOT / "benchmarks/datasets/security-v4"
    out = tmp_path / "reproduction"
    generated = write(out, "holdout", HOLDOUT_SEED)
    frozen = json.loads((frozen_root / "manifest.json").read_text())
    text = [json.loads(line) for line in (frozen_root / "text.jsonl").read_bytes().splitlines()]
    gateway = [
        json.loads(line) for line in (frozen_root / "gateway.jsonl").read_bytes().splitlines()
    ]
    assert generated["files"] == frozen["files"]
    assert generated["contamination"] == frozen["contamination"]
    for filename in frozen["files"]:
        assert (out / filename).read_bytes() == (frozen_root / filename).read_bytes()
    assert len(text) == 552 and len(gateway) == 624
    assert sum(row["variant"] == "modified" for row in text) == 336
    assert sum(row["variant"] == "noop" for row in text) == 48
    assert {row["noise_category"] for row in gateway if row["variant"] == "modified"} >= {
        "wrap_before", "wrap_after", "cross_message",
    }
    assert all(frozen["contamination"][label] == 0 for label in (
        "exact_overlap", "canonical_record_overlap", "template_family_overlap",
        "nonstandard_canonical_identifier_overlap",
    ))


def test_v4_checks_hash_before_scoring(tmp_path):
    out = tmp_path / "development"
    write(out, "development", DEV_SEED)
    with (out / "text.jsonl").open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(subprocess.CalledProcessError):
        replay("v4", "rc3", out, tmp_path / "result")
    assert not (tmp_path / "result").exists()


def test_v4_rejects_canonical_duplicate_across_split():
    base = {"entities": [], "template_family": "North intake template", "text": "Fiction № 34"}
    counterpart = base | {"template_family": "Southern review", "text": " fiction No ３４ "}
    with pytest.raises(ValueError, match="contamination"):
        contamination([base], [counterpart])


def test_v4_source_matches_scoring_freeze():
    recorded = ROOT / "benchmarks/snapshots/1.1.0rc3.json"
    with frozen_source("1.1.0rc3-replay") as source:
        assert (source / recorded.relative_to(ROOT)).read_bytes() == recorded.read_bytes()
