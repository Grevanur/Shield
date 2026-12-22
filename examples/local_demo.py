"""Exercise the detection and enforcement library using fictitious inputs."""

import json
from dataclasses import asdict
from pathlib import Path

from pdp_shield import Detector
from pdp_shield.policy import Destination, load_policy
from pdp_shield.sanitization import enforce


def main() -> None:
    detector = Detector()
    root = Path(__file__).resolve().parents[1]
    policy = load_policy(
        root / "policies" / "us-financial-services.yaml",
        known_entities=detector.entity_types,
    )
    samples = (
        "Ticket 90014. Phone (202) 555-0123; email demo@example.invalid.",
        "Fictitious fixture with SSN: 234-56-7891.",
    )
    for text in samples:
        result = enforce(
            text, detector=detector, policy=policy, destination=Destination.EXTERNAL_LLM,
        )
        print(json.dumps({
            "findings": [asdict(hit) for hit in detector.analyze(text)],
            "action": result.action,
            "reason_codes": result.reason_codes,
            "sanitized_text": result.text,
        }))


if __name__ == "__main__":
    main()
