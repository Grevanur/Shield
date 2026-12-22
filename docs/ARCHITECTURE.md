# Architecture

## Library boundary

The caller passes one Python string to `Detector.analyze()` for metadata or
to `enforce()` with a trusted `Policy` and destination for an enforcement result.
The package keeps transport, persistence, and provider calls outside these interfaces.

1. The detector validates input type and length, then normalizes text while
   maintaining one original index per normalized character.
2. Each registered recognizer receives normalized text and produces candidates
   with evidence. The detector validates candidate spans and maps them back to the
   original text. Precision-oriented context rules require nearby field labels
   for selected ambiguous types.
3. For analysis, the detector ranks by confidence, span length, then position and
   lexical metadata. It returns non-overlapping metadata in document order.
4. For enforcement, policy evaluates all findings, including overlaps. A matching
   entity rule wins over the default. Below-threshold or unruled findings get the
   default. Input with zero findings is allowed. The declared destination must
   equal the trusted caller's destination.
5. BLOCK wins globally. ALLOW cannot suppress a transformation. Identical edits
   collapse. Other intersecting edits join into one redaction. Adjacent spans
   remain separate. Replacements are numbered within one invocation and use
   temporary normalized equality keys to recognize repeats.
6. A second scan of the resulting text uses the same policy. A remaining
   restricted finding yields BLOCK with no text. Failures yield stage-specific
   reason codes, and exception detail stays inside the library.

Analysis metadata may differ from enforcement decisions because finding
precedence for display and rule precedence for protection serve different purposes.
A caller uses the returned `text` only after checking the enforcement outcome.

## Extending detection

Implement the `Recognizer` protocol with an uppercase entity name and a
`recognize(normalized_text)` method yielding `Candidate` objects. Candidates carry
half-open normalized offsets and `Evidence`. Construct `Detector` with the trusted
recognizer set. Validate YAML with `known_entities=detector.entity_types` on load.
Use `enabled` and `min_confidence` for explicit analysis queries. Treat recognizer
plugins as application code because each plugin sees normalized prompt contents.

## Gateway boundary

The FastAPI factory validates the server-selected YAML policy and destination.
The lifespan hook opens the audit store and probes the detector. Requests receive
server-generated IDs. The bounded transport parses only UTF-8 JSON, rejects
duplicates, and suppresses exception detail. Pydantic rejects unknown fields and
validates the text-only schema. A bearer token protects the `/v1` routes by default.

For chat completions, the gateway inspects all messages in order. Each stays a
separate field, and one in-memory replacement scope preserves token numbering across
the conversation. Two unlabelled views concatenate adjacent trimmed messages directly
or with newlines. A newly detected restricted identifier in either view blocks the
request. Matches that include an already restricted same-type span can proceed
through its local edit, then face the outbound boundary scan. This avoids some false
positives from joining the end of a known email and the next message's first word.

After edits, the gateway inspects the outbound boundary views and the exact serialized
UTF-8 JSON. It records a pending audit event before calling the provider. The provider
interface receives the same immutable bytes that were scanned. A later update records
the provider invocation and outcome. A failure to create the pending event blocks
provider invocation.
