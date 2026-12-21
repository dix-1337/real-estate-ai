FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.14.10-slim-bookworm@sha256:e60ad028afdcdd14772a3d46decf0eaf616720f9102aeb4397a2045ff6718c3d

WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-cache
COPY src ./src
COPY alembic.ini ./
COPY migrations ./migrations
RUN install -d -o 10001 -g 10001 -m 0700 /app/security-ledger /app/security-ledger/markers /app/model-weights

USER 10001:10001
EXPOSE 8000
CMD ["/app/.venv/bin/python", "-m", "real_estate_ai.main"]
