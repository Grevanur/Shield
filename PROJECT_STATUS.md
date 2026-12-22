# Project status

## Completed work

- Phase 0. Initialized an isolated local repository, Python package, and test
  environment. Verified local packaging and execution.
- Phase 1. Implemented eight recognizers, Unicode normalization with original
  character offsets, structural validation, contextual evidence, and deterministic
  overlap resolution.
- Phase 2. Implemented strict YAML policies, fail-closed enforcement, original-span
  editing, and post-sanitization inspection.
- Phase 3. Implemented the authenticated text-only FastAPI gateway, immutable
  provider payload inspection, a recording mock for synthetic tests, and a local
  SQLite metadata journal with retention. Verified all six routes in process and
  over Uvicorn's HTTP/1.1 protocol using a connected socket pair.

## Verification

| Check | Observed result |
| --- | --- |
| Independent baseline `.venv/bin/python -m pytest -q` | 82 passed, 0 failed, 0 skipped before Phase 3 edits. |
| Final `.venv/bin/python -m pytest -q` | 138 passed, 0 failed, 0 skipped. The locally installed Starlette emits one HTTPX TestClient deprecation warning. |
| `.venv/bin/python -m compileall -q pdp_shield examples tests` | Passed before and after changes. |
| `.venv/bin/python -m pip check` | No broken requirements before and after changes. |
| `.venv/bin/python -m tabnanny pdp_shield tests examples` | Passed. |
| Line length and whitespace scan | Passed for package, examples, and tests. |
| `.venv/bin/python -m ruff check .` | Blocked. Ruff was unavailable locally and PyPI DNS resolution failed. |
| Uvicorn startup and HTTP/1.1 smoke | Started the ASGI lifespan. Health, readiness, policy list, analysis, sanitization, and clean chat returned HTTP 200. A synthetic SSN chat returned 403 with no extra provider invocation. |
| TCP and Unix listener startup | Sandbox denied both bind attempts with `Operation not permitted`. Listener-based operation remains unverified in this session. |

Verified with Python 3.11.15, FastAPI 0.136.3, Pydantic 2.13.4, Starlette 1.3.1,
Uvicorn 0.49.0, HTTPX 0.28.1, pytest 9.1.0, and PyYAML 6.0.3. Installation
from official PyPI was attempted and blocked by DNS resolution. The gateway and
test dependencies were copied from existing local installations into the project
virtual environment. The editable gateway extra installed offline. The previously
prepared PyYAML pure-Python wheel remains local to this workspace.

## Review and decisions

- The foundation review covered offset mapping, overlapping detections, policy
  precedence, error handling, residual checks, and YAML parsing. Phase 3 added
  explicit integer offset checks and validation that a policy returns an actual
  enforcement action for the same finding. Existing and new regression tests pass.
- Retained the safe YAML loader, size bound, and rejection of duplicate keys,
  unsafe tags, anchors, and aliases. The active policy and destination are selected
  by trusted configuration. Known detector ambiguity and false positives are
  documented in [LIMITATIONS.md](docs/LIMITATIONS.md).
- Contiguous conversation fragments are inspected using direct and newline joins.
  Restricted detections reconstructed across boundaries block the request.
  If aggregation extends an already detected same-type span, the gateway applies
  the local transformation and inspects the transformed joins again.
- The mock only records payloads when explicitly enabled for synthetic tests.
  SQLite stores metadata and prunes on startup and writes. It has ordinary OS file
  protections and no tamper evidence. A process crash can leave a pending row.
  See [GATEWAY.md](docs/GATEWAY.md) for setup and error behavior.

## Phase 4 benchmark

- Created PrivacyBench-US v1 with seed 20261221 and 10,000 extraction records
  split 2,000 development, 2,000 validation, and 6,000 held out. Created 480
  separate structured gateway cases split 120, 120, and 240. The dataset
  manifest records deterministic digests. Text and gateway fixtures are synthetic.
  A second run reproduced extraction counts, bootstrap intervals, gateway
  outcomes, and error records byte-for-byte in their deterministic artifacts.
- Held-out PDP Shield exact-span precision was 94.35%, recall 90.20%, and F1
  92.23%. Regex F1 was 71.56%. Presidio 2.2.360 could not be installed from
  official PyPI because DNS resolution was unavailable. No third-party baseline
  predictions were recorded.
- Actual gateway outcome was correct on 234/240. Six complete restricted
  identifiers leaked across 240 requests, including three expected BLOCK cases
  that reached the mock. Injected detector and policy failures each forwarded
  0/20. Known noisy shapes and hard-negative references remain open issues.
- Detector P95 was 0.025 ms at 100 characters. Local ASGI gateway P95 was
  1.299 ms at 100 and 14.077 ms at 10,000 characters. The mock measures no
  external provider or network latency.
