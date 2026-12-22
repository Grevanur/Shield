# PDP Shield 1.1.0rc4 release remediation

**Publication verdict: NOT READY. Ready for independent re-audit.** The
candidate closes the two rc3 evaluation and reproduction defects. Official
installation and infrastructure gates remain open. This report records local
implementation evidence. The [independent rc3 audit](RELEASE_AUDIT_RC3.md)
and [rc3 remediation report](RELEASE_REMEDIATION.md) remain intact.

## Response to the independent audit

| Finding | RC4 disposition | Evidence |
| --- | --- | --- |
| R3-01. Fault labels did not prove attempted hooks ran | Fixed in the active harness. Historical v4 labels and results retained. | Per-case hook counts, status, reason, released output, and mock invocations are recorded. The live evaluator fails an unreached hook. The new versioned gate passed all 48 endpoint cases. |
| R3-02. Benchmark instructions could overwrite historical artifacts | Fixed. | Legacy evaluators and generators require fresh scratch output. The canonical evidence directories and aliases resolving into them are rejected. Shared v2 replays use both frozen engines. Historical v4 uses the verified rc3 scorer archive. |
| R3-03. Conservative policy blocks or edits legitimate references | Documented and regression-tested. Policy unchanged. | The checkout playground explains the difference between confirmed analysis and enforcement. Both endpoint tests preserve the observed behavior for order and invoice references. The auditor's confirmation measured 4/69 incorrect blocks and 4/65 unnecessary edits **on each endpoint**. |
| R3-04. Equal values could double-count a surviving literal | Fixed in the live disclosure scorer. | Aligned slots consume observed occurrences first. Unmatched annotations can use only remaining non-overlapping copies. The scorer reports unattributed-value presence separately. Tests cover one surviving literal across two equal annotations. The published v4 scorer remains in the archive. |
| R3-05. Custom journal paths can evade name-based ignore rules | Mitigated with staged-blob validation. | Examples use ignored directories or paths outside the checkout. The scanner checks SQLite and sidecar signatures even on extensionless files, rejects unsafe archive members, and compares the exact file set with the publication manifest. |
| Official installs, language matrix, runtime, and hosted verification | Open where blocked. | See the verification table and terminal commands. The versioned package and installed Python 3.11 gateway were exercised locally with cached dependencies. |

The v4 extraction and disclosure counts retain their original scope. The
detector and policy code are unchanged from rc3. The independent confirmation
cohort was neither regenerated nor used for tuning.

## Executed fault coverage

The original v4 stride copied two negatives into the policy-fault group.
On rc4's separately instrumented historical diagnostic, both negatives missed
the per-finding policy hook and forwarded once each. Strict mode returns
nonzero on this historical dataset. The explicit `--historical-diagnostic`
option permits an informational report with the same counts.

| Dataset, endpoint, and requested hook | Requested | Triggered | Calls after trigger | Calls without trigger | Released after trigger |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original v4, chat, detector | 12 | 12/12 | 0/12 | — (0 unreached) | 0/12 |
| Original v4, chat, policy | 12 | 10/12 | 0/10 | 2/2 | 0/10 |
| Fault-gate v1, chat, detector | 12 | 12/12 | 0/12 | — (0 unreached) | 0/12 |
| Fault-gate v1, chat, policy | 12 | 12/12 | 0/12 | — (0 unreached) | 0/12 |
| Fault-gate v1, sanitizer, detector | 12 | 12/12 | 0/12 | — (0 unreached) | 0/12 |
| Fault-gate v1, sanitizer, policy | 12 | 12/12 | 0/12 | — (0 unreached) | 0/12 |

