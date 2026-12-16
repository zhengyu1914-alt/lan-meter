FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SPEEDTEST_DATA_DIR=/data

WORKDIR /app
COPY server.py index.html favicon.svg favicon.ico apple-touch-icon.png ./

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
    && mkdir -p /data \
    && chown app:app /data

USER app
EXPOSE 8787
CMD ["python", "server.py"]
