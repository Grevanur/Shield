from dataclasses import asdict

import pytest

from pdp_shield import Candidate, Detector, EntityType, Evidence, ValidationStatus
from pdp_shield.normalization import normalize

# Fictitious fixtures. Format-valid invented numbers can coincide with real assignments.
SSN = "234-56-7891"
ITIN = "912-50-2478"
CARD = "4242 4242 4242 4242"
PHONE = "+1 (202) 555-0123 ext. 81"
EMAIL = "demo+sample@example.invalid"
ROUTING = "123456780"
ACCOUNT = "7000010024816"
TOKEN = "ghp_" + "DemoFixtureOnly123" * 2


@pytest.mark.parametrize(
    ("prefix", "value", "entity", "status"),
    [
        ("", SSN, EntityType.US_SSN, ValidationStatus.FORMAT_VALID),
        ("seguro social: ", "234567891", EntityType.US_SSN, ValidationStatus.FORMAT_VALID),
        ("", ITIN, EntityType.US_ITIN, ValidationStatus.FORMAT_VALID),
        ("ITIN=", "912502478", EntityType.US_ITIN, ValidationStatus.FORMAT_VALID),
        ("", CARD, EntityType.CREDIT_CARD, ValidationStatus.CHECKSUM_VALID),
        ("card: ", "3782-822463-10005", EntityType.CREDIT_CARD, ValidationStatus.CHECKSUM_VALID),
        ("", PHONE, EntityType.US_PHONE, ValidationStatus.FORMAT_VALID),
        ("teléfono: ", "2025550123", EntityType.US_PHONE, ValidationStatus.FORMAT_VALID),
        ("mailto:", EMAIL, EntityType.EMAIL, ValidationStatus.FORMAT_VALID),
        ('{"routing_number":"', ROUTING, EntityType.ABA_ROUTING, ValidationStatus.CHECKSUM_VALID),
        ("número de ruta: ", "123–456–780", EntityType.ABA_ROUTING,
         ValidationStatus.CHECKSUM_VALID),
        ("número de cuenta: ", ACCOUNT, EntityType.BANK_ACCOUNT, ValidationStatus.CONTEXT_ONLY),
        ('"bank_account": ', "0007-123456", EntityType.BANK_ACCOUNT, ValidationStatus.CONTEXT_ONLY),
        ("token: ", TOKEN, EntityType.API_KEY, ValidationStatus.FORMAT_VALID),
        ("authorization: Bearer ", "Fake-fixture-token-v1.a", EntityType.API_KEY,
         ValidationStatus.CONTEXT_ONLY),
    ],
)
def test_metadata_and_exact_span(prefix, value, entity, status):
    before = "🤖 " + prefix
    text = before + value + '"; next'
    (finding,) = Detector().analyze(text)
    assert finding.entity_type == entity
    assert (finding.start, finding.end) == (len(before), len(before) + len(value))
    assert finding.validation_status == status
    assert value not in repr(asdict(finding))
    assert 0 < finding.confidence <= 1
    assert finding.reason_codes
    assert finding.detection_method


@pytest.mark.parametrize(
    "text",
    [
        "Invoice 123456780; reference 234567891; ZIP 90210.",
        "Tracking: 1234567898765432101234; order: 2025550123.",
        "SKU ABX-4242424242424242; product X234-56-7891Z.",
        "Ship date 2026-12-21 or 2026.12.21. Ticket #456-789.",
        "SSN 000-56-7891; SSN 666-56-7891; SSN 234-00-7891; SSN 234-56-0000.",
        "ITIN 921-69-0001; ITIN 921-93-0001.",
        "Routing number: 123456789; ABA 000000000; ABA 424242426.",
        "Card: 4242 4242 4242 4241. Transaction ID: 4444444444444444444444.",
        "Phone 102-555-0123; phone 202-155-0123; phone 211-555-0123.",
        "International number: +44 202-555-0123.",
        "fake..dots@example.invalid; user@-example.invalid; a@example..invalid.",
        "user@localhost; token: placeholder; bank_account: 12345; case ABCD123456.",
        "Routing date 2026-09-01; tracking: 123-456-780.",
        "Long identifiers: 00-234-56-7891 and 234-56-7891-111.",
    ],
)
def test_hard_negatives(text):
    assert Detector().analyze(text) == ()


