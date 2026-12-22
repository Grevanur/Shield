import json
from collections import Counter

from benchmarks.generators.corpus import FAMILIES, SIZES
from benchmarks.generators.v2 import GATEWAY_SIZES, SEED, build_v2, generate_gateway, generate_text


def test_v2_families_and_requests_are_fresh():
    old = {
        family.name for groups in FAMILIES.values() for families in groups for family in families
    }
    records = list(generate_text())
    assert Counter(row["split"] for row in records) == SIZES
    assert not old & {row["template_family"] for row in records}
    assert Counter(row["split"] for row in generate_gateway()) == GATEWAY_SIZES


def test_v2_manifest_is_seeded_and_reproducible(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    assert build_v2(first) == build_v2(second)
    manifest = json.loads((first / "manifest.json").read_text())
    assert manifest["version"] == 2
    assert manifest["seed"] == SEED
    assert manifest["max_cross_split_template_trigram_jaccard"] < 0.8
    assert manifest["files"]["text-test.jsonl"]["count"] == 6000
    assert manifest["files"]["gateway-test.jsonl"]["count"] == 360
