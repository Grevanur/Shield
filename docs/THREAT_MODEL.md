# Threat model

**Protected assets.** Structured PII and credentials in application text,
policy integrity, the provider boundary, and the audit metadata.

**Trust boundary.** Request text and transport fields are untrusted.
Server configuration, model and role enums, registered recognizers, and the
provider adapter are trusted. The local release uses a mock and performs
zero external AI calls.

| Threat | Mitigation | Residual risk |
| --- | --- | --- |
| Accidental disclosure to an AI model | Apply the policy to all roles and history, transform original spans, and recheck serialized provider bytes. | The detector can miss sensitive content. A caller can bypass the gateway. |
| Obfuscation or identifiers split across messages | Unicode normalization and joined conversation views. A restricted reconstructed finding blocks the request. | Joining adjacent text can cause false positives. Reordered fragments and arbitrary encodings are outside coverage. |
| Prompt injection and policy overrides | Server-side policy and destination, strict request schema, and rejection of untrusted query parameters. | Operators must protect configuration and trusted code. |
| Unknown or uninspected fields | Fixed model and roles, extra fields forbidden, and rejection of tools, media, attachments, and streaming. | Future supported fields require inspection coverage. |
| Raw leakage through logs and error responses | Fixed response codes, no request logging in application code, server-generated request IDs, and a metadata-only audit schema. | Transport, proxies, tracing, and operators have separate access. Use the documented launch settings. |
| Invalid spans, overlapping finds, and detector or policy faults | Original offset checks, all-candidate policy evaluation, safe failure codes, and zero provider calls on failed inspection. | Trusted recognizers can share blind spots. |
| Oversized and slow inputs | Byte and character limits, message count cap, body read deadline, and provider timeout. | Request concurrency limits and production load testing are future work. |
| Provider exceptions and audit outages | Safe provider error handling, committed pending audit row before the call, and status update after invocation. | A crash can leave pending audit state. The mock gives no evidence about external provider behavior. |
| Audit tampering or over-retention | Local file permissions, parameterized writes, and age-based pruning during startup and writes. | Same-user tampering, administrator access, backups, and inactive periods remain. |

## v1.1 hardening

| Threat | v1.1 mitigation | Residual risk |
| --- | --- | --- |
| Internal fragmentation of a labeled structured value | Bounded per-field recovery, original-span mapping, and type-specific checks. | Unknown labels, token formats, and arbitrary encodings remain outside coverage. |
| Misleading operational context | Immediate business references lower extraction certainty. Strict policy still acts on suspicious high-risk findings. | This can block or redact legitimate business references with plausible identifier shapes. |
| Shared detector blind spots | Independent high-risk scanning of decoded content from the exact serialized provider payload. | Both paths remain rule-based and their coverage overlaps. Neither verifies ownership or detects every possible encoding. |
| Final validator failure | Block before the provider and return a fixed machine-readable reason code. | A malicious trusted plugin or caller can bypass controls outside the gateway. |
