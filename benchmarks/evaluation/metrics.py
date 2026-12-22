"""Exact-span counts, disaggregations, and template-family bootstrap."""

import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import mean

from ..baselines.detectors import Span


@dataclass
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add(self, other):
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn

    def as_metrics(self):
        return {
            "tp": self.tp, "fp": self.fp, "fn": self.fn,
            "support": self.tp + self.fn,
            "precision": rate(self.tp, self.tp + self.fp),
            "recall": rate(self.tp, self.tp + self.fn),
            "f1": rate(2 * self.tp, 2 * self.tp + self.fp + self.fn),
        }


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def exact(gold, predicted, supported):
    truth = {span for span in gold if span[0] in supported}
    predictions = {span for span in predicted if span[0] in supported}
    return truth & predictions, predictions - truth, truth - predictions


def spans(entities) -> list[Span]:
    return [(entity["entity_type"], entity["start_offset"], entity["end_offset"])
            for entity in entities]


def count(parts):
    return Counts(*(len(part) for part in parts))


def _bootstrap(clusters, replicates, seed):
    rng = random.Random(seed)
    strata = list(clusters.values())
    scores = defaultdict(list)
    for _ in range(replicates):
        total = Counts()
        for families in strata:
            keys = sorted(families)
            for key in rng.choices(keys, k=len(keys)):
                total.add(families[key])
        for metric in ("precision", "recall", "f1"):
            value = total.as_metrics()[metric]
            if value is not None:
                scores[metric].append(value)
    result = {}
    for metric, values in scores.items():
        values.sort()
        last = len(values) - 1
        result[metric] = [values[round(0.025 * last)], values[round(0.975 * last)]]
    return result


def evaluate(records, predictions, supported, *, seed, replicates=1000):
    total = Counts()
    entities = {entity: Counts() for entity in sorted(supported)}
    breakdown = defaultdict(Counts)
    population = Counter()
    excluded_gold = Counter()
    clusters = defaultdict(lambda: defaultdict(Counts))
    clean_negatives = negative_flagged = duplicate_predictions = 0
    for row, raw_predictions in zip(records, predictions, strict=True):
        actual = spans(row["entities"])
        excluded_gold.update(span[0] for span in set(actual) if span[0] not in supported)
        tp, fp, fn = exact(actual, raw_predictions, supported)
        filtered = [item for item in raw_predictions if item[0] in supported]
        duplicate_predictions += len(filtered) - len(set(filtered))
        observed = count((tp, fp, fn))
        total.add(observed)
        clusters[row["scenario"]][row["template_family"]].add(observed)
        for entity in entities:
            local = tuple({item for item in part if item[0] == entity} for part in (tp, fp, fn))
            entities[entity].add(count(local))
        for field in ("scenario", "language", "noise_category"):
            key = field, row[field]
            breakdown[key].add(observed)
            population[key] += 1
        if row["scenario"] == "hard_negative":
            clean_negatives += 1
            negative_flagged += bool(fp)

    per_entity = {entity: value.as_metrics() for entity, value in entities.items()}
    macro = {}
    for metric in ("precision", "recall", "f1"):
        defined = [result[metric] for result in per_entity.values() if result[metric] is not None]
        macro[metric] = mean(defined) if defined else None

    return {
        "samples": len(records), "coverage": sorted(supported), "micro": total.as_metrics(),
        "macro": macro, "per_entity": per_entity,
        "strata": [
            {"dimension": name, "value": value, "samples": population[(name, value)],
             **observed.as_metrics()}
            for (name, value), observed in sorted(breakdown.items())
        ],
        "false_positive_negative": {"samples": clean_negatives, "flagged": negative_flagged,
                                    "rate": rate(negative_flagged, clean_negatives)},
        "duplicate_predictions_removed": duplicate_predictions,
        "unsupported_gold_by_type": dict(excluded_gold),
        "bootstrap_95": _bootstrap(clusters, replicates, seed),
    }
