# PrivacyBench-US v1 evaluation report

The held-out run covers 6,000 text records with 5,316 annotated identifiers and
240 structured gateway requests. The full run covers 10,000 text records and
480 gateway requests. The dataset seed is 20261221. Existing PDP Shield
detector and policy settings were frozen for this evaluation.

## Exact-span extraction

All percentages are held-out results. The native track uses each detector's
declared classes. The two measured native systems both support eight.

| System | TP | FP | FN | Micro P | Micro R | Micro F1 | Macro P | Macro R | Macro F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Regex | 3,944 | 1,763 | 1,372 | 69.11% | 74.19% | 71.56% | 78.36% | 74.19% | 74.31% |
| PDP Shield | 4,795 | 287 | 521 | 94.35% | 90.20% | 92.23% | 94.85% | 90.20% | 92.33% |
| PDP without normalization | 3,944 | 369 | 1,372 | 91.44% | 74.19% | 81.92% | 92.26% | 74.19% | 82.07% |
| PDP without card Luhn | 4,795 | 387 | 521 | 92.53% | 90.20% | 91.35% | 93.54% | 90.20% | 91.57% |
| Presidio | — | — | — | — | — | — | — | — | — |

PDP Shield's scenario-stratified template bootstrap 95% intervals are
94.32–94.38% precision, 89.39–91.01% recall, and 91.79–92.66% F1.
Regex F1 is 71.54–71.58% by the same method. The intervals reflect only ten
synthetic template families and do not describe uncertainty on deployment traffic.

On the six-class track configured for a future Presidio comparison, both measured
systems were scored on 3,990 gold entities. Regex achieved 64.03% precision,
74.19% recall, and 68.73% F1. PDP Shield achieved 92.70%, 91.28%, and 91.98%.
ABA routing and API keys are excluded from this track. The official PyPI attempt
could not resolve the hostname, so no Presidio predictions were produced.

The false-positive rate on hard-negative records was 200/1,200 (16.67%) for
PDP Shield and 400/1,200 (33.33%) for regex. Removing normalization cost 851
exact matches. Removing only card Luhn added 100 false positives. Those
controlled differences apply to this corpus and the selected ablations.

| Entity | Gold | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ABA routing | 663 | 576 | 0 | 87 | 100.00% | 86.88% | 92.98% |
| API key | 663 | 577 | 0 | 86 | 100.00% | 87.03% | 93.06% |
| Bank account | 663 | 619 | 0 | 44 | 100.00% | 93.36% | 96.57% |
| Credit card | 666 | 623 | 100 | 43 | 86.17% | 93.54% | 89.70% |
| Email | 666 | 579 | 87 | 87 | 86.94% | 86.94% | 86.94% |
| US ITIN | 666 | 600 | 0 | 66 | 100.00% | 90.09% | 94.79% |
| US phone | 663 | 621 | 0 | 42 | 100.00% | 93.67% | 96.73% |
| US SSN | 666 | 600 | 100 | 66 | 85.71% | 90.09% | 87.85% |

The clean, enterprise, and financial slices each reached 100% recall
(1,200/1,200, 1,372/1,372, and 1,372/1,372). Noisy input recall was
851/1,372 (62.03%). Exact recall by selected noise category was 347/347 for
Unicode variants, 330/330 for zero-width insertion, 174/348 for whitespace,
and 0/347 for the punctuation challenge. English recall was 2,419/2,658
(91.01%). Mixed English–Spanish recall was 2,376/2,658 (89.39%). Full
disaggregations and supports are in [metrics.json](../benchmarks/results/v1/metrics.json).

## Gateway enforcement

The gateway benchmark exercised the actual application, SQLite audit writes, and
recorded mock-provider bytes. The leakage oracle used known fixture values and
original spans independently of detector output.

| Outcome | Held-out result |
| --- | ---: |
| Correct decision, HTTP response, and forwarding outcome | 234/240 (97.50%) |
| Requests observed blocked | 145/240 |
| Requests forwarded | 95/240 |
| Leak-free requests with expected redaction or replacement | 69 |
| Expected BLOCK requests that reached the provider | **3/148** |
| Injected detector failures that reached the provider | 0/20 |
| Injected policy failures that reached the provider | 0/20 |
| Incorrectly blocked requests | 0/92 expected-forward |
| Complete restricted identifiers leaked, all annotated occurrences | **6/240 (2.50%)** |
| Complete restricted identifiers leaked, forwarded occurrences | **6/115 (5.22%)** |
| Requests with a leak, all requests | 6/240 (2.50%) |
| Requests with a leak, forwarded sensitive requests | 6/75 (8.00%) |
| Unnecessary edits on eligible forwarded requests | 1/95 (1.05%) |
| Unnecessary edits on forwarded clean requests | 0/20 |

