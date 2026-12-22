import json

import pytest

from benchmarks.evaluation.disclosure import classify_value, score_disclosure


@pytest.mark.parametrize(("kind", "original", "piece"), [
    ("US_SSN", "234-56-7891", "56-789"),
    ("US_ITIN", "912-50-2478", "50-247"),
    ("US_PHONE", "202-555-0124", "555-01"),
    ("CREDIT_CARD", "4242424242424242", "424242"),
    ("ABA_ROUTING", "123456780", "45678"),
    ("BANK_ACCOUNT", "700018375921", "83759"),
    ("EMAIL", "practice17@example.invalid", "practice"),
    ("API_KEY", "ghp_TrainingSyntheticABCDEF1234", "Synthetic"),
])
def test_type_specific_partial(kind, original, piece):
    assert classify_value(kind, original, [piece]) == "partial"
    assert classify_value(kind, original, [original]) == "complete"
    assert classify_value(kind, original, ["[REDACTED]"]) == "redacted"


def test_approved_mask_requires_explicit_fixture_authorization():
    assert classify_value("US_PHONE", "202-555-0124", ["***0124"]) == "partial"
    assert classify_value("US_PHONE", "202-555-0124", ["***0124"],
                          approved_suffix=4) == "approved_mask"
    assert classify_value("US_PHONE", "202-555-0124", ["***0125"],
                          approved_suffix=4) == "unclassified"


@pytest.mark.parametrize(("kind", "identifier", "common"), [
    ("US_PHONE", "202-555-0124", "202"),
    ("EMAIL", "practice17@example.invalid", "example.invalid"),
    ("API_KEY", "ghp_TrainingSynthetic12345678", "ghp_"),
])
def test_common_components_are_insufficient(kind, identifier, common):
    assert classify_value(kind, identifier, [common]) == "unclassified"


def _case(contents, entity):
    return {"request": {"messages": [
        {"role": "user", "content": item} for item in contents
    ]}, "entities": [entity]}


def _wire(*messages):
    return json.dumps({"messages": [
        {"role": "user", "content": item} for item in messages
    ]}).encode()


def test_cross_message_partial_scoring_and_unnecessary_edit():
    fragments = [{"message_index": 0, "start_offset": 7, "end_offset": 14},
                 {"message_index": 1, "start_offset": 0, "end_offset": 4}]
    entity = {"entity_type": "US_PHONE", "fragments": fragments}
    case = _case(["Phone: 202-555", "0124 | Ticket 202555"], entity)
    assert score_disclosure(case, _wire("Phone: 202-555", "0124 | Ticket 202555"))[
        "identifiers"] == {"complete": 1}
    assert score_disclosure(case, _wire("Phone: 202-555", "[REDACTED] | Ticket 202555"))[
        "identifiers"] == {"partial": 1}
    assert score_disclosure(case, _wire("Phone: [REDACTED]", "[REDACTED] | Ticket 202555"))[
        "identifiers"] == {"redacted": 1}
    assert score_disclosure(case, _wire("Changed: [REDACTED]", "[REDACTED] | Ticket 202555")) == {
        "identifiers": {"unclassified": 1}, "unnecessary_edit": True,
        "unattributed_value_present": False,
    }
    assert score_disclosure(case, None) == {
        "identifiers": {"blocked": 1},
        "unnecessary_edit": None,
        "unattributed_value_present": False,
    }


def test_security_suite_generator_is_deterministic():
    from benchmarks.generators.security_holdout import generate

    texts, requests = generate()
    assert (texts, requests) == generate()
    assert len(texts) == 480 and len(requests) == 384
    assert len({row["sample_id"] for row in texts + requests}) == 864
    for row in texts:
        for entity in row["entities"]:
            start, end = entity["start_offset"], entity["end_offset"]
            assert 0 <= start < end <= len(row["text"])


def test_equal_values_count_only_surviving_literals():
    value = "fixture@example.invalid"
    occurrences = [
        {"entity_type": "EMAIL", "fragments": [
            {"message_index": index, "start_offset": 0, "end_offset": len(value)},
        ]}
        for index in range(2)
    ]
    case = _case([value, value], occurrences[0])
    case["entities"] = occurrences
    aligned = score_disclosure(case, _wire("[EMAIL_1]", value))
    assert aligned["identifiers"] == {"complete": 1, "redacted": 1}
    assert aligned["unattributed_value_present"] is False
    unaligned = score_disclosure(case, _wire(f"Changed: {value}"))
    assert unaligned["identifiers"] == {"complete": 1, "unclassified": 1}
    assert unaligned["unattributed_value_present"] is True
