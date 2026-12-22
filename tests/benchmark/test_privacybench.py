import json
from collections import Counter
from itertools import combinations

import pytest

from benchmarks.baselines.detectors import PDP, regex_only
from benchmarks.evaluation.enforcement import independent_leakage, summarize, unnecessary_change
from benchmarks.evaluation.metrics import Counts, count, evaluate, exact
from benchmarks.evaluation.performance import run_performance, time_calls
from benchmarks.evaluation.run import read_rows
from benchmarks.generators.build import build, template_similarity, validate_text
from benchmarks.generators.corpus import SEED, SIZES, TYPES, annotated_parts, generate
from benchmarks.generators.gateway_cases import GATEWAY_SIZES, generate_gateway


def test_generate_deterministic_with_split_local_randomness():
    sizes = {"development": 100, "validation": 100}
    one = list(generate(seed=SEED, sizes=sizes))
    assert one == list(generate(seed=SEED, sizes=sizes))
    assert one != list(generate(seed=SEED + 1, sizes=sizes))
    validation = [row for row in one if row["split"] == "validation"]
    assert validation == list(generate(seed=SEED, sizes={"validation": 100}))


def test_gold_spans_use_python_indices_in_original_unicode():
    text, spans = annotated_parts(["🙂 [", ("EMAIL", "ａ＠example.invalid"), "]"])
    assert spans == [{"entity_type": "EMAIL", "start_offset": 3, "end_offset": len(text) - 1}]
    assert text[3:-1] == "ａ＠example.invalid"


def test_corpus_partitions_are_disjoint_and_have_declared_sizes():
    records = list(generate())
    assert Counter(row["split"] for row in records) == SIZES
    validate_text(records)
    text_family = {}
    for row in records:
        text_family.setdefault(row["split"], set()).add(row["template_family"])
    assert all(not a & b for a, b in combinations(text_family.values(), 2))
    assert template_similarity() < 0.8
    assert {hit["entity_type"] for row in records for hit in row["entities"]} == set(TYPES)


def test_gateway_splits_have_distinct_request_bodies_and_fragment_annotations():
    cases = list(generate_gateway())
    assert Counter(row["split"] for row in cases) == GATEWAY_SIZES
    owners = {}
    for row in cases:
        serialized = json.dumps(row["request"], sort_keys=True)
        assert owners.setdefault(serialized, row["split"]) == row["split"]
    case = next(row for row in cases if row["scenario"] == "split_value")
    gold = case["entities"][0]["fragments"]
    parts = [
        case["request"]["messages"][part["message_index"]]["content"][
            part["start_offset"]:part["end_offset"]
        ]
        for part in gold
    ]
    assert parts[0].endswith("@") and parts[1] == "example.invalid"


def test_validate_rejects_invalid_span_and_cross_split_duplicates():
    source = next(generate())
    with pytest.raises(ValueError, match="Invalid annotated span"):
        validate_text([source | {"entities": [
            {"entity_type": "US_SSN", "start_offset": -1, "end_offset": 10},
        ]}])
    with pytest.raises(ValueError, match="duplicate across splits"):
        validate_text([source, source | {"sample_id": "other", "split": "test"}])


def test_manifest_reproduces_bytes_and_rejects_tampering(tmp_path):
    first = build(tmp_path / "first")
    second = build(tmp_path / "second")
    assert first == second
    assert len(read_rows(tmp_path / "first", first, "text-test.jsonl")) == 6000
    (tmp_path / "first" / "text-test.jsonl").write_text("")
    with pytest.raises(ValueError, match="digest mismatch"):
        read_rows(tmp_path / "first", first, "text-test.jsonl")


def test_exact_match_duplicates_offsets_and_unsupported_labels():
    gold = [("EMAIL", 0, 5), ("EMAIL", 6, 9), ("ABA_ROUTING", 10, 19)]
    predicted = [("EMAIL", 0, 5), ("EMAIL", 0, 5), ("EMAIL", 6, 8), ("ABA_ROUTING", 10, 18)]
    result = count(exact(gold, predicted, {"EMAIL"})).as_metrics()
    assert result == {"tp": 1, "fp": 1, "fn": 1, "support": 2,
                      "precision": 0.5, "recall": 0.5, "f1": 0.5}


