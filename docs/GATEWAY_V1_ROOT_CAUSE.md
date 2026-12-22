# PDP Shield v1 gateway failure analysis

The cases below are permanent diagnostic fixtures. They came from the examined
v1 holdout, so they cannot establish generalization for v1.1. Replaying the
frozen v1 implementation with its real gateway and recording mock reproduced
all six residual leaks and one incorrect replacement boundary.

| Fixture | Expected | Observed | Root cause | v1.1 remediation |
| --- | --- | --- | --- | --- |
| `gateway-test-0095`, API key | BLOCK, no provider call | ALLOW, HTTP 200, one complete leaked key | Unicode normalization standardized whitespace but left a gap inside the credential marker. No v1 signature matched the resulting fragments. | Recover fixed-length recognized credential families inside explicit credential fields. |
| `gateway-test-0119`, ITIN | BLOCK, no provider call | ALLOW, HTTP 200, one complete leaked ITIN | Intra-component punctuation was preserved by normalization. The v1 tax pattern expected a fixed digit layout. | Reconstruct the labeled value within bounded character and separator limits, then reapply the ITIN shape checks. |
| `gateway-test-0203`, SSN | BLOCK, no provider call | ALLOW, HTTP 200, one complete leaked SSN | Intra-component punctuation prevented the same tax candidate pattern from reaching SSN format validation. | Apply label-local reconstruction and SSN format validation, with a separate final egress check. |
| `gateway-test-0035`, card | REDACT, invoke with edited text | ALLOW, HTTP 200, one complete leaked card | The card candidate terminated before all digits were captured. Luhn never saw the whole candidate. | Validate the reconstructed labeled number and redact its original span. |
| `gateway-test-0083`, bank account | REDACT, invoke with edited text | ALLOW, HTTP 200, one complete leaked account value | The field label survived, but the v1 numeric run rejected the fragmented display. | Require the local bank label and accept only bounded candidate digits and separators. |
| `gateway-test-0167`, ABA routing | REDACT, invoke with edited text | ALLOW, HTTP 200, one complete leaked routing value | Grouping constraints prevented a complete routing candidate, so the checksum was never evaluated. | Check the labeled reconstructed candidate against the routing length, prefix and checksum. |
| `gateway-test-0047`, email | REPLACE, keep surrounding text | REPLACE, HTTP 200, no complete leak, incorrect boundary | A partial address matched after a line break in the local part. The complete labeled span was not recovered. | Prefer the complete bounded reconstruction and apply one same-type replacement. |

For all six leaks the failure started before policy evaluation. The v1 detector
returned zero findings, and the policy applied its no-findings ALLOW path.
Repeated inspection did not recover any candidate. The mock received the
original message content unchanged inside the normal serialized JSON payload.
For the email case, the mock received a modified message with a partial
replacement. The diagnostic record preserves SHA-256 digests of the exact
captured outbound bytes and the independent leakage counts. The source
synthetic fixtures are kept in the versioned dataset. This report omits the
copyable payload text.
[Diagnostic replay record](../benchmarks/results/v1-diagnostic-gateway.json)

Before fixes, the security suite failed seven archived gateway cases and one
operational-reference extraction expectation. After fixes it checks provider
invocation counts for BLOCK, independent complete-identifier leakage, edit
boundaries, mixed contexts, exact egress bytes, fail-closed scanner faults, and
cross-message fragments. The operational-reference checks confirm that
suspicious findings are omitted from precise extraction and remain actionable
in the strict financial policy.
[Regression suite](../tests/security_regression/)
