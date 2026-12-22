# PDP Shield 1.1.0rc3 implementation remediation

**Ready for independent re-audit. Publication remains NOT READY.** This is the
implementation team's evidence for a research-preview candidate. The working tree
is uncommitted. The independent audit and publication approval remain separate.
The original rc2 independent report is the user-supplied audit attachment.

## Remediation checklist

- [x] Inspect the existing repository, run the original suite, and inventory frozen evidence.
- [x] Align sanitizer and chat checks, add contract tests, and remove external API documentation assets.
- [x] Preserve unknown audit outcomes and test both journal migration and finalization failure.
- [x] Repair labelled document-wrap detection on development inputs and score an independent freeze.
- [x] Reproduce correctness results and original diagnostics, and reconcile dashboard denominators.
- [x] Build and exercise an installed gateway, test the checkout app, and prepare CI.
- [x] Review candidate paths, historical archive contents, control claims, and fixture exceptions.
- [ ] Complete official installations, lint/format, live browser and Docker checks, and hosted CI.
- [ ] Obtain independent verdict and owner approval for a reviewed publication revision.

## Findings and resolution

| Original audit finding | Status | Implementation and verification |
| --- | --- | --- |
| High. Standalone sanitizer protected less than chat | Remediated in the tested contract | Both routes use the same bounded outbound residual and independent inspection. Sanitizer checks a serialized envelope with the same text returned to the client. Chat also checks message boundaries and passes the exact validated bytes to the provider. Tests inject detector disagreement, serialized detector errors, independent scanner faults, policy exceptions, and audit failures. |
| Medium. Document-break gateway coverage gap | Remediated for the tested matrix | Added wrap-before and wrap-after fixtures for all eight recognized classes in extraction and mock-boundary testing. Within labelled tax and card fields the new recognizer accepts bounded line breaks beside a dash between expected digit groups. It retains the existing format and checksum checks and original offsets. |
| Medium. No-op noise and split contamination | Remediated with stated limits | v4 separates 336 modified occurrences, 48 no-ops, 96 clean positives, and 72 unannotated negatives. Within v4, the exact and canonicalized record overlaps, family overlap, and nonstandard canonical identifier overlap are zero across development and holdout. Two standardized card values intentionally recur. |
| Medium. Reproduction identity and diagnostic | Remediated locally | The v4 runs record source and installed distribution identities independently. The v1.1 wide-spacing replay and rc2 v3 replay select and verify their archived sources. Two v4 runs reproduce correctness JSON and per-request JSONL byte-for-byte. Time series and environment metadata are separate. |
| Medium. Broken installed dashboard and incomplete CI | Packaging fixed, external checks outstanding | Gateway wheels and sdists explicitly exclude the dashboard package. Installed mock gateway verified outside the checkout. Checkout-only dashboard verified through ASGI and HTTP/1.1 connected sockets. The Python 3.11/3.12 matrix now includes package rebuild, Python and Node suites, benchmark determinism, and smoke checks. Hosted CI has not run. |
| Medium. Swagger UI external dependency | Remediated | Swagger UI and ReDoc return 404. The local OpenAPI JSON remains available. The dashboard has a same-origin CSP and allowlisted asset routes. Its HTML cannot be served through the asset endpoint. Official reference links open only on user action. |
| Medium. No publication commit and weak excludes | Prepared, owner review pending | Absolute developer paths removed from public docs. Ignore rules cover local credentials, environments, audit databases, and generated output. Thirteen byte-identical aliases are omitted from the proposed public manifest with the physical files and canonical v1 originals retained. No commit was created. |
| Low. Pending audit row looks like a known non-invocation | Remediated | A pending entry stores SQL NULL and exposes `provider_invoked: null`. Existing private journals migrate pending entries transactionally. Fault injection verified that one sanitized mock call ran even though a finalization failure returned 503 and left the stored status unknown. |
| Low. Regulatory wording was broader than the evidence | Updated | The mapping names the demonstrated input controls. CCPA/CPRA proportionality, GLBA program duties, provider oversight, and system-wide NIST evaluations require separate assessment. Historical phone disclosure is dated to the v1.1 diagnostic. [Control mapping](docs/COMPLIANCE_MAPPING.md) |

