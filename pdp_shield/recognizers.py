"""Bounded local pattern recognizers and identifier-specific validation."""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from .models import EntityType, Evidence, ValidationStatus

_FORMAT = ValidationStatus.FORMAT_VALID
_CHECKSUM = ValidationStatus.CHECKSUM_VALID
_CONTEXT = ValidationStatus.CONTEXT_ONLY

_SEPARATOR = r"[ .\n-]{0,4}"
_REQUIRED_SEPARATOR = r"[ .\n-]{1,4}"
# Explicit punctuation connectors prevent matching tails of hyphenated or dotted IDs.
_NUMBER_START = r"(?<![\w+])(?<!\w[.-])"
_NUMBER_END = r"(?!\w|[.-][0-9])"
_TAX_ID = re.compile(
    rf"{_NUMBER_START}(?:[0-9]{{9}}|[0-9]{{3}}{_REQUIRED_SEPARATOR}"
    rf"[0-9]{{2}}{_REQUIRED_SEPARATOR}[0-9]{{4}}){_NUMBER_END}"
)
_ROUTING = re.compile(
    rf"{_NUMBER_START}(?:[0-9]{{9}}|[0-9]{{3}}{_REQUIRED_SEPARATOR}"
    rf"[0-9]{{3}}{_REQUIRED_SEPARATOR}[0-9]{{3}}){_NUMBER_END}"
)
_CARD = re.compile(rf"{_NUMBER_START}[0-9](?:{_SEPARATOR}[0-9]){{12,}}")
_PHONE = re.compile(
    rf"{_NUMBER_START}(?:(?:\+1|1){_SEPARATOR})?"
    rf"(?:\([0-9]{{3}}\)|[0-9]{{3}}){_SEPARATOR}[0-9]{{3}}{_SEPARATOR}[0-9]{{4}}"
    rf"(?:[ ]{{0,4}}(?:ext\.?|x|#)[ ]{{0,4}}[0-9]{{1,6}})?{_NUMBER_END}",
    re.IGNORECASE,
)
_EMAIL = re.compile(
    r"(?<![\w.!#$%&'*+/=?^`{|}~@-])"
    r"(?P<markup>\*\*|__)?(?P<value>[A-Za-z0-9!#$%&'*+/=?^`_{|}~-]"
    r"[A-Za-z0-9.!#$%&'*+/=?^`_{|}~-]{0,63}"
    r"@[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?"
    r"\.[A-Za-z]{2,63})(?(markup)(?=(?P=markup))|(?![\w@-]|\.[\w.-]))"
)
_ACCOUNT = re.compile(rf"{_NUMBER_START}[0-9](?:{_SEPARATOR}[0-9]){{5,}}")
_SECRET = re.compile(
    r"(?<![\w.-])[A-Za-z0-9_~+/-][A-Za-z0-9_~+/=.-]{15,2047}"
    r"(?<!\.)(?![\w~+/=-]|\.[\w.~+/=-])"
)
_SIGNATURE = re.compile(
    r"(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{30,255}|"
    r"sk_(?:test|live)_[A-Za-z0-9]{16,255}|"
    r"eyJ[A-Za-z0-9_-]{3,511}\.[A-Za-z0-9_-]{6,1024}\.[A-Za-z0-9_-]{6,512})"
)


def _label(expression: str) -> re.Pattern[str]:
    # A nearby field label, including literal JSON keys and Markdown emphasis.
    return re.compile(rf"(?<!\w)(?:{expression})(?:[\s*_\"'#:=]{{1,16}})$", re.IGNORECASE)


