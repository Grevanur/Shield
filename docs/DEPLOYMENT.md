# Run the research preview locally

Use synthetic fixtures. The default adapter is an in-process mock. The
gateway supports Python 3.11 and 3.12 on the preview matrix. Python 3.11.15
was verified on macOS arm64. Python 3.12 and Linux-based container
verification remain pending.

## Install from a clean checkout

From the repository root on a machine with official PyPI access:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: \
  -r requirements/build.txt -r requirements/runtime.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation .
.venv/bin/python -m pip check
```

The package's base dependency supports library use, the `gateway` extra
adds server packages, and the optional research and development
requirements extend the locked runtime. Docker installs runtime packages
only. The preview uses version pins. Local build verification used
temporary wheels recovered from existing installations because this session
could not resolve PyPI. Those temporary wheels are outside the project and
are unnecessary for the documented online installation.

The wheel installs both example policies under
`<venv>/share/pdp-shield/policies`. Set the directory explicitly when
running outside the checkout.

```bash
export PDP_SHIELD_POLICY_DIRECTORY="$(.venv/bin/python -c 'import sys; print(sys.prefix)')/share/pdp-shield/policies"
export PDP_SHIELD_TOKEN="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')"
.venv/bin/python -m uvicorn pdp_shield.gateway.app:create_app --factory \
  --host 127.0.0.1 --port 8000 --no-access-log
```

Use `GET /health` for liveness or `GET /ready` for app and audit
readiness. See [the gateway guide](GATEWAY.md) for environment variables,
request formats, privacy-safe errors, and retention behavior.

## Docker

The Dockerfile pins the official Python 3.11 slim Bookworm image by its
multi-platform digest. The final stage uses UID and GID 10001, a private
audit directory, and a readiness health check. Build dependencies stay in
the builder stage. The build context excludes synthetic datasets and local
credentials. [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
and [official Python image metadata](https://raw.githubusercontent.com/docker-library/repo-info/master/repos/python/remote/3.11-slim-bookworm.md).

```bash
docker build --tag pdp-shield:1.1.0rc4 .
export PDP_SHIELD_TOKEN="$(python3.11 -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker run --rm --name pdp-shield-preview \
  --publish 127.0.0.1:8000:8000 \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --mount type=volume,source=pdp-shield-preview-audit,target=/var/lib/pdp-shield \
  --env PDP_SHIELD_TOKEN \
  pdp-shield:1.1.0rc4
```

The example named volume persists SQLite audit metadata at
`/var/lib/pdp-shield/audit.sqlite3`. Prefer a fresh volume for a new
preview environment. If overriding `PDP_SHIELD_AUDIT_PATH` or bind-mounting
a directory, give UID 10001 write access and retain private file permissions.
Set `PDP_SHIELD_AUDIT_RETENTION_DAYS` for local expiration. SQLite logs
provide no tamper evidence. Pass the token at runtime rather than including
it in a build argument, image layer, or checked-in file.

From a shell that shares the configured token:

```bash
curl --fail --silent http://127.0.0.1:8000/ready
curl --fail --silent http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer ${PDP_SHIELD_TOKEN}" \
  -H 'Content-Type: application/json' \
  --data '{"model":"pdp-shield-mock","messages":[{"role":"user","content":"Email demo@example.invalid."}]}'
```

Use synthetic inputs only. Docker build and run remain unverified because
the Docker daemon socket is inaccessible in the current session. The host
sandbox also denied a loopback bind. Neither result is a runtime finding
against the container configuration. A fresh installation of the wheel did pass
Uvicorn HTTP/1.1 over a connected socket pair for health, readiness,
synthetic email replacement, and SSN blocking.

## Build the Python artifacts

Use the pinned build environment above. Set a fixed wheel timestamp
and use a new output directory to retain previous artifacts.

```bash
export SOURCE_DATE_EPOCH=1767225600
.venv/bin/python -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
.venv/bin/python -c 'from setuptools.build_meta import build_sdist; build_sdist("dist")'
(cd dist && shasum -a 256 pdp_shield-1.1.0rc4-py3-none-any.whl pdp_shield-1.1.0rc4.tar.gz)
```

The runtime wheel and source distribution contain the application and reference
policies. To run the full benchmark, use the repository checkout and frozen
snapshots. See [evaluation reproduction](../benchmarks/README.md).