The six leaks all came from the noisy scenario. One API key, one ITIN, and
one SSN were permitted where the policy oracle required blocking. One card,
one bank account, and one routing number were permitted without the required
redaction. The expected-block failures are higher priority than utility failures.
The 20 adjacent split-value cases, 20 context-split cases, and 20 unsupported
payloads were all blocked. Each of those small groups supports a test observation,
with limited evidence about less common cases.

### Error analysis

| Priority | Observed pattern | Count and effect |
| --- | --- | --- |
| 1 | Missed restricted identifiers in noisy gateway inputs | Six recorded leaks, including three unexpected provider invocations for BLOCK cases. |
| 2 | Unmatched extraction labels in the controlled punctuation and whitespace slices | 521 gold misses. Within these, 87 email spans overlapped a predicted span with incorrect offsets and contributed 87 extra predictions. |
| 3 | Checksum-valid invoice references and SSN-shaped operational references | 100 card and 100 SSN false positives among hard negatives. These are contextual ambiguities despite plausible identifier structure. |
| 4 | Altered text outside the annotated span | One forwarded noisy email case. The independent oracle found no complete email leak in that request. |

No same-offset wrong-class PDP Shield predictions occurred on this holdout.
A detector offset error and a gateway disclosure are different events. Retain
the error references and create fresh held-out families before measuring any
changes driven by these observations.
[Error details](../benchmarks/results/v1/error_analysis.json)

## Latency and resource use

The run used a MacBook Air M4, 16 GB RAM, arm64 macOS (Darwin 27.2.0), and
Python 3.11.15. The gateway stack was FastAPI 0.136.3, Pydantic 2.13.4,
Starlette 1.3.1, Uvicorn 0.49.0, and HTTPX 0.28.1. Each stage and length had
12 warm-ups and 90 measured iterations in three batches. Approximate process
peak RSS was 75.02 MiB, a cumulative high-water mark for the evaluation run.

| Characters | Detector P95 | Library sanitization P95 | Gateway P95 | Gateway mean | Gateway req/s |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 0.025 ms | 0.051 ms | 1.299 ms | 1.206 ms | 829.1 |
| 500 | 0.098 ms | 0.195 ms | 1.592 ms | 1.487 ms | 672.7 |
| 1,000 | 0.192 ms | 0.382 ms | 1.859 ms | 1.763 ms | 567.3 |
| 5,000 | 0.900 ms | 1.792 ms | 4.048 ms | 3.951 ms | 253.1 |
| 10,000 | 1.773 ms | 3.555 ms | 14.077 ms | 13.781 ms | 72.6 |

At 100 characters, gateway P50 and P99 were 1.197 and 1.556 ms. At 10,000
characters, they were 13.760 and 14.451 ms. Throughput is the reciprocal of
single-request mean time, not measured concurrent capacity. ASGI timings
include local audit storage and a mock provider. They contain no TCP or
external LLM latency. [Complete timing CSV](../benchmarks/results/v1/latency_results.csv)

## Engineering targets

| Goal | Observed | Result |
| --- | ---: | --- |
| Clean recall ≥98% | 100.00% | Met |
| Overall precision ≥95% | 94.35% | Missed |
| Noisy recall ≥95% | 62.03% | Missed |
| Residual restricted-identifier leakage <1% | 2.50% overall, 5.22% among forwarded occurrences | Missed |
| Short-prompt detector P95 <50 ms | 0.025 ms at 100 characters | Met |
| Zero provider calls for expected BLOCK | 3 calls | Missed |

The evaluation establishes performance on the pinned synthetic corpus and local
mock stack. Detector changes based on this report should be developed against
development and validation data, using a fresh held-out corpus to assess the
final change. Presidio should be run with its pinned package and local spaCy
model before any claim about comparative performance against it.
