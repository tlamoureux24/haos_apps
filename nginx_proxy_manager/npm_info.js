#!/usr/bin/env node
// Publish what the Security Watch app needs to know about this NPM instance in
// /share/security_watch/npm_info.json:
//   - the NPM, OpenResty and nginx versions and the compiled modules;
//   - which nginx features the running configuration actually uses
//     (directive names, `on`/`off` switches, listen parameters, variable names).
//
// Only names and on/off switches are published, never directive values:
// certificates paths, upstream addresses, headers or custom snippets stay
// private.
//
// It must never prevent NPM from working: every failure is reported in the
// "error" fields of the file and in the log, and the caller ignores the exit
// code. Security Watch reads a missing or failed fact as "assume exposed".
"use strict";

const childProcess = require("child_process");
const fs = require("fs");
const path = require("path");

const OUTPUT_DIR = "/share/security_watch";
const OUTPUT_FILE = path.join(OUTPUT_DIR, "npm_info.json");
const SCHEMA_VERSION = 1;
const SWITCH_VALUES = new Set(["on", "off"]);
const LISTEN_PARAMETER = /^[a-z_]+$/;
const VARIABLE = /\$([A-Za-z_][A-Za-z0-9_]*)/g;
// Blocks whose entries are data (MIME types, map keys, addresses), not
// directives: only the block name is published.
const DATA_BLOCKS = new Set(["types", "map", "geo", "split_clients", "charset_map", "match"]);

