# PDP Shield v1.1 and PrivacyBench-US v2

Both frozen systems ran against the same fresh v2 holdout of 6,000 extraction
records, 5,199 annotated identifiers, and 360 gateway requests. The generation
seed was 20270119. The original v1 results remain separately archived.
[Frozen v1 snapshot](../benchmarks/snapshots/v1.json)
[Frozen v1.1 snapshot](../benchmarks/snapshots/v1.1.json)
[v2 dataset design](PRIVACYBENCH_V2.md)

## Held-out exact-span extraction

| System | TP | FP | FN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Basic regex | 3,584 | 1,573 | 1,615 | 69.50% | 68.94% | 69.22% |
| Frozen v1 | 4,429 | 340 | 770 | 92.87% | 85.19% | 88.86% |
| Frozen v1.1 | 5,149 | 0 | 50 | 100.00% | 99.04% | **99.52%** |
| Presidio | — | — | — | — | — | Unavailable |

On v2, v1.1 improved F1 by **10.65 percentage points** relative to v1. The
95% template-family bootstrap intervals for v1.1 are 100.00–100.00% precision,
97.92–100.00% recall, and 98.95–100.00% F1. The v1 F1 interval was
77.43–98.36%. These intervals reflect the limited synthetic family sampling
scheme. The zero-false-positive precision interval indicates no variation in
these sampled families and provides no production guarantee.

| PDP Shield v1.1 entity | Gold | TP | FP | FN | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ABA routing | 651 | 651 | 0 | 0 | 100.00% | 100.00% |
| API key | 648 | 648 | 0 | 0 | 100.00% | 100.00% |
| Bank account | 648 | 648 | 0 | 0 | 100.00% | 100.00% |
| Credit card | 651 | 651 | 0 | 0 | 100.00% | 100.00% |
| Email | 651 | 651 | 0 | 0 | 100.00% | 100.00% |
| ITIN | 651 | 636 | 0 | 15 | 97.70% | 98.83% |
| US phone | 651 | 636 | 0 | 15 | 97.70% | 98.83% |
| SSN | 648 | 628 | 0 | 20 | 96.91% | 98.43% |

| Text scenario | Gold | v1 recall | v1.1 recall |
| --- | ---: | ---: | ---: |
| Clean | 1,200 | 100.00% | 100.00% |
| Financial | 1,333 | 100.00% | 100.00% |
| Enterprise | 1,333 | 100.00% | 100.00% |
| Noisy | 1,333 | 42.24% | **96.25%** |
| Hard-negative requests flagged | 1,200 requests | 240/1,200 | 0/1,200 |

All 50 v1.1 misses occurred in the wide-spacing slice: 20 SSNs, 15 ITINs,
and 15 phones. That slice recovered 167/217 exact spans. The 240 v1
hard-negative false positives were valid-shaped card and SSN references.
Contextual disposition removed these from v1.1 extraction. It retains them
as suspicious evidence for enforcement when the active policy is strict.

### Ablations

| v1.1 configuration | F1 | TP | FP | FN |
| --- | ---: | ---: | ---: | ---: |
| Full | 99.52% | 5,149 | 0 | 50 |
| Field reconstruction disabled | 91.06% | 4,429 | 100 | 770 |
| Contextual disposition disabled | 97.26% | 5,149 | 240 | 50 |
| Normalization disabled | 89.91% | 4,307 | 75 | 892 |
| Card Luhn disabled | 98.38% | 5,149 | 120 | 50 |

The benchmark separately records native and planned Presidio-compatible tracks.
No Presidio predictions were produced because the official package installation
failed at DNS resolution.

## Held-out gateway enforcement

| Outcome | v1 | v1.1 |
| --- | ---: | ---: |
| Correct action, HTTP status, and forwarding | 330/360 (91.67%) | 354/360 (98.33%) |
| Expected BLOCK requests that reached the mock | 14/216 (6.48%) | **0/216** |
| Injected detector and policy failures that reached the mock | 0/48 | **0/48** |
| Leaked complete known identifiers | 24/336 (7.14%) | **0/336** |
| Leaked complete identifiers among forwarded annotated occurrences | 24/158 (15.19%) | **0/144** |
| Requests with a complete identifier leak | 24/360 (6.67%) | **0/360** |
| Incorrect blocks | 3/144 (2.08%) | 3/144 (2.08%) |
| Unnecessary edit on an eligible forwarded request | 7/155 (4.52%) | 3/141 (2.13%) |
| Successfully sanitized requests | 86 | 96 |

All six v1.1 gateway decision errors were in the 24-case operational-reference
stratum. Strict policy blocked three legitimate references and unnecessarily
redacted three. The other 14 gateway strata each had 24/24 correct decisions.
On this sample, disabling the independent egress layer produced the same
aggregate outcomes as v1.1. The regression suite independently establishes that
the layer blocks a restricted payload when the primary detector produces no
findings. The holdout does not establish that the egress layer caused the
observed reduction in leaks.

Zero observed complete leaks in these cases leaves uncertainty for real traffic,
especially arbitrary encodings, unannotated content and partially exposed
fragments. The v1.1 diagnostic replay also recorded zero complete leaks and
zero unexpected provider calls on the 240 previously examined v1 gateway
cases. Those are regression results.

## Latency

Both snapshots ran on a MacBook Air M4 with Python 3.11.15 using the same
sequential local ASGI timing harness, with 12 warm-up runs and 90 observations
per stage and length. Values are P95 in milliseconds.

| Characters | v1 detector | v1.1 detector | v1 gateway | v1.1 gateway |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0.025 | 0.031 | 1.447 | 1.757 |
| 500 | 0.102 | 0.127 | 1.598 | 1.961 |
| 1,000 | 0.199 | 0.235 | 1.964 | 2.317 |
| 5,000 | 0.902 | 1.162 | 4.300 | 5.463 |
| 10,000 | 1.879 | 2.240 | 15.413 | 20.603 |

At 100 characters, v1.1 added about 0.006 ms to detector P95 and 0.310 ms
to gateway P95. At 10,000 characters, gateway P95 increased by 5.190 ms.
These are local mock timings. The long gateway request uses two message
fields. The full CSV includes mean, P50, P99, throughput, and separate
sanitization measurements.
[Timing CSV](../benchmarks/results/v1.1/latency_results.csv)

## Verification boundaries

The results met the declared engineering targets on this v2 holdout.
TestClient emitted the existing Starlette dependency warning. Ruff was
unavailable and official PyPI DNS resolution failed. Uvicorn initialized
its application lifecycle; the sandbox denied binding a loopback listener. A connected-socket Uvicorn smoke returned HTTP 200 for a sanitized request and 403 for a blocked one.
Gateway results exercise the actual ASGI app and mock boundary.

Compare [frozen v1 results on v2](../benchmarks/results/v2-v1/metrics.json),
[v1.1 results on v2](../benchmarks/results/v1.1/metrics.json), and
[v1.1 gateway errors](../benchmarks/results/v1.1/error_analysis.json).
