# Security reporting

Please send vulnerability reports privately to a maintainer. If the repository
host provides private vulnerability reporting, use that channel. Otherwise,
contact a maintainer to arrange a private submission. Include the affected version,
expected and observed behavior, and the smallest synthetic example that shows
the issue. Omit production prompts, identifiers, credentials, and logs containing them.

## Security boundary

The library and local gateway use trusted policy files, registered recognizers,
and server-side destination selection. The gateway accepts text-only requests and
uses an in-process mock provider. Keep it on loopback for development, use bearer
authentication, and disable transport access logging. See the [threat
model](docs/THREAT_MODEL.md) and [limitations](docs/LIMITATIONS.md).

## v1.1 provider boundary

Sanitized messages pass a second, independent high-risk check over decoded
content from the exact bytes sent to the provider. Any policy-restricted
signal or inspection error stops invocation. A strict policy can act on
suspicious candidates excluded from extraction results. The test recorder is
for synthetic fixtures only. See [regression evidence](docs/GATEWAY_V1_ROOT_CAUSE.md)
and the [v1.1 evaluation](docs/EVALUATION_REPORT_V1_1.md).

## Research-preview release gate

Use only synthetic content and the local mock provider. The targeted rc1 release
diagnostic confirmed complete disclosure to the mock for 15 wide-spacing
phone fixtures requiring redaction. The dedicated gateway benchmark had no
complete leaks across 360 requests. Partial identifier leakage was not
measured. Keep those outcomes separate when evaluating security claims.
[Release assessment](docs/EVALUATION_REPORT.md)

The bearer token must be set at runtime. Keep access logs disabled for these
experiments and account for proxy, tracing, filesystem, and same-user access.
Audit records contain decision metadata. They offer no tamper evidence.
[Deployment](docs/DEPLOYMENT.md)

See the [rc2 security holdout](docs/SECURITY_HOLDOUT_V3.md) for the phone fix,
partial-leak oracle, and current release gating decision.

The rc3 checkout dashboard uses local assets and a bearer token. Its audit
view can show unknown provider invocation after an audit finalization failure.
The mock is the only supported demonstration provider. Use only synthetic
data and review the [rc3 publication gates](RELEASE_REMEDIATION.md).
