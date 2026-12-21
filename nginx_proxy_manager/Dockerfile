ARG NPM_VERSION="2.17.1"
# Multi-architecture index digest of the official image, written by the update
# workflow as "@sha256:<hex>". Empty only until that workflow first pins it.
ARG NPM_DIGEST="@sha256:d2af7b6fd844a03d20a4db93d0ec78391d66a87d71682ea84865bbb2493ad7de"
FROM docker.io/jc21/nginx-proxy-manager:${NPM_VERSION}${NPM_DIGEST}

ARG BUILD_VERSION="2.17.1-4"
ARG BUILD_ARCH

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}" \
  org.opencontainers.image.title="Nginx Proxy Manager for Home Assistant" \
  org.opencontainers.image.description="Official Nginx Proxy Manager packaged as a Home Assistant app" \
  org.opencontainers.image.source="https://github.com/tlamoureux24/haos_apps" \
  org.opencontainers.image.url="https://github.com/tlamoureux24/haos_apps/tree/main/nginx_proxy_manager" \
  org.opencontainers.image.licenses="MIT"

ENV HA_APP_VERSION="${BUILD_VERSION}"

COPY entrypoint.sh /usr/local/bin/ha-npm-entrypoint
COPY npm_info_loop.sh /usr/local/bin/ha-npm-info-loop
COPY npm_info.js /usr/local/lib/ha-npm-info/npm_info.js

RUN chmod 755 /usr/local/bin/ha-npm-entrypoint /usr/local/bin/ha-npm-info-loop \
  && rm -rf /etc/letsencrypt /var/lib/logrotate \
  && ln -s /data/letsencrypt /etc/letsencrypt \
  && ln -s /data/logrotate /var/lib/logrotate

ENTRYPOINT [ "/usr/local/bin/ha-npm-entrypoint" ]
