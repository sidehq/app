FROM python:3.10-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv

# Copy dependency files
COPY shared/_lib /shared/_lib
COPY catalog-service/pyproject.toml catalog-service/uv.lock ./

# Install dependencies
RUN uv sync --frozen --no-dev --no-editable

# Copy source code
COPY catalog-service/src/ ./src/

ENV PYTHONPATH=/app/src

USER 10001:10001

CMD ["/app/.venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
