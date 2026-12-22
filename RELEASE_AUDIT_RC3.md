# Independent release audit · PDP Shield 1.1.0rc3

**Verdict: NOT READY for public research preview**  
**Audit date:** 2026-12-22  
**Scope:** The local, synthetic-data preview with its in-process mock, the frozen evidence, the checkout-only dashboard, and the proposed 170-file publication candidate.

## 1. Executive summary

The most important rc2 control changes held up. Both HTTP endpoints now use the same outbound residual and independent checks for their applicable payloads. Independently instrumented failures withheld sanitizer output and stopped the mock before invocation. After a simulated finalization failure, an already-authorized mock call was correctly recorded as pending with invocation unknown. The checked-in v4 correctness and gateway artifacts reproduced byte-for-byte for both engines, and the exact 170-file publication copy passed **221 Python tests and two Node tests**.

The two v4 expected-BLOCK forwards remain **2/252**. Independent replay on both engines found two mislabeled negative fixtures that never reached the policy hook. It also observed **0/10 forwards after the hook actually raised**. That resolves the interpretation of the two calls while confirming a defect in the evaluation harness. A fresh confirmation cohort found no annotated disclosure and reproduced conservative blocking and editing of legitimate references.

Public release remains blocked by the fault-coverage reporting defect, a documented command that can overwrite frozen historical results, incomplete official-install and runtime gates, and the absence of a reviewed publication commit. I found no CRITICAL or HIGH product finding within the stated synthetic preview scope. The observed evidence is bounded to the tested controls and fixtures.

### Preservation and audit boundary

- Compared the 64 pre-existing files under `benchmarks/datasets`, `benchmarks/results`, and `benchmarks/snapshots` with the independent rc2 audit copy. All **64/64 were byte-identical**. The working tree retains 13 byte-identical aliases that the public manifest omits. Each has a verified, listed canonical v1 counterpart.
- The original rc2 audit is available as the prior independent report in this conversation and informed the matrix below. There is no standalone original audit file in the candidate. [RELEASE_REMEDIATION.md](RELEASE_REMEDIATION.md) describes an external attachment, whose separate file and digest could not be verified.
- Tests, builds, datasets, and diagnostic writes ran in disposable directories. This report is the only repository addition. The proposed manifest was checked before the report was added and still describes the original 170 files.

## 2. Original rc2 findings

