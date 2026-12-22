"""Write deterministic JSONL and a corpus integrity manifest."""

import hashlib
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

from benchmarks.output import new_run_dir

from .corpus import FAMILIES, SEED, TYPES, generate
from .gateway_cases import generate_gateway


def _trigrams(text):
    words = re.findall(r"\w+", text.casefold())
    return set(zip(words, words[1:], words[2:]))


def template_similarity():
    by_split = {
        split: [_trigrams(family.template) for group in groups for family in group]
        for split, groups in FAMILIES.items()
    }
    return max(
        len(left & right) / len(left | right) if left | right else 0.0
        for a, b in combinations(by_split, 2)
        for left in by_split[a] for right in by_split[b]
    )


def _validate_spans(text, entities):
    previous_end = 0
    for entity in entities:
        start, end = entity["start_offset"], entity["end_offset"]
        if entity["entity_type"] not in TYPES or not previous_end <= start < end <= len(text):
            raise ValueError("Invalid annotated span")
        if not text[start:end].strip():
            raise ValueError("Empty annotated identifier")
        previous_end = end


def validate_text(records):
    ids = set()
    text_splits = {}
    family_splits = {}
    for record in records:
        split = record["split"]
        sample_id, text, family = record["sample_id"], record["text"], record["template_family"]
        if sample_id in ids:
            raise ValueError("Duplicate sample ID")
        if text_splits.setdefault(text, split) != split:
            raise ValueError("Exact text duplicate across splits")
        if family_splits.setdefault(family, split) != split:
            raise ValueError("Template family occurs in multiple splits")
        ids.add(sample_id)
        _validate_spans(text, record["entities"])
    if template_similarity() >= 0.8:
        raise ValueError("Near duplicate template skeletons occur across splits")


def _write(path, rows):
    with path.open("w", encoding="utf-8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(directory, *, seed=SEED):
    directory = new_run_dir(directory)
    texts, gateway = list(generate(seed)), list(generate_gateway(seed))
    validate_text(texts)
    for row in gateway:
        for entity in row["entities"]:
            for fragment in entity["fragments"]:
                message = row["request"]["messages"][fragment["message_index"]]
                _validate_spans(message["content"], [fragment])
    manifest = {"name": "PrivacyBench-US", "version": 1, "seed": seed, "files": {},
                "max_cross_split_template_trigram_jaccard": template_similarity()}
    for rows, prefix in ((texts, "text"), (gateway, "gateway")):
        for split in sorted({row["split"] for row in rows}):
            selected = [row for row in rows if row["split"] == split]
            filename = f"{prefix}-{split}.jsonl"
            manifest["files"][filename] = {
                "count": len(selected), "sha256": _write(directory / filename, selected),
                "scenarios": dict(Counter(row["scenario"] for row in selected)),
            }
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    build(parser.parse_args().output_dir)
