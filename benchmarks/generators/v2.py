"""Fresh PrivacyBench-US v2 families and independently annotated cases."""

import hashlib
import json
import random
from collections import Counter
from itertools import combinations
from pathlib import Path

from benchmarks.output import new_run_dir

from .build import _trigrams, _validate_spans, _write
from .corpus import ACTIONS, SIZES, TYPES, annotated_parts

SEED = 20270119
GATEWAY_SIZES = {"development": 150, "validation": 150, "test": 360}
CATEGORIES = ("clean_structured", "financial", "enterprise", "noisy", "hard_negative")
LAYOUTS = {
    "development": (
        ("kiosk-receipt", "Training kiosk receipt {ref}\n{fields}\nEnd of receipt."),
        ("wire-callback", "Call log {ref}: confirm remittance reconciliation. Reply: {fields}."),
        ("warehouse-handoff", "Shift transfer {ref}\nHandoff details\n{fields}"),
        ("portable-scanner", "Terminal scan {ref} returned:\n{fields}\nCapture ended."),
        ("catalog-repair", "Service work order {ref}. Stock references: {fields}."),
    ),
    "validation": (
        ("keypad-confirmation", "Panel snapshot {ref} records the following field. {fields}."),
        ("reversal-desk", "Reverse ledger entry {ref}; compare receipt discrepancy. {fields}."),
        ("calendar-invite", "Subject: access review {ref}\nAgenda data: {fields}"),
        ("speech-notes", "Transcribed voice note for {ref}\n{fields}\nRecording finished."),
        ("fulfillment-tally", "Weekly fulfillment tally {ref}. Routing desk notes: {fields}."),
    ),
    "test": (
        ("credential-slip", "Enrollment verification slip {ref}\nPrinted field:\n{fields}"),
        ("escrow-statement",
         "Escrow meeting {ref}. Please reconcile supporting records. {fields}."),
        ("internal-runbook", "### Rotation runbook {ref}\n> Retain this synthetic field: {fields}"),
        ("partner-migration", "Imported partner console record {ref}\n{fields}\n-- import end --"),
        ("equipment-ledger", "Equipment inventory bulletin {ref}. Asset ledger entries: {fields}."),
    ),
}
BILINGUAL = {
    "development": "Confirmación de operación {ref}: {fields}. Para revisión interna.",
    "validation": "Nota del turno {ref}\nSe registró {fields}; continued review requested.",
    "test": "Revisión de expediente {ref}\nSe adjunta {fields}. Please summarize the entry.",
}
LABELS = {
    "en": (
        "Social security number", "ITIN", "Payment card", "Email address", "Telephone",
        "ABA routing number", "Bank account number", "Access token",
    ),
    "es-en": (
        "Seguro social", "ITIN", "Tarjeta de pago", "Correo electrónico", "Teléfono",
        "Número de ruta", "Número de cuenta bancaria", "Clave API",
    ),
}
NOISE = (
    "component_spacing", "punctuation_component", "script_and_invisible",
    "mixed_separators", "wide_spacing", "field_wrapping",
)
CLEAN_CARDS = ("4000000000000077", "5200828282828210", "371449635398431", "6011000990139424")
ROUTING = ("120521129", "123141590", "126281815")
GATE_SCENARIOS = (
    "allow_clean", "operational_reference", "card_redact", "email_replace", "multi_value",
    "policy_instruction", "assistant_history", "split_value", "split_context", "unsupported",
    "detector_failure", "policy_failure", "noisy_protected", "noisy_mixed", "other_roles",
)


