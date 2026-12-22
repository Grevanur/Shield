"""Strict policy loading and deterministic decisions for server-trusted configuration."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType

import yaml
from yaml.nodes import MappingNode

from .models import Disposition, EntityType, Finding

_MAX_POLICY_BYTES = 32_768
_POLICY_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
_VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){0,3}")


class PolicyError(ValueError):
    """A safe error for invalid trusted configuration."""


class Action(StrEnum):
    ALLOW = "allow"
    REPLACE = "replace"
    REDACT = "redact"
    BLOCK = "block"


class Destination(StrEnum):
    EXTERNAL_LLM = "external_llm"
    INTERNAL_LLM = "internal_llm"


@dataclass(frozen=True, slots=True)
class Rule:
    action: Action
    min_confidence: float
    suspicious_action: Action | None = None


@dataclass(frozen=True, slots=True)
class EntityDecision:
    finding: Finding
    action: Action
    reason_code: str


@dataclass(frozen=True, slots=True)
class Policy:
    policy_id: str
    version: str
    destination: Destination
    default_action: Action
    enabled_recognizers: frozenset[str]
    entities: Mapping[str, Rule]

    def evaluate(self, finding: Finding) -> EntityDecision:
        rule = self.entities.get(finding.entity_type)
        if rule is None:
            return EntityDecision(finding, self.default_action, "DEFAULT_ACTION")
        if finding.disposition == Disposition.SUSPICIOUS:
            action = rule.suspicious_action if rule.suspicious_action is not None else rule.action
            return EntityDecision(finding, action, "SUSPICIOUS_ENTITY_RULE")
        if finding.confidence < rule.min_confidence:
            return EntityDecision(finding, self.default_action, "BELOW_RULE_THRESHOLD")
        return EntityDecision(finding, rule.action, "ENTITY_RULE")


def evaluate_findings(policy: Policy, findings: Iterable[Finding]) -> tuple[EntityDecision, ...]:
    decisions = []
    for finding in findings:
        decision = policy.evaluate(finding)
        if not isinstance(decision.action, Action) or decision.finding != finding:
            raise PolicyError("Invalid enforcement decision")
        decisions.append(decision)
    return tuple(decisions)


class _StrictLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.peek_event().anchor is not None:
            raise PolicyError("YAML anchors and aliases are unsupported")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        if not isinstance(node, MappingNode):
            raise PolicyError("Expected a YAML mapping")
        keys = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, str) or key in keys:
                raise PolicyError("Duplicate or non-string YAML key")
            keys.add(key)
        return super().construct_mapping(node, deep=deep)


def _fields(value: object, names: set[str]) -> dict:
    if not isinstance(value, dict) or value.keys() != names:
        raise PolicyError("Unexpected or missing policy fields")
    return value


def _action(value: object) -> Action:
    try:
        return Action(value)
    except ValueError:
        raise PolicyError("Unknown enforcement action") from None


def parse_policy(source: str, *, known_entities: Iterable[str] = EntityType) -> Policy:
    try:
        if not isinstance(source, str) or len(source.encode("utf-8")) > _MAX_POLICY_BYTES:
            raise PolicyError("Invalid policy size")
        raw = yaml.load(source, Loader=_StrictLoader)
    except (yaml.YAMLError, RecursionError, UnicodeError, OverflowError, ValueError) as exc:
        if isinstance(exc, PolicyError):
            raise
        raise PolicyError("Invalid policy YAML") from None

    raw = _fields(raw, {
        "policy_id", "version", "destination", "default_action", "enabled_recognizers",
        "entities", "security",
    })
    policy_id, version = raw["policy_id"], raw["version"]
    if not isinstance(policy_id, str) or not _POLICY_ID.fullmatch(policy_id):
        raise PolicyError("Invalid policy ID")
    if not isinstance(version, str) or len(version) > 32 or not _VERSION.fullmatch(version):
        raise PolicyError("Invalid policy version")
    try:
        destination = Destination(raw["destination"])
    except ValueError:
        raise PolicyError("Unknown destination classification") from None

    enabled = raw["enabled_recognizers"]
    if (
        not isinstance(enabled, list)
        or not enabled
        or any(type(item) is not str for item in enabled)
    ):
        raise PolicyError("Invalid enabled recognizers")
    if len(set(enabled)) != len(enabled) or not set(enabled) <= set(known_entities):
        raise PolicyError("Unknown or repeated recognizer")

    rules = raw["entities"]
    if not isinstance(rules, dict) or not rules.keys() <= set(enabled):
        raise PolicyError("Invalid entity rules or disabled recognizer")
    entities = {}
    for name, value in rules.items():
        if not isinstance(value, dict) or not {"action", "min_confidence"} <= value.keys():
            raise PolicyError("Missing entity rule fields")
        if value.keys() - {"action", "min_confidence", "suspicious_action"}:
            raise PolicyError("Unknown entity rule field")
        score = value["min_confidence"]
        if type(score) not in (float, int) or not 0 <= score <= 1:
            raise PolicyError("Invalid confidence threshold")
        suspicious = _action(value["suspicious_action"]) if "suspicious_action" in value else None
        entities[name] = Rule(_action(value["action"]), float(score), suspicious)

    security = _fields(raw["security"], {"fail_closed", "store_raw_prompts"})
    if security["fail_closed"] is not True or security["store_raw_prompts"] is not False:
        raise PolicyError("Policy must fail closed with raw prompt storage disabled")

    return Policy(
        policy_id, version, destination, _action(raw["default_action"]),
        frozenset(enabled), MappingProxyType(entities),
    )


def load_policy(path: str | Path, *, known_entities: Iterable[str] = EntityType) -> Policy:
    try:
        with Path(path).open("rb") as policy_file:
            source = policy_file.read(_MAX_POLICY_BYTES + 1)
        if len(source) > _MAX_POLICY_BYTES:
            raise PolicyError("Invalid policy size")
        return parse_policy(source.decode("utf-8"), known_entities=known_entities)
    except (OSError, UnicodeError):
        raise PolicyError("Could not read policy") from None