- The independent baseline was 138 passed, 0 failed, 0 skipped. Final verification
  was 152 passed, 0 failed, 0 skipped with the existing Starlette TestClient
  warning. Compilation and dependency checks passed. Ruff was unavailable.
- Detection and gateway source remained unchanged during the benchmark phase.
  See the [evaluation report](docs/EVALUATION_REPORT.md),
  [dataset card](docs/DATASET_CARD.md), and
  [commands](benchmarks/README.md).

## v1.1 security hardening and evaluation

- Archived the original v1 code, report, methodology, configurations, datasets
  and results. The archived source hashes match the original benchmark. The
  examined v1 holdout is reserved for diagnostics and regression.
- Replayed all six v1 leaks and the separate email boundary error. Added bounded
  field-local reconstruction, suspicious-candidate policy actions, a narrower
  cross-message overlap exception, and independent fail-closed egress inspection.
- Froze v1.1 and v2 seed 20270119 before evaluating the fresh test split. On
  6,000 identical held-out extraction records, v1 F1 was 88.86%, v1.1 was
  99.52%, and regex was 69.22%. v1.1 clean recall was 100%, noisy recall 96.25%,
  and precision 100%. Fifty wide-spacing extraction misses remain.
- On 360 fresh gateway cases, v1.1 recorded 0/216 expected BLOCK forwards,
  0/48 internal-fault forwards, and 0/336 complete identifier leaks. The strict
  policy incorrectly blocked 3/144 expected-forward requests and unnecessarily
  edited 3/141 eligible forwards. v1 leaked 24/336 identifiers on the same cases.
- v1.1 short-prompt detector P95 was 0.031 ms and gateway P95 was 1.757 ms.
  These timings use local ASGI and a mock provider.
- Final verification recorded 171 passed, 0 failed, 0 skipped with one existing
  Starlette warning. Compilation and dependency checks passed. Presidio and Ruff
  were unavailable. Uvicorn application startup passed, but the sandbox denied
  binding a loopback listener. A connected-socket HTTP/1.1 smoke passed.
  [Measured report](docs/EVALUATION_REPORT_V1_1.md) and
  [security regression analysis](docs/GATEWAY_V1_ROOT_CAUSE.md).

## Remaining work

- Improve precision around suspicious business references at the enforcement
  layer and recover wide-spacing misses using development and validation data.
  Generate a third independent holdout before evaluating changes informed by
  the v2 test outcomes.
- Run Presidio, Ruff, and the loopback listener smoke test in a suitable
  environment. Dashboard and release work remain deferred.

## Research-preview release preparation

- Reproduced both frozen v2 outputs. The original v1 artifacts stayed
  unchanged. The consolidated report records counts, denominators, and
  P50/P95 timings. Partial disclosure was not measured.
- Replay of the 50 v1.1 extraction misses showed 35 independent egress blocks
  for SSNs and ITINs and 15 complete phone identifiers reaching the mock.
  The separate 360-case gateway result remains 0/216 unexpected BLOCK calls,
  0/48 forwarded internal faults, and 0/144 complete leaks among annotated
  forwarded identifiers. Use the preview only with synthetic inputs.
- Verified 171 tests passed with 0 failures and 0 skips, including a
  separately rerun 86-test security and gateway subset. Compilation and
  dependency checks passed. The deterministic benchmark outputs reproduced.
- Built the `1.1.0rc1` wheel and source distribution, rebuilt the same wheel
  from the source distribution, and installed in a fresh local Python 3.11
  environment with temporary repacked offline dependencies. The installed wheel
passed a Uvicorn HTTP/1.1 smoke over a connected socket pair outside the
checkout. Official PyPI and
  the GitHub model download both failed DNS resolution. Presidio and Ruff
  remain unverified.
- Added a non-root Dockerfile and Python 3.11/3.12 checks plus a manual benchmark
  workflow. Docker daemon access and local listener binding were denied by
  this environment. GitHub Actions has not run.

Before publication, validate official installs and the optional baseline on
a network-enabled machine, run Ruff and the Python 3.12 CI matrix, and build
and exercise the container over loopback. Keep the phone diagnostic visible
in any synthetic preview announcement. A release that handles real
identifiers needs remediation of that gap and validation on a new holdout.
Publication requires owner approval.
[Release documentation](docs/DEPLOYMENT.md) and
[security gate](docs/EVALUATION_REPORT.md).

## rc2 blocker verification

Release classification: **NOT READY**. The known phone disclosure is fixed
on the historical 50-case replay. A frozen independent security holdout
contained 480 texts and 384 gateway requests. Results include 95.95% F1,
0/192 expected BLOCK forwards, 0/64 forwarded internal faults, 0/160
complete and 0/160 attributable partial leaks among forwarded restricted
occurrences, 5/192 incorrect blocks, and 6/187 unnecessary edits.
Noisy extraction recall was 259/287 (90.24%).
[Results and limitations](docs/SECURITY_HOLDOUT_V3.md)

