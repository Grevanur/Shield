# Phone remediation and fresh security holdout

**Release classification: NOT READY.** The known phone disclosure is contained
in regression and no complete or partial disclosure was observed in the fresh
synthetic gateway run. Official installs, Ruff, Python 3.12, Presidio, container
runtime, and hosted CI are still unverified. The fresh extraction run also
missed the earlier 95% noisy recall target.

## Finding and narrow fix

The frozen release diagnostic replayed 50 known extraction misses. It confirmed
that 15 synthetic phone requests expected redaction but returned ALLOW and
transmitted the complete identifier to the mock. The others comprised 20 SSNs
and 15 ITINs. All 35 returned a blocked decision through independent egress.
[Historical diagnostic](../benchmarks/results/release-gate-wide-spacing.json)

The primary scanner identified a labeled candidate with the full digit run.
Its reconstruction eligibility test rejected a separator that combined
normalized whitespace with a dash. The ordinary recognizer also missed that
display. The egress scan did not include a telephone rule. SSNs and ITINs
shared the primary eligibility weakness on these fixtures, but already had
independent egress coverage. Other types that use bounded recognition can
still miss unfamiliar display variants.

The phone-only fix accepts a labeled mixed line-break separator when removing
whitespace preserves conventional dash-group structure and the existing NANP
plausibility checks succeed. The numeric candidate remains bounded to its
original span. A separate egress rule inspects labeled NANP candidates and
stops forwarding if the configured policy requires a transformation. Tests
confirm valid offsets, successful redaction, fail-closed egress when the
primary detector is silent, and separation of unrelated labeled numbers.
Three of the four checks failed before the fix. All four pass now.
[Regression tests](../tests/security_regression/test_phone_release_gate.py)

Replaying those same 50 cases against rc2 redacted all 15 complete phone
values, blocked all 35 tax identifiers, and recorded no complete or
attributable partial leaks. This is a regression result.
[Post-fix regression replay](../benchmarks/results/rc2-v2-regression.json)

## Independent partial-disclosure measurement

The scorer checks the exact mock payload against the fixture annotations. It
uses the unchanged surrounding text, message roles, and positions to align
each fragment. It counts a complete identifier wherever the formatting-normalized
value survives, including across adjacent messages. It counts a partial disclosure
only in an aligned, attributable slot, with the following minimum contiguous
matching units.

| Entity | Partial-disclosure criterion |
| --- | --- |
| SSN, ITIN, US phone, ABA routing number, bank account | At least five consecutive matching digits. |
| Payment card | At least six consecutive matching digits. |
| Email | At least four consecutive matching characters from the local part. A domain alone is insufficient. |
| API key or token | At least eight consecutive matching characters from the token body. A known prefix alone is insufficient. |

An exact matching four-digit numeric suffix exposed by an explicit mask counts
as partial, unless the fixture expressly authorizes that display. Approved masking
is a separate outcome and is never inferred from the presence of asterisks. The
current gateway has no last-four masking feature. Exact redaction placeholders,
replacement tokens, and empty removed slots count as redaction. Other outcomes
with no demonstrated leak are reported as unclassified. Unnecessary edits are
changes outside the annotated regions or changes to message shape or roles.

This method deliberately excludes unrelated common components. It can miss
shorter, noncontiguous or shifted fragments, disclosures that lose surrounding
anchors, transformed or encoded values, and identifiers outside the annotations.
An unclassified result provides no assurance of redaction. The thresholds are
scoring conventions, not guarantees about what can identify someone.
[Hand-labeled scoring tests](../tests/benchmark/test_disclosure_scoring.py)

## Fresh holdout results

A new seed (267843), templates, synthetically generated values, and request
mix were frozen before materialization and scoring. The suite contains 480
extraction texts and 384 gateway requests covering phone formatting, message
fragments, operational references, other identifiers, hard negatives, and
injected faults. Changes driven by these outcomes need a new holdout.

| Measure | Observed |
| --- | ---: |
| Exact-span precision | 332/332 (100.00%) |
| Exact-span recall | 332/360 (92.22%) |
| Exact-span F1 | 95.95% |
| Template bootstrap 95% F1 interval | 94.88–97.21% |
| Noisy recall | 259/287 (90.24%) |
| Clean recall | 73/73 (100.00%) |
| Expected BLOCK requests | 192/384 |
| Unexpected mock invocations | 0/192 |
| Detector or policy failure forwards | 0/64 |
| Complete leaks among forwarded restricted occurrences | 0/160 |
| Attributable partial leaks among forwarded restricted occurrences | 0/160 |
| Successfully redacted or replaced annotated occurrences | 160/160 forwarded |
| Incorrect blocks | 5/192 expected-forward requests (2.60%) |
| Unnecessary edits | 6/187 forwarded requests (3.21%) |
| Unclassified / approved masks | 0 / 0 |

All 28 extraction misses occurred in the document-break stratum. All 11
gateway utility errors were in the operational-reference stratum. The zero
disclosure counts apply to the selected synthetic fixtures and scoring rules.
The v2 benchmark and its prior phone failure are unchanged and should not
be pooled with these v3 counts.

| Prompt characters | Detector P50 / P95 | Gateway P50 / P95 |
| ---: | ---: | ---: |
| 100 | 0.0268 / 0.0292 ms | 1.2362 / 1.5195 ms |
| 1,000 | 0.2191 / 0.2290 ms | 1.9999 / 2.2659 ms |

Timing uses the local ASGI mock, with 12 warmups and 90 observations per
stage and size. Presidio coverage is planned for SSN, ITIN, payment card,
email, phone, and bank account. The pinned package and model could not be
installed. Its extraction metrics and timing are unavailable, with no
unsupported-class penalties assessed.
[Fresh measurements](../benchmarks/results/security-v3/metrics.json)
[Source freeze](../benchmarks/snapshots/1.1.0rc2.json)

## Reproduction

From the repository root with the verified dependencies installed:

```bash
.venv/bin/python -m tools.replay_security --track v3 \
  --dataset-dir benchmarks/datasets/security-v3 \
  --output-dir "$(mktemp -d)/security-v3-results"
.venv/bin/python -m pytest -q
```

The scorer reads existing immutable JSONL. To regenerate elsewhere, call
`benchmarks.generators.security_holdout.write` with a new destination.
