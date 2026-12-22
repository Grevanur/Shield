"""Independent regex patterns and optional pinned Presidio structured recognizers."""

import re
from importlib.metadata import PackageNotFoundError, version
from unittest.mock import patch

from pdp_shield import Detector
from pdp_shield.normalization import NormalizedText

from ..generators.corpus import TYPES

REGEX = {
    "US_SSN": re.compile(r"(?<!\w)([0-8][0-9]{2}[ .-]?[0-9]{2}[ .-]?[0-9]{4})(?!\w)"),
    "US_ITIN": re.compile(r"(?<!\w)(9[0-9]{2}[ .-]?[0-9]{2}[ .-]?[0-9]{4})(?!\w)"),
    "CREDIT_CARD": re.compile(r"(?<!\w)([0-9](?:[ -]?[0-9]){12,18})(?!\w|[ -]?[0-9])"),
    "EMAIL": re.compile(r"(?<![\w@])([a-z0-9.+_%-]+@[a-z0-9.-]+\.[a-z]{2,})(?!\w)", re.I),
    "US_PHONE": re.compile(
        r"(?<![\w+])((?:\+?1[ .-]?)?(?:\([0-9]{3}\)|[0-9]{3})"
        r"[ .-]?[0-9]{3}[ .-]?[0-9]{4})(?!\w)"
    ),
    "ABA_ROUTING": re.compile(
        r'(?:routing[ _]number|número de ruta|ABA)[" :\t=]{1,10}([0-9]{9})(?!\w)', re.I
    ),
    "BANK_ACCOUNT": re.compile(
        r'(?:bank[ _]account|número de cuenta)[" :\t=]{1,10}([0-9]{6,17})(?!\w)', re.I
    ),
    "API_KEY": re.compile(
        r"(?<!\w)((?:gh[pousr]_|sk_(?:test|live)_)[a-z0-9_]{16,100})(?!\w)", re.I
    ),
}
PRESIDIO_VERSION = "2.2.360"
PRESIDIO_MODEL_VERSION = "3.8.0"
SPACY_VERSION = "3.8.7"
PRESIDIO_MAPPING = {
    "US_SSN": "US_SSN", "US_ITIN": "US_ITIN", "CREDIT_CARD": "CREDIT_CARD",
    "EMAIL_ADDRESS": "EMAIL", "PHONE_NUMBER": "US_PHONE", "US_BANK_NUMBER": "BANK_ACCOUNT",
}
PRESIDIO_TYPES = frozenset(PRESIDIO_MAPPING.values())
Span = tuple[str, int, int]


def regex_only(text: str) -> list[Span]:
    return [(entity, *match.span(1)) for entity, pattern in REGEX.items()
            for match in pattern.finditer(text)]


class PDP:
    types = frozenset(TYPES)

    def __init__(self, **detector_options):
        self.detector = Detector(**detector_options)

    def __call__(self, text):
        return [(hit.entity_type, hit.start, hit.end) for hit in self.detector.analyze(text)]

    def without_normalization(self, text):
        with patch("pdp_shield.detection.normalize",
                   lambda text: NormalizedText(text, tuple(range(len(text))))):
            return self(text)

    def without_card_luhn(self, text):
        with patch("pdp_shield.recognizers._luhn_valid", return_value=True):
            return self(text)


class PresidioUnavailable(RuntimeError):
    pass


class Presidio:
    types = PRESIDIO_TYPES

    def __init__(self):
        for package, expected in (
            ("presidio-analyzer", PRESIDIO_VERSION), ("spacy", SPACY_VERSION),
            ("en-core-web-sm", PRESIDIO_MODEL_VERSION),
        ):
            try:
                actual = version(package)
            except PackageNotFoundError:
                raise PresidioUnavailable(f"{package}=={expected} unavailable locally") from None
            if actual != expected:
                raise PresidioUnavailable(f"{package}=={expected} required; found {actual}")

        from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
        from presidio_analyzer.nlp_engine import SpacyNlpEngine
        from presidio_analyzer.predefined_recognizers import (
            CreditCardRecognizer,
            EmailRecognizer,
            PhoneRecognizer,
            UsBankRecognizer,
            UsItinRecognizer,
            UsSsnRecognizer,
        )

        registry = RecognizerRegistry()
        for recognizer in (
            UsSsnRecognizer(), UsItinRecognizer(), CreditCardRecognizer(), EmailRecognizer(),
            PhoneRecognizer(supported_regions=("US",)), UsBankRecognizer(),
        ):
            registry.add_recognizer(recognizer)
        engine = SpacyNlpEngine(models=[{"lang_code": "en", "model_name": "en_core_web_sm"}])
        self.analyzer = AnalyzerEngine(
            registry=registry, nlp_engine=engine, supported_languages=["en"],
        )

    def __call__(self, text):
        return [
            (PRESIDIO_MAPPING[hit.entity_type], hit.start, hit.end)
            for hit in self.analyzer.analyze(
                text=text, language="en", entities=list(PRESIDIO_MAPPING), score_threshold=0.05,
            )
        ]
