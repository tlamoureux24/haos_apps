FROM ghcr.io/home-assistant/base:latest

ARG BUILD_VERSION
ARG BUILD_ARCH
ARG BASE_IMAGE_DIGEST=unrecorded-local-build

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}" \
  org.opencontainers.image.base.name="ghcr.io/home-assistant/base:latest" \
  org.opencontainers.image.base.digest="${BASE_IMAGE_DIGEST}"

# Chromium is deliberately not pinned to an exact version: Alpine only keeps
# the latest build in its repository, so an exact pin breaks the build at every
# Chromium security update. chromium-chromedriver depends on the same chromium
# version, and the daily base refresh validates and releases each update.
RUN apk add --no-cache python3 py3-pip su-exec \
      chromium chromium-chromedriver \
  && addgroup -S mcp-capability-bridge \
  && adduser -S -D -H -h /data -G mcp-capability-bridge -u 1000 mcp-capability-bridge

COPY requirements.txt /app/requirements.txt
RUN python3 -m pip install --break-system-packages --disable-pip-version-check \
  --no-cache-dir --requirement /app/requirements.txt

COPY src /app/src
COPY icon.png /app/icon.png
COPY logo.png /app/logo.png
COPY run.sh /run.sh
RUN chmod 755 /run.sh

WORKDIR /app
CMD [ "/run.sh" ]