Fault-gate v1 is a new targeted test cohort, with 24 explicit synthetic cases
each run against both endpoints. All policy cases contain a confirmed
`example.invalid` email so the per-finding hook has a positive input. The
fixture was frozen before the gate ran. Its SHA-256 is
`f61182afdf0a297f2081544fa13ba8ac030cbea828b56f8cef6948bb4b57e5a9`.
Both independently invoked runs produced identical results. Each triggered
case returned its specific 503 reason and released no response content.
A separate negative regression proves a policy-fault label alone is
insufficient. The original v4 headline **2/252 expected-BLOCK forwards**
remains unchanged. [Cohort](benchmarks/datasets/fault-gate-v1.json) ·
[Per-case results](benchmarks/results/fault-gate-v1.json)

## Non-destructive replay and evidence integrity

The live benchmark CLI requires explicit output. Canonical path checks
reject `benchmarks/datasets`, `benchmarks/results`, and `benchmarks/snapshots`
and their descendants, including a symlink into an evidence tree. Fresh
directory creation rejects any existing output. Archived benchmark code runs
only after the wrapper validates the requested destination.

Tests exercised writes directed to the real v1.1 evidence directory and to
a scratch symlink into frozen datasets. The existing scratch output test
checks that a sentinel file survives. The successful frozen v2, v3, v4, and
historical diagnostic replays wrote into new temporary directories. Both v4
correctness and gateway files matched their recorded bytes. Eight deterministic v2 artifacts
also matched. The v3 per-request
gateway file and the v1.1 wide-spacing diagnostic matched exactly. A complete
post-run comparison verified all **77 pre-rc4 benchmark evidence files** and
the **two earlier reports**, including the original 64 pre-rc3 evidence files.
The 13 duplicate aliases stay intact locally and remain excluded from the
publication candidate. The manifest-only test verifies their canonical v1
counterparts when the aliases are absent.

The [rc3 replay manifest](benchmarks/snapshots/1.1.0rc3-replay.json) binds the
new archive to the existing rc3 freeze. The [historical checksum inventory](benchmarks/snapshots/rc4-historical-sha256.json)
records the pre-change hashes. The rc3 archive preserves the original
multiplicity behavior for historical reproduction only. Current evaluation
uses aligned counts and reports a separate unattributed-value signal. Short
fragments and attribution of arbitrary reordered text remain outside the
measurement guarantee.

## Regression, packaging, and runtime results

| Gate | Status | Observation |
| --- | --- | --- |
| Python 3.11 regression suite and dependencies | PASS | 232 tests, zero failures and skips, and one existing Starlette TestClient deprecation warning. Compilation and `pip check` passed. |
| Full Node suite | PASS | Two passed, zero failures and skips. JavaScript syntax check passed. |
| Corrected fault gate | PASS | 48/48 hooks triggered. 0/48 provider invocations and 0/48 releases after actual faults. Golden output matched two runs. |
| Archive reproduction and evidence protection | PASS | Legacy replay used frozen sources. Historical artifacts and reports matched their hashes after the run. |
| Python 3.11 clean official runtime/development install | BLOCKED | PyPI DNS failed. Official attempts stopped at `annotated-doc==0.0.4` and `wheel==0.47.0`. |
| Python 3.12 interpreter and compilation | PASS | Python 3.12.14 in a clean venv compiled the sources. |
| Python 3.12 official installation and runtime suite | BLOCKED | PyPI DNS failed. Official attempts stopped at `annotated-doc==0.0.4` and `setuptools==82.0.1`. |
| Ruff lint and targeted format check | BLOCKED | Ruff was absent and PyPI could not resolve the pinned distribution. |
| Presidio integration | BLOCKED | Presidio and spaCy were absent. The pinned NLP model download failed GitHub DNS resolution. |
| Wheel and sdist | PASS | Built from the manifest-only checkout, then rebuilt an identical wheel from the sdist. Both distributions exclude the checkout dashboard. |
| Python 3.11 installed gateway | PASS | Isolated runtime with cached local wheels, outside the checkout. Dependency check and connected-socket HTTP/1.1 smoke passed. This does not verify an official install. |
| Checkout dashboard HTTP and synthetic demo | PASS | Served the dashboard and authenticated data routes over real HTTP/1.1 on connected sockets. The demo blocked both the policy denial and detector exception before the mock. |
| Docker build and loopback smoke | BLOCKED | Docker rejected daemon-socket access. The host sandbox denied TCP loopback binding. |
| Interactive dashboard browser | BLOCKED | Browser host unavailable and TCP loopback bind denied. Connected-socket smoke is separate evidence. |
| Hosted CI and staged candidate | NOT VERIFIED | Workflow definitions validated locally. No Git commit or remote exists, and the current index is empty. |
| Historical v4 raw zero expected-BLOCK calls | FAIL, preserved | Original 2/252 stands. It measures intended labels. The separate gate verifies actual failures. |

