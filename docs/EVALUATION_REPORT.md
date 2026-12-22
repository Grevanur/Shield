# Research-preview evaluation and security gate

PDP Shield v1 and v1.1 were evaluated on the same PrivacyBench-US **v2**
holdout. It contains 6,000 text records, 5,199 annotated identifiers and 360
separate structured gateway requests. Replaying both archived snapshots
reproduced the deterministic extraction, confidence interval, and gateway
artifacts. Reported timing comes from the original frozen benchmark runs on
a MacBook Air M4 using Python 3.11.15 and a local ASGI mock.

| Metric | Frozen v1 on v2 | Frozen v1.1 on v2 |
| --- | ---: | ---: |
| Exact-span precision, TP / all predictions | 4,429/4,769 (92.87%) | 5,149/5,149 (100.00%) |
| Exact-span recall, TP / gold | 4,429/5,199 (85.19%) | 5,149/5,199 (99.04%) |
| Exact-span F1, 2TP / (2TP + FP + FN) | 8,858/9,968 (88.86%) | 10,298/10,348 (99.52%) |
| Clean identifier recall | 1,200/1,200 (100.00%) | 1,200/1,200 (100.00%) |
| Noisy identifier recall | 563/1,333 (42.24%) | 1,283/1,333 (96.25%) |
| Expected BLOCK requests, of all gateway requests | 216/360 | 216/360 |
| Unexpected provider invocations, of expected BLOCK requests | 14/216 (6.48%) | 0/216 (0.00%) |
| Complete identifier leaks, of all restricted occurrences | 24/336 (7.14%) | 0/336 (0.00%) |
| Gateway requests with complete leaks | 24/360 (6.67%) | 0/360 (0.00%) |
| Partial identifier leaks | Not measured | Not measured |
| Complete leaks, of forwarded restricted occurrences | 24/158 (15.19%) | 0/144 (0.00%) |
| Internal failure cases that called the provider | 0/48 | 0/48 |
| Incorrect blocks, of expected-forward requests | 3/144 (2.08%) | 3/144 (2.08%) |
| Unnecessary edits, of eligible forwarded requests | 7/155 (4.52%) | 3/141 (2.13%) |
| Detector P50 / P95 at 100 characters, 90 observations | 0.0243 / 0.0247 ms | 0.0305 / 0.0309 ms |
| Gateway P50 / P95 at 100 characters, 90 observations | 1.2477 / 1.4473 ms | 1.3635 / 1.7572 ms |
| Project tests passed / failed / skipped | 152 / 0 / 0, historical v1 report | 171 / 0 / 0, rerun in this gate |

The v2 regex baseline reached 69.22% F1. Presidio remains unmeasured.
The v1 and v1.1 test counts describe their project suites, separate from
the benchmark case counts. The statement that v1.1 had zero complete leaks
applies only to the dedicated 360-request v2 gateway suite.

The earlier **v1 benchmark** was different. On that corpus, v1 had 92.23%
F1, 94.35% precision, and 90.20% recall. It forwarded 3/148 expected BLOCK
requests and leaked 6/240 restricted occurrences overall, including
6/115 (5.22%) among forwarded restricted occurrences. Those results are
historical and do not enter the v2 comparison.
[Original v1 report](EVALUATION_REPORT_V1.md)

## Targeted replay of all 50 v1.1 exact-span misses

The release gate submitted the original synthetic text for each miss to the
unchanged v1.1 gateway and checked the actual mock payload independently of
the detector. These 50 requests were selected because extraction missed the
identifier. This diagnostic replay is separate from the dedicated gateway
suite and cannot estimate prevalence.

| Missed class | Extraction misses | Requests blocked by independent egress | Complete identifiers forwarded to the mock |
| --- | ---: | ---: | ---: |
| US SSN | 20 | 20 | 0 |
| ITIN | 15 | 15 | 0 |
| US phone | 15 | 0 | 15 |
| Total | 50 | 35 | 15 |

The SSN and ITIN rows show successful blocking despite extraction misses.
The phone rows show actual full disclosure to the mock where the policy
expected redaction. No requests in this diagnostic were sent to a live
provider. Partial disclosure remains unmeasured. No detector or policy
changes were made during release preparation.
[Aggregate diagnostic artifact](../benchmarks/results/release-gate-wide-spacing.json)

## Engineering targets

| Criterion | v1.1 result |
| --- | --- |
| Exact-span F1 higher than v1 on the same holdout | Met, 99.52% versus 88.86%. |
| Precision ≥95% | Met, 100.00% on the v2 extraction holdout. |
| Clean recall ≥98% | Met, 100.00%. |
| Noisy recall ≥95% | Met, 96.25%. |
| Zero unexpected provider calls for BLOCK and internal fault cases | Met in the tested sets, 0/216 expected blocks and 0/48 injected faults on the dedicated gateway suite. |
| Complete residual leakage below 1% | Met on the dedicated gateway suite, 0/144 forwarded restricted occurrences. Failed the targeted diagnostic, 15 complete phone values out of 15 forwarded misses. |
| Short-prompt detector P95 below 50 ms | Met, 0.0309 ms at 100 characters. |

The v2 report includes per-entity and per-scenario results, the frozen
confidence intervals, and P50/P95 performance across prompt lengths.
[v1.1 benchmark report](EVALUATION_REPORT_V1_1.md)
[v1 timing CSV](../benchmarks/results/v2-v1/latency_results.csv)
[v1.1 timing CSV](../benchmarks/results/v1.1/latency_results.csv)

## Release security assessment

All 86 security-regression, adversarial, and gateway integration tests passed.
The covered fixtures rejected client policy overrides and unsupported fields.
Injected detection and policy failures stopped provider invocation. In tested
scenarios, application logs and SQLite audit records omitted raw identifiers
and credentials. The mock can still receive restricted content, as the
phone diagnostic demonstrates. This candidate is suitable for isolated,
synthetic research use. The unresolved disclosure risk precludes using it as
a protection boundary for real data.

## rc2 follow-up

The rc1 results and phone disclosure above are historical. The rc2 follow-up
contains those 15 known phone cases and reports zero complete and attributable
partial leaks among 160 forwarded restricted occurrences on a separate
384-request security holdout. It also reports five incorrect blocks, six
unnecessary edits, and 28 extraction misses. See the
[rc2 holdout, measurement definitions, and release decision](SECURITY_HOLDOUT_V3.md).

## rc3 security v4 comparison

Frozen rc2 and rc3 share the separate v4 holdout with 552 extraction texts
and 624 mock gateway requests. Exact-span F1 was 91.89% for rc2 and 100% for
rc3. Modified-noise recall was 264/336 vs. 336/336. No-op perturbations are
excluded from those denominators. Mock disclosure was 0/276 vs. 0/300 for
complete, partial, and unclassified outcomes. The raw expected-BLOCK result
was 2/252 for both. Fault instrumentation found that both labelled cases
reached the mock without entering the policy hook. All ten cases that
entered the hook returned 503 and never invoked the provider. Earlier v1,
v1.1 and rc2 v3 figures retain their original scope and denominators.
[Counts, limitations and reproduction](../RELEASE_REMEDIATION.md)
