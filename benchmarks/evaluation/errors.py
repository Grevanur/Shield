"""Exact matching failure taxonomy with short evidence references."""

from collections import Counter, defaultdict

from .metrics import exact, spans


def _overlaps(left, right):
    return left[1] < right[2] and right[1] < left[2]


def extraction_errors(records, predictions, support):
    frequency = Counter()
    examples = defaultdict(list)
    for row, predicted in zip(records, predictions, strict=True):
        truth = [span for span in spans(row["entities"]) if span[0] in support]
        predicted = [span for span in predicted if span[0] in support]
        _, false_positives, false_negatives = exact(truth, predicted, support)
        for grouping, items, peers in (
            ("miss", false_negatives, set(predicted)),
            ("false_positive", false_positives, set(truth)),
        ):
            for span in sorted(items):
                if any(other[0] != span[0] and other[1:] == span[1:] for other in peers):
                    subtype = "type_mismatch"
                elif any(other[0] == span[0] and _overlaps(other, span) for other in peers):
                    subtype = "offset_mismatch"
                elif grouping == "miss" and row["noise_category"] not in {"none", "multiple"}:
                    subtype = "miss_on_noisy_input"
                else:
                    subtype = "unmatched"
                key = grouping, subtype, span[0]
                frequency[key] += 1
                if len(examples[key]) < 3:
                    examples[key].append({
                        "sample_id": row["sample_id"], "span": span, "scenario": row["scenario"],
                        "noise": row["noise_category"], "template": row["template_family"],
                    })
    return [
        {"direction": direction, "category": category, "entity": entity, "count": number,
         "impact": "privacy" if direction == "miss" else "utility",
         "examples": examples[direction, category, entity]}
        for (direction, category, entity), number in sorted(
            frequency.items(), key=lambda item: (-item[1], item[0]),
        )
    ]