_SSN_LABEL = _label(r"ssn|social security(?: number)?|seguro social")
_ITIN_LABEL = _label(r"itin|individual taxpayer identification(?: number)?")
_PHONE_LABEL = _label(r"phone(?: number)?|telephone|tel|tel[eé]fono|mobile")
_ROUTING_LABEL = _label(r"(?:aba[ _-])?routing(?:[ _-]number)?|aba|n[uú]mero de ruta")
_ACCOUNT_LABEL = _label(
    r"bank[ _-]account(?:[ _-](?:number|no))?|account[ _-](?:number|no)|"
    r"n[uú]mero de cuenta(?: bancaria)?|cuenta bancaria"
)
_SECRET_LABEL = _label(r"api[ _-]?key|access[ _-]token|bearer|clave[ _-]api")
_FOREIGN_PHONE_PREFIX = re.compile(r"\+[0-9]{1,3}[ .\n-]{0,4}$")

# Known numeric continuations: do not classify a truncated prefix of a longer value.
_NUMERIC_END = re.compile(_NUMBER_END)


@dataclass(frozen=True, slots=True)
class Candidate:
    """Recognizer output in normalized character indices."""

    start: int
    end: int
    evidence: Evidence


class Recognizer(Protocol):
    """A trusted plugin examines normalized text and returns candidates of one type."""

    @property
    def entity_type(self) -> str: ...

    def recognize(self, text: str) -> Iterable[Candidate]: ...


@dataclass(frozen=True, slots=True)
class PatternRecognizer:
    entity_type: str
    pattern: re.Pattern[str]
    validate: Callable[[re.Match[str]], Evidence | None]

    def recognize(self, text: str) -> Iterable[Candidate]:
        for match in self.pattern.finditer(text):
            evidence = self.validate(match)
            if evidence is not None:
                span = match.span("value" if "value" in self.pattern.groupindex else 0)
                yield Candidate(*span, evidence)


def _preceding(match: re.Match[str]) -> str:
    return match.string[max(0, match.start() - 80):match.start()]


def _digits(text: str) -> str:
    return "".join(char for char in text if "0" <= char <= "9")


def _tax_evidence(match: re.Match[str], label: re.Pattern[str], reason: str) -> Evidence | None:
    if label.search(_preceding(match)):
        return Evidence(0.98, "PATTERN_FORMAT_CONTEXT", _FORMAT, (reason, "FIELD_LABEL"))
    if len(match[0]) > 9:
        return Evidence(0.90, "PATTERN_FORMAT", _FORMAT, (reason, "GROUPED_FORMAT"))
    return None


def _ssn(match: re.Match[str]) -> Evidence | None:
    digits = _digits(match[0])
    area = int(digits[:3])
    if area in {0, 666} or area >= 900 or digits[3:5] == "00" or digits[5:] == "0000":
        return None
    return _tax_evidence(match, _SSN_LABEL, "SSN_FORMAT")


_ITIN_GROUPS = {*range(50, 66), *range(70, 89), *range(90, 93), *range(94, 100)}


def _itin(match: re.Match[str]) -> Evidence | None:
    digits = _digits(match[0])
    if digits[0] != "9" or int(digits[3:5]) not in _ITIN_GROUPS:
        return None
    return _tax_evidence(match, _ITIN_LABEL, "ITIN_FORMAT")


def _supported_card(digits: str) -> bool:
    size = len(digits)
    return (
        (size in {13, 16, 19} and digits.startswith("4"))
        or (size == 15 and digits.startswith(("34", "37")))
        or (size == 16 and (51 <= int(digits[:2]) <= 55 or 2221 <= int(digits[:4]) <= 2720))
        or (size in {16, 19} and (
            digits.startswith(("6011", "65"))
            or 644 <= int(digits[:3]) <= 649
            or 622126 <= int(digits[:6]) <= 622925
        ))
    )


def _luhn_valid(digits: str) -> bool:
    total = 0
    for position, digit in enumerate(reversed(digits)):
        value = int(digit)
        if position % 2:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _card(match: re.Match[str]) -> Evidence | None:
    if not _NUMERIC_END.match(match.string, match.end()):
        return None
    digits = _digits(match[0])
    if _supported_card(digits) and _luhn_valid(digits):
        return Evidence(0.97, "PATTERN_CHECKSUM", _CHECKSUM, ("CARD_PREFIX", "LUHN_MATCH"))
    return None


