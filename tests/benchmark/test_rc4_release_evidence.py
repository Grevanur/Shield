import json
import subprocess
import sys
from hashlib import sha256

import pytest

from benchmarks.evaluation.enforcement import run_gateway
from benchmarks.fault_gate import DATASET, measure
from benchmarks.generators.v2 import build_v2
from benchmarks.output import ROOT, new_run_dir

REPO = ROOT.parent


@pytest.mark.parametrize("endpoint", ["chat", "sanitize"])
def test_fault_probe_records_fail_closed_and_rejects_unreached(endpoint):
    positive = json.loads(DATASET.read_text())["cases"][-1]
    observed, = run_gateway([positive], endpoint=endpoint)
    assert observed["fault_hook_hits"] == 1
    assert observed["reason_codes"] == ["POLICY_EVALUATION_FAILED"]
    assert observed["provider_invocations"] == 0
    assert observed["output_released"] is False
    assert observed["fault_passed"] is True

    negative = positive | {
        "request": {"model": "pdp-shield-mock", "messages": [
            {"role": "user", "content": "Synthetic training notes."},
        ]},
        "entities": [],
    }
    with pytest.raises(ValueError, match="hook hits=0"):
        run_gateway([negative], endpoint=endpoint)
    diagnostic = measure([negative], endpoint)
    assert diagnostic["passed"] is False
    assert diagnostic["faults"]["policy_failure"]["requested"] == 1
    assert diagnostic["faults"]["policy_failure"]["triggered"] == 0


@pytest.mark.parametrize("endpoint", ["chat", "sanitize"])
def test_detector_fault_reaches_the_hook(endpoint):
    case = json.loads(DATASET.read_text())["cases"][0]
    result, = run_gateway([case], endpoint=endpoint)
    assert result["fault_hook_hits"] == 1
    assert result["reason_codes"] == ["INPUT_INSPECTION_FAILED"]
    assert result["provider_invocations"] == 0
    assert result["output_released"] is False


def test_output_guard_blocks_protected_subdirectory_and_symlink(tmp_path):
    target = ROOT / "results/not-a-real-release-run"
    with pytest.raises(ValueError, match="frozen"):
        new_run_dir(target)
    assert not target.exists()
    redirect = tmp_path / "redirect"
    redirect.symlink_to(ROOT / "datasets", target_is_directory=True)
    with pytest.raises(ValueError, match="frozen"):
        build_v2(redirect / "new-fixtures")
    assert not (redirect / "new-fixtures").exists()
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    marker = occupied / "metrics.json"
    marker.write_bytes(b"existing")
    with pytest.raises(FileExistsError, match="exists"):
        new_run_dir(occupied)
    assert marker.read_bytes() == b"existing"


def test_historical_result_paths_are_rejected_by_the_clis():
    path = ROOT / "results/v1.1/metrics.json"
    original = sha256(path.read_bytes()).hexdigest()
    for module, flags in (
        ("benchmarks.evaluation.run", []),
        ("tools.reproduce_evaluation", []),
        ("tools.replay_security", [
            "--track", "v3", "--dataset-dir", str(ROOT / "datasets/security-v3"),
        ]),
    ):
        result = subprocess.run(
            [sys.executable, "-m", module, "--output-dir", str(path.parent), *flags],
            cwd=REPO, capture_output=True, check=False,
        )
        assert result.returncode != 0
        assert b"outside frozen evidence directories" in result.stderr
    assert sha256(path.read_bytes()).hexdigest() == original


@pytest.mark.parametrize(("reference", "expected_code"), [
    ("Order reference: 514-29-7913.", 403),
    ("Invoice reference: 4000-0000-0000-9995.", 200),
])
def test_reference_enforcement_can_differ_from_confirmed_analysis(reference, expected_code):
    from pdp_shield import Detector

    case = {
        "sample_id": "operational-reference", "scenario": "hard_negative", "injected_failure": None,
        "expected_policy_action": "allow", "expected_http_status": 200, "entities": [],
        "request": {"model": "pdp-shield-mock", "messages": [
            {"role": "user", "content": reference},
        ]},
    }
    assert not Detector().analyze(reference)
    for endpoint in ("chat", "sanitize"):
        observed, = run_gateway([case], endpoint=endpoint)
        assert observed["http_status"] == expected_code
        if expected_code == 200:
            assert observed["unnecessary_change"] is True
        else:
            assert observed["output_released"] is False


def test_all_historical_artifact_digests_match():
    evidence = json.loads((ROOT / "snapshots/rc4-historical-sha256.json").read_text())
    for name, digest in evidence.items():
        path = REPO / name
        if not path.exists() and path.parent in {ROOT / "datasets", ROOT / "results"}:
            # Known byte-identical aliases are omitted from the public candidate.
            path = path.parent / "v1" / path.name
            assert evidence[path.relative_to(REPO).as_posix()] == digest
        assert sha256(path.read_bytes()).hexdigest() == digest, name


def test_publication_gate_detects_an_extensionless_sqlite_journal():
    from collections import Counter

    from tools.publication_scan import review_gate, scan

    blobs = {"custom-journal": b"SQLite format 3\0" + b"test-fixture"}
    findings = {}
    scan("custom-journal", blobs["custom-journal"], findings, Counter())
    assert review_gate(findings, blobs, {}) == {"sqlite_database": ["custom-journal"]}
