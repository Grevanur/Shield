# PrivacyBench-US

Run from the repository root with the pinned development environment.
The benchmark uses synthetic JSONL, annotated character offsets, and the local
mock. The optional [Presidio baseline](requirements-presidio.txt) requires the
pinned package and NLP model. Results are environment observations.

Every run requires a fresh output path outside the frozen datasets, results,
and snapshots. Existing output directories are refused. The following commands
use a temporary workspace and do not modify the reference artifacts.

```bash
out="$(mktemp -d)"
py=.venv/bin/python
"$py" -m benchmarks.generators.build --output-dir "$out/regenerated-v1"
"$py" -m tools.reproduce_evaluation --skip-latency --output-dir "$out/shared-v2"
"$py" -m tools.replay_security --track v3 --engine rc2 \
  --dataset-dir benchmarks/datasets/security-v3 --output-dir "$out/rc2-v3"
for engine in rc2 rc3; do
  "$py" -m tools.replay_security --track v4 --engine "$engine" \
    --dataset-dir benchmarks/datasets/security-v4 --output-dir "$out/v4-$engine"
done
"$py" -m benchmarks.fault_gate --output-dir "$out/fault-gate"
"$py" -m pytest -q tests/benchmark
```

The comparison commands verify and load archived source. To measure the current
candidate on development data, invoke the live evaluator explicitly.

```bash
.venv/bin/python -m benchmarks.evaluation.run \
  --splits development validation --skip-latency \
  --output-dir "$(mktemp -d)/candidate-development"
```

Use `benchmarks.generators.v2 --output-dir` to generate a scratch copy before
an evaluation with a different dataset directory. The original v1 seed is
`20261221`. V2 uses seed `20270119`. The frozen v4 values and labels retain
their original denominators.

The separate [fault-gate-v1 cohort](datasets/fault-gate-v1.json) exercises both
HTTP endpoints. It fails if a hook is unreached, the response is incorrect,
output is released, or a provider is invoked for an injected fault. The v4
historical diagnostic reports the two original unreached hooks and exits
nonzero by default. Use `--historical-diagnostic` to request its original
informational behavior explicitly.

- [Dataset card](../docs/DATASET_CARD.md)
- [Evaluation methodology](../docs/BENCHMARK_METHODOLOGY.md)
- [Historical comparison](../docs/EVALUATION_REPORT.md)
- [rc4 evidence and verification](../RELEASE_REMEDIATION_RC4.md)
