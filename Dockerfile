FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.16 /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER nobody
ARG SERVICE
ENV SERVICE=${SERVICE}
HEALTHCHECK --interval=5s --timeout=3s --retries=20 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
# By default, idle connections are closed after 5 seconds. A caller that reuses one at that moment
# gets an error, so they stay open for longer than callers usually pause.
CMD ["sh", "-c", "exec opentelemetry-instrument uvicorn cleanlogs.${SERVICE}.app:app --host 0.0.0.0 --port 8000 --timeout-keep-alive 75 --no-access-log"]
