// Unit tests for npm_info.js: node --test nginx_proxy_manager/tests/test_npm_info.js
"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const info = require("../npm_info.js");

const NGINX_V = `nginx version: openresty/1.31.9.1
built with OpenSSL 3.5.4 30 Sep 2025
configure arguments: --prefix=/etc/nginx --with-http_v2_module --with-http_v3_module --with-stream --with-threads --add-module=../headers-more-nginx-module-0.42 --add-dynamic-module=/tmp/ngx_brotli`;

test("nginx -V gives versions and modules", () => {
  const result = info.parseNginxV(NGINX_V);
  assert.equal(result.openresty_version, "1.31.9.1");
  assert.equal(result.nginx_version, "1.31.9");
  assert.deepEqual(result.modules.builtin, ["ngx_http_v2_module", "ngx_http_v3_module", "ngx_stream_module"]);
  assert.deepEqual(result.modules.added, [{ name: "headers-more-nginx-module", version: "0.42" }]);
  assert.deepEqual(result.modules.dynamic, [{ name: "ngx_brotli", version: null }]);
  assert.throws(() => info.parseNginxV("nginx version: nginx/1.27.0"));
});

test("nginx -T is reduced to names and switches only", () => {
  const config = info.summarizeConfig(`# configuration file /etc/nginx/nginx.conf:
user root; # a comment with http2 on;
http {
  map $http_upgrade $connection { default "secret-value"; }
  types { text/html html; }
  server {
    listen 443 ssl;
    http2 on;
    set $token "a;b{c}";
    access_by_lua_block { if x then y() end }
    location / { proxy_pass http://192.168.1.15:8123; }
  }
}
# configuration file /data/nginx/proxy_host/1.conf:
server { listen 443 ssl proxy_protocol; http2 off; }
# configuration file /data/nginx/stream/3.conf:
server { listen 9000; }`);
  assert.deepEqual(config.directives.http2, ["off", "on"]);
  assert.deepEqual(config.directives.proxy_pass, ["*"]);
  assert.deepEqual(config.listen_parameters, ["proxy_protocol", "ssl"]);
  assert.deepEqual(config.npm_hosts, { proxy_host: 1, stream: 1 });
  assert.deepEqual(config.variables, ["connection", "http_upgrade", "token"]);
  assert.ok(config.blocks.includes("access_by_lua_block"));
  const published = JSON.stringify(config);
  for (const secret of ["secret-value", "192.168.1.15", "text/html", "default", "then"]) {
    assert.ok(!published.includes(secret), `${secret} must not be published`);
  }
});
