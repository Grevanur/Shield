# PDP Shield

PDP Shield is an MIT-licensed **research-preview AI privacy gateway** for
evaluating how structured identifiers are detected, redacted, replaced, or
blocked before a text request reaches a provider. It runs locally and uses
a mock provider. Use synthetic data for evaluation.

The rc1 diagnostic found 15 synthetic phone values that reached the mock.
rc2 redacted all 15 in regression and recorded no complete or attributable
partial leaks in a fresh 384-request mock holdout. These are historical rc2
results. The rc4 candidate subsequently passed its targeted independent audit
and hosted verification on Python 3.11 and 3.12, including the Docker smoke
test. See the [latest verification and limitations](docs/RELEASE_VERIFICATION.md)
and [historical rc2 assessment](docs/SECURITY_HOLDOUT_V3.md).

## Architecture

```mermaid
flowchart LR
    A["Text request"] --> B["Authentication and schema checks"]
    B --> C["Normalize and detect identifiers"]
    C --> D["Trusted server-side policy"]
    D -->|"Block"| E["Return safe error"]
    D -->|"Allow or edit"| F["Sanitize original text spans"]
    F --> G["Serialize and independently inspect egress"]
    G -->|"Restricted signal or failure"| E
    G -->|"Pass"| H["In-process mock provider"]
    D -. "Decision metadata" .-> I["SQLite audit"]
    H -. "Invocation status" .-> I
```

The gateway checks message history as well as the latest message. The
configured policy can treat a suspicious identifier differently from a
confirmed extraction result. The audit store records decision metadata and
provider invocation status. [Architecture and operation](docs/GATEWAY.md)

| Supported identifier | Evidence used |
| --- | --- |
| US Social Security numbers and ITINs | Format constraints, field labels, and contextual evidence. |
| Payment cards | Supported prefix and length combinations with Luhn checking. |
| US-style telephone numbers | NANP syntax and contextual labels. NANP also includes other regions. |
| Email addresses | Bounded syntax and label-local reconstruction. |
| ABA routing numbers | Routing labels, supported prefixes, and checksum. |
| Bank account numbers | Account labels and bounded local numeric patterns. |
| API keys and access tokens | Selected known signatures and explicitly labeled token shapes. |

## Quick start

Use Python 3.11 or 3.12. Both versions passed the hosted verification matrix.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: \
  -r requirements/build.txt -r requirements/research.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation .
.venv/bin/python -m examples.research_preview_demo
```

The demo asserts that a clean request is forwarded unchanged, an email is
replaced, a test card is redacted, and an SSN request and a detector failure
each produce zero mock calls. To run only the server, install
`requirements/runtime.txt` in place of the optional research requirements.

```bash
export PDP_SHIELD_TOKEN="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')"
.venv/bin/python -m uvicorn pdp_shield.gateway.app:create_app --factory \
  --host 127.0.0.1 --port 8000 --no-access-log
```

From a client with the same token:

```bash
curl -fsS http://127.0.0.1:8000/ready
curl -fsS http://127.0.0.1:8000/v1/sanitize \
  -H "Authorization: Bearer ${PDP_SHIELD_TOKEN}" \
  -H 'Content-Type: application/json' \
  --data '{"text":"Email demo@example.invalid."}'
curl -fsS http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer ${PDP_SHIELD_TOKEN}" \
  -H 'Content-Type: application/json' \
  --data '{"model":"pdp-shield-mock","messages":[{"role":"user","content":"Email demo@example.invalid."}]}'
```

The preview also exposes `/v1/analyze`, `/v1/policies`, `/health`, and a
local `/openapi.json`. Transport and policy configuration are documented in
[the Docker and installation guide](docs/DEPLOYMENT.md).

## Local demonstration dashboard

From the repository checkout, reuse the gateway virtual environment and
start the optional dashboard factory on loopback. It uses the rc4
engine with the reference policies. It is a synthetic-data research preview,
not a production deployment.

```bash
# Run from the repository checkout.
export PDP_SHIELD_TOKEN="$(
  .venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))'
)"
export PDP_SHIELD_AUDIT_PATH=".pdp-shield/dashboard-audit.sqlite3"
.venv/bin/python -m uvicorn pdp_shield.dashboard.app:create_dashboard_app \
  --factory --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

Open `http://127.0.0.1:8000/dashboard`. Run `printf '%s\n' "$PDP_SHIELD_TOKEN"`
in the shell that exported the token and enter it in **Connect gateway**.
The browser keeps the token and playground text in memory and clears them
on disconnect or page exit. Use only synthetic text. Browser extensions
and system input services remain outside the dashboard's control.

