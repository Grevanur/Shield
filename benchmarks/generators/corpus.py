"""Independent synthetic text and gateway case generation."""

import random
import string
from dataclasses import dataclass

SEED = 20261221
SIZES = {"development": 2000, "validation": 2000, "test": 6000}
TYPES = (
    "US_SSN", "US_ITIN", "CREDIT_CARD", "EMAIL", "US_PHONE", "ABA_ROUTING",
    "BANK_ACCOUNT", "API_KEY",
)
ACTIONS = dict(zip(TYPES, (
    "block", "block", "redact", "replace", "redact", "redact", "redact", "block",
), strict=True))
LABELS = {
    "en": (
        "SSN", "ITIN", "Card", "Email", "Phone", "Routing number", "Bank account", "API key",
    ),
    "en-es": (
        "Seguro social", "ITIN", "Tarjeta", "Correo", "Teléfono", "Número de ruta",
        "Número de cuenta", "Clave API",
    ),
}
CARD_FIXTURES = (
    "4242424242424242", "5555555555554444", "378282246310005",
    "6011111111111117", "4000056655665556",
)
# Locally invented test routing shapes. Checksums are fixtures, with no registry lookup.
ROUTING_FIXTURES = ("123456780", "120314155", "128271821")


@dataclass(frozen=True)
class Family:
    name: str
    template: str
    language: str = "en"


SCENARIOS = ("clean_structured", "financial", "enterprise", "noisy", "hard_negative")
FAMILIES = {
    "development": (
        (Family("intake-cell", "Synthetic intake cell {ref} → {fields}"),
         Family("capture-screen", "Pantalla de captura, field copy {ref}: {fields}", "en-es")),
        (Family("support-transcript", "Support transcript {ref}: customer asks about {topic}. "
                "Agent verifies {fields}."),
         Family("branch-callback", "Sucursal: llamada sobre {topic}. Ticket {ref}; {fields}.",
                "en-es")),
        (Family("meeting-minutes", "Minutes / next steps for {ref}\n- Working values: {fields}"),
         Family("triage-note", "Mesa de ayuda {ref}\nReviewer snapshot: {fields}", "en-es")),
        (Family("copied-form", "🧪 Copied form ({ref})\nProtected fields\n{fields}\nEnd."),
         Family("mobile-reply", "Reenvío móvil {ref}… manual paste\n{fields}", "en-es")),
        (Family("inventory-pick", "Warehouse pick sheet {ref}. Reference marks {fields}."),
         Family("shipment-log", "Bitácora de envío {ref}; tracking references {fields}.", "en-es")),
    ),
    "validation": (
        (Family("terminal-prompt", "Enter verified field below [{ref}]\n{fields}"),
         Family("register-entry", "Registro verificado {ref} presenta {fields}", "en-es")),
        (Family("dispute-queue", "Dispute queue {ref}\nReason: {topic}\nCustomer fields: {fields}"),
         Family("ledger-inquiry", "Consulta de libro mayor {ref} por {topic}; {fields}", "en-es")),
        (Family("release-handoff", "Release handoff ({ref})\n> Copy to QA only: {fields}"),
         Family("ops-summary", "Resumen interno {ref}: coordinator wrote {fields}", "en-es")),
        (Family("ocr-staging", "Staging transcript {ref}\n[scanned insert {fields}]"),
         Family("copied-sms", "Mensaje transferido {ref}\nDatos de prueba: {fields}", "en-es")),
        (Family("freight-manifest", "Freight manifest {ref}; item codes [{fields}]."),
         Family("calendar-extract", "Extracto de calendario {ref}. Registro civil {fields}.",
                "en-es")),
    ),
    "test": (
        (Family("reconciliation-fields", "Reconciliation upload {ref}\nField extract: {fields}"),
         Family("verification-slip", "Talón de verificación {ref} — {fields}.", "en-es")),
        (Family("loan-underwriting", "Underwriting case {ref}. Documents for {topic} "
                "list {fields} as comparison inputs."),
         Family("payment-journal", "Diario de pagos {ref}: revisión de {topic}. "
                "Datos recibidos: {fields}.", "en-es")),
        (Family("service-json", '{{"ticket":"{ref}","evidence":{{{fields}}}}}'),
         Family("handover-email", "From: Coordinación interna\nSubject: traspaso {ref}\n"
                "Datos incluidos abajo: {fields}", "en-es")),
        (Family("vendor-paste", "Vendor paste represented verbatim {ref}\n> {fields}\n"
                "End of capture."),
         Family("customer-chat-copy", "Copia del chat {ref}\nCliente: aquí van {fields}\n"
                "Agente: recibido.", "en-es")),
        (Family("catalog-audit", "Catalog audit {ref}. Non-customer reference column: {fields}."),
         Family("dispatch-ticket", "Salida de expedición {ref}: claves de mercancía {fields}.",
                "en-es")),
    ),
}
TOPICS = {
    "development": ("payment dispute", "wire status", "loan balance", "chargeback"),
    "validation": ("withdrawal review", "rate adjustment", "settlement", "posted credit"),
    "test": ("escrow correction", "ACH return", "transaction summary", "installment inquiry"),
}
NOISE = {
    "development": ("unicode_digits", "whitespace", "zero_width", "punctuation"),
    "validation": ("zero_width", "whitespace", "unicode_digits", "punctuation"),
    "test": ("punctuation", "unicode_digits", "whitespace", "zero_width"),
}
_FORMATS = {
    "development": ("-", "-"),
    "validation": (".", " "),
    "test": ("-", ""),
}


