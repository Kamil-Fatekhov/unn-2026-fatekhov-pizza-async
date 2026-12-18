FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DB_PATH=/data/orders.sqlite3

WORKDIR /app
COPY pyproject.toml ./
COPY pizza_bot ./pizza_bot
RUN python -m pip install . \
    && useradd --create-home --uid 10001 bot \
    && mkdir -p /data \
    && chown bot:bot /data

USER bot
VOLUME ["/data"]
CMD ["python", "-m", "pizza_bot"]