The original rc2 failures were concentrated in three labels. The normalized
pattern carried five separator characters after a digit group. The primary
pattern accepted four, and field reconstruction accepted the bounded span
but skipped a dash-plus-line-break without another split signal. The v4 tests
also assert that group recovery does not connect separate words or operational
labels. Broader word breaks, arbitrary encodings, unrecognized types, and
provider-output protection are outside the demonstrated scope.

## Evaluation

The freeze was generated before either v4 run and before viewing the v4
results. This is a locally recorded sequence. With no repository history,
the hash files cannot independently prove when the freeze occurred.
Development seed `859103` was separate from holdout seed `932767` and
bootstrap seed `480923`. The frozen dataset is 552 texts and 624 chat
requests. Three holdout template families are distinct from the two
development families. The observed maximum cross-split template trigram
Jaccard score was 0.0. The semantic checks mask formatting via canonical
records and compare canonical annotated values. They do not establish
semantic uniqueness for arbitrary natural-language paraphrases.

The two repeated standardized payment values are Stripe test cards. The
generator also uses the reserved fictional North American 555-01xx range,
`example.invalid` domains, and generated credential-shaped fixtures. Numeric
shapes for tax, routing, and account data can coincide with issued values.
Fixtures carry no real-person association. [Stripe test cards](https://docs.stripe.com/testing#cards)

The [pre-scoring source and evaluator manifest](benchmarks/snapshots/1.1.0rc3-pre-scoring.json)
and [dataset manifest](benchmarks/datasets/security-v4/manifest.json) preserve
the initial hashes. A later whitespace-only line-wrapping pass changed the
generator and scorer file digests. The evaluated engine hashes, generated
JSONL bytes, correctness JSON, and per-request JSONL stayed identical. The
[final scoring manifest](benchmarks/snapshots/1.1.0rc3.json) records the formatted
sources. Regeneration matches the two frozen dataset files byte-for-byte.
The original dataset manifest retains its initial generator file digest.
Both v4 provenance reports separately record installed metadata `1.1.0rc3`,
including the run that explicitly loaded rc2 source.

### Shared v4 holdout

| Metric | Frozen rc2 source | rc3 |
| --- | ---: | ---: |
| Exact-span precision | 408/408 (100%) | 480/480 (100%) |
| Exact-span recall | 408/480 (85.00%) | 480/480 (100%) |
| Exact-span F1 | 816/888 (91.89%) | 960/960 (100%) |
| Clean recall | 96/96 (100%) | 96/96 (100%) |
| Recall on modified noise | 264/336 (78.57%) | 336/336 (100%) |
| Recall on unchanged perturbations | 48/48 (100%) | 48/48 (100%) |
| Document wraps before a dash or within a value | 60/96 (62.50%) | 96/96 (100%) |
| Document wraps after a dash or within a value | 60/96 (62.50%) | 96/96 (100%) |
| Correct decision and HTTP status | 574/624 (91.99%) | 598/624 (95.83%) |
| Provider calls among expected BLOCK cases | 2/252 (0.79%) | 2/252 (0.79%) |
| Provider calls on detector-fault cases | 0/12 | 0/12 |
| Complete / partial / unclassified disclosures | 0/276 each | 0/300 each |
| Incorrect blocks among expected-forward cases | 36/372 (9.68%) | 12/372 (3.23%) |
| Unnecessary edits among eligible forwarded cases | 12/338 (3.55%) | 12/362 (3.31%) |
| Detector P50 / P95, 100 characters | 0.0306 / 0.0310 ms | 0.0297 / 0.0308 ms |
| Detector P50 / P95, 1,000 characters | 0.2248 / 0.2384 ms | 0.2266 / 0.2311 ms |
| ASGI mock gateway P50 / P95, 100 characters | 1.1832 / 1.4024 ms | 1.4265 / 2.0990 ms |
| ASGI mock gateway P50 / P95, 1,000 characters | 1.8606 / 2.1155 ms | 1.9939 / 2.2171 ms |

The two provider calls came from policy-fault-labelled negative inputs with
no finding to evaluate. The raw comparison retains both because the cases
were labelled BLOCK before scoring. Instrumented replay measured **0/10
forwards after the injected policy hook raised** and two forwards without
entering the hook. The new endpoint contract tests assert that the mock
stays untouched when a real policy call raises. The raw expected-BLOCK
target remains unmet. Independent reproduction should exercise verified fault
injections as well as the seeded benchmark.

Disclosure uses independently annotated occurrences in the exact forwarded
mock payloads. Attributed partial results use minimum fragment lengths and
structural alignment. Unclassified output is reported separately where the
scorer cannot attribute an occurrence. A zero count does not rule out
smaller fragments, other canonicalizations, or real production disclosures.
The 12 incorrect blocks were order-reference negatives and the 12 unnecessary
edits affected invoice-reference negatives. Both reflect the reference
policy's treatment of suspicious values. The raw evaluation scope includes
one policy and one local mock provider. It does not measure extensions to
other classes, outbound model replies, or downstream data handling.

SSN, ITIN, and payment-card recall each moved from 36/60 to 60/60. The other
five classes remained at 60/60 each. The bootstrap reports degenerate
intervals on the balanced template families, including [1.00, 1.00] for rc3
extraction metrics. These are not meaningful bounds on production
performance. Timing is an environment-specific measurement from macOS arm64,
Python 3.11.15, with 12 warmups and 90 observations per stage and size.
The 95% modified-noise recall, 95% precision, 98% clean recall, and 50 ms
short detector P95 targets were met on v4. The mock yielded zero complete
or attributable partial disclosures in 300 forwarded annotated occurrences.
[rc2 v4 correctness](benchmarks/results/security-v4/rc2/correctness.json) ·
[rc3 v4 correctness](benchmarks/results/security-v4/rc3/correctness.json) ·
[rc3 environment and timing](benchmarks/results/security-v4/rc3/performance.json)

The historical shared v2 comparison remains 88.86% F1 for v1 and 99.52% for
v1.1. The earlier rc2 v3 run scored 332/360 recall, 332/332 precision,
95.95% F1, and 259/287 noisy recall. Preserve the original noisy denominator
because it includes no-ops. The different v3 and v4 results are separate
observations. [Historical comparison](docs/EVALUATION_REPORT.md) ·
[rc2 security v3](docs/SECURITY_HOLDOUT_V3.md)

## Reproduction for the independent auditor

From the checkout, with the pinned development environment available:

```bash
out="$(mktemp -d)"
py=.venv/bin/python
"$py" -m pytest -q
node --test tests/dashboard/*.test.mjs
"$py" -m tools.http_smoke --dashboard
"$py" -m tools.verify_release_evaluation
"$py" -m tools.replay_security --track v3 \
  --dataset-dir benchmarks/datasets/security-v3 --output-dir "$out/rc2-v3"
"$py" -m tools.replay_security --track v4 \
  --dataset-dir benchmarks/datasets/security-v4 --output-dir "$out/rc2-v4"
for run in first repeat; do
  "$py" -m benchmarks.evaluation.security_v4 \
    --dataset-dir benchmarks/datasets/security-v4 --output-dir "$out/$run"
done
for artifact in correctness.json gateway.jsonl; do
  cmp "$out/first/$artifact" "$out/repeat/$artifact"
  cmp "$out/first/$artifact" "benchmarks/results/security-v4/rc3/$artifact"
done
"$py" -m tools.verify_v4_fault_coverage benchmarks/datasets/security-v4/gateway.jsonl

# Choose a new integer privately in the independent audit session.
"$py" -m benchmarks.generators.security_v4 --split holdout \
  --seed "${AUDITOR_SEED:?set a new auditor seed}" --output-dir "$out/auditor"
shasum -a 256 "$out/auditor/"{manifest.json,text.jsonl,gateway.jsonl}
"$py" -m benchmarks.evaluation.security_v4 \
  --dataset-dir "$out/auditor" --output-dir "$out/auditor-rc3"
"$py" -m tools.verify_v4_fault_coverage "$out/auditor/gateway.jsonl"
```

A different seed gives new values within the same holdout families and modes.
For stronger evidence, independently author new expectation-labelled template
families, confirm that each injected hook trips, and review for contamination
before evaluating. Run timing separately with `--timing`. If the optional
Presidio baseline is subsequently installed, compare the PDP and enforcement
portions of the artifacts separately from the added Presidio measurements.

## Verification and publication gates

| Check | Result |
| --- | --- |
| Python 3.11 working-tree tests | 221 passed, 0 failed, 0 skipped. Existing FastAPI TestClient deprecation warning. |
| Node dashboard suite | 2 passed, 0 failed, 0 skipped. JavaScript syntax check passed. |
| Compile, current dependencies and mock demo | Passed. The SSN and detector-failure demo cases returned 403 and 503 with zero provider calls. |
| Wheel and sdist | Passed under Python 3.11 with installed build tools and a fixed build timestamp. The rebuilt wheel was byte-identical. Both distributions exclude dashboard code. |
| Isolated installed Python 3.11 gateway | Passed outside the checkout with previously cached, locally repacked runtime wheels. `pip check`, exact distribution metadata, dashboard exclusion, readiness, sanitizer and provider smoke all passed. |
| Clean official runtime/development install | BLOCKED. PyPI DNS resolution failed. Official runtime and development attempts stopped at `annotated-doc==0.0.4` and `wheel==0.47.0`, respectively. A clean offline research install also lacked pinned certifi. The separate offline runtime smoke does not verify official packages. |
| Python 3.12 | BLOCKED. Interpreter is absent. |
| Ruff lint and targeted formatting | BLOCKED. Ruff is absent and official installation is blocked by DNS. |
| Dashboard factory, authenticated endpoints and assets | Passed in ASGI and real Uvicorn HTTP/1.1 over connected sockets. |
| Interactive rc3 browser validation | BLOCKED. Browser access host unavailable and TCP loopback bind denied. The previous user's rc2 check does not verify rc3. |
| Docker build and network smoke | BLOCKED. Docker daemon socket permission denied and TCP loopback binding denied. |
| Presidio | BLOCKED. Presidio and the pinned NLP model are absent. The official model download failed GitHub DNS resolution. |
| Hosted CI and reviewed first commit | NOT VERIFIED. Workflows prepared. The repository has no commits or remotes. |

[Exact commands for blocked checks](docs/RELEASE_VERIFICATION.md)

## Change inventory and publication preparation

- Gateway and dashboard changes live in `pdp_shield/gateway/{app,inspection,egress,audit}.py`, `pdp_shield/reconstruction.py`, and `pdp_shield/dashboard/{app,evidence,static}`.
- Evaluation changes are the v4 generator, scorer, datasets, result trees, both rc3 freeze manifests, and `tools/{frozen_source,replay_security,verify_release_evaluation,verify_v4_fault_coverage}.py`.
- Verification changes include the security contract, benchmark, gateway and dashboard tests, CI, package discovery in `pyproject.toml`, and `tools/http_smoke.py`.
- Documentation and hygiene changes include `.gitignore`, the changelog, readme, project status, security, limitation, benchmark, deployment, and compliance docs, this report, the publication manifest, and the scan tool.

The [proposed publication manifest](PUBLICATION_MANIFEST.txt) enumerates
170 working-tree files without staging them. Canonical v1, v2 and v3
evidence, diagnostics, and archives remain in place. All 64 pre-existing
evidence files match pre-remediation digests, including the omitted alias
copies. The local scan covered 170 files and 188 archived members, including
the historical source archives and the candidate wheel and sdist.
Its credential-shaped hits are synthetic GitHub-style and Stripe-style
fixtures in the generated JSONL. Reserved contact values, test card numbers,
and synthetic detector test markers are intentional exceptions. The scan is
pattern-based and cannot establish provenance for an arbitrary numeric value.
Review the exact first-commit manifest and run the scan again immediately
before publication. Preserve the MIT license and the official attribution in
the compliance and fixture documentation.

## Remaining risks

1. **High for real data.** The gateway recognizes a small set of structured
   input types under bounded transformations. No production or external
   provider validation exists. Use synthetic inputs with the mock.
2. **Medium.** Policy tuning trades ambiguity for incorrect blocking and
   unnecessary edits. v4 has one fault-fixture assignment defect and cannot
   establish system-wide failure rates. Keep the raw v4 result and request
   a broader independent holdout.
3. **Medium.** Official installs, Python 3.12, lint and formatting, Docker,
   live interactive browser behavior, Presidio, and hosted CI remain gated.
4. **Low for the local preview.** SQLite audit integrity depends on local
   filesystem security. Unfinished provider calls have an unknown outcome
   and lack an idempotency contract. Input protection does not implement
   broader organizational privacy or regulatory obligations.