def _phone(match: re.Match[str]) -> Evidence | None:
    main = re.split(r"ext\.?|[x#]", match[0], maxsplit=1, flags=re.IGNORECASE)[0]
    national = _digits(main)[-10:]
    if (
        national[0] not in "23456789"
        or national[3] not in "23456789"
        or national[1:3] == "11"
        or national[4:6] == "11"
        or _FOREIGN_PHONE_PREFIX.search(_preceding(match))
    ):
        return None
    if _PHONE_LABEL.search(_preceding(match)):
        return Evidence(0.96, "PATTERN_FORMAT_CONTEXT", _FORMAT, ("NANP_FORMAT", "FIELD_LABEL"))
    if main.startswith("+1") or re.search(r"[ ().\n-]", main):
        return Evidence(0.88, "PATTERN_FORMAT", _FORMAT, ("NANP_FORMAT", "GROUPED_FORMAT"))
    return None


def _email(match: re.Match[str]) -> Evidence | None:
    local, domain = match["value"].split("@")
    if (
        local.endswith(".")
        or ".." in local
        or len(domain) > 253
        or any(len(label) > 63 or label.startswith("-") or label.endswith("-")
               for label in domain.split("."))
    ):
        return None
    return Evidence(0.97, "PATTERN_FORMAT", _FORMAT, ("EMAIL_SYNTAX",))


def _routing(match: re.Match[str]) -> Evidence | None:
    if not _ROUTING_LABEL.search(_preceding(match)):
        return None
    digits = _digits(match[0])
    prefix = int(digits[:2])
    if not (0 <= prefix <= 12 or 21 <= prefix <= 32 or 61 <= prefix <= 72 or prefix == 80):
        return None
    weights = (3, 7, 1) * 3
    if digits != "000000000" and sum(int(d) * w for d, w in zip(digits, weights)) % 10 == 0:
        return Evidence(
            0.99, "PATTERN_CHECKSUM_CONTEXT", _CHECKSUM, ("ABA_CHECKSUM", "FIELD_LABEL"),
        )
    return None


def _account(match: re.Match[str]) -> Evidence | None:
    if not _ACCOUNT_LABEL.search(_preceding(match)) or not _NUMERIC_END.match(
        match.string, match.end()
    ):
        return None
    digits = _digits(match[0])
    if 6 <= len(digits) <= 17:
        return Evidence(0.88, "CONTEXTUAL_PATTERN", _CONTEXT, ("ACCOUNT_LABEL", "NUMERIC_LENGTH"))
    return None


def _secret(match: re.Match[str]) -> Evidence | None:
    if _SIGNATURE.fullmatch(match[0]):
        return Evidence(0.99, "TOKEN_SIGNATURE", _FORMAT, ("KNOWN_TOKEN_FORMAT",))
    if (
        _SECRET_LABEL.search(_preceding(match))
        and any(char.isalpha() for char in match[0])
        and len(set(match[0])) >= 6
    ):
        return Evidence(0.90, "CONTEXTUAL_PATTERN", _CONTEXT, ("CREDENTIAL_LABEL", "TOKEN_SHAPE"))
    return None


BUILTIN_RECOGNIZERS: tuple[Recognizer, ...] = (
    PatternRecognizer(EntityType.US_SSN, _TAX_ID, _ssn),
    PatternRecognizer(EntityType.US_ITIN, _TAX_ID, _itin),
    PatternRecognizer(EntityType.CREDIT_CARD, _CARD, _card),
    PatternRecognizer(EntityType.US_PHONE, _PHONE, _phone),
    PatternRecognizer(EntityType.EMAIL, _EMAIL, _email),
    PatternRecognizer(EntityType.ABA_ROUTING, _ROUTING, _routing),
    PatternRecognizer(EntityType.BANK_ACCOUNT, _ACCOUNT, _account),
    PatternRecognizer(EntityType.API_KEY, _SECRET, _secret),
)
