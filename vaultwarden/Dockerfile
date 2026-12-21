ARG VAULTWARDEN_VERSION="1.38.0"
FROM docker.io/vaultwarden/server:${VAULTWARDEN_VERSION}-alpine

ARG VAULTWARDEN_VERSION
ARG BUILD_VERSION="1.38.0-1"
ARG BUILD_ARCH

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}" \
  org.opencontainers.image.title="Vaultwarden Home Assistant App" \
  org.opencontainers.image.description="Official Vaultwarden packaged as a Home Assistant app" \
  org.opencontainers.image.source="https://github.com/tlamoureux24/haos_apps" \
  org.opencontainers.image.version="${BUILD_VERSION}" \
  org.opencontainers.image.licenses="AGPL-3.0-only"

# The numeric identity is fixed: it owns the persistent vault across rebuilds.
RUN apk add --no-cache jq su-exec \
  && addgroup -S -g 7277 vaultwarden \
  && adduser -S -D -H -u 7277 -G vaultwarden -s /sbin/nologin vaultwarden

COPY run.sh /run.sh
RUN chmod 755 /run.sh

EXPOSE 7277

HEALTHCHECK --interval=60s --timeout=10s --start-period=30s \
  CMD ["curl", "--insecure", "--fail", "--silent", "--show-error", "--output", "/dev/null", "https://127.0.0.1:7277/alive"]

ENTRYPOINT ["/run.sh"]
CMD []
