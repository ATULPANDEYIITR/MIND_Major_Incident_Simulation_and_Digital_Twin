FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MIND_HOST=0.0.0.0 \
    MIND_PORT=8080

WORKDIR /app
COPY mind/ ./mind/
COPY main.py ./main.py

RUN groupadd --system --gid 10001 mind \
    && useradd --system --uid 10001 --gid mind --home-dir /nonexistent --shell /usr/sbin/nologin mind \
    && mkdir -p /data \
    && chown 10001:10001 /data
USER 10001:10001

VOLUME ["/data"]

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=2)" || exit 1

CMD ["python", "main.py", "serve"]