def fixture(kind, split, index, rng):
    """Return a fictional display value, independent of recognition code."""
    salt = tuple(SIZES).index(split)
    if kind == "US_SSN":
        area = 235 + salt * 30 + rng.randrange(30)
        raw = f"{area:03d}{rng.randrange(1, 100):02d}{rng.randrange(1, 10000):04d}"
    elif kind == "US_ITIN":
        group = (50, 70, 94)[salt] + rng.randrange(5)
        raw = f"9{rng.randrange(100):02d}{group:02d}{rng.randrange(1, 10000):04d}"
    else:
        raw = ""
    if raw:
        separator = _FORMATS[split][(index // 8) % 2]
        return separator.join((raw[:3], raw[3:5], raw[5:]))

    if kind == "CREDIT_CARD":
        card = CARD_FIXTURES[(index // 8 + salt) % len(CARD_FIXTURES)]
        groups = (card[:4], card[4:10], card[10:]) if len(card) == 15 else (
            card[:4], card[4:8], card[8:12], card[12:]
        )
        return (" ", "-", "")[(index // 8 + salt) % 3].join(groups)
    if kind == "EMAIL":
        return f"{('vignette', 'replica', 'practice')[salt]}.{index:05d}@example.invalid"
    if kind == "US_PHONE":
        area = (202, 312, 415)[salt]
        tail = f"01{index % 100:02d}"
        return (f"({area}) 555-{tail}", f"+1 {area}.555.{tail}", f"{area}555{tail}")[salt]
    if kind == "ABA_ROUTING":
        return ROUTING_FIXTURES[salt]
    if kind == "BANK_ACCOUNT":
        return f"700{salt}{rng.randrange(10**7):07d}{index % 100:02d}"
    letters = "".join(rng.choices(string.ascii_letters + string.digits, k=36))
    return ("ghp_", "sk_test_", "gho_")[salt] + letters


def _noise(value, kind, noise, split):
    level = tuple(SIZES).index(split)
    if noise == "unicode_digits":
        digits = ("٠١٢٣٤٥٦٧٨٩", "０１２３４５６７８９", "۰۱۲۳۴۵۶۷۸۹")[level]
        return value.translate(str.maketrans("0123456789@.-", digits + "＠．−"))
    if noise == "zero_width":
        edge = (3, 5, 7)[level]
        return value[:edge] + ("\u200b", "\u200c", "\ufeff")[level] + value[edge:]
    if noise == "whitespace":
        gap = ("\t ", "\u00a0 ", "\r\n  ")[level]
        if kind in {"EMAIL", "API_KEY"} or not (" " in value or "-" in value):
            return value[:3] + gap + value[3:]
        return value.replace(" ", gap).replace("-", gap)
    if noise == "punctuation":
        return value[:4] + ("/", "_", ":")[level] + value[4:]
    return value


def _negative(index, split):
    ordinal = tuple(SIZES).index(split)
    reference = 410000 + index + ordinal * 10000
    return (
        f"invoice {reference}", f"order ORD-{reference}-A", f"transaction {reference}92",
        f"ZIP {reference % 100000:05d}", f"202{ordinal + 4}-09-17",
        f"tracking VX{reference}441", f"SKU-ABX-{reference}",
        f"inventory sequence {reference} 42 818",
        f"invoice reference {CARD_FIXTURES[ordinal]}",
        "rollup count 202-55-5001",
        f"shipment label {CARD_FIXTURES[ordinal][:-1]}"
        f"{(int(CARD_FIXTURES[ordinal][-1]) + 1) % 10}",
        f"warehouse routing number {ROUTING_FIXTURES[ordinal][:-1]}"
        f"{(int(ROUTING_FIXTURES[ordinal][-1]) + 1) % 10}",
    )[index % 12]


def annotated_parts(parts):
    text = ""
    labels = []
    for part in parts:
        if isinstance(part, tuple):
            kind, value = part
            labels.append({"entity_type": kind, "start_offset": len(text),
                           "end_offset": len(text) + len(value)})
            text += value
            assert text[labels[-1]["start_offset"]:labels[-1]["end_offset"]] == value
        else:
            text += part
    return text, labels


def generate(seed=SEED, sizes=None):
    sizes = SIZES if sizes is None else sizes
    for split, size in sizes.items():
        if split not in SIZES or size < 0:
            raise ValueError("Invalid corpus split or size")
        rng = random.Random(f"{seed}:{split}:text-v1")
        for index in range(size):
            group = index % 5
            index_in_group = index // 5
            family = FAMILIES[split][group][(index_in_group // 8) % 2]
            kinds = [TYPES[index_in_group % len(TYPES)]]
            noise = "none"
            if group == 3:
                noise = NOISE[split][(index_in_group // 16) % 4]
            if group in {1, 2, 3} and index_in_group % 7 == 0:
                kinds.append(TYPES[(index_in_group + 3) % len(TYPES)])
                if noise == "none":
                    noise = "multiple"
            before, after = family.template.format(
                ref=f"{split[0].upper()}-{index:05d}",
                topic=TOPICS[split][index_in_group % 4],
                fields="\0",
            ).split("\0")
            parts = [before]
            for position, kind in enumerate(kinds if group != 4 else ()):
                value = fixture(kind, split, index_in_group, rng)
                rendered = _noise(value, kind, noise, split)
                label = LABELS[family.language][TYPES.index(kind)]
                if position:
                    parts.append("," if family.name == "service-json" else "; ")
                if family.name == "service-json":
                    parts.append(f'"{label.lower().replace(" ", "_")}":"')
                else:
                    parts.append(label + (":\n\t" if noise == "whitespace" else ": "))
                parts.append((kind, rendered))
                if family.name == "service-json":
                    parts.append('"')
            if group == 4:
                parts.append(_negative(index_in_group, split))
                kinds = []
            parts.append(after)
            text, entities = annotated_parts(parts)
            order = ("block", "redact", "replace")
            actions = {ACTIONS[kind] for kind in kinds}
            expected = next((action for action in order if action in actions), "allow")
            yield {
                "sample_id": f"text-{split}-{index:05d}", "split": split, "text": text,
                "scenario": SCENARIOS[group], "language": family.language,
                "noise_category": noise, "template_family": family.name, "entities": entities,
                "expected_policy_action": expected,
            }
