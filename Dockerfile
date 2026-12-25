# KirraPlay Suite — Docker image
# Concept, idea, product vision and project management — Rasel Mahmud
# (founder, KirraSyncAU); developers Ashi and Arizrah on his team.
# MIT licence. Copyright contact: KirraSyncAU@gmail.com
#
# Build from the folder you downloaded/copied:
#   docker build -t kirraplaysuite .
# Or simply: docker compose up -d --build
# (compose uses host networking so speaker discovery works — see
# docker-compose.yml for the plain-words explanation.)

FROM python:3.12-slim

# FFmpeg lets the suite convert audio into formats speakers understand.
# It is optional at runtime, but included here so casting "just works".
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Run as a non-root user. Port 8771 is above 1024, so no special
# privileges are needed to bind it.
RUN useradd --system --create-home --home-dir /home/kirraplay kirraplay \
    && mkdir -p /app /data \
    && chown -R kirraplay:kirraplay /app /data

WORKDIR /app
COPY app.py /app/app.py
COPY static/ /app/static/

ENV KIRRAPLAY_HOME=/data \
    KIRRAPLAY_PORT=8771 \
    PYTHONUNBUFFERED=1

VOLUME ["/data"]
EXPOSE 8771

USER kirraplay

# Health: GET /api/status (checked by KirraNAS / your own monitoring).
CMD ["python3", "app.py", "--port", "8771"]
