"""Separate high-risk check of decoded content from the exact provider payload."""

import json
import re
import unicodedata

from ..models import Disposition, EntityType, Finding, ValidationStatus
from ..policy import Action, Policy, evaluate_findings

_LABELS = {
    EntityType.US_SSN: r"ssn|social security(?: number)?|seguro social",
    EntityType.US_PHONE: r"telephone|tel[eé]fono|phone(?: number)?|tel|mobile",
    EntityType.US_ITIN: r"itin|individual taxpayer identification(?: number)?",
    EntityType.CREDIT_CARD: r"(?:payment )?card(?: number)?|tarjeta(?: de pago)?",
    EntityType.BANK_ACCOUNT: r"bank account(?: number)?|account number|n[uú]mero de cuenta",
    EntityType.ABA_ROUTING: r"routing(?: number)?|aba|n[uú]mero de ruta",
}
_NUMBER_FIELDS = re.compile(
    r"(?<!\w)(?:" + "|".join(
        f"(?P<{entity}>{terms})" for entity, terms in _LABELS.items()
    ) + r")\s*[:=]\s{0,12}(?P<body>[0-9](?:[\s.·,/:_\-]{0,6}[0-9]){5,19})(?!\w)",
    re.IGNORECASE,
)
_TOKEN = re.compile(
    r"(?<!\w)(?:gh[pousr]_|github_pat_|sk_(?:test|live)_)"
    r"(?:[\s_:·/\-]{0,6}[A-Za-z0-9]){16,96}(?!\w)",
)
_NUMBER_END = re.compile(r"[\s.·,/:_\-]{0,6}[0-9]")


def _canonical(text):
    characters = []
    for char in unicodedata.normalize("NFKC", text):
        if char.isdecimal():
            characters.append(str(unicodedata.decimal(char)))
        elif unicodedata.category(char) != "Cf":
            characters.append("-" if unicodedata.category(char) == "Pd" else char)
    return "".join(characters)


def _plausible(kind, digits):
    length = len(digits)
    if kind == EntityType.US_SSN:
        return (length == 9 and digits[:3] not in {"000", "666"} and digits[0] != "9"
                and digits[3:5] != "00" and digits[-4:] != "0000")
    if kind == EntityType.US_PHONE:
        national = digits[-10:]
        return ((length == 10 or length == 11 and digits[0] == "1")
                and national[0] in "23456789" and national[3] in "23456789"
                and national[1:3] != "11" and national[4:6] != "11")
    if kind == EntityType.US_ITIN:
        return length == 9 and digits[0] == "9" and digits[3:5] != "00"
    if kind == EntityType.BANK_ACCOUNT:
        return 6 <= length <= 17
    if kind == EntityType.ABA_ROUTING:
        return length == 9 and digits != "000000000"
    if length not in {13, 15, 16, 19} or digits[0] not in "23456":
        return False
    products = (int(digit) * (1 + index % 2) for index, digit in enumerate(reversed(digits)))
    return sum(value - 9 if value > 9 else value for value in products) % 10 == 0


def _signals(text, enabled):
    text = _canonical(text)
    if EntityType.API_KEY in enabled:
        for match in _TOKEN.finditer(text):
            yield EntityType.API_KEY, *match.span()
    for match in _NUMBER_FIELDS.finditer(text):
        kind = next(entity for entity in _LABELS if match[entity] is not None)
        if kind not in enabled or _NUMBER_END.match(text, match.end()):
            continue
        digits = re.sub(r"[^0-9]", "", match["body"])
        if kind == EntityType.US_PHONE and re.fullmatch(
            r"(?:1-?)?(?:[0-9]{10}|[0-9]{3}-[0-9]{3}-[0-9]{4})",
            re.sub(r"\s+", "", match["body"]),
        ) is None:
            continue
        if _plausible(kind, digits):
            yield kind, *match.span("body")


def validate_egress(payload: bytes, policy: Policy) -> bool:
    """Return True only when no independent signal violates the active policy."""
    decoded = json.loads(payload)
    texts = ([decoded["text"]] if "text" in decoded
             else [item["content"] for item in decoded["messages"]])
    views = texts if len(texts) < 2 else [*texts, "\n".join(texts)]
    for view in views:
        findings = (
            Finding(
                kind, start, end, 0.75, "INDEPENDENT_EGRESS", ValidationStatus.CONTEXT_ONLY,
                ("EGRESS_STRUCTURED_SIGNAL",), Disposition.SUSPICIOUS,
            )
            for kind, start, end in _signals(view, policy.enabled_recognizers)
        )
        if any(decision.action != Action.ALLOW for decision in evaluate_findings(policy, findings)):
            return False
    return True