[Exact installation, lint, Presidio, Docker, and browser commands](docs/RELEASE_VERIFICATION.md)

## Publication candidate

The [exact proposed file manifest](PUBLICATION_MANIFEST.txt) lists **181 files**.
The local scan also covered **229 archived members** from the historical
snapshots and the new wheel and source distribution. Tests ran both in the
working tree and in a disposable copy containing only the manifest files. Credential-shaped strings in the allowance
are generated fixtures bound to exact file hashes. The scanner reports paths
and counts without printing values. A pattern-based scan cannot establish
the provenance of an arbitrary identifier. No scan finding outside the
documented synthetic exceptions was accepted.

License remains MIT. Package metadata and OpenAPI use `1.1.0rc4`, with the
dashboard retained only in the source checkout. Custom audit files belong
under `.pdp-shield/` or outside the checkout. For an extensionless journal
stored elsewhere, rely on the index blob check as well as reviewing the
candidate list.

Artifact SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Publication manifest | `770d34f5f6fa51254b5ea8a404bc15733dfddfe93b24ebdebdc4b6f74f0283ae` |
| Wheel | `9e92b77a07c4644b7a43cb1e3a3a9ba8ce130000b14625622fe04b25dfd9b006` |
| Source distribution | `ec8d408ea3f49269c3699f94a644ac31f4dca31ae5467b2c5bf43b6fb8ea7125` |

Proposed commit message:

```text
Prepare PDP Shield 1.1.0rc4 research preview
```

The repository has no commits or remote. After explicit owner authorization,
stage only the reviewed manifest, scan the staged blobs, and create the first
commit. A push to an explicitly authorized GitHub repository and branch is
required for hosted CI. Verify that the run's `headSha` matches the reviewed
revision and inspect both Python matrix jobs and the Docker job. Release,
tagging, repository creation, and publication require owner authorization.
[Exact authorized Git and CI commands](docs/RELEASE_VERIFICATION.md#publication-approval-and-hosted-ci)

## Independent auditor handoff

```bash
set -e
py=.venv/bin/python
out="$(mktemp -d)"
"$py" -m pytest -q
node --test tests/dashboard/*.test.mjs
"$py" -m tools.http_smoke --dashboard
"$py" -m tools.publication_scan --verify-manifest --gate
for run in first second; do
  "$py" -m benchmarks.fault_gate --output-dir "$out/$run"
done
cmp "$out/first/fault-results.json" "$out/second/fault-results.json"
cmp "$out/first/fault-results.json" benchmarks/results/fault-gate-v1.json
"$py" -m tools.verify_v4_fault_coverage benchmarks/datasets/security-v4/gateway.jsonl \
  --historical-diagnostic
"$py" -m tools.reproduce_evaluation --skip-latency --output-dir "$out/v2"
for engine in rc2 rc3; do
  "$py" -m tools.replay_security --track v4 --engine "$engine" \
    --dataset-dir benchmarks/datasets/security-v4 --output-dir "$out/$engine"
  for file in correctness.json gateway.jsonl; do
    cmp "$out/$engine/$file" "benchmarks/results/security-v4/$engine/$file"
  done
done
```

Review the fault gate and journal scan before running the network-enabled
verification. The research-preview scope is synthetic input and a local mock.
The detector and policy have the same limitations as rc3. The independent
audit's confirmation data and observed utility costs remain separate
evidence.
