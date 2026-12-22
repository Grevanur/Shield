"""Detection metadata and recognizer contracts."""

import re
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

_ENTITY_NAME = re.compile(r"[A-Z][A-Z0-9_]{0,47}")


def is_entity_name(value: object) -> bool:
    return isinstance(value, str) and _ENTITY_NAME.fullmatch(value) is not None


class EntityType(StrEnum):
    US_SSN = "US_SSN"
    US_ITIN = "US_ITIN"
    CREDIT_CARD = "CREDIT_CARD"
    US_PHONE = "US_PHONE"
    EMAIL = "EMAIL"
    ABA_ROUTING = "ABA_ROUTING"
    BANK_ACCOUNT = "BANK_ACCOUNT"
    API_KEY = "API_KEY"


class Disposition(StrEnum):
    CONFIRMED = "confirmed"
    SUSPICIOUS = "suspicious"


class ValidationStatus(StrEnum):
    FORMAT_VALID = "FORMAT_VALID"
    CHECKSUM_VALID = "CHECKSUM_VALID"
    CONTEXT_ONLY = "CONTEXT_ONLY"


@dataclass(frozen=True, slots=True)
class Evidence:
    confidence: float
    detection_method: str
    validation_status: ValidationStatus
    reason_codes: tuple[str, ...]
    disposition: Disposition = Disposition.CONFIRMED

    def __post_init__(self) -> None:
        if not isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("Invalid confidence")
        if not is_entity_name(self.detection_method) or not self.reason_codes or not all(
            is_entity_name(code) for code in self.reason_codes
        ):
            raise ValueError("Invalid evidence codes")
        if not isinstance(self.validation_status, ValidationStatus):
            raise ValueError("Invalid validation status")


@dataclass(frozen=True, slots=True)
class Finding:
    """A half-open span in Python character indices of the original input."""

    entity_type: str
    start: int
    end: int
    confidence: float
    detection_method: str
    validation_status: ValidationStatus
    reason_codes: tuple[str, ...]
    disposition: Disposition = Disposition.CONFIRMED
