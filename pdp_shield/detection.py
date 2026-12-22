"""Normalized scanning, original span validation, and deterministic overlap resolution."""

from bisect import bisect_left
from collections.abc import Iterable, Mapping
from math import isfinite
from typing import Protocol

from .models import Disposition, Evidence, Finding, is_entity_name
from .normalization import normalize
from .recognizers import BUILTIN_RECOGNIZERS, Recognizer
from .reconstruction import operational_context, reconstruct


def resolve_overlaps(findings: Iterable[Finding]) -> tuple[Finding, ...]:
    """Prefer confidence, then length, then leftmost span and lexical metadata."""
    ranked = sorted(
        findings,
        key=lambda hit: (
            -hit.confidence, hit.start - hit.end, hit.start, hit.entity_type,
            hit.detection_method, hit.validation_status, hit.reason_codes,
        ),
    )
    starts: list[int] = []
    accepted: list[Finding] = []
    for hit in ranked:
        index = bisect_left(starts, hit.start)
        if index and accepted[index - 1].end > hit.start:
            continue
        if index < len(starts) and starts[index] < hit.end:
            continue
        starts.insert(index, hit.start)
        accepted.insert(index, hit)
    return tuple(accepted)


class Scanner(Protocol):
    def scan(
        self, text: str, *, enabled: Iterable[str] | None = None,
    ) -> tuple[Finding, ...]: ...


class Detector:
    def __init__(
        self,
        recognizers: Iterable[Recognizer] = BUILTIN_RECOGNIZERS,
        *,
        max_chars: int = 32_768,
        reconstruction: bool = True,
        contextual_classification: bool = True,
    ) -> None:
        if type(max_chars) is not int or max_chars <= 0:
            raise ValueError("Invalid character limit")
        self._recognizers: dict[str, Recognizer] = {}
        for recognizer in recognizers:
            name = recognizer.entity_type
            if not is_entity_name(name) or name in self._recognizers:
                raise ValueError("Invalid or duplicate recognizer entity type")
            self._recognizers[name] = recognizer
        self._max_chars = max_chars
        self._reconstruct = reconstruction and recognizers is BUILTIN_RECOGNIZERS
        self._classify = contextual_classification and recognizers is BUILTIN_RECOGNIZERS

    @property
    def entity_types(self) -> frozenset[str]:
        return frozenset(self._recognizers)

    def analyze(
        self,
        text: str,
        *,
        enabled: Iterable[str] | None = None,
        min_confidence: Mapping[str, float] | None = None,
    ) -> tuple[Finding, ...]:
        return resolve_overlaps(
            hit for hit in self.scan(text, enabled=enabled, min_confidence=min_confidence)
            if hit.disposition == Disposition.CONFIRMED
        )

    def scan(
        self,
        text: str,
        *,
        enabled: Iterable[str] | None = None,
        min_confidence: Mapping[str, float] | None = None,
    ) -> tuple[Finding, ...]:
        """Retain overlaps so enforcement can inspect lower-ranked findings too."""
        if type(text) is not str or len(text) > self._max_chars:
            raise ValueError("Invalid text or character limit exceeded")
        selected = self.entity_types if enabled is None else frozenset(enabled)
        thresholds = {} if min_confidence is None else min_confidence
        if not selected <= self.entity_types or not thresholds.keys() <= selected:
            raise ValueError("Unknown or disabled recognizer")
        if any(
            type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 1
            for value in thresholds.values()
        ):
            raise ValueError("Invalid confidence threshold")
        normalized = normalize(text)
        findings: dict[tuple[str, int, int], Finding] = {}

        def collect(kind: str, left: int, right: int, evidence: Evidence) -> None:
            start, end = normalized.original_span(left, right)
            suspicious = self._classify and operational_context(normalized.text, left, kind)
            score = min(0.75, evidence.confidence) if suspicious else evidence.confidence
            if score < thresholds.get(kind, 0.0):
                return
            reason_codes = evidence.reason_codes + (("COMPETING_OPERATIONAL_CONTEXT",)
                                                      if suspicious else ())
            disposition = Disposition.SUSPICIOUS if suspicious else evidence.disposition
            hit = Finding(
                kind, start, end, score, evidence.detection_method, evidence.validation_status,
                reason_codes, disposition,
            )
            key = kind, start, end
            if key not in findings or findings[key].confidence < score:
                findings[key] = hit

        for entity_type in sorted(selected):
            for candidate in self._recognizers[entity_type].recognize(normalized.text):
                collect(entity_type, candidate.start, candidate.end, candidate.evidence)
        if self._reconstruct:
            for kind, start, end, evidence in reconstruct(normalized.text, selected):
                left, right = normalized.original_span(start, end)
                if any(hit.entity_type == kind and hit.start <= left and right <= hit.end
                       for hit in findings.values()):
                    continue
                collect(kind, start, end, evidence)
        return tuple(findings.values())
