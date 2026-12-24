FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    YTM_VIZ_CONFIG=/config/config.json \
    YTM_VIZ_EMULATOR_DIR=/app/emulator \
    YTM_VIZ_FIRMWARE_DIR=/app/firmware \
    YTM_VIZ_PORT=8000

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml backend/requirements.txt ./backend/
COPY backend/src ./backend/src
COPY emulator ./emulator
COPY firmware ./firmware

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir ./backend \
    && mkdir -p /config

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"YTM_VIZ_PORT\", \"8000\")}/api/state', timeout=3)" || exit 1

CMD ["sh", "-c", "exec ytm-visualizer serve --host 0.0.0.0 --port ${YTM_VIZ_PORT:-8000} --no-mdns"]
