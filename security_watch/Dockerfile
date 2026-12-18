FROM ghcr.io/home-assistant/base:latest

ARG BUILD_VERSION
ARG BUILD_ARCH

ENV BUILD_VERSION="${BUILD_VERSION}"

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}"

RUN apk add --no-cache \
  ca-certificates \
  python3

COPY run.sh /
COPY security_watch.py /app/security_watch.py

RUN chmod 755 /run.sh

CMD [ "/run.sh" ]
