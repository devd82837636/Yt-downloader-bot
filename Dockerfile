FROM python:3.11-slim

# pip ka "running as root" warning band (Docker build me root hona normal hai)
ENV PIP_ROOT_USER_ACTION=ignore \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg gcc curl unzip ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# yt-dlp ko YouTube ke liye JavaScript runtime chahiye -> Deno
RUN curl -fsSL https://deno.land/install.sh | DENO_INSTALL=/usr/local sh \
    && deno --version

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["python", "-m", "bot.main"]
