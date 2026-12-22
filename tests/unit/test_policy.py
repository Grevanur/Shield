from pathlib import Path

import pytest

from pdp_shield import Detector
from pdp_shield.policy import Action, Destination, PolicyError, load_policy, parse_policy
from pdp_shield.sanitization import enforce

POLICIES = Path(__file__).resolve().parents[2] / "policies"

MINIMAL_POLICY = '''policy_id: test-policy
version: "1.0"
destination: external_llm
default_action: allow
enabled_recognizers: [EMAIL]
entities:
  EMAIL: {action: replace, min_confidence: 0.90}
security:
  fail_closed: true
  store_raw_prompts: false
'''


@pytest.mark.parametrize("name", ["us-general-privacy", "us-financial-services"])
def test_reference_policies(name):
    detector = Detector()
    policy = load_policy(POLICIES / f"{name}.yaml", known_entities=detector.entity_types)
    assert policy.policy_id == name
    assert policy.version == "1.1"
    assert policy.destination == Destination.EXTERNAL_LLM
    assert policy.enabled_recognizers == detector.entity_types
    with pytest.raises(TypeError):
        policy.entities["EMAIL"] = None


@pytest.mark.parametrize(
    ("existing", "invalid"),
    [
        ("version: \"1.0\"", "version: 1.0"),
        ("version: \"1.0\"", "version: \"1.0\"\nversion: \"2.0\""),
        ("version: \"1.0\"", "version: &version \"1.0\""),
        ("version: \"1.0\"", "version: *version"),
        ("version: \"1.0\"", "version: !!python/object:untrusted {}"),
        ("destination: external_llm", "destination: unknown"),
        ("destination: external_llm", "destination: [external_llm]"),
        ("default_action: allow", "default_action: passthrough"),
        ("default_action: allow", "default_action: {action: allow}"),
        ("[EMAIL]", "[]"),
        ("[EMAIL]", "[EMAIL, EMAIL]"),
        ("[EMAIL]", "[DOES_NOT_EXIST]"),
        ("[EMAIL]", "[US_SSN]"),
        ("  EMAIL:", "  null:"),
        ("  EMAIL:", "  EMAIL: {action: block, min_confidence: 0.5}\n  EMAIL:"),
        ("action: replace", "action: invalid"),
        ("min_confidence: 0.90", "min_confidence: .nan"),
        ("min_confidence: 0.90", "min_confidence: .inf"),
        ("min_confidence: 0.90", "min_confidence: true"),
        ("min_confidence: 0.90", "min_confidence: \"0.9\""),
        ("min_confidence: 0.90", "min_confidence: 1.01"),
        ("fail_closed: true", "fail_closed: false"),
        ("fail_closed: true", "fail_closed: \"true\""),
        ("store_raw_prompts: false", "store_raw_prompts: true"),
        ("store_raw_prompts: false", "store_raw_prompts: false\nextra: true"),
        ("store_raw_prompts: false", "store_raw_prompts: false\n---\n{}"),
    ],
)
def test_invalid_policy_rejected(existing, invalid):
    with pytest.raises(PolicyError):
        parse_policy(MINIMAL_POLICY.replace(existing, invalid))


def test_parser_errors_omit_source_and_size_is_bounded(tmp_path):
    path = tmp_path / "policy.yaml"
    path.write_text("example-secret: [unfinished")
    with pytest.raises(PolicyError, match="^Invalid policy YAML$"):
        load_policy(path)
    path.write_bytes(b"#" * 32_769)
    with pytest.raises(PolicyError, match="size"):
        load_policy(path)


def test_confidence_threshold_uses_default_when_not_met():
    source = MINIMAL_POLICY.replace("0.90", "0.98").replace("default_action: allow",
                                                              "default_action: block")
    policy = parse_policy(source)
    result = enforce("demo@example.invalid", detector=Detector(), policy=policy,
                     destination=Destination.EXTERNAL_LLM)
    assert result.action == Action.BLOCK
    assert result.decisions[0].reason_code == "BELOW_RULE_THRESHOLD"


def test_threshold_is_inclusive():
    policy = parse_policy(MINIMAL_POLICY.replace("0.90", "0.97"))
    result = enforce("demo@example.invalid", detector=Detector(), policy=policy,
                     destination=Destination.EXTERNAL_LLM)
    assert result.action == Action.REPLACE
    assert result.decisions[0].reason_code == "ENTITY_RULE"


def test_default_applies_to_unruled_findings_and_clean_input_is_allowed():
    source = MINIMAL_POLICY.replace("entities:\n  EMAIL: {action: replace, min_confidence: 0.90}",
                                   "entities: {}").replace("default_action: allow",
                                                           "default_action: redact")
    policy = parse_policy(source)
    result = enforce("demo@example.invalid", detector=Detector(), policy=policy,
                     destination=Destination.EXTERNAL_LLM)
    assert result.action == Action.REDACT
    assert result.decisions[0].reason_code == "DEFAULT_ACTION"
    clean = enforce("Invoice 12484", detector=Detector(), policy=policy,
                    destination=Destination.EXTERNAL_LLM)
    assert clean.action == Action.ALLOW
