"""Bounded, field-local recovery of structured identifiers."""

import re

from .models import Disposition, EntityType, Evidence, ValidationStatus
from .recognizers import _luhn_valid, _supported_card

_FIELD_NAMES = {
    EntityType.US_SSN: r"ssn|social security(?: number)?|seguro social",
    EntityType.US_ITIN: r"itin|individual taxpayer identification(?: number)?",
    EntityType.CREDIT_CARD: r"(?:payment[ _-])?card(?:[ _-]number)?|tarjeta(?: de pago)?",
    EntityType.US_PHONE: r"phone(?: number)?|tel[eé]fono|telephone|tel|mobile",
    EntityType.ABA_ROUTING: r"(?:aba[ _-])?routing(?:[ _-]number)?|aba|n[uú]mero de ruta",
    EntityType.BANK_ACCOUNT: (
        r"bank[ _-]account(?:[ _-](?:number|no))?|account[ _-](?:number|no)|"
        r"n[uú]mero de cuenta(?: bancaria)?|cuenta bancaria"
    ),
    EntityType.API_KEY: r"api[ _-]?key|access[ _-]token|bearer|clave[ _-]api",
    EntityType.EMAIL: r"e[ _-]?mail(?: address)?|correo(?: electrónico)?",
}
_FIELDS = re.compile(
    r"(?<!\w)(?:" + "|".join(
        f"(?P<{kind}>{pattern})" for kind, pattern in _FIELD_NAMES.items()
    ) + r")[ \"'*#_]{0,8}(?:[:=][ \"'*#_\t\n]{0,12}|[ \t\n]{1,6})",
    re.IGNORECASE,
)
_NUMBER = re.compile(r"\+?\(?[0-9](?:[ .\n:/_()\-·]{0,6}[0-9]){5,18}")
_NUMBER_TAIL = re.compile(r"(?:[ .\n:/_()\-·]{0,6}[0-9]|[\w])")
_WRAPPED_GROUPS = {
    EntityType.US_SSN: re.compile(r"[0-9]{3}-[0-9]{2}-[0-9]{4}"),
    EntityType.US_ITIN: re.compile(r"[0-9]{3}-[0-9]{2}-[0-9]{4}"),
    EntityType.CREDIT_CARD: re.compile(
        r"(?:[0-9]{4}(?:-[0-9]{4}){3}(?:-[0-9]{3})?|[0-9]{4}-[0-9]{6}-[0-9]{5})",
    ),
}
_WRAPPED_DASH = re.compile(r" *(?:(?:\n *){1,2}- *|-(?: *\n){1,2} *)")
_EMAIL = re.compile(
    r"([A-Za-z0-9._%+\-]+(?:[ \n:·]{1,6}[A-Za-z0-9._%+\-]+){0,3})"
    r"[ \n]{0,2}@[ \n]{0,2}([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,63})"
    r"(?![\w@-]|\.[\w.-])"
)
_TOKEN = re.compile(
    r"(?:gh[pousr]_|github_pat_|sk_(?:test|live)_)"
    r"(?:[ \n:/·]{0,6}[A-Za-z0-9_]){16,96}(?![A-Za-z0-9_])"
)
# Recover the fixed-length credential family even when the marker is split.
_GITHUB = re.compile(
    r"g[ \n:/·]{0,6}h[ \n:/·]{0,6}[pousr][ \n:/·]{0,6}_"
    r"(?:[ \n:/·]{0,6}[A-Za-z0-9]){36}(?![A-Za-z0-9_])"
)
_TOKEN_PREFIX = re.compile(r"gh[pousr]_|github_pat_|sk_(?:test|live)_")
_BUSINESS = re.compile(
    r"(?:invoice(?:[ _-](?:id|number))?[ _-]reference|invoice[ _-](?:id|number)|"
    r"order[ _-](?:reference|id)|tracking[ _-](?:number|id)|product[ _-]identifier|"
    r"internal[ _-]transaction[ _-]reference|rollup[ _-]count)"
    r"[ \"'#:=]{1,12}$", re.IGNORECASE,
)


def operational_context(text, start, entity):
    if entity not in {EntityType.US_SSN, EntityType.US_ITIN, EntityType.CREDIT_CARD}:
        return False
    return _BUSINESS.search(text[max(0, start - 90):start]) is not None


