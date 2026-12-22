# Research-preview limitations

PDP Shield is an open-source research preview for local synthetic
evaluations. The gateway uses a mock provider. Detection is heuristic,
its output can contain sensitive information, and the preview has no
production or regulatory certification.

- In the rc1 release diagnostic, 15 of 15 missed wide-spacing phone numbers
  reached the mock provider in full. The 35 missed SSNs and ITINs were
  blocked by independent egress. These selected cases complement the
  dedicated gateway benchmark, which observed zero complete leaks across
  360 synthetic requests. rc2 fixed those known cases. The fresh v3 suite
  still observed 28 extraction misses and strict-policy utility errors.
- Earlier evaluations did not measure partial disclosure. The rc2 v3 scorer
  observed zero attributable partial leaks in 160 forwarded restricted
  occurrences under the documented matching thresholds. Arbitrary encodings,
  unsupported identifier types, conversation fragmentation, and unannotated
  sensitive values can escape inspection.
- Strict policy can block or alter benign business references. Replacements
  can reveal identifier type and repeated occurrence.
- SQLite audit retention is local and event-driven. The database is accessible
  to processes with the same OS identity and offers no tamper evidence.
- Mock timings cover local ASGI processing. Container networking, third-party
  provider behavior and production load are outside the measured scope.

For more detail, see [detector and gateway limitations](docs/LIMITATIONS.md),
[the release security gate](docs/EVALUATION_REPORT.md), and
[organizational control gaps](docs/COMPLIANCE_MAPPING.md).

## rc3 outbound inspection and evaluation scope

The sanitizer checks a canonical representation of its returned text.
Chat adds request-envelope and conversation-boundary inspection. Both still
miss unknown encodings and identifier types, and the local mock provides no
evidence about provider responses or retention. The v4 scorer reports
unclassified outcomes separately and cannot rule out fragments below its
attribution threshold. Some plausible operational references were blocked
or edited by the strict policy.
[Measured outcomes and publication gates](RELEASE_REMEDIATION.md)
