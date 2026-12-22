FROM python:3.11-slim-bookworm@sha256:239247b4474bd06f64928957080b8b3f0e6b889288c1d1c9cbe77ad489628254 AS build

ENV SOURCE_DATE_EPOCH=1767225600
WORKDIR /build
COPY requirements/build.txt requirements/runtime.txt requirements/
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements/build.txt

COPY pyproject.toml README.md LICENSE ./
COPY policies/ policies/
COPY pdp_shield/ pdp_shield/
RUN python -m pip wheel --no-cache-dir --no-deps --no-build-isolation --wheel-dir /wheels . \
    && python -m venv --without-pip /opt/venv \
    && python -m pip --python /opt/venv/bin/python install --no-cache-dir --only-binary=:all: \
       -r requirements/runtime.txt /wheels/pdp_shield-*.whl \
    && python -m pip --python /opt/venv/bin/python check

FROM python:3.11-slim-bookworm@sha256:239247b4474bd06f64928957080b8b3f0e6b889288c1d1c9cbe77ad489628254

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PDP_SHIELD_POLICY_DIRECTORY=/opt/venv/share/pdp-shield/policies \
    PDP_SHIELD_AUDIT_PATH=/var/lib/pdp-shield/audit.sqlite3

RUN groupadd --gid 10001 pdp \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin pdp \
    && install -d -m 0700 -o pdp -g pdp /var/lib/pdp-shield
COPY --from=build /opt/venv /opt/venv

WORKDIR /var/lib/pdp-shield
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"]
CMD ["python", "-m", "uvicorn", "pdp_shield.gateway.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
