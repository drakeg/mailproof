FROM ghcr.io/astral-sh/uv:0.12.3@sha256:2d890623d310b57771ce840f0da5eed5fc6d657da05ffaa45d82797b53fa3abc AS uv
FROM mcr.microsoft.com/playwright/python:v1.66.0-noble@sha256:3bf4f79ee1a783259b966e0b6f5ec2275c50090afdcb08b12bb4cc03d53396d0

COPY --from=uv /uv /uvx /bin/
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    HOME=/tmp
WORKDIR /app

RUN groupadd --system --gid 10001 mailproof \
    && useradd --system --uid 10001 --gid mailproof --home-dir /home/mailproof --create-home mailproof

COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable \
    && rm -f /bin/uv /bin/uvx \
    && chown -R 10001:10001 /app

USER 10001:10001
ENTRYPOINT ["/app/.venv/bin/mailproof"]
