# Changelog

## 1.1.0rc4 · independent re-audit candidate

- Added a separate fault gate that requires hook execution and verifies
  fail-closed behavior on chat and sanitizer.
- Made benchmark outputs scratch-only and archived the rc3 evaluator so
  earlier results remain reproducible.
- Corrected repeated-value counts for new disclosure evaluations and added a
  publication check against exact Git index blobs.
- Clarified the confirmed-finding and enforcement distinction. Detector and
  policy behavior remain as evaluated in rc3.
- Passed hosted Python 3.11/3.12 verification and the Docker smoke check.
- Corrected the checkout dashboard version label and recorded interactive
  verification; added separately preserved measured Presidio comparison
  artifacts without changing historical benchmarks.

## 1.1.0rc3 · independent re-audit candidate

- Unified applicable sanitizer and chat outbound inspection and removed
  externally hosted API documentation assets.
- Added bounded tax and payment-card document-wrap recovery and explicit
  unknown audit state when provider finalization cannot be confirmed.
- Added frozen security v4 cases, repeatable correctness artifacts,
  separately recorded timing and source identity, and contract regressions.
- Excluded the checkout-only dashboard from gateway distributions and
  expanded release CI. Publication remains gated on independent review and
  infrastructure checks.

## 1.1.0rc2 · local verification candidate

- Added phone-specific recovery and independent egress coverage for labeled
  mixed-spacing NANP displays. All 15 historical phone disclosures now redact.
- Added independently scoped partial-disclosure scoring, a frozen security
  holdout, and exact commands for the remaining release verification.
- Public release remains gated on official dependency, Docker, and hosted CI checks.

## 1.1.0rc1 · research preview candidate

- Prepared a local wheel and source distribution with both reference policies,
  reproducible dependency pins, a non-root Dockerfile, and CI configuration
  for Python 3.11 and 3.12.
- Preserved the frozen v1 and v1.1 source and evaluation artifacts. Reproduced
  the extraction and gateway results. Added a diagnostic of the extraction
  misses and a five-case synthetic demonstration.
- The diagnostic confirmed that 35 missed SSN and ITIN examples were blocked
  by independent egress, while 15 missed phone numbers reached the mock
  in full. The candidate is intended only for local synthetic evaluation.

## v1.1 · frozen evaluation snapshot

- Added bounded identifier reconstruction, policy handling for suspicious
  candidates, and an independent egress check.
- Fixed the previously observed synthetic leakage regressions. On the
  dedicated PrivacyBench-US v2 gateway suite, observed 0/216 unexpected
  BLOCK forwards and 0/144 complete leaks among forwarded restricted
  occurrences.

## v1 · archived baseline

- Added the local detector, policy rules, authenticated mock gateway, SQLite
  audit metadata, and PrivacyBench-US v1.
