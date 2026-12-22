"""Inspect and sanitize one text payload without retaining original values."""

import re
from collections import Counter
from dataclasses import dataclass, field

from .detection import Scanner
from .models import EntityType, is_entity_name
from .normalization import normalize
from .policy import Action, Destination, EntityDecision, Policy, evaluate_findings

_NUMERIC_ENTITIES = frozenset({
    EntityType.US_SSN, EntityType.US_ITIN, EntityType.CREDIT_CARD, EntityType.ABA_ROUTING,
    EntityType.BANK_ACCOUNT,
})


@dataclass(frozen=True, slots=True)
class EnforcementResult:
    action: Action
    text: str | None = field(repr=False)
    reason_codes: tuple[str, ...]
    decisions: tuple[EntityDecision, ...] = ()


@dataclass(frozen=True, slots=True)
class _Edit:
    start: int
    end: int
    action: Action
    entity_type: str


def _edits(text: str, decisions: tuple[EntityDecision, ...]) -> list[_Edit]:
    edits = sorted(
        (_Edit(item.finding.start, item.finding.end, item.action, item.finding.entity_type)
         for item in decisions if item.action in (Action.REDACT, Action.REPLACE)),
        key=lambda edit: (edit.start, edit.end, edit.entity_type),
    )
    merged: list[_Edit] = []
    for edit in edits:
        if not 0 <= edit.start < edit.end <= len(text) or not is_entity_name(edit.entity_type):
            raise ValueError("Invalid edit")
        if merged and edit.start < merged[-1].end:
            previous = merged[-1]
            if edit.action == previous.action and edit.entity_type == previous.entity_type:
                if previous.end >= edit.end:
                    continue
                if previous.start == edit.start:
                    merged[-1] = edit
                    continue
            merged[-1] = _Edit(
                previous.start, max(previous.end, edit.end), Action.REDACT, previous.entity_type,
            )
        else:
            merged.append(edit)
    return merged


def _replacement_key(entity_type: str, value: str) -> str:
    normalized = normalize(value).text
    if entity_type in _NUMERIC_ENTITIES:
        return re.sub(r"[^0-9]", "", normalized)
    if entity_type == EntityType.US_PHONE:
        main, *extension = re.split(r"ext\.?|[x#]", normalized, maxsplit=1, flags=re.IGNORECASE)
        national = re.sub(r"[^0-9]", "", main)[-10:]
        return national + ("x" + extension[0].strip() if extension else "")
    if entity_type == EntityType.EMAIL:
        local, domain = normalized.rsplit("@", 1)
        return f"{local}@{domain.lower()}"
    return normalized


@dataclass(slots=True)
class ReplacementScope:
    """Ephemeral equality keys for one enforcement request."""

    replacements: dict[tuple[str, str], str] = field(default_factory=dict, repr=False)
    counters: Counter[str] = field(default_factory=Counter, repr=False)


def _apply(text: str, edits: list[_Edit], scope: ReplacementScope) -> str:
    parts = []
    cursor = 0
    for edit in edits:
        parts.append(text[cursor:edit.start])
        if edit.action == Action.REDACT:
            parts.append("[REDACTED]")
        else:
            value = _replacement_key(edit.entity_type, text[edit.start:edit.end])
            key = (edit.entity_type, value)
            if key not in scope.replacements:
                scope.counters[edit.entity_type] += 1
                number = scope.counters[edit.entity_type]
                scope.replacements[key] = f"[{edit.entity_type}_{number}]"
            parts.append(scope.replacements[key])
        cursor = edit.end
    parts.append(text[cursor:])
    return "".join(parts)


def enforce(
    text: str, *, detector: Scanner, policy: Policy, destination: Destination,
    replacement_scope: ReplacementScope | None = None,
) -> EnforcementResult:
    """Return an inspected payload, or a block with no outbound text."""
    decisions: tuple[EntityDecision, ...] = ()
    stage = "POLICY_EVALUATION_FAILED"
    try:
        if not isinstance(destination, Destination) or destination != policy.destination:
            return EnforcementResult(Action.BLOCK, None, ("DESTINATION_MISMATCH",))

        stage = "INPUT_INSPECTION_FAILED"
        findings = detector.scan(text, enabled=policy.enabled_recognizers)
        stage = "POLICY_EVALUATION_FAILED"
        decisions = evaluate_findings(policy, findings)
        if any(decision.action == Action.BLOCK for decision in decisions):
            return EnforcementResult(Action.BLOCK, None, ("POLICY_BLOCK",), decisions)

        stage = "SANITIZATION_FAILED"
        edits = _edits(text, decisions)
        outbound = _apply(text, edits, replacement_scope or ReplacementScope()) if edits else text

        stage = "OUTBOUND_INSPECTION_FAILED"
        residual = detector.scan(outbound, enabled=policy.enabled_recognizers)
        stage = "POLICY_EVALUATION_FAILED"
        residual_decisions = evaluate_findings(policy, residual)
        if any(decision.action != Action.ALLOW for decision in residual_decisions):
            return EnforcementResult(Action.BLOCK, None, ("RESIDUAL_RESTRICTED_ENTITY",), decisions)

        if any(edit.action == Action.REDACT for edit in edits):
            return EnforcementResult(Action.REDACT, outbound, ("REDACTED",), decisions)
        if edits:
            return EnforcementResult(Action.REPLACE, outbound, ("REPLACED",), decisions)
        return EnforcementResult(Action.ALLOW, outbound, ("NO_RESTRICTED_FINDINGS",), decisions)
    except Exception:
        # Do not serialize exception messages or tracebacks containing untrusted text.
        return EnforcementResult(Action.BLOCK, None, (stage,), decisions)
