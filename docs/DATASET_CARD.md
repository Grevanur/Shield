# PrivacyBench-US dataset card

## Purpose and composition

PrivacyBench-US v1 evaluates exact-span detection of eight structured identifier
classes and text gateway enforcement under the PDP Shield financial-services
reference policy. Each extraction split contains equal numbers of clean,
financial, enterprise, noisy, and hard-negative scenarios.

| Split | Text records | Records per text scenario | Gateway cases |
| --- | ---: | ---: | ---: |
| Development | 2,000 | 400 | 120 |
| Validation | 2,000 | 400 | 120 |
| Held-out test | 6,000 | 1,200 | 240 |
| Total | 10,000 | 2,000 | 480 |

Financial examples cover support, payment disputes, account and loan inquiries,
and transactions. Enterprise examples cover tickets, internal notes and emails,
Markdown, and literal JSON. Noise covers local spacing, script variants,
zero-width characters, punctuation, multiple values, and multiline text.
The author-defined language slices are English and mixed English–Spanish.
The structured gateway cases also cover message history, adjacent fragments,
context carried across messages, schema rejection, and injected detector or
policy faults.

## Generation and safety

The generator uses only local synthetic templates, documented test card values,
reserved 555-01xx phone ranges, and the reserved `example.invalid` domain. It
invents tax identifier, bank and credential shapes. These are fixtures and
have no verified connection to any account, person, lender, or credential
service. Valid-looking invented identifiers may accidentally match issued
values. Keep data local and treat it as synthetic evaluation input. No
lookups against issuer or customer systems are used.
[Stripe test cards](https://docs.stripe.com/testing#cards) and
[NANPA reserved 555 lines](https://nanpa.com/numbering/555-line-numbers).

## Splits and annotations

Seed `20261221` drives per-split streams. Different narrative families, case
suffixes, digit scripts, invisible characters, and formatting combinations
distinguish the splits. There are 10 text families per split. Some common field
labels and documented test fixtures intentionally recur. Cross-split checks
reject reused family IDs, exact text duplicates, and template skeletons with
token-trigram Jaccard similarity of 0.80 or higher. This does not prove semantic
independence of all cases. The gateway suite uses split-specific framing and
a fixed request schema.

Each entity is annotated during rendering with Python character offsets
`[start_offset, end_offset)` in the original text. Formatting within the
designated span belongs to the entity. Field labels and adjacent sentence
punctuation do not. Gateway annotations give the message index and source
offsets for each fragment. Scenario and policy labels come from the generator's
specification, independent of predictions. The manifest publishes counts and
SHA-256 checksums for each JSONL file.

The author manually inspected representative development and validation
fixtures before final scoring. The review covered every entity class in both
language slices, identifiers edited by the four noise operators, invoices,
orders, dates, ZIP codes, tracking and product references, valid-shaped
business references, intentionally failing checksums, and adjacent gateway
fragments. Representative anchors include `text-development-00003`,
`text-development-00044`, `text-development-00054`, `text-validation-00059`,
`text-validation-00243`, and `gateway-development-0006`. The review was
a spot check, not independent dual annotation.

## Ambiguity and limitations

A checksum-valid invoice fixture is labeled negative because the generator
created a business reference. A conservative detector can reasonably flag that
shape. Punctuation-inserted values retain their intended class even when the
display form no longer matches a canonical grammar. For noisy cases, the
benchmark measures recovery of intentionally transformed synthetic data.
Exact-span matching counts a one-character offset error as an omitted gold
span and an extra predicted span even if an edit happens to prevent leakage.

Short templates, reused test values, limited transformations, and two language
slices underrepresent real traffic. Entity and language frequencies are
generator choices. Even 6,000 held-out prompts contain only 10 family clusters,
and each held-out gateway scenario has 20 trials. The benchmark is appropriate
for reproducible comparison and regression studies. It is inappropriate for
identity verification, prevalence estimates, production leakage guarantees,
regulatory certification, or comparisons with an unmeasured detector.