def test_empty_counts_and_missing_positive_distinct():
    assert Counts().as_metrics()["f1"] is None
    assert Counts(fn=2).as_metrics()["f1"] == 0
    assert count(exact([], [], set(TYPES))) == Counts()


def test_disaggregation_no_duplicate_or_unsupported_penalty():
    records = [
        {"scenario": "hard_negative", "language": "en", "noise_category": "none",
         "template_family": "negative", "entities": []},
        {"scenario": "clean_structured", "language": "en", "noise_category": "none",
         "template_family": "positive", "entities": [
             {"entity_type": "EMAIL", "start_offset": 0, "end_offset": 3},
             {"entity_type": "ABA_ROUTING", "start_offset": 4, "end_offset": 13},
         ]},
    ]
    result = evaluate(
        records, [[("EMAIL", 1, 3)], [("EMAIL", 0, 3), ("EMAIL", 0, 3)]],
        {"EMAIL"}, seed=1, replicates=20,
    )
    assert result["micro"]["f1"] == pytest.approx(2 / 3)
    assert result["macro"]["recall"] == 1
    assert result["duplicate_predictions_removed"] == 1
    assert result["unsupported_gold_by_type"] == {"ABA_ROUTING": 1}
    assert result["false_positive_negative"] == {"samples": 1, "flagged": 1, "rate": 1}
    assert result["bootstrap_95"]["precision"] == [0.5, 0.5]


def test_leakage_uses_payload_and_independent_unicode_equivalence():
    text = "X: ４٢４２-4242\u200b-4242-4242"
    case = {
        "request": {"messages": [{"role": "user", "content": text}]},
        "entities": [{"entity_type": "CREDIT_CARD", "fragments": [
            {"message_index": 0, "start_offset": 3, "end_offset": len(text)},
        ]}],
    }
    residual = b'{"messages":[{"role":"user","content":"X: 4242424242424242"}]}'
    sanitized = b'{"messages":[{"role":"user","content":"X: [REDACTED]"}]}'
    too_much = b'{"messages":[{"role":"user","content":"[REDACTED]"}]}'
    assert independent_leakage(case, residual) == 1
    assert independent_leakage(case, sanitized) == 0
    assert independent_leakage(case, None) == 0
    assert unnecessary_change(case, sanitized) is False
    assert unnecessary_change(case, too_much) is True


def test_cross_message_leakage_in_exact_payload_is_counted():
    case = next(row for row in generate_gateway() if row["scenario"] == "split_value")
    raw = json.dumps(case["request"]).encode()
    assert independent_leakage(case, raw) == 1
    assert unnecessary_change(case, raw) is None


def test_expected_block_reaching_provider_uses_correct_denominators():
    shared = {
        "expected_status": 403, "http_status": 200, "expected_action": "block",
        "observed_action": "allow", "scenario": "history",
        "provider_invocations": 1, "restricted_entities": 2,
        "leaked_entities": 1, "unnecessary_change": False,
    }
    result = summarize([shared, shared | {
        "http_status": 403, "observed_action": "block", "provider_invocations": 0,
        "leaked_entities": 0, "unnecessary_change": None,
    }])
    assert result["policy_decision_accuracy"] == 0.5
    assert result["identifier_leakage_rate"] == 0.25
    assert result["identifier_leakage_forwarded"] == 0.5
    assert result["request_leakage_rate"] == 0.5
    assert result["incorrectly_permitted"] == 1
    assert result["provider_calls_expected_block"] == 1


def test_normalization_ablation_preserves_production_detector():
    system = PDP()
    text = "Contact ａ＠example.invalid"
    assert system(text)
    assert not system.without_normalization(text)
    assert system(text)
    assert not regex_only(text)


def test_latency_harness_executes_all_three_stages():
    rows = run_performance((100,), warmup=1, repetitions=2, batches=2)
    assert {row["stage"] for row in rows} == {"detector", "sanitization", "gateway_asgi"}
    assert all(row["observations"] == 4 and row["p99_ms"] > 0 for row in rows)
    with pytest.raises(ValueError, match="timing configuration"):
        time_calls(lambda: None, warmup=0, repetitions=0, batches=1)
