# Limitations

- Scores are heuristic and uncalibrated. Pattern, format, or checksum success establishes
  structural plausibility. Issuance, ownership, reachability, and active credential
  status are outside the detection boundary.
- The normalizer maps Unicode decimal digits, fullwidth ASCII, selected dashes,
  whitespace, and selected invisible characters. It leaves other characters intact
  and preserves half-open Python character offsets. Byte offsets and JavaScript
  UTF-16 code units require conversion. Removing invisible characters or equating
  spaces and punctuation can join unrelated text into a matching pattern.
- Context recognizes selected English and Spanish labels. Literal Markdown and
  unescaped JSON-like fields can be scanned as strings. Escaped JSON content,
  base64, word-spelled digits, rich text rendering, and content distributed across
  messages require separate handling.
- Compact tax IDs, routing and account numbers, and most compact phone numbers
  depend on direct field labels. Grouped numeric patterns can misclassify
  references. Consecutive numbers separated only by whitespace can merge into a
  candidate and produce a miss. Internationalized email, some payment card
  ranges, arbitrary token schemes, and loosely formatted identifiers are outside
  current coverage. Phone matching applies NANP structure, including regions
  beyond the United States.
- The primary final scan reuses the recognizers and shares their blind spots.
  An ALLOW result can contain sensitive information. A replacement leaks the
  detected type and equality of repeats in one call, and surrounding context can
  remain identifying. Placeholder strings can also exist in the original text.
- Inputs are capped at 32,768 Python characters by default. The final scan uses
  the same cap, so expansion from replacements can block an otherwise valid
  request. The library keeps ordinary Python strings in memory during processing.
- The gateway checks each supported message and uses direct and newline joins
  of contiguous message content. Reconstructed restricted detections block the
  entire request. Joining unrelated content can also produce a match. Reordered
  fragments, fragments separated by unrelated content, and encodings outside
  normalizer coverage can still be missed. Never use the gateway as the sole
  protection for deliberately fragmented sensitive data.
- The API covers a strict subset of chat completions. Attachments, tools, images,
  streaming, and additional model parameters are rejected. Provider output screening,
  production transport controls, load testing, and egress enforcement are outside
  this phase. Applications that bypass the gateway remain outside its protection.
- The final inspection decodes the exact serialized UTF-8 JSON bytes sent to the
  mock, in addition to inspecting decoded message text. Repeated inspection with
  the same detector shares its blind spots and can miss the same identifier.

## v1.1

Candidate reconstruction is bounded to explicit fields and supported length,
script, separator, and signature rules. It can miss arbitrarily fragmented,
encoded, or unlabeled values. The independent egress scanner covers selected
high-risk structured types and can block text that the primary recognizers
could not sanitize. Strict handling of suspicious shapes can affect legitimate
operational references. Complete-identifier leakage scores do not measure the
exposure of individual fragments or newly disclosed identifiers outside the
ground truth. The fresh evaluation uses synthetic families and a mock provider.

## Release diagnostic

The 50 v2 wide-spacing extraction misses were replayed independently. The
gateway egress check blocked 20 SSN and 15 ITIN requests, while 15 phone
requests requiring redaction forwarded complete synthetic phone values to
the mock. This is a selected diagnostic group. See
[the separate security gate](EVALUATION_REPORT.md) and
[the synthetic-only preview boundary](../LIMITATIONS.md).