def test_normalization_maps_mixed_unicode_and_keeps_adjacent_text():
    source_value = "４٢\u200b٤۲\u2009４٢٤۲\n４٢٤۲\u00a0４٢٤۲"
    text = f"\ufeff🧪 **Card**: ({source_value})🚀"
    normalized = normalize(text)
    assert "4242 4242\n4242 4242" in normalized.text
    (finding,) = Detector().analyze(text)
    assert text[finding.start:finding.end] == source_value
    assert text[finding.start - 1] == "("
    assert text[finding.end] == ")"
    assert source_value not in repr(normalized)
    with pytest.raises(ValueError, match="Invalid normalized span"):
        normalized.original_span(1, len(normalized.text) + 1)


def test_newline_md_json_and_multiple_entities():
    text = f'**SSN**: {SSN}\n{{"email":"{EMAIL}","routing_number":"{ROUTING}"}}'
    hits = Detector().analyze(text)
    assert [hit.entity_type for hit in hits] == [
        EntityType.US_SSN, EntityType.EMAIL, EntityType.ABA_ROUTING,
    ]
    assert [text[hit.start:hit.end] for hit in hits] == [SSN, EMAIL, ROUTING]


def test_thresholds_and_enabled_recognizers():
    detector = Detector()
    text = f"SSN: {SSN}, contact {EMAIL}"
    (hit,) = detector.analyze(text, enabled={EntityType.EMAIL})
    assert hit.entity_type == EntityType.EMAIL
    assert detector.analyze(text, min_confidence={"US_SSN": 0.99, "EMAIL": 0.98}) == ()
    with pytest.raises(ValueError, match="Unknown"):
        detector.analyze(text, enabled={"UNKNOWN"})
    with pytest.raises(ValueError, match="Invalid confidence threshold"):
        detector.analyze(text, min_confidence={"EMAIL": float("nan")})


def test_custom_recognizer_and_stable_tie_break():
    class FixtureRecognizer:
        def __init__(self, entity_type):
            self.entity_type = entity_type

        def recognize(self, text):
            assert text == "Demo"
            yield Candidate(0, 4, Evidence(
                0.9, "FIXTURE_PATTERN", ValidationStatus.FORMAT_VALID, ("FIXTURE",),
            ))

    detector = Detector([FixtureRecognizer("SECOND"), FixtureRecognizer("FIRST")])
    assert {hit.entity_type for hit in detector.scan("Demo")} == {"FIRST", "SECOND"}
    (hit,) = detector.analyze("Demo")
    assert hit.entity_type == "FIRST"
    with pytest.raises(ValueError, match="duplicate"):
        Detector([FixtureRecognizer("FIRST"), FixtureRecognizer("FIRST")])


def test_size_limit_and_empty_input():
    detector = Detector(max_chars=16)
    assert detector.analyze("") == ()
    assert detector.analyze("\u200b") == ()
    with pytest.raises(ValueError, match="limit"):
        detector.analyze("a" * 17)


@pytest.mark.parametrize("marker", ["**", "__"])
def test_markdown_email_excludes_emphasis_markers(marker):
    text = f"Contact {marker}{EMAIL}{marker}."
    (hit,) = Detector().analyze(text)
    assert text[hit.start:hit.end] == EMAIL


def test_original_span_requires_integer_character_indices():
    normalized = normalize("A\u200bＢ")
    assert normalized.original_span(0, 2) == (0, 3)
    for invalid in (True, 1.0):
        with pytest.raises(ValueError, match="Invalid normalized span"):
            normalized.original_span(invalid, 2)
