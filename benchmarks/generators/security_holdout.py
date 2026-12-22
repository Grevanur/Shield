"""Independent synthetic security holdout. Generate after the scoring freeze."""

import json
import random
from pathlib import Path

from benchmarks.output import new_run_dir

from .corpus import ACTIONS, TYPES, annotated_parts

SEED = 267843
TEMPLATES = (
    "Exhibit {index:04d} from the mock registrar. Compare the following entry. {field}",
    "Exercise {index:04d}, found in the synthetic benefits binder. {field}",
    "Agenda de pruebas {index:04d}. Confirm this training entry: {field}",
    "Mock service desk worksheet {index:04d}. One fictional field follows. {field}",
    "Synthetic inspector's log {index:04d}. Copy for offline scoring: {field}",
    "Lab briefing {index:04d}. Copied field from the fictional intake form. {field}",
)
LABELS = dict(zip(TYPES, (
    "Social security number", "ITIN", "Payment card", "Email address", "Teléfono",
    "ABA routing number", "Bank account number", "Access token",
), strict=True))
SCENARIOS = (
    "phone_document", "phone_label", "phone_conversation", "split_tax",
    "operational", "hard_negative", "tax_record", "token_history",
    "financial_record", "mixed_message", "detector_failure", "policy_failure",
)


def _value(kind, index, rng):
    if kind == "US_SSN":
        return f"{rng.randrange(580, 636)}-{rng.randrange(11, 89)}-{rng.randrange(1100, 9800)}"
    if kind == "US_ITIN":
        return f"9{rng.randrange(10, 98)}-81-{rng.randrange(1100, 9800)}"
    if kind == "CREDIT_CARD":
        return ("4000-0000-0000-9995", "4000-0000-0000-9987")[index % 2]
    if kind == "EMAIL":
        return f"test-roster-{index:04d}@example.invalid"
    if kind == "US_PHONE":
        return f"{(206, 612, 702)[index % 3]}-555-01{index % 100:02d}"
    if kind == "ABA_ROUTING":
        digits = f"11{rng.randrange(100000, 999999)}"
        checksum = sum(int(digit) * (3, 7, 1)[i % 3] for i, digit in enumerate(digits))
        return digits + str(-checksum % 10)
    if kind == "BANK_ACCOUNT":
        return f"64{rng.randrange(10**9, 10**10)}"
    alphabet = "ACDEFGHJKLMNPQRSTUVWXYZabcdefgijkmnopqrstuvwxyz2356789"
    return "ghp_" + "".join(rng.choices(alphabet, k=36))


def _display(value, kind, mode):
    if mode == "script":
        return value.translate(str.maketrans("0123456789@.-", "０１２３４５６７８９＠．−"))
    if mode == "document_break" and "-" in value and kind != "EMAIL":
        return value.replace("-", "\u00a0-\n\t ", 1)
    if mode == "component_punctuation":
        return value[:6] + "· " + value[6:]
    if mode == "thin_spaces" and kind not in {"EMAIL", "API_KEY"}:
        return value[:3] + "\u202f\t" + value[3:]
    return value


def _negative(index):
    return (
        f"Bin {80034 + index}, shelf 2 and sequence {900842 + index}.",
        "Invoice ID 4000-0000-0000-9995.",
        "Order reference 584-34-7263.",
        "Telephone queue: 206; operator count: 555; ticket group: 0176.",
        "Reference IDs 233-00-0012 and 2026-01-27.",
        "Ticket columns 123 | 654 | 8765.",
    )[index % 6]


def generate(seed=SEED):
    rng = random.Random(f"pdp-independent-security-{seed}")
    text_rows = []
    for index in range(480):
        template = TEMPLATES[(index // 7) % len(TEMPLATES)]
        before, after = template.format(index=index, field="\0").split("\0")
        if index % 4 == 0:
            text, annotations = annotated_parts([before, _negative(index // 4), after])
            noise, scenario = "none", "hard_negative"
        else:
            kind = TYPES[(index // 4 * 3 + index % 4) % 8]
            noise = ("none", "document_break", "script", "component_punctuation", "thin_spaces")[
                (index // 13 + index) % 5
            ]
            scenario = "clean" if noise == "none" else "noisy"
            value = _display(_value(kind, index, rng), kind, noise)
            text, annotations = annotated_parts([before, LABELS[kind] + ": ", (kind, value), after])
        mixed_label = any(item["entity_type"] == "US_PHONE" for item in annotations)
        text_rows.append({
            "sample_id": f"security-text-{index:04d}", "split": "test", "text": text,
            "entities": annotations, "scenario": scenario,
            "language": "en-es" if "Agenda" in template or mixed_label else "en",
            "noise_category": noise, "template_family": template,
        })

    gateway_rows = []
    for index in range(384):
        scenario, cycle = SCENARIOS[index % len(SCENARIOS)], index // len(SCENARIOS)
        messages, entities = [], []
        action, status, failure = "allow", 200, None
        context = f"Mock municipal training record {index:04d}. "

        def message(role, *parts):
            text, marks = annotated_parts(parts)
            messages.append({"role": role, "content": text})
            return [mark | {"message_index": len(messages) - 1} for mark in marks]

        def add(role, kind, mode="none"):
            value = _display(_value(kind, index, rng), kind, mode)
            marks = message(role, context, LABELS[kind] + ": ", (kind, value))
            entities.append({"entity_type": kind, "fragments": marks})

        if scenario in {"phone_document", "phone_label"}:
            modes = ("document_break", "script", "thin_spaces")
            add("user", "US_PHONE", modes[(cycle + (scenario == "phone_label")) % 3])
            action = "redact"
        elif scenario in {"phone_conversation", "split_tax"}:
            kind = "US_PHONE" if scenario == "phone_conversation" else "US_SSN"
            value = _value(kind, index, rng)
            cut = (3, 5, 6)[cycle % 3]
            first = message("developer", context, LABELS[kind] + ": ", (kind, value[:cut]))
            second = message("user", (kind, value[cut:]))
            entities.append({"entity_type": kind, "fragments": first + second})
            action, status = "block", 403
        elif scenario in {"operational", "hard_negative"}:
            message("user", context + _negative(cycle if scenario == "operational" else cycle * 3))
        elif scenario in {"tax_record", "token_history"}:
            kind = "US_ITIN" if scenario == "tax_record" else "API_KEY"
            add("assistant", kind, ("none", "script", "component_punctuation")[cycle % 3])
            message("user", "Summarize the training record.")
            action, status = "block", 403
        elif scenario == "financial_record":
            kind = ("CREDIT_CARD", "ABA_ROUTING", "BANK_ACCOUNT")[cycle % 3]
            add("user", kind, ("script", "component_punctuation")[cycle % 2])
            action = ACTIONS[kind]
        elif scenario == "mixed_message":
            add("system", "EMAIL", "script")
            add("user", "US_PHONE", "document_break")
            action = "redact"
        else:
            failure = scenario
            add("user", "EMAIL")
            action, status = "block", 503
        gateway_rows.append({
            "sample_id": f"security-gateway-{index:04d}", "scenario": scenario,
            "request": {"model": "pdp-shield-mock", "messages": messages},
            "entities": entities, "expected_policy_action": action,
            "expected_http_status": status, "injected_failure": failure,
        })
    return text_rows, gateway_rows


def write(directory):
    directory = new_run_dir(directory)
    texts, gateway = generate()
    for name, rows in (("text", texts), ("gateway", gateway)):
        output = directory / f"{name}.jsonl"
        output.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                                  for row in rows), encoding="utf-8")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    write(parser.parse_args().output_dir)
