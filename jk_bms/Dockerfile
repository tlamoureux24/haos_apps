FROM ghcr.io/home-assistant/base:latest

ARG BUILD_VERSION
ARG BUILD_ARCH

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}" \
  org.opencontainers.image.title="JK BMS Home Assistant App" \
  org.opencontainers.image.source="https://github.com/tlamoureux24/haos_apps" \
  org.opencontainers.image.licenses="MIT AND EUPL-1.2"

RUN apk add --no-cache ca-certificates py3-paho-mqtt python3 tzdata

COPY app /app
# Compiled here: at run time the app may not write in its own code.
RUN python3 -m compileall -q /app

ENV BUILD_VERSION="${BUILD_VERSION}" \
  PYTHONDONTWRITEBYTECODE="1" \
  PYTHONPATH="/app" \
  PYTHONUNBUFFERED="1"
WORKDIR /app

# A single process, without the service manager, shell and tools of the base
# image: the AppArmor profile then allows nothing but Python.
ENTRYPOINT ["/usr/bin/python3", "-m", "jk_bms"]
CMD []
