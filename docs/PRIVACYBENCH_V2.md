# PrivacyBench-US v2 design

v2 uses seed `20270119` and newly authored scenario families, field wording,
fixture pools, case framing, and transformations. Development, validation,
and the held-out test set contain 2,000, 2,000, and 6,000 extraction records.
The separate gateway suites contain 150, 150, and 360 requests. The primary
holdout is v2 only. v1 was examined during diagnosis and is excluded from
new generalization claims.

The extraction record compares enrollment, escrow, internal runbook, partner
migration, and equipment-handling examples in the held-out families. Split-specific
families and narratives are declared in code. English and Spanish-led
English–Spanish cases appear in all splits. The generator checks across splits
for reused family identifiers, exact text and request reuse, and high template
trigram similarity. Standard identifier shapes and public test conventions can
still recur. Offsets are generated during rendering independently of predictions
and refer to half-open Python character ranges in the original string.

The gateway suites include 15 scenario strata. The test split has 24 cases in
each, including business references, noisy credentials, policy instructions,
adjacent fragments, and injected faults. Status, policy action, provider calls,
complete known-identifier leakage, and utility changes use the v1 evaluation
methods. Both systems receive the very same v2 cases and use their respective
archived financial policies. Positive-looking fixture values are synthetic
and may coincidentally match issued values.

The hardening candidate was developed and checked against v2 development and
validation and against previously examined v1 diagnostics. Code, policies, and
the v2 manifest were frozen before the first v2 test run. See the
[snapshot manifest](../benchmarks/snapshots/v1.1.json). A future hardening change
based on v2 test outcomes needs a new holdout. The first v2 evaluation remains
an archived measurement of the frozen snapshots.

Both runs preserve the normalization and card-Luhn ablations. The v1.1 run
also measures field reconstruction, contextual disposition, and the independent
egress check. These are single-component ablations against a fixed benchmark.
Turning off contextual classification does not delete the structured labels
used to establish candidate eligibility. The egress ablation leaves policy,
reconstruction, and the ordinary outbound pass in place.
