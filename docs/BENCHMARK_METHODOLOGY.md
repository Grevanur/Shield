# PrivacyBench-US methodology

Version 1 uses seed 20261221 and three deliberately distinct dataset partitions.
The extraction corpus has 2,000 development, 2,000 validation, and 6,000 held-out
test records. Each split has equal counts of clean structured, financial,
enterprise, noisy, and hard-negative examples. Text families are allocated
before generation. Repeated public test values and common formatting conventions
may span splits. They do not define a split. See the [dataset card](DATASET_CARD.md).

Gold annotations are computed while inserting the already formatted fictional
value. Offsets are zero-based half-open Python character indices in the untouched
input. The scorer matches unique (class, start, end) triples. Exact duplicates
count once. Overlapping spans with different coordinates remain separate.
Only the evaluated detector's declared classes contribute on its native track.
Intersection tracks use identical records and entity classes. Empty ground truth
and predictions contribute zero counts. Undefined ratios are JSON null.
Macro scores average supported classes with gold or predictions, omitting
undefined class ratios. A class with gold and zero hits has recall and F1 zero.

Configuration is frozen before the final evaluation. PDP Shield uses its existing
heuristics with its default analysis threshold. The regex baseline has no
confidence scores. Presidio uses explicit predefined structured recognizers,
English contextual scoring, and a pinned 0.05 score floor. Floors are operating
points for each detector because confidence scales differ. No threshold is tuned
for this release. If held-out results are used to change a detector, policy,
or benchmark, retire this holdout and create independent families for a fresh
final assessment.

A 95% percentile bootstrap samples template families with replacement within
scenario strata (1,000 replicates). It reports uncertainty under this synthetic
family design. Small numbers of template families and shared fixture sources
limit interpretation. Metrics include exact counts and scenario, noise,
language, and entity breakdowns. Clean-negative false-positive rate is the
fraction of annotated hard-negative records with any in-scope prediction.

Gateway cases use an independent fixture policy oracle and the real FastAPI
application with its mock provider and temporary SQLite store. The checker
reads exact recorded JSON bytes and compares decoded text to known fixture
values and spans. It does not invoke the detector for leakage scoring.
Report leakage per annotated restricted occurrence and per request, both
overall and conditional on forwarding. A blocked payload has no outbound
leakage. Policy accuracy measures observed audit action and forwarding against
both expected action and expected transport status. The incorrect block rate
uses expected-forward cases as its denominator. Unnecessary redaction measures
forwarded, editable requests with changes outside gold spans. The separate
clean subset has no authorized edits.

Timing uses one sequential process with warm-up and repeated samples. Record
detector-only, complete library enforcement, and ASGI gateway round-trip
including SQLite and a local mock. Lengths refer to message characters before
JSON encoding. A 10,000-character gateway input uses two message fields to
respect the 8,192-character per-field limit. Timing excludes network and any
external model. Process peak RSS, where reported, is cumulative and is not
attributed to a single stage.

## Baselines and ablations

- **Regex baseline** uses independent ASCII-oriented patterns and explicit labels
  for a few ambiguous classes, without normalization, checksum validation, context
  scores, or overlap arbitration. It declares all eight classes.
- **Presidio configuration** loads only the predefined SSN, ITIN, card, email,
  phone, and US bank recognizers with English spaCy context, US phone regions,
  and a 0.05 minimum score. Map `EMAIL_ADDRESS` → `EMAIL`, `PHONE_NUMBER` →
  `US_PHONE`, and `US_BANK_NUMBER` → `BANK_ACCOUNT`. ABA routing and API keys
  are outside this configured baseline. Report eight-class native and planned
  six-class results separately, even if the Presidio run is unavailable.
  [Presidio recognizer documentation](https://microsoft.github.io/presidio/supported_entities/).
- **PDP Shield ablations** change one operation during benchmark calls only.
  The no-normalization condition keeps original text and identity offsets.
  The no-card-Luhn condition keeps card shape checks but skips only Luhn, so
  ABA validation stays active. A contextual-scoring ablation is omitted
  because the current recognizers use context for both eligibility and scores.
  Removing only their confidence boosts would leave eligibility unchanged.

An independent leakage oracle decodes recorded JSON and compares known annotated
values on individual messages and contiguous reconstructed message text.
It accepts fixture equivalences for digits, formatting separators, and Unicode
variants. It measures recoverable complete annotated identifiers. Unannotated
values, partial fragment exposure by itself, arbitrary encodings, model output,
and gateway bypass are outside this measurement. Manually configured fixture
expectations and injected fault outcomes remain separate from the detector.
