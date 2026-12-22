# Release verification commands

The rc4 implementation report records the earlier local checks. Hosted
verification on commit `1f98c20a7c646a01f20b99afdfdd2545be117dda` passed
all three jobs: Python 3.11, Python 3.12, and Docker.
[Successful CI run](https://github.com/Grevanur/Shield/actions/runs/51096051385).
The independent rc4 delta audit found no material implementation defect and
approved a private CI verification push; that verdict was not a public release
approval. The final publication revision must pass CI and be authorized by the owner.

The following commands require official package access, Python 3.11 and 3.12,
a local Docker daemon, and a browser. Run the shell examples from a checkout
on an authorized developer machine. Use Bash for the brace expansions and
stop a running smoke server with Ctrl+C.

## Official installation, distributions, and checks

```bash
set -e
verify_root="$(mktemp -d)"
repo="$PWD"
export SOURCE_DATE_EPOCH=1767225600

for minor in 3.11 3.12; do
  "python$minor" -m venv "$verify_root/$minor"
  py="$verify_root/$minor/bin/python"
  "$py" -m pip --isolated install --index-url https://pypi.org/simple \
    --only-binary=:all: -r requirements/runtime.txt
  "$py" -m pip check
  "$py" -m pip --isolated install --index-url https://pypi.org/simple \
    --only-binary=:all: -r requirements/dev.txt
  build="$verify_root/$minor/dist"
  mkdir -p "$build"
  "$py" -m pip wheel --no-deps --no-build-isolation --wheel-dir "$build" .
  "$py" -c 'import sys; from setuptools.build_meta import build_sdist; build_sdist(sys.argv[1])' \
    "$build"
  "$py" -m pip wheel --no-deps --no-build-isolation --wheel-dir "$build/rebuilt" "$build"/*.tar.gz
  for wheel in "$build"/*.whl; do cmp "$wheel" "$build/rebuilt/$(basename "$wheel")"; done
  "$py" -m pip install --no-deps "$build"/pdp_shield-1.1.0rc4-py3-none-any.whl
  "$py" -m pip check
  (cd "$verify_root" && "$py" -I "$repo/tools/http_smoke.py")
  "$py" -m ruff check .
  "$py" -m ruff format --check tools/frozen_source.py
  "$py" -m compileall -q pdp_shield tests benchmarks examples tools
  "$py" -m pytest -q
  "$py" -m examples.research_preview_demo
  "$py" -m tools.http_smoke --dashboard
done
node --input-type=module --check < pdp_shield/dashboard/static/app.js
node --test tests/dashboard/*.test.mjs
```

The installed smoke confirms that gateway packages exclude the dashboard.
Interactive dashboard verification uses the checkout. Install the optional
benchmark dependencies through the pinned research/development requirements.
Hosted CI exercised locked dependency installation, distribution builds and
installed smoke tests, Ruff, Python tests, Node dashboard tests, deterministic
benchmark and fault-gate regressions, and the synthetic demo on both Python versions.
The Docker build and authenticated loopback smoke also passed.

## Presidio and the shared coverage comparison

Use the Python 3.11 environment above. The pinned baseline uses Presidio
2.2.360, spaCy 3.8.7, and the English `en_core_web_sm` 3.8.0 model.
The adapter uses six predefined recognizers, US phone regions, and a 0.05
score threshold. API keys and ABA routing are outside its shared track.

```bash
py="$verify_root/3.11/bin/python"
"$py" -m pip --isolated install --index-url https://pypi.org/simple \
  -r benchmarks/requirements-presidio.txt
"$py" -m pip check
"$py" -c "from benchmarks.baselines.detectors import Presidio; assert Presidio()('Contact demo@example.invalid.')"
"$py" -m tools.replay_security --track v4 --engine rc3 \
  --dataset-dir benchmarks/datasets/security-v4 \
  --output-dir "$verify_root/with-presidio"
"$py" -m tools.replay_security --track v4 --dataset-dir benchmarks/datasets/security-v4 \
  --output-dir "$verify_root/rc2-with-presidio"
```

Read the Presidio metrics and the PDP shared-class metrics in
`correctness.json`. Compare only the same supported entity set. For local
adapter timing on the same v4 text rows:

```bash
"$py" - <<'PY'
import json
from itertools import cycle
from pathlib import Path
from benchmarks.baselines.detectors import PRESIDIO_MAPPING, Presidio
from benchmarks.evaluation.performance import time_calls

with Path("benchmarks/datasets/security-v4/text.jsonl").open() as stream:
    texts = [json.loads(line)["text"] for line in stream]
adapter = Presidio()
for native, label in PRESIDIO_MAPPING.items():
    prompts = cycle(texts)
    result = time_calls(
        lambda: adapter.analyzer.analyze(
            text=next(prompts), language="en", entities=[native], score_threshold=0.05,
        ),
        warmup=12, repetitions=30, batches=3,
    )
    print(label, json.dumps(result, sort_keys=True))
PY
```

## Measured Presidio comparison

A subsequent local Python 3.11.15 run installed the pinned Presidio 2.2.360,
spaCy 3.8.7, and English model 3.8.0. The installed Shield distribution was
1.1.0rc4; the evaluated Shield source snapshots were rc2 and rc3. Both runs
reported the baseline as measured. The original frozen results are unchanged:
non-Presidio correctness fields and gateway JSONL matched the archived results.

| Shared six-class extraction metric | Frozen rc2 | Frozen rc3 | Presidio |
| --- | ---: | ---: | ---: |
| Precision | 288/288 (100%) | 360/360 (100%) | 96/252 (38.10%) |
| Recall | 288/360 (80%) | 360/360 (100%) | 96/360 (26.67%) |
| Exact-span F1 | 88.89% | 100% | 31.37% |

On genuinely modified inputs, rc3 recalled 264/264 shared-class identifiers
and Presidio recalled 24/264 (9.09%). The scoped comparison covers 552 text
records, including 72 hard negatives. Presidio flagged 24/72 hard negatives;
rc3 flagged 0/72. API keys and ABA routing are excluded from the shared track.
The baseline results depend on the pinned recognizers, threshold, English
model, synthetic fixtures, and exact-span scorer; no universal performance or
production-safety claim follows from the comparison.

New evidence is stored separately from the original frozen artifacts:

- [rc2 correctness](../benchmarks/results/presidio-v4/rc2/correctness.json) and
  [rc2 provenance](../benchmarks/results/presidio-v4/rc2/provenance.json).
- [rc3 correctness](../benchmarks/results/presidio-v4/rc3/correctness.json) and
  [rc3 provenance](../benchmarks/results/presidio-v4/rc3/provenance.json).

The duplicated gateway records are not republished because their bytes match
the existing archived v4 gateway files. The dashboard continues to display the
original frozen comparisons, in which the baseline was unavailable.

## Docker and loopback verification

```bash
docker build --tag pdp-shield:1.1.0rc4 .
export PDP_SHIELD_TOKEN="$(python3.11 -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker run --rm --detach --name pdp-shield-rc4-local \
  -p 127.0.0.1:8000:8000 --cap-drop ALL --security-opt no-new-privileges \
  -e PDP_SHIELD_TOKEN pdp-shield:1.1.0rc4
trap 'docker stop pdp-shield-rc4-local >/dev/null 2>&1 || true' EXIT
curl -fsS --retry 12 --retry-connrefused --retry-delay 1 http://127.0.0.1:8000/ready
curl -fsS -H "Authorization: Bearer $PDP_SHIELD_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"model":"pdp-shield-mock","messages":[{"role":"user","content":"Email demo@example.invalid"}]}' \
  http://127.0.0.1:8000/v1/chat/completions
test "$(curl -sS -o /dev/null -w '%{http_code}' \
  -H "Authorization: Bearer $PDP_SHIELD_TOKEN" -H 'Content-Type: application/json' \
  --data '{"model":"pdp-shield-mock","messages":[{"role":"user","content":"Synthetic SSN: 234-56-7891"}]}' \
  http://127.0.0.1:8000/v1/chat/completions)" = 403
docker stop pdp-shield-rc4-local
trap - EXIT
```

For a real browser, start the checkout dashboard on a separate loopback port.

```bash
py="$verify_root/3.11/bin/python"
export PDP_SHIELD_TOKEN="$("$py" -c 'import secrets; print(secrets.token_urlsafe(32))')"
export PDP_SHIELD_AUDIT_PATH="$verify_root/dashboard-audit.sqlite3"
printf '%s\n' "$PDP_SHIELD_TOKEN"
"$py" -m uvicorn pdp_shield.dashboard.app:create_dashboard_app \
  --factory --host 127.0.0.1 --port 8001 --no-access-log --no-proxy-headers
```

Open `http://127.0.0.1:8001/dashboard`. Connect using the local token and run
the four presets. Verify the audit table, three separate evidence scopes,
and the browser Network panel showing same-origin assets only. Open the
official reference links separately if needed.

Interactive browser verification subsequently exercised all four synthetic
presets with the expected replace, redact, block, and allow outcomes, and
displayed the policy rules, evaluation scopes, audit metadata, and regulatory
mapping. Observed page assets and API requests were same-origin; no captured
browser console warnings or errors were observed during the test. The version
label was corrected from rc2 to rc4, the local package metadata was refreshed
to rc4, and all four presets passed again. This is a scoped manual browser
check, not a comprehensive browser or security audit.

Before publication, review the authorized staged file manifest and rerun the
scanner against that exact candidate. [Earlier local findings](../RELEASE_REMEDIATION_RC4.md)


## Publication approval and hosted CI

The candidate was committed and pushed to the owner-authorized private
GitHub repository. Before any follow-up publication commit, verify that the
checkout matches the reviewed file list. Stage only that list and scan the
Git index. Do not expose private data or rewrite reviewed history.

```bash
.venv/bin/python -m tools.publication_scan --verify-manifest --gate
git add --pathspec-from-file=PUBLICATION_MANIFEST.txt
.venv/bin/python -m tools.publication_scan --staged --verify-manifest --gate
git diff --cached --stat
git commit -m "Record rc4 release verification and Presidio comparison"
```

Once the owner authorizes a push, use the approved private repository.
For example, for an authorized existing remote named `origin` and a review branch:

```bash
git remote -v
git push origin HEAD:refs/heads/rc4-review
gh run list --repo OWNER/REPO --branch rc4-review --workflow ci.yml
gh run watch RUN_ID --repo OWNER/REPO --exit-status
git rev-parse HEAD
gh run view RUN_ID --repo OWNER/REPO --json headSha,conclusion,jobs
```

Confirm the hosted run's `headSha` equals the approved revision. A release or
tag requires separate approval.