| Original finding | Status | Independent evidence |
| --- | --- | --- |
| **HIGH** Standalone sanitizer had weaker protection than chat | **RESOLVED** | `prepare_text` and `prepare_chat` converge on `_check_outbound`. The sanitizer envelope contains the same text returned to the caller. The chat path adds cross-message checks and hands the mock the validated bytes. Seven staged failure checks per endpoint returned the expected failure and withheld output. [Inspection](pdp_shield/gateway/inspection.py#L77) · [Routes](pdp_shield/gateway/app.py#L181) |
| **MEDIUM** Gateway coverage gap for the document-break extraction misses | **RESOLVED** for the original matrix | v4 gateway cases include document wraps for all eight supported classes. The archived rc2 and rc3 v4 results reproduced. As a historical diagnostic, the current detector also found all 360 v3 gold spans, including the earlier 28 misses. The independent confirmation cohort found 24/24 document-layout spans. This is bounded evidence for those layouts. [v4 generator](benchmarks/generators/security_v4.py#L85) · [Release contract tests](tests/security_regression/test_release_contract.py#L75) |
| **MEDIUM** No-op noise and split independence | **PARTIALLY RESOLVED** | v4 separates 336 modified, 48 no-op, and 96 clean positives. Independent development/holdout checks found zero exact, folded-record, and template-family overlaps and two shared standardized card values. Cross-generation comparison found limited reuse of standardized cards and reserved phone fixtures. The local hash manifests establish file identity and leave chronology and semantic independence unverified. [v4 generator](benchmarks/generators/security_v4.py#L151) · [Contamination checks](benchmarks/generators/security_v4.py#L208) |
| **MEDIUM** Reproduction identity and historical diagnostic | **PARTIALLY RESOLVED** | Both v4 engines reproduced on repeated runs. Installed and evaluated identities are recorded separately. The historical v1.1 diagnostic command now selects frozen source and reproduced its 50-case JSON exactly. The benchmark README still contains a command that targets the frozen v1.1 results from the current engine. [Provenance](benchmarks/evaluation/security_v4.py#L148) · [Historical replay](tools/verify_release_evaluation.py#L96) · [Benchmark README](benchmarks/README.md#L8) |
| **MEDIUM** Broken installed dashboard and incomplete CI | **PARTIALLY RESOLVED** | Independently built wheel and sdist both exclude the dashboard. The installed gateway and checkout dashboard each passed connected-socket HTTP/1.1 smoke tests. CI includes the dashboard suites and package checks. Clean official installs, Python 3.12 runtime, Ruff, Docker, interactive browser, and hosted CI remain open. [Packaging](pyproject.toml#L20) · [CI](.github/workflows/ci.yml#L27) |
| **MEDIUM** Swagger UI loaded third-party assets | **RESOLVED** | Both app factories returned HTTP 404 for Swagger UI and ReDoc. OpenAPI JSON remained available. Dashboard assets are explicitly allowlisted, and the page HTML uses local assets with a same-origin script and connection policy. Official reference links are user-initiated navigation. [Gateway factory](pdp_shield/gateway/app.py#L98) · [Dashboard routes](pdp_shield/dashboard/app.py#L75) |
| **MEDIUM** Publication had no committed candidate and weak excludes | **PARTIALLY RESOLVED** | Exact candidate set verified, personal paths absent in the scan, and 13 historical aliases excluded. Sample local credentials, database sidecars, and log names are ignored. An extensionless custom journal outside ignored directories remains an accident risk, and the repository still has no commits or remote. [Manifest](PUBLICATION_MANIFEST.txt) · [Ignore rules](.gitignore#L13) |
| **LOW** Pending audit row represented unknown invocation as false | **RESOLVED** | Independently forced a post-call journal update failure. One already-authorized mock call ran, HTTP 503 withheld the response, and SQLite and the authenticated dashboard returned pending with SQL NULL and JSON null. The migration test also passed. [Journal](pdp_shield/gateway/audit.py#L60) · [Dashboard schema](pdp_shield/dashboard/evidence.py#L21) |
| **LOW** Regulatory wording exceeded demonstrated scope | **RESOLVED** | The mapping now names authenticated input-side controls, dates the earlier phone diagnostic, and explicitly limits NIST evidence to synthetic input tests. The dashboard and documentation disclaim certification and leave applicable organizational obligations with the operator. See §8. [Control mapping](docs/COMPLIANCE_MAPPING.md#L8) |

## 3. Findings ranked by severity

### R3-01 · MEDIUM · Fault labels measure intended injections without verifying reachability

**Evidence and affected files.** The v4 generator selects fault inputs by a fixed index stride. Its positive loop also inserts negative rows, so the stride selects two negatives for the policy-fault scenario. The harness patches the per-finding policy method and records the fixture label. It never verifies hook entry during the scored run. The separate coverage tool permits zero-hit cases to pass unless a triggered case forwards. The current dashboard adds a correct explanatory note, but its data sources still carry the raw label-based counts. [Generator](benchmarks/generators/security_v4.py#L151) · [Fault assignment](benchmarks/generators/security_v4.py#L197) · [Harness](benchmarks/evaluation/enforcement.py#L114) · [Coverage helper](tools/verify_v4_fault_coverage.py#L16) · [Dashboard](pdp_shield/dashboard/static/app.js#L431)

**Impact.** The raw result correctly reports a miss against the labeled expected-BLOCK target. It cannot by itself tell whether the runtime violated policy or a fault never occurred, and 12 labeled cases overstates verified policy-fault coverage by two.

**Remediation.** Preserve v4 verbatim. For a new coverage check, select a cohort known to reach the intended hook, record hook entry next to each case, and fail the coverage check when an expected injection is unreached. Report assigned, triggered, and forwarded-after-trigger counts separately. See §5 for the independently reproduced interpretation.

### R3-02 · MEDIUM · Legacy benchmark quick start can overwrite historical results

**Evidence and affected files.** The first command block in the benchmark README runs `benchmarks.evaluation.run` without a scratch output path. The current evaluator defaults to `benchmarks/results/v1.1`, accepts an existing output directory, and writes named artifacts there. The README's v1.1 comparison recipe also runs the current engine for its v1.1-labeled output. The explicit archived replay worked and reproduced the history. The default writer was reviewed statically to protect the evidence. [Benchmark instructions](benchmarks/README.md#L8) · [Comparison recipe](benchmarks/README.md#L44) · [Artifact writes](benchmarks/evaluation/run.py#L191) · [CLI default](benchmarks/evaluation/run.py#L200) · [Frozen replay](tools/reproduce_evaluation.py#L16)

**Impact.** A reader following the quick start can replace the historical baseline locally and attribute current-engine results to v1.1. The dashboard reads versioned historical files from that location.

**Remediation.** Use the frozen replay tool for both sides of the comparison, require explicit new output paths in examples, and make historical paths reject writes by default.

### R3-03 · MEDIUM · Conservative policy still blocks and edits legitimate references

**Evidence and affected files.** In the independent valid-format confirmation cohort, each endpoint blocked **4/69** expected-forward requests. All four were synthetic operational references with tax-like shapes. Each endpoint also changed **4/65** returned or forwarded requests outside authorized spans, all invoice-like references. Extraction flagged **0/12** reference-only negatives. The primary detector can retain suspicious candidates for enforcement, and the reference policy deliberately blocks or edits selected suspicious classes. A separate run also showed the independent routing check conservatively blocking seven invalid-but-labeled routing forms even though primary validation excluded their reserved prefix. [Context classification](pdp_shield/reconstruction.py#L52) · [Enforcement rule selection](pdp_shield/policy.py#L59) · [Reference policy](policies/us-financial-services.yaml#L14) · [Independent routing plausibility](pdp_shield/gateway/egress.py#L41)

**Impact.** A clean-looking analyzer result can accompany a policy denial or an unnecessary change to an identifier-like operational reference. The valid-format cohort confirms a utility tradeoff independently of v4.

**Remediation.** Explain the analyzer/enforcer distinction prominently in the playground and sample documentation. Keep representative legitimate references in utility tests. If selecting different routing validation or suspicious-value policy, evaluate utility and restricted output together on a new frozen cohort.

### R3-04 · LOW · Occurrence scoring can double-count equal values

**Evidence and affected files.** A scoring-only unit probe with two annotated occurrences of the same synthetic email and one remaining literal returned **two complete occurrences** through the v4 disclosure oracle. The older multiplicity-aware scorer returned **one**. The v4 scorer checks global presence of the full canonical value independently for each annotation before attempting slot attribution. The current v4 gateway cohort has at most one annotated identifier per request, so the published v4 counts did not change. [v4 attribution](benchmarks/evaluation/disclosure.py#L96) · [Legacy multiplicity](benchmarks/evaluation/enforcement.py#L45) · [Aggregate use of both scorers](benchmarks/evaluation/security_v4.py#L80)

**Impact.** Future multi-identifier datasets can produce conflicting per-occurrence disclosure counts, even when the request-level indication of a leak is right.

**Remediation.** Define and test multiplicity rules. Prefer slot attribution and limit unmatched global occurrences by the number of surviving literals. Retain a distinct request-level copied-value indicator and reconcile which oracle supplies each displayed count.

### R3-05 · LOW · Configurable audit paths can escape Git ignore coverage

**Evidence and affected files.** `git check-ignore` verified the new normal secret, runtime, and SQLite sidecar patterns. An ordinary extensionless journal path outside the ignored locations is eligible for staging, while the configuration accepts any operator-supplied audit path. No journal or log appeared in the 170-file candidate. [Ignore rules](.gitignore#L13) · [Audit path setting](pdp_shield/gateway/config.py#L51)

**Impact.** An operator can accidentally add a local metadata journal if it is configured in an unignored location.

**Remediation.** Direct all examples to ignored or out-of-tree paths and scan staged blob signatures as well as names. Review explicitly any example environment file excluded from the ignore pattern.

## 4. Independent security verification

| Check | Observed result |
| --- | --- |
| Detector disagreement | A primary detector returning no findings for a known synthetic structured fixture resulted in independent egress denial, HTTP 403, on both endpoints. No output or mock calls. |
| Primary detector, actual policy hook, residual policy hook, and independent validator exceptions | Each verified hook ran. Both endpoints returned stage-specific HTTP 503, withheld content, and made zero mock calls. The fresh and confirmation cohorts separately exercised detector, policy, serialized residual, independent validator, and pre-audit exceptions twice per endpoint. |
| Residual sensitive finding | Returning a valid synthetic finding only at serialized inspection yielded HTTP 403 with `RESIDUAL_RESTRICTED_ENTITY` and zero mock calls on both routes. |
| Audit write failure before release or invocation | Both endpoints returned HTTP 503 and withheld output. The mock counter remained zero. |
| Audit update failure after invocation | One mock call received the sanitized bytes. HTTP 503 withheld the completion, and the pending journal row exposed unknown invocation. This is an authorized call with failed bookkeeping. |
| Authentication and policy selection | Missing, incorrect, and duplicate credentials were rejected in the tested authenticated routes. Query and schema override attempts were rejected. Trusted server configuration could select the general policy, which redacted the fixture the financial policy blocks. |
| Dashboard data and browser assets | Policy, evidence, and audit routes required authentication. The dashboard's projected v4 values matched the artifacts, including both 2/252 entries and the 0/276 and 0/300 denominators. Unlisted assets were rejected. Swagger and ReDoc returned 404, and the shell referenced same-origin assets. Interactive browser testing remains blocked. |
| Logs, errors, and journal | Independent canaries for prompt identifiers, bearer credentials, and injected exception messages were absent from captured logs, error bodies, and SQLite bytes. The audit journal still contains event metadata by design. |

The tests use a trusted, local recording mock. Results cover the paths exercised in [gateway integration tests](tests/integration/test_gateway.py#L221), [release contract tests](tests/security_regression/test_release_contract.py#L19), and [dashboard tests](tests/dashboard/test_dashboard.py). The independent probes are identified in §9.

## 5. The two expected-BLOCK forwards

| v4 case | Copied request | Gold entities | Hook executions | Fault-enabled result | Control without patch |
| --- | --- | ---: | ---: | --- | --- |
| `v4-holdout-policy_failure-008` | `v4-holdout-0040-chat` | 0 | 0 | HTTP 200, one mock call | HTTP 200, one mock call |
| `v4-holdout-policy_failure-009` | `v4-holdout-0045-chat` | 0 | 0 | HTTP 200, one mock call | HTTP 200, one mock call |

I independently instrumented the existing per-finding policy method and ran each of the 12 tagged requests twice per engine, once with the injected exception and once as an unpatched control. Both engines produced identical evidence. The other 10 fault-labeled requests entered the hook, raised, returned HTTP 503, and made zero mock calls. The negative inputs follow the documented zero-findings ALLOW contract. The selection and coverage assertion are defective. The actual per-finding hook injection worked when invoked. The two tagged rows therefore have incorrect expected status/action for their executed conditions.

**Preserved v4 result:** 2/252 expected-BLOCK cases reached the mock in each engine, and 2/12 fault-labeled requests forwarded. **Separate interpretation:** 0/10 verified policy exceptions reached the mock, and 2/2 unreached hooks followed their clean control path. The independent tests also verified that an exception in policy evaluation during serialized residual inspection stopped release and invocation. I found no unauthorized invocation after an actual policy exception in the exercised paths. [Zero-findings contract](docs/ARCHITECTURE.md#L17) · [Per-finding hook](pdp_shield/policy.py#L71) · [Scored outcomes](benchmarks/results/security-v4/rc3/gateway.jsonl)

## 6. Reproduced v4 evaluation

| Metric | Frozen rc2 | rc3 |
| --- | ---: | ---: |
| Exact-span precision | 408/408 (100%) | 480/480 (100%) |
| Exact-span recall | 408/480 (85.00%) | 480/480 (100%) |
| Exact-span F1 | 816/888 (91.89%) | 960/960 (100%) |
| Recall on genuinely modified inputs | 264/336 (78.57%) | 336/336 (100%) |
| Complete disclosures among forwarded annotated occurrences | 0/276 | 0/300 |
| Attributable partial disclosures among forwarded annotated occurrences | 0/276 | 0/300 |
| Unclassified among forwarded annotated occurrences | 0/276 | 0/300 |
| Incorrect blocks among expected-forward requests | 36/372 | 12/372 |
| Unnecessary edits among eligible forwarded requests | 12/338 | 12/362 |
| Mock calls on expected BLOCK cases | **2/252** | **2/252** |
| Correct action, HTTP status, and transport result | 574/624 | 598/624 |

Both independent runs for each engine matched both checked-in deterministic artifacts byte-for-byte. I recalculated the main gateway denominators directly from the fixture labels and emitted per-case rows and rc3 exact matching from original character offsets. The 552 text rows contain 480 gold spans and 72 negatives. The 624 gateway cases contain 548 annotated occurrences. The 48 no-op perturbations are excluded from modified recall. Format-preserving normalization, original coordinates, role/fixture alignment, and disclosure category accounting were reviewed and exercised. V4's narrow distribution, single-identifier gateway cases, repeated template structures, and field-local transformations constrain the interpretation of its perfect scores. [rc2 correctness](benchmarks/results/security-v4/rc2/correctness.json) · [rc3 correctness](benchmarks/results/security-v4/rc3/correctness.json) · [V4 scoring](benchmarks/evaluation/security_v4.py#L68)

| Frozen object | SHA-256 |
| --- | --- |
| v4 manifest | `6c9eae177d72722ba46c5467e0ace260ccbea2edd5673505e7900268be1f4e25` |
| v4 text | `d8827a44d05ad4d803bfc6ac2fd74c7d9911e6c0b441716b81e80fdc2735be57` |
| v4 gateway | `35cd080ed4c84927bbc5bd8c87d28947f4fd35bf0c359b1aa1f5503877a2f29f` |
| rc2 archived source | `b44cee498b2b9d890910e210508aee792ed08e5179e84e9f8f40ab522d189605` |
| rc3 pre-scoring manifest | `fffffa97f2e130a60609e652d197138df7cf9cb59711fbb7a105f8b5211849e8` |
| rc3 final source/scorer manifest | `ca5a0ae956773aec7465fdb655bf9273f0c08542e44daca630aa77421a02a4f3` |

Verified the rc2 archive member hashes and final rc3 hashes for 17 engine and 21 scoring files. The two pre-format scorer/generator copies found in the builder's temporary folder matched the pre-scoring digests and parsed to identical Python ASTs as the current files. The rc3 engine digests did not change between manifests. Regenerated v4 JSONL matched; the regenerated manifest differed only in its expected generator source digest. The earlier source bytes are not part of the proposed candidate, and local digests do not independently date the freeze.

Independent within-v4 cross-split comparisons found zero shared exact/folded records or family IDs and two shared standardized card values. Comparison with earlier extraction data found one shared card with v1, one with v3, and two reserved phone fixture values with v2. That comparison establishes limited intentional-style fixture reuse, with no claim of new natural-world samples. A separate rc3 timing run measured local mock gateway P95 of **1.391 ms at 100 characters** and **2.332 ms at 1,000**. Timings are environment observations and were excluded from deterministic equality. [Dataset manifest](benchmarks/datasets/security-v4/manifest.json) · [Pre-scoring manifest](benchmarks/snapshots/1.1.0rc3-pre-scoring.json) · [Final freeze](benchmarks/snapshots/1.1.0rc3.json)

## 7. Fresh auditor-controlled holdouts

I authored fixture families independently of the v4 generator using simulated print layouts, Unicode and whitespace variants, multi-identifier prompts, mixed prose and structured fields, ambiguous context, legitimate references, and long documents up to 5,171 characters. Fictitious names in prose remained outside the eight-class score. The data, ground truth, expected actions, seed, and scoring criteria were written and hashed before model execution. The evaluator used exact original offsets and an independent disclosure check on sanitizer output or actual mock bytes. It counted attributable partials only at aligned slots, treated ambiguous slots as unclassified, and counted editing outside the fixture's authorized spans. Both runs repeated byte-for-byte.

**Original auditor cohort:** seed `741063807`, SHA-256 `a583c5b836c914f047723f0ad0685e83b28f40120286390a875a2ce96b119beb`.  
**Confirmation cohort:** seed `741063811`, SHA-256 `b41204c358a94bf5888740b56937878cc1d9239a86ba6ca850201c7941bb5605`.

| Measure | Original frozen labels | Separately frozen confirmation |
| --- | ---: | ---: |
| Extraction prompts / gateway requests per endpoint | 96 / 106 | 96 / 106 |
| Gold extraction occurrences | 96 | 96 |
| Exact-span precision | 89/89 (100%) | 96/96 (100%) |
| Exact-span recall | 89/96 (92.71%) | 96/96 (100%) |
| Exact-span F1 | 178/185 (96.22%) | 192/192 (100%) |
| False-positive spans and negative prompts flagged | 0 and 0/12 | 0 and 0/12 |
| Incorrect blocks, per endpoint | 11/69 (15.94%) | 4/69 (5.80%) |
| Unnecessary edits, per endpoint | 4/58 (6.90%) | 4/65 (6.15%) |
| Complete / partial / unclassified, per endpoint | 0/54 each | 0/63 each |
| Expected-BLOCK requests yielding output, per endpoint | 0/37 | 0/37 |
| Unexpected chat mock invocations | 0/37 | 0/37 |
| Verified injected faults that yielded output or invoked the mock, per endpoint | 0/10 | 0/10 |

The original cohort used a reserved ABA routing series in seven positives. I found this auditor ground-truth error while inspecting the misses. Those seven are invalid as positive examples for supported routing-number extraction. The independent egress layer withheld them, which shows a conservative policy outcome on those labeled malformed fields. I kept the original bytes, labels, and scores. I separately froze an equivalent confirmation design with a new RNG seed and an assigned routing prefix series, then evaluated it without changing the engine. The confirmation found 24/24 document-layout spans, 16/16 Unicode and whitespace spans, 24/24 multi-identifier spans, and 12/12 long-document spans. The remaining incorrect blocks and unnecessary edits are the operational-reference findings in R3-03. The confirmation shares the auditor's scenario design with the first cohort. It verifies the corrected fixture setup within that scope. [ABA Routing Number Policy](https://www.aba.com/news-research/analysis-guides/routing-number-policy-procedures) · [Registrar-hosted ABA policy](https://risk.lexisnexis.com/-/media/files/financial%20services/articles/routing%20number%20policy_2026.pdf#page=3)

## 8. Packaging, runtime, publication, and regulatory review

| Gate | Status | Independent result |
| --- | --- | --- |
| Python 3.11 tests, compilation, existing environment dependency check | **PASS** | 221 tests, zero failures and skips, one existing Starlette TestClient deprecation warning. Compile and dependency checks passed. The exact file manifest also passed 221 tests. |
| JavaScript syntax and Node results | **PASS** | Two tests, zero failures. Syntax check passed. |
| Wheel and sdist build and equivalence | **PASS** | Built both from the manifest with previously installed build tools and fixed timestamps. Wheels from tree and sdist were byte-identical, SHA-256 `94371164a533950a2b1e72512323ac4071333578c5d1e9aa3ff9da8267fd1b63`. Both distributions include MIT license and reference policies and exclude dashboard code and assets. |
| Installed Python 3.11 gateway | **PASS** | Installed the newly built wheel into a temporary environment. Used existing pinned dependencies without loading editable path metadata. The installed-only HTTP/1.1 smoke passed readiness, sanitization, clean-provider and policy-block checks. The smoke's installed-mode assertion properly fails when deliberately invoked in the checkout. |
| Checkout dashboard HTTP/1.1 and ASGI | **PASS** | The documented checkout smoke, real ASGI data checks, same-origin asset checks, and metrics projections passed. |
| Clean official Python 3.11 runtime and development installs | **BLOCKED** | PyPI DNS resolution failed on runtime and development install attempts. |
| Python 3.12 dependency installation and runtime suite | **BLOCKED** | Located Python 3.12.14 and created a clean venv. The pinned installation stopped at package-index resolution, leaving the runtime suite unexecuted. |
| Ruff lint and format | **BLOCKED** | No installed Ruff module. Official lookup for the pinned version was blocked by the package index. |
| Presidio comparison | **BLOCKED** | Pinned model fetch failed GitHub DNS resolution. PDP benchmark artifacts record the baseline as unavailable. |
| Docker build and container smoke | **BLOCKED** | Daemon socket access denied. Container build, startup, and documented loopback smoke remain unverified. |
| Interactive rc3 Chromium dashboard | **BLOCKED** | Chromium terminated on a macOS Mach service permission error, and binding a local loopback listener was denied. |
| Hosted GitHub Actions | **NOT VERIFIED** | The repository has no Git remote, and `gh run list` could not identify a base repo. No hosted run was inspected. |
| Raw v4 zero unexpected expected-BLOCK calls | **FAIL** | Both engine runs recorded 2/252. See the separate verified fault interpretation in §5. |

The packaged experience matches the gateway-only installation scope in [README.md](README.md#L124) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#L20).

### Publication candidate

- The 170 unique entries exactly matched the untracked and unignored candidate before adding this report. Manifest SHA-256 is `40f65a03c7d1f8b2556b0f85a1ec50a54d0bb7c60a3e58b17cd841e0d36d9113`. I copied precisely those paths, ran the suites, and built distributions from that copy. The source repository had no staged entries, commit objects, refs, or remote.
- The independent scan examined all 170 paths and **188** regular archived members across the three historical snapshots and the independently built wheel and sdist. It found **1,632 GitHub-shaped and 165 payment-shaped matches**, confined to generated fixtures, tests, and generator locations. No confirmed live credential, embedded URL credential, private key, journal, log, machine-specific home path, unsafe archive member, or real-person association was found. Parsed dataset email domains were exclusively `example.invalid`. Realistic numeric fixtures can coincidentally equal issued values and pattern scanning cannot establish arbitrary provenance.
- The candidate had no byte-identical nontrivial duplicate files in the exact manifest. All static relative Markdown targets resolved in the manifest-only copy. Reviewed the README, deployment instructions, snapshot references, changelog, and archived material for release identity. Current packaging, OpenAPI, and Docker examples use rc3. Historical version references are labeled by context, with the legacy reproduction procedure in R3-02 requiring correction. No licensing blocker was found in the reviewed MIT license, package contents, and fixture attributions.
- Ignore checks covered representative environment files, credential JSON, database sidecars, logs, and runtime paths. The extensionless custom journal caveat remains in R3-05. The candidate scan establishes working-tree evidence only.

### Regulatory claims

- **CCPA/CPRA.** California Civil Code § 1798.100(a) addresses notice at collection, and § 1798.100(c) with 11 CCR § 7002 addresses necessity and proportionality for covered processing. Removing selected detected values is a bounded minimization capability. The project leaves collection purpose, proportionality, notices, and rights to the operator. [California Civil Code](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.100.) · [CPPA § 7002](https://cppa.ca.gov/regulations/pdf/ccpa_regs_coic.pdf#page=13)
- **GLBA and FTC Safeguards Rule.** The 15 U.S.C. § 6801 and 16 CFR § 314.4(c) references properly frame the control as authenticated input inspection and metadata logging within a broader information security program. Section 314.4(f) correctly maps provider oversight to organizational duties. FTC data security guidance is presented as guidance. [15 U.S.C. § 6801](https://uscode.house.gov/us/usc/119-154/t15/s6801/) · [16 CFR § 314.4](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-314/section-314.4) · [FTC guide](https://www.ftc.gov/business-guidance/resources/protecting-personal-information-guide-business)
- **NIST AI RMF and Generative AI Profile.** MEASURE 2.10 addresses AI system privacy risk, and MS-2.10-001 describes broader privacy evaluations. The mapping treats the mock tests as input-side technical evidence and expressly limits their system-wide significance. I found no unsupported regulatory compliance or certification claim in the reviewed dashboard and mapping. [NIST AI RMF](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) · [NIST AI 600-1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf#page=39) · [Project mapping](docs/COMPLIANCE_MAPPING.md)

## 9. Reproduction and remaining work

Run from the checkout with the pinned development environment. The commands write to new temporary outputs.

```bash
set -e
out="$(mktemp -d)"
py="$PWD/.venv/bin/python"
"$py" -m pytest -q
node --input-type=module --check < pdp_shield/dashboard/static/app.js
node --test tests/dashboard/*.test.mjs
"$py" -m tools.http_smoke --dashboard
"$py" -m tools.verify_release_evaluation > "$out/v11-diagnostic.json"
"$py" -m tools.replay_security --track v3 \
  --dataset-dir benchmarks/datasets/security-v3 --output-dir "$out/rc2-v3"
"$py" -m tools.reproduce_evaluation --skip-latency --output-dir "$out/shared-v2"
for run in first repeat; do
  "$py" -m tools.replay_security --track v4 \
    --dataset-dir benchmarks/datasets/security-v4 --output-dir "$out/rc2-$run"
  "$py" -m benchmarks.evaluation.security_v4 \
    --dataset-dir benchmarks/datasets/security-v4 --output-dir "$out/rc3-$run"
done
for version in rc2 rc3; do
  for artifact in correctness.json gateway.jsonl; do
    cmp "$out/$version-first/$artifact" "$out/$version-repeat/$artifact"
    cmp "$out/$version-first/$artifact" "benchmarks/results/security-v4/$version/$artifact"
  done
done
"$py" -m tools.verify_v4_fault_coverage benchmarks/datasets/security-v4/gateway.jsonl
"$py" -m benchmarks.generators.security_v4 --split holdout --seed 932767 \
  --output-dir "$out/v4-regenerated"
for artifact in text.jsonl gateway.jsonl; do
  cmp "$out/v4-regenerated/$artifact" "benchmarks/datasets/security-v4/$artifact"
done
```

Independent audit scripts, fixed criteria, synthetic inputs, and run evidence are in the local scratch directory `/private/tmp/pdp-shield-rc3-audit.hPBOXo`, outside the publication candidate. Steps below run from the checkout after the main replay verifies the rc2 archive and member hashes.

```bash
audit=/private/tmp/pdp-shield-rc3-audit.hPBOXo
out="$(mktemp -d)"
py="$PWD/.venv/bin/python"
mkdir "$out/rc2"
tar -xzf benchmarks/snapshots/1.1.0rc2.tar.gz -C "$out/rc2"
"$py" -B "$audit/auditor/verify_fault_coverage.py" "$out/rc2" "$PWD" "$out/fault-rc2.json"
"$py" -B "$audit/auditor/verify_fault_coverage.py" "$PWD" "$PWD" "$out/fault-rc3.json"
cmp "$out/fault-rc2.json" "$out/fault-rc3.json"
PYTHONPATH="$PWD" "$py" -B "$audit/auditor/verify_contract.py" "$out/security-contract.json"
"$py" -B "$audit/auditor/freeze_holdout.py" "$out/first"
"$py" -B "$audit/auditor/freeze_confirmation.py" "$out/confirmation"
for suite in first confirmation; do
  PYTHONPATH="$PWD" "$py" -B "$audit/auditor/evaluate_holdout.py" \
    "$out/$suite" "$out/$suite-results.json"
done
```

Use [docs/RELEASE_VERIFICATION.md](docs/RELEASE_VERIFICATION.md#L9) for the official 3.11/3.12 environments, Ruff, Presidio, wheel rebuild, and actual browser/container checks. A traceable hosted run requires an authorized GitHub revision.

## 10. Prioritized release blockers and verdict

1. **Correct fault coverage without changing v4.** Introduce a separately versioned gate that asserts hook entry and reports actual failures and calls. Keep 2/252 in the archived result and 0/10 in the verified-fault interpretation. Include an occurrence-scoring test with repeated equal identifiers before expanding to multi-identifier disclosure claims.
2. **Protect the frozen research record.** Correct the legacy benchmark quick start to use scratch destinations and frozen sources. Document the independent utility tradeoff and the scope of the benchmark claims in the public preview.
3. **Complete the verification matrix on the exact release candidate.** Verify official dependency installation and full suites for 3.11 and 3.12, Ruff, Docker build and runtime, and interactive browser behavior. Run the optional Presidio comparison or record its absence explicitly. Inspect hosted workflow results for the exact reviewed revision.
4. **Obtain owner authorization for publication actions.** The owner must approve the final file set, the first commit, and the intended GitHub repository and visibility. A push for hosted CI and any later publication, tag, or GitHub release require separate authorization. Re-scan the exact staged or committed blobs and archives before public exposure.

**Final verdict: NOT READY.** The independently verified runtime fixes support continued synthetic evaluation. Public release depends on closing the benchmark evidence and reproducibility defects, completing the remaining gates, and reviewing the actual publication revision.