function localIsoTimestamp(date = new Date()) {
  const offsetMinutes = -date.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? "+" : "-";
  const abs = Math.abs(offsetMinutes);
  const pad = (value, size = 2) => String(value).padStart(size, "0");
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}` +
    `${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`
  );
}

function log(level, message) {
  const stream = level === "INFO" ? process.stdout : process.stderr;
  stream.write(`${localIsoTimestamp()} [NPM info] ${level}: ${message}\n`);
}

// "--add-module=../headers-more-nginx-module-0.42" -> name and version.
function splitVersionedName(base) {
  const match = /^(.*?)-(v?\d[\w.]*)$/.exec(base);
  return match ? { name: match[1], version: match[2] } : { name: base, version: null };
}

// Normalise built-in modules to their nginx source names, as advisories cite
// them ("ngx_http_mp4_module"). "--with-mail" and "--with-stream" enable the
// ngx_mail_module and ngx_stream_module families.
function builtinModuleName(option) {
  const name = option.replace(/^--with-/, "");
  if (name.endsWith("_module")) {
    return `ngx_${name}`;
  }
  if (name === "mail" || name === "stream") {
    return `ngx_${name}_module`;
  }
  return null;
}

function parseNginxV(output) {
  const versionMatch = /^nginx version: openresty\/(\d+\.\d+\.\d+\.\d+)\s*$/m.exec(output);
  if (!versionMatch) {
    throw new Error("OpenResty version not found in nginx -V output");
  }
  const openrestyVersion = versionMatch[1];
  // OpenResty X.Y.Z.N bundles the nginx core X.Y.Z: the binary itself only
  // reports the OpenResty version.
  const nginxVersion = openrestyVersion.split(".").slice(0, 3).join(".");

  const argsMatch = /^configure arguments: (.*)$/m.exec(output);
  if (!argsMatch) {
    throw new Error("configure arguments not found in nginx -V output");
  }
  const builtin = new Set();
  const added = [];
  const dynamic = [];
  for (const argument of argsMatch[1].trim().split(/\s+/)) {
    if (argument.startsWith("--with-") && !argument.includes("=")) {
      const name = builtinModuleName(argument);
      if (name) {
        builtin.add(name);
      }
    } else if (argument.startsWith("--add-module=")) {
      added.push(splitVersionedName(path.basename(argument.slice("--add-module=".length))));
    } else if (argument.startsWith("--add-dynamic-module=")) {
      dynamic.push(splitVersionedName(path.basename(argument.slice("--add-dynamic-module=".length))));
    }
  }
  return {
    openresty_version: openrestyVersion,
    nginx_version: nginxVersion,
    modules: { builtin: [...builtin].sort(), added, dynamic },
  };
}

// Split an nginx configuration into tokens. Quoted strings stay one token;
// comments are dropped. "{", "}" and ";" are tokens of their own.
function tokenize(text) {
  const tokens = [];
  let index = 0;
  while (index < text.length) {
    const char = text[index];
    if (/\s/.test(char)) {
      index += 1;
    } else if (char === "#") {
      while (index < text.length && text[index] !== "\n") {
        index += 1;
      }
    } else if (char === "{" || char === "}" || char === ";") {
      tokens.push(char);
      index += 1;
    } else if (char === '"' || char === "'") {
      let value = "";
      index += 1;
      while (index < text.length && text[index] !== char) {
        if (text[index] === "\\" && index + 1 < text.length) {
          index += 1;
        }
        value += text[index];
        index += 1;
      }
      index += 1;
      tokens.push({ quoted: value });
    } else {
      let value = "";
      while (index < text.length && !/[\s{};]/.test(text[index])) {
        if (text[index] === "\\" && index + 1 < text.length) {
          value += text[index];
          index += 1;
        }
        value += text[index];
        index += 1;
      }
      tokens.push(value);
    }
  }
  return tokens;
}

function tokenText(token) {
  return typeof token === "string" ? token : token.quoted;
}

// nginx -T prints "# configuration file /data/nginx/<kind>/<id>.conf:" before
// each file. NPM writes one file per enabled host, by kind (proxy_host, stream,
// redirection_host, dead_host): count them. NPM's default "stream {}" block is
// empty, so only these files tell whether streams are really used.
function countNpmHosts(text) {
  const counts = {};
  for (const match of text.matchAll(/^# configuration file \/data\/nginx\/([a-z_]+)\/[^/\n]+\.conf:$/gm)) {
    counts[match[1]] = (counts[match[1]] || 0) + 1;
  }
  return counts;
}

// Reduce the effective configuration (`nginx -T`) to the names Security Watch
// needs. Lua blocks ("*_by_lua_block { ... }") contain Lua, not nginx syntax:
// their body is skipped.
function summarizeConfig(text) {
  const tokens = tokenize(text);
  const directives = {};
  const blocks = new Set();
  const listenParameters = new Set();
  const variables = new Set();
  let statement = [];

  const record = (words) => {
    const name = tokenText(words[0]);
    const args = words.slice(1).map(tokenText);
    const values = directives[name] || (directives[name] = new Set());
    values.add(args.length === 1 && SWITCH_VALUES.has(args[0]) ? args[0] : "*");
    if (name === "listen") {
      for (const arg of args.slice(1)) {
        if (LISTEN_PARAMETER.test(arg)) {
          listenParameters.add(arg);
        }
      }
    }
    for (const arg of args) {
      for (const match of arg.matchAll(VARIABLE)) {
        variables.add(match[1]);
      }
    }
  };

  for (let index = 0; index < tokens.length; index += 1) {
    const token = tokens[index];
    if (token === ";") {
      if (statement.length) {
        record(statement);
      }
      statement = [];
    } else if (token === "{") {
      if (statement.length) {
        const name = tokenText(statement[0]);
        blocks.add(name);
        record(statement);
        if (name.endsWith("_by_lua_block") || DATA_BLOCKS.has(name)) {
          let depth = 1;
          while (depth > 0 && index + 1 < tokens.length) {
            index += 1;
            if (tokens[index] === "{") depth += 1;
            if (tokens[index] === "}") depth -= 1;
          }
        }
      }
      statement = [];
    } else if (token === "}") {
      statement = [];
    } else {
      statement.push(token);
    }
  }

  const sortedDirectives = {};
  for (const name of Object.keys(directives).sort()) {
    sortedDirectives[name] = [...directives[name]].sort();
  }
  return {
    directives: sortedDirectives,
    blocks: [...blocks].sort(),
    npm_hosts: countNpmHosts(text),
    listen_parameters: [...listenParameters].sort(),
    variables: [...variables].sort(),
  };
}

function run(command, args) {
  const result = childProcess.spawnSync(command, args, {
    encoding: "utf8",
    timeout: 30000,
    maxBuffer: 64 * 1024 * 1024,
  });
  if (result.error) {
    throw result.error;
  }
  return result;
}

function readNpmVersion() {
  try {
    const packageJson = JSON.parse(fs.readFileSync("/app/package.json", "utf8"));
    if (typeof packageJson.version === "string" && packageJson.version) {
      return packageJson.version;
    }
  } catch (err) {
    log("WARNING", `Cannot read /app/package.json: ${err.message}`);
  }
  return null;
}

function collect() {
  const info = {
    schema_version: SCHEMA_VERSION,
    generated_at: localIsoTimestamp(),
    app_version: process.env.HA_APP_VERSION || null,
    npm_version: readNpmVersion(),
    openresty_version: null,
    nginx_version: null,
    modules: null,
    build_error: null,
    config: null,
    config_error: null,
  };
  try {
    // nginx -V prints to stderr.
    const result = run("nginx", ["-V"]);
    if (result.status !== 0) {
      throw new Error(`nginx -V exited with status ${result.status}`);
    }
    Object.assign(info, parseNginxV(`${result.stdout || ""}${result.stderr || ""}`));
  } catch (err) {
    info.build_error = err.message;
  }
  try {
    // nginx -T tests the configuration and dumps every file it loads.
    const result = run("nginx", ["-T", "-q"]);
    if (result.status !== 0) {
      throw new Error(`nginx -T exited with status ${result.status}`);
    }
    info.config = summarizeConfig(result.stdout || "");
  } catch (err) {
    info.config_error = err.message;
  }
  return info;
}

function write(info) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true, mode: 0o755 });
  const temporary = `${OUTPUT_FILE}.${process.pid}.tmp`;
  fs.writeFileSync(temporary, `${JSON.stringify(info, null, 2)}\n`, { mode: 0o644 });
  fs.renameSync(temporary, OUTPUT_FILE);
}

// The file is rewritten every few minutes to prove it is fresh; the log only
// reports a change of its content.
function unchanged(info) {
  try {
    const previous = JSON.parse(fs.readFileSync(OUTPUT_FILE, "utf8"));
    const strip = ({ generated_at: _ignored, ...rest }) => JSON.stringify(rest);
    return strip(previous) === strip(info);
  } catch (_err) {
    return false;
  }
}

function main() {
  if (!fs.existsSync("/share")) {
    log("WARNING", "/share is not mounted: npm_info.json not written");
    return 1;
  }
  const info = collect();
  const quiet = unchanged(info);
  try {
    write(info);
  } catch (err) {
    log("ERROR", `Cannot write ${OUTPUT_FILE}: ${err.message}`);
    return 1;
  }
  if (info.build_error || info.config_error) {
    for (const field of ["build_error", "config_error"]) {
      if (info[field] && !quiet) {
        log("ERROR", `${OUTPUT_FILE} written with ${field}: ${info[field]}`);
      }
    }
    return 1;
  }
  if (quiet) {
    return 0;
  }
  const http2 = (info.config.directives.http2 || []).includes("on") ? "on" : "off";
  log(
    "INFO",
    `${OUTPUT_FILE} written: NPM ${info.npm_version}, OpenResty ${info.openresty_version}, ` +
      `nginx ${info.nginx_version}, HTTP/2 ${http2}`,
  );
  return 0;
}

if (require.main === module) {
  process.exitCode = main();
}

module.exports = { parseNginxV, builtinModuleName, splitVersionedName, summarizeConfig, tokenize, countNpmHosts };
