FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    HOME=/data/home \
    PERSONA_FORGE_DATA_DIR=/data \
    PERSONA_FORGE_HOST=0.0.0.0 \
    PERSONA_FORGE_PORT=8787

# Runtime libraries for Chromium (Clearcote), Firefox (Camoucat), and Xvfb + noVNC Server Mode
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    xz-utils \
    xvfb \
    x11vnc \
    websockify \
    novnc \
    fonts-liberation \
    fonts-dejavu-core \
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libdbus-glib-1-2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libpango-1.0-0 \
    libcairo2 \
    libgtk-3-0 \
    libxt6 \
    libx11-xcb1 \
    libxcb-dri3-0 \
    libxshmfence1 \
    libpci3 \
    libegl1 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

RUN mkdir -p /data /data/home

EXPOSE 8787

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -sf http://127.0.0.1:8787/api/health >/dev/null || exit 1

CMD ["python", "-m", "persona_forge", "serve", "--host", "0.0.0.0", "--port", "8787", "--data-dir", "/data"]
