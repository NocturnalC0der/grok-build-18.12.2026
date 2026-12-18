# syntax=docker/dockerfile:1
# Build context is the repository root, not this directory (web/ and backend/
# both have to be visible). From a checkout:
#   docker build -f backend/Dockerfile .
# deploy/compose.yml does the same. Ignore rules live in backend/.dockerignore
# (BuildKit reads that file because it sits next to this Dockerfile).

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_ROOT_USER_ACTION=ignore \
    TOOLBOX_DATA_DIR=/data \
    TOOLBOX_TOOLSETS_DIR=/app/backend/toolsets \
    TOOLBOX_WEB_DIST=/app/web/dist \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app/backend

# Playwright's bundled Node needs libatomic1, which python:3.12-slim does not ship.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 \
 && rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml backend/README.md ./

# pyproject.toml has [project] and no [build-system]. Append a backend on the
# image copy only, so `pip install .` works without editing the repo file.
# Dependencies and Chromium are their own layer: later source edits do not
# re-download the browser. Browsers live in /ms-playwright, readable after we
# drop root.
RUN if ! grep -q '^\[build-system\]' pyproject.toml; then \
      printf '\n[build-system]\nrequires = ["setuptools>=69"]\nbuild-backend = "setuptools.build_meta"\n\n[tool.setuptools.packages.find]\ninclude = ["toolbox*"]\n' >> pyproject.toml; \
    fi \
 && mkdir -p toolbox \
 && printf '%s\n' '"""toolbox"""' > toolbox/__init__.py \
 && pip install --no-cache-dir "setuptools>=69" wheel \
 && pip install --no-cache-dir . \
 && rm -rf toolbox toolbox.egg-info \
 && python -m playwright install --with-deps chromium \
 && chmod -R a+rX /ms-playwright \
 && useradd --create-home --uid 1000 --shell /usr/sbin/nologin toolbox \
 && mkdir -p /data \
 && chown toolbox:toolbox /data

COPY backend/toolbox ./toolbox
COPY backend/toolsets ./toolsets

# Same version string as the deps layer, so pip must be told to replace it.
RUN pip install --no-cache-dir --no-build-isolation --no-deps --force-reinstall . \
 && rm -rf toolbox.egg-info

# web/dist is gitignored and may be absent. Copy it when the context has one.
RUN --mount=type=bind,source=.,target=/ctx,ro \
    if [ -d /ctx/web/dist ] && [ -n "$(ls -A /ctx/web/dist 2>/dev/null || true)" ]; then \
      mkdir -p /app/web/dist && cp -a /ctx/web/dist/. /app/web/dist/; \
    fi

VOLUME /data
EXPOSE 8000
USER toolbox

CMD ["uvicorn", "toolbox.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
