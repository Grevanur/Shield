"""Per-request inspection of messages, boundary views, and the exact outbound bytes."""

import json
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from time import perf_counter

from ..detection import Detector, resolve_overlaps
from ..models import Disposition, Finding
from ..policy import Action, Destination, Policy, evaluate_findings
from ..sanitization import EnforcementResult, ReplacementScope, enforce
from .egress import validate_egress
from .schemas import ChatRequest

_Span = tuple[str, int, int]


def _encode(document: dict) -> bytes:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True, slots=True)
class PreparedChat:
    action: Action
    reason_codes: tuple[str, ...]
    payload: bytes | None = field(default=None, repr=False)


def _span(hit: Finding) -> _Span:
    return hit.entity_type, hit.start, hit.end


class Inspection:
    def __init__(self, detector: Detector, policy: Policy, destination: Destination) -> None:
        self._detector = detector
        self.policy = policy
        self.destination = destination
        self.counts: Counter[str] = Counter()
        self.detection_ms = 0.0

    def scan(self, text: str, *, enabled: Iterable[str] | None = None) -> tuple[Finding, ...]:
        start = perf_counter()
        try:
            return self._detector.scan(text, enabled=enabled)
        finally:
            self.detection_ms += (perf_counter() - start) * 1000

    def _count(self, findings: Iterable[Finding]) -> None:
        self.counts.update(entity for entity, _, _ in {_span(hit) for hit in findings})

    def analyze(self, text: str) -> tuple[Finding, ...]:
        findings = self.scan(text, enabled=self.policy.enabled_recognizers)
        self._count(findings)
        return resolve_overlaps(
            hit for hit in findings if hit.disposition == Disposition.CONFIRMED
        )

    def sanitize(
        self, text: str, replacements: ReplacementScope | None = None,
    ) -> EnforcementResult:
        result = enforce(
            text, detector=self, policy=self.policy, destination=self.destination,
            replacement_scope=replacements,
        )
        self._count(decision.finding for decision in result.decisions)
        return result

    def _restricted(self, text: str) -> tuple[Finding, ...]:
        findings = self.scan(text, enabled=self.policy.enabled_recognizers)
        return tuple(
            item.finding for item in evaluate_findings(self.policy, findings)
            if item.action != Action.ALLOW
        )

    def prepare_text(self, text: str, *, max_outbound_bytes: int) -> EnforcementResult:
        result = self.sanitize(text)
        if result.action == Action.BLOCK or result.text is None:
            return result
        try:
            payload = _encode({"text": result.text})
        except Exception:
            return EnforcementResult(Action.BLOCK, None, ("OUTBOUND_INSPECTION_FAILED",))
        reasons = self._check_outbound(payload, [result.text], max_outbound_bytes)
        return EnforcementResult(Action.BLOCK, None, reasons) if reasons else result

    def _check_outbound(
        self, payload: bytes, texts: list[str], max_outbound_bytes: int,
    ) -> tuple[str, ...]:
        if len(payload) > max_outbound_bytes:
            return ("OUTBOUND_SIZE_LIMIT",)
        try:
            residual = self._restricted(payload.decode("utf-8"))
            if not residual:
                residual = self._boundary_findings(texts, [set() for _ in texts])
            if residual:
                self._count(residual)
                return ("RESIDUAL_RESTRICTED_ENTITY",)
        except Exception:
            return ("OUTBOUND_INSPECTION_FAILED",)
        try:
            if not validate_egress(payload, self.policy):
                return ("INDEPENDENT_EGRESS_BLOCK",)
        except Exception:
            return ("INDEPENDENT_EGRESS_FAILED",)
        return ()

    def _boundary_findings(
        self, texts: list[str], local_spans: list[set[_Span]],
    ) -> tuple[Finding, ...]:
        if len(texts) < 2:
            return ()
        pieces = [text.strip() for text in texts]
        stripped = [len(text) - len(text.lstrip()) for text in texts]
        for separator in ("", "\n"):
            starts = []
            cursor = 0
            for piece in pieces:
                starts.append(cursor)
                cursor += len(piece) + len(separator)
            covered = [
                (entity, base + start - removed, base + end - removed)
                for base, removed, spans in zip(starts, stripped, local_spans, strict=True)
                for entity, start, end in spans
            ]
            uncovered = []
            for hit in self._restricted(separator.join(pieces)):
                index = bisect_right(starts, hit.start) - 1
                start = hit.start - starts[index]
                end = hit.end - starts[index]
                projected = (hit.entity_type, start + stripped[index], end + stripped[index])
                if end <= len(pieces[index]) and projected in local_spans[index]:
                    continue
                # A join can extend an already-restricted email into the next word.
                # Allow its local edit to run, then demand a clean outbound boundary view.
                if any(
                    entity == hit.entity_type == "EMAIL" and hit.start == start < end < hit.end
                    for entity, start, end in covered
                ):
                    continue
                uncovered.append(hit)
            if uncovered:
                return tuple(uncovered)
        return ()

    def prepare_chat(self, request: ChatRequest, *, max_outbound_bytes: int) -> PreparedChat:
        replacements = ReplacementScope()
        input_texts = [message.content for message in request.messages]
        output_texts: list[str] = []
        local_spans: list[set[_Span]] = []
        actions: set[Action] = set()
        for text in input_texts:
            result = self.sanitize(text, replacements)
            if result.action == Action.BLOCK or result.text is None:
                return PreparedChat(Action.BLOCK, result.reason_codes)
            output_texts.append(result.text)
            actions.add(result.action)
            local_spans.append({
                _span(item.finding) for item in result.decisions if item.action != Action.ALLOW
            })

        try:
            split_hits = self._boundary_findings(input_texts, local_spans)
        except Exception:
            return PreparedChat(Action.BLOCK, ("BOUNDARY_INSPECTION_FAILED",))
        if split_hits:
            self._count(split_hits)
            return PreparedChat(Action.BLOCK, ("CROSS_MESSAGE_RESTRICTED_ENTITY",))

        try:
            messages = [
                {"role": message.role, "content": text}
                for message, text in zip(request.messages, output_texts, strict=True)
            ]
            payload = _encode(
                {"model": request.model, "messages": messages, "stream": False},
            )
        except Exception:
            return PreparedChat(Action.BLOCK, ("OUTBOUND_INSPECTION_FAILED",))
        reasons = self._check_outbound(payload, output_texts, max_outbound_bytes)
        if reasons:
            return PreparedChat(Action.BLOCK, reasons)

        if Action.REDACT in actions:
            return PreparedChat(Action.REDACT, ("REDACTED",), payload)
        if Action.REPLACE in actions:
            return PreparedChat(Action.REPLACE, ("REPLACED",), payload)
        return PreparedChat(Action.ALLOW, ("NO_RESTRICTED_FINDINGS",), payload)
