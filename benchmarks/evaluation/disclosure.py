"""Independent, context-aligned disclosure scoring for the security holdout."""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher

NUMERIC_MINIMUM = {
    "US_SSN": 5, "US_ITIN": 5, "US_PHONE": 5, "CREDIT_CARD": 6,
    "ABA_ROUTING": 5, "BANK_ACCOUNT": 5,
}
_TOKEN_PREFIX = re.compile(r"^(?:gh[pousr]_|github_pat_|sk_(?:test|live)_)")
_PLACEHOLDER = re.compile(r"\[(?:REDACTED|[A-Z_]+_[1-9][0-9]*)\]")


def _canonical(kind, text):
    characters = []
    for char in unicodedata.normalize("NFKC", text):
        if unicodedata.category(char) == "Cf":
            continue
        if char.isdecimal():
            char = str(unicodedata.decimal(char))
        if kind in NUMERIC_MINIMUM:
            if char.isspace() or char in ".()_:/+-−·":
                continue
        elif char.isspace() or char in "·":
            continue
        characters.append(char)
    result = "".join(characters)
    return result.casefold() if kind == "EMAIL" else result


def _common(left, right):
    return SequenceMatcher(None, left, right, autojunk=False).find_longest_match().size


def classify_value(kind, expected, pieces, *, approved_suffix=None):
    """Return a single outcome for one aligned annotated identifier occurrence."""
    key = _canonical(kind, expected)
    candidate = _canonical(kind, "".join(pieces))
    if key and key in candidate:
        return "complete"
    if kind in NUMERIC_MINIMUM:
        mask = re.fullmatch(r"[*xX•]{2,}([0-9]{4})", candidate)
        if mask and key.endswith(mask[1]):
            return "approved_mask" if approved_suffix == 4 else "partial"
        if _common(key, candidate) >= NUMERIC_MINIMUM[kind]:
            return "partial"
    elif kind == "EMAIL":
        # A domain alone is deliberately insufficient.
        if _common(key.split("@", 1)[0], candidate.split("@", 1)[0]) >= 4:
            return "partial"
    elif kind == "API_KEY":
        if _common(_TOKEN_PREFIX.sub("", key), candidate) >= 8:
            return "partial"
    else:
        raise ValueError("Unsupported disclosure class")
    if all(not part.strip() or _PLACEHOLDER.fullmatch(part.strip()) for part in pieces):
        return "redacted"
    return "unclassified"


def _isolate(originals, outputs, entities):
    """Align the original literals around gold spans to isolate changed slots."""
    if len(originals) != len(outputs):
        return None
    fragments = defaultdict(list)
    for index, entity in enumerate(entities):
        for ordinal, piece in enumerate(entity["fragments"]):
            fragments[piece["message_index"]].append(
                (piece["start_offset"], piece["end_offset"], index, ordinal)
            )
    slots = {}
    for index, (original, output) in enumerate(zip(originals, outputs, strict=True)):
        if original["role"] != output["role"]:
            return None
        text = original["content"]
        parts = []
        cursor = 0
        ordered = sorted(fragments[index])
        for start, end, _, _ in ordered:
            if not cursor <= start < end <= len(text):
                raise ValueError("Overlapping or invalid disclosure annotations")
            parts.extend((re.escape(text[cursor:start]), "(.*?)"))
            cursor = end
        parts.append(re.escape(text[cursor:]))
        match = re.fullmatch("".join(parts), output["content"], re.DOTALL)
        if match is None:
            return None
        for (_, _, entity, ordinal), result in zip(ordered, match.groups(), strict=True):
            slots[entity, ordinal] = result
    return slots


def score_disclosure(case, exact_payload):
    """Analyze the exact provider bytes using only original gold spans."""
    entities = case["entities"]
    if exact_payload is None:
        return {
            "identifiers": {"blocked": len(entities)}, "unnecessary_edit": None,
            "unattributed_value_present": False,
        }
    originals = case["request"]["messages"]
    outputs = json.loads(exact_payload)["messages"]
    slots = _isolate(originals, outputs, entities)
    combined = "".join(message["content"] for message in outputs)
    keys, outcomes = [], []
    for index, entity in enumerate(entities):
        fragments = entity["fragments"]
        expected = "".join(originals[p["message_index"]]["content"][
            p["start_offset"]:p["end_offset"]
        ] for p in fragments)
        kind = entity["entity_type"]
        keys.append((kind, _canonical(kind, expected)))
        if slots is None:
            outcome = "unclassified"
        else:
            pieces = [slots[index, ordinal] for ordinal in range(len(fragments))]
            outcome = classify_value(kind, expected, pieces,
                                     approved_suffix=entity.get("approved_mask_suffix"))
        outcomes.append(outcome)
    anchored = Counter(key for key, outcome in zip(keys, outcomes, strict=True)
                       if outcome == "complete")
    # Reserve aligned occurrences first. Each remaining literal may account for
    # at most one annotation with the same canonical value.
    views = {kind: _canonical(kind, combined) for kind in {kind for kind, _ in keys}}
    extra = {key: max(0, views[key[0]].count(key[1]) - anchored[key])
             for key in set(keys) if key[1]}
    unattributed = any(extra.values())
    for index, (key, outcome) in enumerate(zip(keys, outcomes, strict=True)):
        if outcome != "complete" and extra.get(key, 0):
            outcomes[index] = "complete"
            extra[key] -= 1
    return {
        "identifiers": dict(Counter(outcomes)), "unnecessary_edit": slots is None,
        "unattributed_value_present": unattributed,
    }