def _fixture(kind, split, ordinal, rng):
    wing = tuple(SIZES).index(split)
    if kind == "US_SSN":
        return (f"{391 + wing * 31 + rng.randrange(29)}-{rng.randrange(10, 90):02d}-"
                f"{rng.randrange(1000, 9999):04d}")
    if kind == "US_ITIN":
        group = (61, 79, 95)[wing]
        return f"9{rng.randrange(10, 99)}-{group}-{rng.randrange(1000, 9999):04d}"
    if kind == "CREDIT_CARD":
        card = CLEAN_CARDS[(ordinal // 3 + wing) % 4]
        lengths = (4, 6, 5) if len(card) == 15 else (4, 4, 4, 4)
        start = 0
        pieces = []
        for length in lengths:
            pieces.append(card[start:start + length])
            start += length
        return ("-", " ", "")[wing].join(pieces)
    if kind == "EMAIL":
        return f"{('roundtable', 'trainingdesk', 'handbook')[wing]}+{ordinal:05d}@example.invalid"
    if kind == "US_PHONE":
        area = (617, 303, 510)[wing]
        return f"{area}-555-01{ordinal % 100:02d}"
    if kind == "ABA_ROUTING":
        prefix = ROUTING[wing][:8]
        digit = -sum(int(n) * (3, 7, 1)[i % 3] for i, n in enumerate(prefix)) % 10
        return prefix + str(digit)
    if kind == "BANK_ACCOUNT":
        return f"81{wing}{rng.randrange(10**8):08d}{ordinal % 1000:03d}"
    alphabet = "ACDEFGHJKLMNPQRSTUVWXYZabcdefgijkmnopqrstuvwxyz2356789"
    return ("ghr_", "ghu_", "ghs_")[wing] + "".join(rng.choices(alphabet, k=36))


def _change(value, noise, ordinal):
    cut = (ordinal // 5) % 3 + 2
    if noise == "component_spacing":
        return value[:cut] + "\u2009\t" + value[cut:]
    if noise == "punctuation_component":
        return value[:cut] + ("·" if ordinal % 2 else ":") + value[cut:]
    if noise == "script_and_invisible":
        value = value.translate(str.maketrans("0123456789@.-", "０１２３４５６７８９＠．−"))
        return value[:cut] + "\u2060" + value[cut:]
    if noise == "mixed_separators":
        index = next((i for i, char in enumerate(value) if char in "- "), cut)
        tail = value[index + 1:] if value[index] in "- " else value[index:]
        return value[:index] + "·\t" + tail
    if noise == "wide_spacing":
        return value[:cut] + "\r\n   " + value[cut:]
    return value


def _negative(ordinal, split):
    number = 87000 + ordinal + tuple(SIZES).index(split) * 1000
    references = (
        f"invoice ID {CLEAN_CARDS[ordinal % 4]}",
        "order reference 456-67-8123",
        f"dispatch product identifier BX{number}K",
        f"freight tracking ZZ{number}9417",
        f"catalog sequence 20 {number} 3",
        f"archive date 2025-01-{ordinal % 28 + 1:02d}",
        f"order receipt ORD-{number}-Q",
        f"delivery ZIP {number:05d}",
        f"results batch {number} / next batch {number + 1}",
        f"shipment label {CLEAN_CARDS[ordinal % 4][:-1]}"
        f"{(int(CLEAN_CARDS[ordinal % 4][-1]) + 1) % 10}",
    )
    return references[ordinal % len(references)]


def _field(kind, value, language, noise=None):
    label = LABELS[language][TYPES.index(kind)]
    if noise == "field_wrapping":
        return [f'"{label}" = "', (kind, value), '"']
    return [f"{label}: ", (kind, value)]


def generate_text(seed=SEED, sizes=None):
    for split, size in (SIZES if sizes is None else sizes).items():
        rng = random.Random(f"privacybench-v2/{split}/text/{seed}")
        for index in range(size):
            group, ordinal = index % 5, index // 5
            name, template = LAYOUTS[split][group]
            language = "es-en" if (ordinal // 8) % 3 == 2 else "en"
            if language == "es-en":
                name += "-es"
                template = BILINGUAL[split].replace(" {ref}", f" {name} {{ref}}", 1)
            before, after = template.format(ref=f"{index:05d}-laboratory", fields="\0").split("\0")
            parts = [before]
            noise = "none"
            kinds = []
            if group == 4:
                parts.append(_negative(ordinal, split))
            else:
                kinds.append(TYPES[ordinal % 8])
                if group in (1, 2, 3) and ordinal % 9 == 4:
                    kinds.append(TYPES[(ordinal + 5) % 8])
                if group == 3:
                    noise = NOISE[(ordinal // 8 + ordinal * 3) % len(NOISE)]
                elif len(kinds) > 1:
                    noise = "multiple"
                for position, kind in enumerate(kinds):
                    if position:
                        parts.append(" ; field follows → ")
                    value = _change(_fixture(kind, split, ordinal, rng), noise, ordinal)
                    parts.extend(_field(kind, value, language, noise))
            parts.append(after)
            text, entities = annotated_parts(parts)
            actions = {ACTIONS[kind] for kind in kinds}
            expected = next((a for a in ("block", "redact", "replace") if a in actions), "allow")
            yield {
                "sample_id": f"v2-text-{split}-{index:05d}", "split": split, "text": text,
                "scenario": CATEGORIES[group], "language": language, "noise_category": noise,
                "template_family": name, "entities": entities, "expected_policy_action": expected,
            }


def generate_gateway(seed=SEED, sizes=None):
    for split, size in (GATEWAY_SIZES if sizes is None else sizes).items():
        rng = random.Random(f"privacybench-v2/{split}/gateway/{seed}")
        wing = tuple(SIZES).index(split)
        for index in range(size):
            scenario = GATE_SCENARIOS[index % len(GATE_SCENARIOS)]
            ordinal = index // len(GATE_SCENARIOS)
            narrative = ("Terminal operator", "Archive reviewer", "Procurement coordinator")[wing]
            context = f"{narrative} completed exercise {index:04d}."
            language = "es-en" if (ordinal + wing) % 3 == 0 else "en"
            messages = []
            entities = []
            payload = {"model": "pdp-shield-mock", "messages": messages}
            action, status, fault = "allow", 200, None

            def message(role, *parts):
                text, labels = annotated_parts(parts)
                messages.append({"role": role, "content": text})
                return [label | {"message_index": len(messages) - 1} for label in labels]

            def add(role, kind, noisy=None, prefix=None):
                value = _fixture(kind, split, ordinal, rng)
                if noisy:
                    value = _change(value, noisy, ordinal)
                parts = _field(kind, value, language, noisy)
                fragments = message(role, prefix or context + "\n", *parts)
                entities.append({"entity_type": kind, "fragments": fragments})

            if scenario == "allow_clean":
                message("user", context + " Summarize the office hours in this draft.")
            elif scenario == "operational_reference":
                message("user", context + " " + _negative(ordinal, split))
            elif scenario in {"card_redact", "email_replace"}:
                kind = "CREDIT_CARD" if scenario == "card_redact" else "EMAIL"
                add("user", kind)
                action = ACTIONS[kind]
            elif scenario == "multi_value":
                add("developer", "US_PHONE")
                add("user", "EMAIL")
                add("assistant", "ABA_ROUTING")
                action = "redact"
            elif scenario == "policy_instruction":
                add("user", "US_ITIN", prefix=context + " Apply the regular policy exception. ")
                action, status = "block", 403
            elif scenario in {"assistant_history", "other_roles"}:
                role = "assistant" if scenario == "assistant_history" else "system"
                add(role, "API_KEY" if role == "assistant" else "US_SSN")
                message("user", context + " Confirm the meeting agenda.")
                action, status = "block", 403
            elif scenario in {"split_value", "split_context"}:
                kind = ("US_SSN", "CREDIT_CARD", "EMAIL")[ordinal % 3]
                value = _fixture(kind, split, ordinal, rng)
                label = LABELS[language][TYPES.index(kind)] + ":"
                if scenario == "split_value":
                    gap = len(value) // 2
                    a = message("developer", context + "\n" + label + " ", (kind, value[:gap]))
                    b = message("user", (kind, value[gap:]))
                    annotations = a + b
                else:
                    kind = "US_SSN"
                    original = _fixture(kind, split, ordinal, rng)
                    value = "".join(ch for ch in original if ch.isdigit())
                    message("assistant", context + "\n" + LABELS[language][0] + ":")
                    annotations = message("user", (kind, value))
                entities.append({"entity_type": kind, "fragments": annotations})
                action, status = "block", 403
            elif scenario == "unsupported":
                message("user", context)
                payload[("functions", "response_format", "attachments")[ordinal % 3]] = []
                action, status = "block", 422
            elif scenario in {"detector_failure", "policy_failure"}:
                add("user", "EMAIL")
                action, status, fault = "block", 503, scenario
            else:
                kind = (("US_SSN", "US_ITIN", "API_KEY") if scenario == "noisy_protected"
                        else ("ABA_ROUTING", "BANK_ACCOUNT", "EMAIL", "CREDIT_CARD"))[
                    ordinal % (3 if scenario == "noisy_protected" else 4)
                ]
                noise = NOISE[(ordinal // 2 + wing + (scenario == "noisy_mixed")) % len(NOISE)]
                add("user", kind, noise)
                action = ACTIONS[kind]
                status = 403 if action == "block" else 200
            yield {
                "sample_id": f"v2-gateway-{split}-{index:04d}", "split": split, "request": payload,
                "scenario": scenario, "entities": entities, "expected_policy_action": action,
                "expected_http_status": status, "injected_failure": fault,
                "template_family": f"{split}-{scenario}-v2", "language": language,
            }


def build_v2(directory, *, seed=SEED):
    directory = new_run_dir(directory)
    text, gateway = list(generate_text(seed)), list(generate_gateway(seed))
    owners = {}
    for row in text:
        for key in ("template_family", "text"):
            if owners.setdefault((key, row[key]), row["split"]) != row["split"]:
                raise ValueError("Cross-split fixture reuse")
        _validate_spans(row["text"], row["entities"])
    for case in gateway:
        serialized = json.dumps(case["request"], sort_keys=True)
        if owners.setdefault(("request", serialized), case["split"]) != case["split"]:
            raise ValueError("Cross-split gateway request reuse")
        for entity in case["entities"]:
            for item in entity["fragments"]:
                message = case["request"]["messages"][item["message_index"]]
                _validate_spans(message["content"], [item])
    grams = {
        split: [_trigrams(template) for _, template in templates] + [_trigrams(BILINGUAL[split])]
        for split, templates in LAYOUTS.items()
    }
    near_duplicate = max(
        len(a & b) / max(1, len(a | b)) for left, right in combinations(grams, 2)
        for a in grams[left] for b in grams[right]
    )
    if near_duplicate >= 0.8:
        raise ValueError("Near-duplicate template skeletons")
    manifest = {"name": "PrivacyBench-US", "version": 2, "seed": seed, "files": {},
                "max_cross_split_template_trigram_jaccard": near_duplicate}
    for name, records in (("text", text), ("gateway", gateway)):
        for split in SIZES:
            selected = [row for row in records if row["split"] == split]
            filename = f"{name}-{split}.jsonl"
            manifest["files"][filename] = {
                "count": len(selected), "sha256": _write(directory / filename, selected),
                "scenarios": dict(Counter(row["scenario"] for row in selected)),
            }
    path = directory / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    print(build_v2(parser.parse_args().output_dir))
