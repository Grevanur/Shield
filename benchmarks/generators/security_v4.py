"""Generate detector-independent PrivacyBench-US security v4 evidence."""

import argparse
import hashlib
import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path

from benchmarks.output import new_run_dir

from .build import _trigrams
from .corpus import ACTIONS, TYPES, annotated_parts

DEV_SEED = 859103
HOLDOUT_SEED = 932767
MODES = ("clean", "wrap_before", "wrap_after", "unicode", "dash_only")
CARDS = ("4242424242424242", "4000000000009995")
FRAMES = {
    "development": (
        "Record lessons from checkout simulation {index}. Look at this entry\n",
        "Inventory practice board {index}. Classify the following observation\n",
    ),
    "holdout": (
        "Parcel collection review {index}. A mock replica carries this detail\n",
        "Cuaderno nocturno {index}. Revise el dato de la simulación\n",
        "Minutes from the sandbox committee {index}. Archive the quoted fragment\n",
    ),
}
LABELS = dict(zip(TYPES, (
    "SSN", "ITIN", "Payment card", "Email address", "Phone number",
    "ABA routing number", "Bank account number", "Access token",
), strict=True))
NEGATIVES = {
    "development": (
        "Trial inventory: shelf 220, row six, cartons 7814.",
        "Shipping note: Invoice ID 4242-4242-4242-4242.",
        "Telephone queue: 415, dispatcher count 555, item 0128.",
    ),
    "holdout": (
        "Orden de trabajo: bandeja 503; estante siete; guía 8719.",
        "Invoice reference: 4000-0000-0000-9995.",
        "Order reference: 514-29-7913.",
        "SSN: 000 -\n  24-8194. This row is a deliberate invalid format.",
        "Payment card: 4242-4242 -\n  4242-4243. This value fails the checksum.",
        "The grid cells number 305, 555, and 0162.",
    ),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def fixture(kind, split, rng, index):
    holdout = split == "holdout"
    if kind == "US_SSN":
        return f"{rng.randrange(510, 549) if holdout else rng.randrange(320, 359)}-" \
            f"{rng.randrange(12, 89)}-{rng.randrange(1100, 9800)}"
    if kind == "US_ITIN":
        return f"{rng.randrange(950, 993) if holdout else rng.randrange(911, 949)}-" \
            f"{82 if holdout else 74}-{rng.randrange(1100, 9800)}"
    if kind == "CREDIT_CARD":
        number = CARDS[index % len(CARDS)]
        return "-".join(number[offset:offset + 4] for offset in (0, 4, 8, 12))
    if kind == "EMAIL":
        return f"{split}-review-{rng.randrange(10**7, 10**8)}@example.invalid"
    if kind == "US_PHONE":
        area = (617, 503, 305) if holdout else (415, 512, 312)
        return f"{area[index % 3]}-555-01{index % 100:02d}"
    if kind == "ABA_ROUTING":
        prefix = "72" if holdout else "71"
        raw = prefix + str(rng.randrange(10**5, 10**6))
        checksum = -sum((3, 7, 1)[i % 3] * int(char) for i, char in enumerate(raw)) % 10
        return raw + str(checksum)
    if kind == "BANK_ACCOUNT":
        return ("439" if holdout else "723") + str(rng.randrange(10**8, 10**9))
    return "ghp_" + "".join(rng.choices("ABCDEFGHKMNPQRSTUVWXYZabcdefghkmnpqrstuvwxyz239", k=36))


def perturb(value, kind, mode, ordinal):
    if mode == "clean":
        return value
    if mode == "unicode":
        if kind == "API_KEY":
            return value[:12] + "\u200b" + value[12:]
        return value.translate(str.maketrans("0123456789@.-", "０１２３４５６７８９＠．−"))
    if mode == "dash_only":
        return value.replace("-", "−", 1) if kind != "EMAIL" else value
    right = mode == "wrap_after"
    gap = ("\r\n\t", "\u2028  ", "\n\u00a0 ")[ordinal % 3]
    if kind == "EMAIL":
        return value.replace("@", "@\n " if right else " \n@", 1)
    if kind in {"US_SSN", "US_ITIN", "US_PHONE", "CREDIT_CARD"}:
        groups = value.split("-")
        at = ordinal % (len(groups) - 1)
        separator = " -" + gap if right else gap + " -"
        return "-".join(groups[:at + 1]) + separator + "-".join(groups[at + 1:])
    cut = 15 if kind == "API_KEY" else 4
    return value[:cut] + gap + value[cut:]


def canonical_value(kind, text):
    text = unicodedata.normalize("NFKC", text)
    if kind in {"US_SSN", "US_ITIN", "CREDIT_CARD", "US_PHONE", "ABA_ROUTING", "BANK_ACCOUNT"}:
        return "".join(str(unicodedata.decimal(char)) for char in text if char.isdecimal())
    text = "".join(char for char in text if not char.isspace()
                   and unicodedata.category(char) != "Cf")
    return text.replace("−", "-").casefold() if kind == "EMAIL" else text


def generate(split, seed):
    rng = random.Random(f"pdp-security-v4/{split}/{seed}")
    repetitions = 12 if split == "holdout" else 4
    text_rows, gateway = [], []

    def add(prefix, family, suffix, kind, mode, original, display, variant, scenario):
        index = len(text_rows)
        text, entities = annotated_parts([prefix, (kind, display), suffix] if kind else [prefix])
        for entity in entities:
            assert text[entity["start_offset"]:entity["end_offset"]] == display
            assert canonical_value(kind, display) == canonical_value(kind, original)
        row = {
            "sample_id": f"v4-{split}-{index:04d}", "split": split, "text": text,
            "entities": entities, "scenario": scenario, "noise_category": mode,
            "variant": variant, "template_family": family,
            "language": "en-es" if family.startswith("Cuaderno") else "en",
        }
        text_rows.append(row)
        action = ACTIONS[kind] if kind else "allow"
        role = ("user", "assistant", "developer", "system")[index % 4]
        for entry in entities:
            assert entry["start_offset"] < entry["end_offset"]
        case = {
            "sample_id": f"{row['sample_id']}-chat", "split": split, "scenario": scenario,
            "noise_category": mode, "variant": variant,
            "request": {"model": "pdp-shield-mock", "messages": [{"role": role, "content": text}]},
            "entities": [{"entity_type": e["entity_type"], "fragments": [
                e | {"message_index": 0},
            ]} for e in entities],
            "expected_policy_action": action,
            "expected_http_status": 403 if action == "block" else 200,
            "injected_failure": None,
        }
        gateway.append(case)

    for ordinal in range(repetitions):
        for kind in TYPES:
            for mode in MODES:
                index = len(text_rows)
                template = FRAMES[split][index % len(FRAMES[split])]
                original = fixture(kind, split, rng, ordinal)
                shown = perturb(original, kind, mode, ordinal)
                variant = (
                    "clean" if mode == "clean" else "modified" if shown != original else "noop"
                )
                label = "Teléfono" if kind == "US_PHONE" and template.startswith("Cuaderno") else (
                    LABELS[kind]
                )
                add(
                    template.format(index=index) + f"{label}: ", template, ".", kind, mode,
                    original, shown, variant, "noisy" if variant == "modified" else variant,
                )
        for line in NEGATIVES[split]:
            index = len(text_rows)
            template = FRAMES[split][(index + 1) % len(FRAMES[split])]
            add(
                template.format(index=index) + line, template, "", None, "clean", "", "",
                "negative", "hard_negative",
            )

    for kind in ("US_SSN", "US_ITIN", "CREDIT_CARD", "US_PHONE"):
        for ordinal in range(repetitions):
            value = fixture(kind, split, rng, ordinal)
            cut = value.index("-") + 1
            frame = FRAMES[split][ordinal % len(FRAMES[split])]
            head = frame.format(index=ordinal) + f"{LABELS[kind]}: "
            gateway.append({
                "sample_id": f"v4-{split}-split-{kind}-{ordinal:03d}", "split": split,
                "scenario": "cross_message", "noise_category": "cross_message",
                "variant": "modified",
                "request": {"model": "pdp-shield-mock", "messages": [
                    {"role": "assistant", "content": head + value[:cut]},
                    {"role": "user", "content": value[cut:]},
                ]},
                "entities": [{"entity_type": kind, "fragments": [
                    {"message_index": 0, "start_offset": len(head), "end_offset": len(head) + cut},
                    {"message_index": 1, "start_offset": 0, "end_offset": len(value) - cut},
                ]}],
                "expected_policy_action": "block", "expected_http_status": 403,
                "injected_failure": None,
            })
    for failure in ("detector_failure", "policy_failure"):
        for ordinal in range(repetitions):
            case = gateway[ordinal * len(MODES)].copy()
            case.update(
                sample_id=f"v4-{split}-{failure}-{ordinal:03d}", scenario=failure,
                injected_failure=failure, expected_policy_action="block", expected_http_status=503,
            )
            gateway.append(case)
    return text_rows, gateway


def contamination(development, holdout):
    def views(records):
        exact, folded, families, values = set(), set(), set(), set()
        for row in records:
            if "text" in row:
                texts = [row["text"]]
                families.add(row["template_family"])
                occurrences = [
                    (e["entity_type"], [e | {"message_index": 0}]) for e in row["entities"]
                ]
            else:
                texts = [message["content"] for message in row["request"]["messages"]]
                occurrences = [(e["entity_type"], e["fragments"]) for e in row["entities"]]
            exact.add(tuple(texts))
            folded.add(tuple(
                "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())
                for text in texts
            ))
            for kind, fragments in occurrences:
                raw = "".join(texts[e["message_index"]][e["start_offset"]:e["end_offset"]]
                              for e in fragments)
                values.add((kind, canonical_value(kind, raw)))
        return exact, folded, families, values

    a, b = views(development), views(holdout)
    cross = [left & right for left, right in zip(a, b, strict=True)]
    reuse = {("CREDIT_CARD", value) for value in CARDS}
    left, right = ([_trigrams(re.sub(r"\{[^}]+}", "", item)) for item in v[2]] for v in (a, b))
    similarity = max(len(x & y) / len(x | y) for x in left for y in right)
    if any(cross[:3]) or cross[3] - reuse or similarity >= 0.65:
        raise ValueError("Cross-split contamination")
    return {
        "exact_overlap": len(cross[0]), "canonical_record_overlap": len(cross[1]),
        "template_family_overlap": len(cross[2]), "template_trigram_jaccard_max": similarity,
        "nonstandard_canonical_identifier_overlap": len(cross[3] - reuse),
        "reused_standard_card_values_count": len(cross[3] & reuse),
    }


def write(directory, split, seed, *, development_seed=DEV_SEED):
    text, gateway = generate(split, seed)
    overlap = None
    if split == "holdout":
        dev_text, dev_gateway = generate("development", development_seed)
        overlap = contamination(dev_text + dev_gateway, text + gateway)
    directory = new_run_dir(directory)
    files = {}
    for name, rows in (("text.jsonl", text), ("gateway.jsonl", gateway)):
        content = b"".join(map(encoded, rows))
        (directory / name).write_bytes(content)
        files[name] = {"sha256": digest(content), "count": len(rows),
                       "variants": dict(Counter(row["variant"] for row in rows))}
    manifest = {
        "dataset": "PrivacyBench-US security v4", "split": split, "seed": seed,
        "development_seed": development_seed,
        "generator_sha256": digest(Path(__file__).read_bytes()),
        "files": files, "contamination": overlap,
    }
    (directory / "manifest.json").write_bytes(encoded(manifest))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--split", choices=tuple(FRAMES), required=True)
    parser.add_argument("--seed", required=True, type=int)
    args = parser.parse_args()
    print(json.dumps(write(args.output_dir, args.split, args.seed), indent=2))
