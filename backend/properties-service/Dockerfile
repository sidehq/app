FROM python:3.10-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv

# Copy dependency files
COPY shared/_lib /shared/_lib
COPY properties-service/pyproject.toml properties-service/uv.lock ./

# Install dependencies
RUN uv sync --frozen --no-dev --no-build --no-install-project --no-install-package backend-common
RUN uv build --wheel --out-dir /tmp/dist /shared/_lib \
    && uv pip install --no-deps --no-build /tmp/dist/*.whl \
    && rm -rf /tmp/dist

# Copy source code
COPY properties-service/src/ ./src/

ENV PYTHONPATH=/app/src

USER 10001:10001

CMD ["/app/.venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