The full Python 3.11 suite passed 189 tests with zero failures and zero
skips. The six-class Presidio comparison is unavailable. Official runtime,
research, development, and Presidio installs stalled on DNS. Python 3.12 is
absent, Ruff is unavailable, Docker daemon access is denied, real host
listener binding is denied, and hosted CI has not run. The rc2 wheel
rebuilt byte-for-byte from the source archive and passed installed
ASGI health, readiness, and phone redaction checks with existing dependencies.
[Exact verification commands](docs/RELEASE_VERIFICATION.md)

## Local dashboard demonstration

Release classification remains **NOT READY**. Added a checkout-only FastAPI
dashboard factory with five views. The Privacy Playground uses the existing
bearer-authenticated analyze and sanitize routes, and the Audit Trail reads
metadata from the gateway's SQLite journal without writing to it. Policy rules
are read-only and the server remains responsible for selecting the active policy.
Evaluation Lab reads the shared v2 artifacts and the separate rc2 security
holdout. Regulatory Mapping links to official sources and describes partial
coverage and operator responsibilities.

The dashboard leaves the frozen rc2 detector, gateway, policies, historical
metrics, datasets, snapshots, and prior release packages byte-identical.
Verified 203 Python tests, including 14 dashboard cases, and two Node offset
tests. Compilation and dependency checks passed. The local sandbox denied
TCP loopback binding, and the browser host was unavailable. The dashboard was
verified through the real ASGI app and connected-socket HTTP rather than a
browser on a TCP listener. Ruff remains unavailable.
[Dashboard startup](README.md#local-demonstration-dashboard)

## rc3 release remediation

The candidate is ready for independent re-audit. **Publication remains
NOT READY.** Sanitizer and chat share applicable outbound inspection, and the
dashboard reports unknown provider invocation after an unfinalized audit.
The gateway serves the local OpenAPI schema with the interactive API
documentation routes disabled. Controlled tests exercised disagreement,
internal failures, and audit finalization.

The new frozen v4 comparison recorded rc3 noisy recall of 336/336 and exact-span
precision of 480/480. Mock disclosure was 0/300 each for complete, partial,
and unclassified occurrences. The raw expected-BLOCK count remains 2/252
for both sources. Instrumentation found no forwards on 10 executed policy
faults and traced both calls to negatives that never entered the injected
policy hook. There were 12/372 incorrect blocks and 12/362 unnecessary edits.
All historical datasets, results, and snapshots were preserved.

Verified 221 Python tests, 2 Node tests, compilation, dependency integrity,
byte-identical wheel rebuild, isolated Python 3.11 installed-runtime smoke
using cached dependencies, checkout dashboard HTTP/1.1 smoke, and two
deterministic correctness runs. Official packages, Python 3.12, Ruff,
Presidio, Docker, live browser checks, and hosted CI remain gated.
[Remediation and reproduction](RELEASE_REMEDIATION.md)

## rc4 release remediation

Ready for independent re-audit, with publication **NOT READY**. The corrected
versioned fault gate verified 48/48 requested hooks across chat and sanitizer,
with no provider calls or output released. The historical v4 2/252 result and
both rc3 reports remain unchanged. Legacy replays use checked archives and
refuse frozen or existing output paths.

The active disclosure scorer counts surviving repeated values once per
occurrence. The checkout playground describes the analyzer and enforcement
distinction without modifying the detector or policy. The release gate scans
publication files and, after authorization, staged Git blobs for unexpected
credentials and audit databases. Official installs, Python 3.12 runtime,
Ruff, Presidio, Docker, browser, and hosted CI remain gated.
[rc4 remediation and auditor handoff](RELEASE_REMEDIATION_RC4.md)

## rc4 post-audit release verification

The independent rc4 delta audit found no material implementation defect. It
reproduced all 48 executed detector and policy faults with zero provider calls
or released responses, and verified protection of 77 historical artifacts and
two prior reports. The historical v4 2/252 unexpected-forward count remains
unchanged; neither case exercised the intended policy hook.

Hosted CI passed the Python 3.11 and 3.12 matrices and Docker loopback smoke
on commit `1f98c20a7c646a01f20b99afdfdd2545be117dda`.
The checkout dashboard passed a live browser check of all four presets and
five views. The pinned Presidio comparison was also successfully measured on
the frozen v4 holdout. No historical benchmark results were overwritten.

[Verification results, measured baseline, and reproduction commands](docs/RELEASE_VERIFICATION.md).
Research-preview publication remains subject to review of the final staged
candidate, CI for that exact revision, and owner authorization; the preview
is not production-certified.