def _digit_evidence(kind, digits, surface):
    length = len(digits)
    if kind == EntityType.US_SSN:
        valid = (length == 9 and 0 < int(digits[:3]) < 900 and digits[:3] != "666"
                 and digits[3:5] != "00" and digits[5:] != "0000")
    elif kind == EntityType.US_ITIN:
        valid = (length == 9 and digits[0] == "9" and int(digits[3:5]) in {
            *range(50, 66), *range(70, 89), *range(90, 93), *range(94, 100),
        })
    elif kind == EntityType.CREDIT_CARD:
        valid = _supported_card(digits) and _luhn_valid(digits)
        if valid:
            return ValidationStatus.CHECKSUM_VALID
    elif kind == EntityType.ABA_ROUTING:
        prefix = int(digits[:2])
        valid = (length == 9 and digits != "000000000"
                 and (prefix <= 12 or 21 <= prefix <= 32 or 61 <= prefix <= 72 or prefix == 80)
                 and sum(int(d) * (3, 7, 1)[i % 3] for i, d in enumerate(digits)) % 10 == 0)
        if valid:
            return ValidationStatus.CHECKSUM_VALID
    elif kind == EntityType.BANK_ACCOUNT:
        # Contextual only. Reject free-form lists with multiple nonstandard separators.
        valid = 6 <= length <= 17 and len(re.findall(r"[:/_·]", surface)) <= 1
        if valid:
            return ValidationStatus.CONTEXT_ONLY
    else:
        national = digits[-10:]
        valid = ((length == 10 or length == 11 and digits[0] == "1")
                 and national[0] in "23456789" and national[3] in "23456789"
                 and national[1:3] != "11" and national[4:6] != "11")
    return ValidationStatus.FORMAT_VALID if valid else None


def _value(kind, text, start):
    if kind == EntityType.EMAIL:
        hit = _EMAIL.match(text, start)
        if hit is not None and re.search(r"[ \n:·]", hit[0]) and len(hit[0]) <= 254:
            local = re.sub(r"[ \n:·]", "", hit[1])
            if 0 < len(local) <= 64 and ".." not in local and not local.startswith("."):
                return hit.end(), ValidationStatus.FORMAT_VALID
        return None
    if kind == EntityType.API_KEY:
        fixed = _GITHUB.match(text, start)
        if fixed is not None and re.search(r"[ \n:/·]", fixed[0]):
            return fixed.end(), ValidationStatus.FORMAT_VALID
        hit = _TOKEN.match(text, start)
        if hit is None or not re.search(r"[ \n:/·]", hit[0]):
            return None
        marker = _TOKEN_PREFIX.match(hit[0])
        body = re.sub(r"[ \n:/·]", "", hit[0][marker.end():])
        if marker[0].startswith("gh") and marker[0] != "github_pat_" and len(body) != 36:
            return None
        return hit.end(), ValidationStatus.FORMAT_VALID

    hit = _NUMBER.match(text, start)
    if hit is None or _NUMBER_TAIL.match(text, hit.end()):
        return None
    display = hit[0]
    phone_line_break = (
        kind == EntityType.US_PHONE
        and "\n" in display
        and re.fullmatch(r"(?:\+?1-?)?[0-9]{3}-[0-9]{3}-[0-9]{4}",
                         re.sub(r"\s+", "", display)) is not None
    )
    group_pattern = _WRAPPED_GROUPS.get(kind)
    grouped_line_break = (
        group_pattern is not None and "\n" in display
        and group_pattern.fullmatch(_WRAPPED_DASH.sub("-", display)) is not None
    )
    if not (phone_line_break or grouped_line_break
            or re.search(r"[:/_·]|[0-9]\s+[0-9]", display)):
        return None
    digits = re.sub(r"[^0-9]", "", display)
    status = _digit_evidence(kind, digits, display)
    if status is not None:
        return hit.end(), status
    return None


def reconstruct(text, selected):
    """Yield normalized spans only inside an explicitly labelled field."""
    for field in _FIELDS.finditer(text):
        kind = field.lastgroup
        if kind not in selected:
            continue
        start = field.end()
        if kind != EntityType.US_PHONE and text[start:start + 1] == "(":
            start += 1
        result = _value(kind, text, start)
        if result is not None:
            end, status = result
            yield kind, start, end, Evidence(
                0.98, "FIELD_RECONSTRUCTION", status,
                ("LABEL_BOUND_RECONSTRUCTION",), Disposition.CONFIRMED,
            )