- **Privacy Playground** calls the existing authenticated analysis and
  sanitization routes. It highlights original character spans and shows
  confidence, reasons, and the server-side detection time when available.
  Sanitization also checks residual and independent egress signals. Chat adds
  message-boundary checks. The preview calls no provider.
- **Evaluation Lab** reads the frozen v2 results for v1 and v1.1 and the
  separate rc2 security holdout. Leakage uses forwarded restricted
  occurrences as the denominator. The v2 runs did not measure partial
  leakage. The v4 comparison uses a separately frozen shared holdout, reports
  unclassified outcomes, and excludes no-op transformations from noisy recall.
- **Policy Explorer** displays the server's loaded read-only rules.
- **Audit Trail** reads metadata from the same SQLite journal as the
  gateway, including provider invocation status. The latest 100 retained
  events are shown.
- **Regulatory Mapping** describes documented control coverage and links
  to the underlying California and FTC sources.

The dashboard runs from the checkout with its versioned result files.
Wheels, source distributions, and the Docker image package the gateway only. For the
dashboard checks, run `.venv/bin/python -m pytest -q tests/dashboard`
and optionally `node --test tests/dashboard/offsets.test.mjs`.

## Reference policy

The active policy is chosen by trusted configuration using
`PDP_SHIELD_POLICY_ID`. The default is `us-financial-services`.
A smaller example of the YAML format:

```yaml
policy_id: example
version: "1.1"
destination: external_llm
default_action: allow
enabled_recognizers: [EMAIL, US_SSN]
entities:
  EMAIL: {action: replace, min_confidence: 0.85}
  US_SSN: {action: block, min_confidence: 0.70, suspicious_action: block}
security:
  fail_closed: true
  store_raw_prompts: false
```

The wheel includes both [reference policies](policies/). Policy examples
show configurable controls. Governance, selection, and validation remain
the responsibility of the operator.

## Evaluation

PrivacyBench-US v2 uses reproducible synthetic fixtures and independent gold
spans. The extraction benchmark checks exact spans, and the gateway benchmark
checks recorded mock bytes for complete known identifiers. On the same
v2 holdout, exact-span F1 rose from **88.86% (v1)** to **99.52% (v1.1)**.
Noisy recall rose from **42.24%** to **96.25%**. The dedicated 360-case
gateway suite went from 14 to zero unexpected BLOCK forwards. The separate
phone diagnostic above shows why those results do not imply production
safety. [Evaluation and methodology](docs/EVALUATION_REPORT.md)

```bash
.venv/bin/python -m tools.reproduce_evaluation --output-dir "$(mktemp -d)/v2-replay"
.venv/bin/python -m tools.verify_release_evaluation
```

v1.1 introduced bounded field reconstruction, explicit suspicious-candidate
policy, and fail-closed independent checks over the provider payload.
The application code used for the published benchmark artifacts and the
reasoning behind the fixes are archived.
[Root-cause analysis](docs/GATEWAY_V1_ROOT_CAUSE.md)

[rc4 evidence, reproduction, and auditor handoff](RELEASE_REMEDIATION_RC4.md)

On the frozen v4 synthetic holdout, the measured six-class comparison used
360 annotated identifiers across 552 text records. Frozen rc3 achieved
100% exact-span F1 (360 TP, 0 FP, 0 FN), versus 31.37% for the configured
Presidio 2.2.360 adapter (96 TP, 156 FP, 264 FN). The comparison is confined
to shared entity coverage and the pinned configuration; it is not a claim
of universal superiority. [Measured results and provenance](docs/RELEASE_VERIFICATION.md#measured-presidio-comparison).

Benchmark runs require new scratch outputs. The v1/v1.1 and v4 comparisons
load verified archived source. Analyze highlights confirmed findings. The
active policy may block or edit identifier-like references even when a preview
shows no highlights.

## Scope and roadmap

PDP Shield demonstrates technical controls for input inspection, configured
decisions, limited egress checks, and metadata-only auditing. It carries
no production certification. Organizational duties such as policy
governance, retention, user rights, incident response, and vendor review
remain with the operator.
[Regulatory control mapping](docs/COMPLIANCE_MAPPING.md) ·
[Limitations](LIMITATIONS.md) · [Security reporting](SECURITY.md)

The next priorities are remaining extraction and utility errors, broader
validation beyond synthetic fixtures, and evaluation of production integration
risks. Material detector changes need a fresh holdout.
[Project status](PROJECT_STATUS.md)
