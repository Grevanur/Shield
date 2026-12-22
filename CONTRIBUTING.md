# Contributing to PDP Shield

Use synthetic fixtures and local mock providers. Send vulnerability
details privately as described in [SECURITY.md](SECURITY.md).

## Development checks

From the repository root, create a Python 3.11 or 3.12 environment with
`python3.11 -m venv .venv` or the corresponding 3.12 command.

```bash
.venv/bin/python -m pip install --only-binary=:all: -r requirements/dev.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
.venv/bin/python -m pip check
.venv/bin/python -m ruff check .
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q pdp_shield benchmarks examples tests tools
```

Keep behavior changes separate from release documentation. Cover privacy
enforcement changes with regression tests at the mock-provider boundary.
Keep raw values out of application logs and audit metadata. Use the
development and validation splits for tuning. A change informed by an
examined holdout needs new independent families for a final evaluation.

The ordinary workflow runs tests and benchmark integrity checks without
performing full scoring. The manually triggered workflow runs the frozen
snapshots and uploads its report as a workflow artifact. Neither workflow
publishes packages or container images.
