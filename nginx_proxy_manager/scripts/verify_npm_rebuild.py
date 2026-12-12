#!/usr/bin/env python3
"""Decide whether a moved NPM release tag is a plain upstream rebuild.

Upstream sometimes pushes a released tag of jc21/nginx-proxy-manager again,
for example after rebuilding its nginx-full base image. The update workflow
must never follow a moved tag blindly, so this script only accepts the new
digest when the registry content itself shows a rebuild of the same release:

- both images are built from the commit of the upstream GitHub tag, with the
  same Dockerfile and the same kinds of build dependencies (BuildKit
  provenance, which is unsigned and therefore only a consistency check);
- for amd64 and arm64, the new image starts with exactly the layers of an
  image published in nginxproxymanager/nginx-full, the base named by the
  provenance;
- every layer that NPM adds on top of that base contains the same files with
  the same content, mode and owner as in the pinned image, except build
  caches, logs and package-manager state listed in VOLATILE;
- the image configuration is unchanged, except NPM_BUILD_DATE and environment
  values inherited from the new base image.

Anything else fails closed and leaves the decision to a human. Only the Python
standard library is used. Every registry object is checked against its digest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tarfile
import urllib.parse
import urllib.request
from typing import Any, BinaryIO


NPM_REPOSITORY = "jc21/nginx-proxy-manager"
BASE_REPOSITORY = "nginxproxymanager/nginx-full"
SOURCE = "https://github.com/NginxProxyManager/nginx-proxy-manager.git"
GITHUB_REPOSITORY = "NginxProxyManager/nginx-proxy-manager"
ARCHITECTURES = ("amd64", "arm64")
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
INDEX_TYPES = (
    "application/vnd.oci.image.index.v1+json,"
    "application/vnd.docker.distribution.manifest.list.v2+json"
)
MANIFEST_TYPES = (
    "application/vnd.oci.image.manifest.v1+json,"
    "application/vnd.docker.distribution.manifest.v2+json"
)
PROVENANCE_TYPE = "https://slsa.dev/provenance/v1"

# Paths whose content legitimately changes when the same Dockerfile is built
# again: caches, logs, package-manager state and native-module build files.
# Application code, binaries and configuration are not listed and must match.
VOLATILE = re.compile(
    r"^(?:"
    r"tmp/.*"
    r"|root/\.cache/.*"
    r"|var/log/.*"
    r"|var/cache/.*"
    r"|var/lib/apt/.*"
    r"|var/lib/dpkg/.*"
    r"|etc/ld\.so\.cache"
    r"|etc/machine-id"
    r"|usr/lib/node_modules/npm/node_modules/node-gyp/gyp/pylib/(?:.+/)?__pycache__/[^/]+\.pyc"
    r"|usr/lib/node_modules/npm/node_modules/node-gyp/gyp/pylib/(?:.+/)?__pycache__"
    r"|app/node_modules/(?:@[^/]+/)?[^/]+/build/(?:Makefile|config\.gypi|[^/]+\.mk)"
    r")$"
)
# Files compared after normalisation instead of being skipped: only the
# "last password change" day of /etc/shadow may differ between two builds.
SHADOW = {"etc/shadow", "etc/shadow-"}
# Image environment variables that encode the build itself.
BUILD_ENV = {"NPM_BUILD_DATE"}


class RebuildRejected(Exception):
    """The moved tag cannot be accepted automatically."""


class _DropAuthorizationOnRedirect(urllib.request.HTTPRedirectHandler):
    """Never send the registry token to the blob storage host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            new.remove_header("Authorization")
        return new


_OPENER = urllib.request.build_opener(_DropAuthorizationOnRedirect)
_TOKENS: dict[str, str] = {}


def _open(url: str, headers: dict[str, str]) -> BinaryIO:
    request = urllib.request.Request(url, headers={"User-Agent": "haos-apps-npm-rebuild-check", **headers})
    return _OPENER.open(request, timeout=120)


def _token(repository: str) -> str:
    if repository not in _TOKENS:
        url = (
            "https://auth.docker.io/token?service=registry.docker.io&scope="
            + urllib.parse.quote(f"repository:{repository}:pull")
        )
        with _open(url, {}) as response:
            _TOKENS[repository] = json.load(response)["token"]
    return _TOKENS[repository]


def _registry(repository: str, path: str, accept: str) -> BinaryIO:
    return _open(
        f"https://registry-1.docker.io/v2/{repository}/{path}",
        {"Authorization": f"Bearer {_token(repository)}", "Accept": accept},
    )


def _verified_json(repository: str, kind: str, digest: str, accept: str) -> dict[str, Any]:
    if not DIGEST.fullmatch(digest):
        raise RebuildRejected(f"invalid digest {digest!r}")
    with _registry(repository, f"{kind}/{digest}", accept) as response:
        data = response.read()
    if "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise RebuildRejected(f"{repository} {kind} {digest} does not match its digest")
    return json.loads(data)


def index(repository: str, digest: str) -> dict[str, Any]:
    return _verified_json(repository, "manifests", digest, INDEX_TYPES)


def manifest(repository: str, digest: str) -> dict[str, Any]:
    return _verified_json(repository, "manifests", digest, MANIFEST_TYPES)


def blob_json(repository: str, digest: str) -> dict[str, Any]:
    return _verified_json(repository, "blobs", digest, "*/*")


class _HashingReader:
    def __init__(self, raw: BinaryIO) -> None:
        self.raw = raw
        self.sha = hashlib.sha256()

    def read(self, size: int = -1) -> bytes:
        data = self.raw.read(size)
        self.sha.update(data)
        return data


def normalise_shadow(content: bytes) -> bytes:
    lines = []
    for line in content.decode("utf-8", "replace").splitlines():
        fields = line.split(":")
        if len(fields) >= 3:
            fields[2] = ""
        lines.append(":".join(fields))
    return "\n".join(lines).encode()


def layer_files(repository: str, digest: str) -> dict[str, tuple[Any, ...]]:
    """Map each path of a layer to its type, mode, owner, link and content hash."""
    files: dict[str, tuple[Any, ...]] = {}
    with _registry(repository, f"blobs/{digest}", "*/*") as response:
        reader = _HashingReader(response)
        with tarfile.open(fileobj=reader, mode="r|*") as archive:  # type: ignore[call-overload]
            for member in archive:
                name = member.name.removeprefix("./").lstrip("/")
                content_hash = None
                if member.isfile():
                    extracted = archive.extractfile(member)
                    assert extracted is not None
                    content = extracted.read()
                    if name in SHADOW:
                        content = normalise_shadow(content)
                    content_hash = hashlib.sha256(content).hexdigest()
                files[name] = (member.type, member.mode, member.uid, member.gid, member.linkname, content_hash)
        while reader.read(1 << 20):
            pass
    if "sha256:" + reader.sha.hexdigest() != digest:
        raise RebuildRejected(f"{repository} layer {digest} does not match its digest")
    return files


def unexpected_changes(old: dict[str, tuple[Any, ...]], new: dict[str, tuple[Any, ...]]) -> tuple[list[str], int]:
    changed = sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))
    unexpected = [path for path in changed if not VOLATILE.fullmatch(path)]
    return unexpected, len(changed) - len(unexpected)


def parse_env(config: dict[str, Any]) -> dict[str, str]:
    return dict(item.split("=", 1) for item in config.get("config", {}).get("Env") or [])


def env_changes(old: dict[str, Any], new: dict[str, Any], base: dict[str, Any]) -> dict[str, list[str | None]]:
    old_env, new_env, base_env = parse_env(old), parse_env(new), parse_env(base)
    changes: dict[str, list[str | None]] = {}
    for key in sorted(old_env.keys() | new_env.keys()):
        before, after = old_env.get(key), new_env.get(key)
        if before == after:
            continue
        if key not in BUILD_ENV and (after is None or base_env.get(key) != after):
            raise RebuildRejected(f"environment variable {key} changed and does not come from the new base image")
        if key not in BUILD_ENV:
            changes[key] = [before, after]
    return changes


def check_config(old: dict[str, Any], new: dict[str, Any]) -> None:
    for key in ("architecture", "os", "variant"):
        if old.get(key) != new.get(key):
            raise RebuildRejected(f"image {key} changed")
    keys = ("Entrypoint", "Cmd", "WorkingDir", "User", "ExposedPorts", "Volumes", "StopSignal", "Labels", "Shell")
    for key in keys:
        if old.get("config", {}).get(key) != new.get("config", {}).get(key):
            raise RebuildRejected(f"image configuration {key} changed")


def platform_digest(image_index: dict[str, Any], architecture: str) -> str:
    matches = [
        entry["digest"]
        for entry in image_index.get("manifests", [])
        if entry.get("platform", {}).get("os") == "linux" and entry["platform"].get("architecture") == architecture
    ]
    if len(matches) != 1:
        raise RebuildRejected(f"expected one linux/{architecture} image, found {len(matches)}")
    return matches[0]


def provenance(image_index: dict[str, Any], image_digest: str) -> dict[str, Any]:
    attestations = [
        entry["digest"]
        for entry in image_index.get("manifests", [])
        if (entry.get("annotations") or {}).get("vnd.docker.reference.type") == "attestation-manifest"
        and entry["annotations"].get("vnd.docker.reference.digest") == image_digest
    ]
    if len(attestations) != 1:
        raise RebuildRejected(f"no build provenance for {image_digest}")
    attestation = manifest(NPM_REPOSITORY, attestations[0])
    layers = [
        layer["digest"]
        for layer in attestation.get("layers", [])
        if (layer.get("annotations") or {}).get("in-toto.io/predicate-type") == PROVENANCE_TYPE
    ]
    if len(layers) != 1:
        raise RebuildRejected(f"no SLSA v1 provenance for {image_digest}")
    statement = blob_json(NPM_REPOSITORY, layers[0])
    if not any(subject.get("digest", {}).get("sha256") == image_digest[7:] for subject in statement.get("subject", [])):
        raise RebuildRejected(f"provenance subject does not name {image_digest}")
    definition = statement.get("predicate", {}).get("buildDefinition", {})
    parameters = definition.get("externalParameters", {})
    arguments = parameters.get("request", {}).get("root", {}).get("request", {}).get("args", {})
    dependencies: dict[str, str] = {}
    for dependency in definition.get("resolvedDependencies", []):
        uri = dependency.get("uri", "")
        name = uri.split("?", 1)[0]
        if not uri.startswith("pkg:docker/") or name in dependencies:
            raise RebuildRejected(f"unexpected build dependency {uri!r}")
        dependencies[name] = "sha256:" + dependency.get("digest", {}).get("sha256", "")
    return {
        "source": arguments.get("vcs:source"),
        "revision": arguments.get("vcs:revision"),
        "dockerfile": [
            parameters.get("configSource", {}).get("path"),
            arguments.get("vcs:localdir:dockerfile"),
            arguments.get("vcs:localdir:context"),
        ],
        "dependencies": dependencies,
    }


def tag_commit(version: str) -> str:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/git/ref/tags/v{version}"
    with _open(url, headers) as response:
        target = json.load(response)["object"]
    if target["type"] == "tag":
        with _open(f"https://api.github.com/repos/{GITHUB_REPOSITORY}/git/tags/{target['sha']}", headers) as response:
            target = json.load(response)["object"]
    if target["type"] != "commit":
        raise RebuildRejected(f"tag v{version} does not point to a commit")
    return str(target["sha"])


def base_dependency(dependencies: dict[str, str]) -> str:
    matches = [digest for name, digest in dependencies.items() if name.startswith(f"pkg:docker/{BASE_REPOSITORY}@")]
    if len(matches) != 1:
        raise RebuildRejected(f"provenance does not name exactly one {BASE_REPOSITORY} base image")
    return matches[0]


def verify(version: str, old_digest: str, new_digest: str, log=print) -> dict[str, Any]:
    if not SEMVER.fullmatch(version):
        raise RebuildRejected(f"invalid version {version!r}")
    if old_digest == new_digest:
        raise RebuildRejected("the tag did not move")
    old_index, new_index = index(NPM_REPOSITORY, old_digest), index(NPM_REPOSITORY, new_digest)
    commit = tag_commit(version)
    log(f"Upstream tag v{version} is commit {commit}")
    evidence: dict[str, Any] = {
        "version": version,
        "old_digest": old_digest,
        "new_digest": new_digest,
        "source_commit": commit,
        "architectures": {},
    }

    for architecture in ARCHITECTURES:
        old_image, new_image = platform_digest(old_index, architecture), platform_digest(new_index, architecture)
        old_build, new_build = provenance(old_index, old_image), provenance(new_index, new_image)
        for build in (old_build, new_build):
            if build["source"] != SOURCE or build["revision"] != commit:
                raise RebuildRejected(
                    f"{architecture}: provenance source {build['source']}@{build['revision']} is not {SOURCE}@{commit}"
                )
        if old_build["dockerfile"] != new_build["dockerfile"]:
            raise RebuildRejected(f"{architecture}: the Dockerfile location changed")
        if old_build["dependencies"].keys() != new_build["dependencies"].keys():
            raise RebuildRejected(f"{architecture}: the build dependencies changed")

        old_base_index = base_dependency(old_build["dependencies"])
        new_base_index = base_dependency(new_build["dependencies"])
        base_index = index(BASE_REPOSITORY, new_base_index)
        base_manifest = manifest(BASE_REPOSITORY, platform_digest(base_index, architecture))
        base_config = blob_json(BASE_REPOSITORY, base_manifest["config"]["digest"])
        base_layers = [layer["digest"] for layer in base_manifest["layers"]]

        old_manifest, new_manifest = manifest(NPM_REPOSITORY, old_image), manifest(NPM_REPOSITORY, new_image)
        old_layers = [layer["digest"] for layer in old_manifest["layers"]]
        new_layers = [layer["digest"] for layer in new_manifest["layers"]]
        if new_layers[: len(base_layers)] != base_layers:
            raise RebuildRejected(f"{architecture}: the new image is not built on {BASE_REPOSITORY}@{new_base_index}")
        if len(old_layers) != len(new_layers):
            raise RebuildRejected(f"{architecture}: the number of layers changed ({len(old_layers)} -> {len(new_layers)})")

        old_config = blob_json(NPM_REPOSITORY, old_manifest["config"]["digest"])
        new_config = blob_json(NPM_REPOSITORY, new_manifest["config"]["digest"])
        check_config(old_config, new_config)
        changed_env = env_changes(old_config, new_config, base_config)

        compared = volatile = 0
        for position in range(len(base_layers), len(new_layers)):
            if old_layers[position] == new_layers[position]:
                continue
            old_files = layer_files(NPM_REPOSITORY, old_layers[position])
            new_files = layer_files(NPM_REPOSITORY, new_layers[position])
            unexpected, skipped = unexpected_changes(old_files, new_files)
            if unexpected:
                shown = ", ".join(unexpected[:10])
                raise RebuildRejected(
                    f"{architecture}: layer {position} changed {len(unexpected)} application file(s): {shown}"
                )
            compared += len(new_files)
            volatile += skipped
        log(
            f"{architecture}: same source and application files; base {old_base_index[:19]} -> "
            f"{new_base_index[:19]}; {compared} files compared, {volatile} cache/log/state differences"
        )
        evidence["architectures"][architecture] = {
            "old_base": old_base_index,
            "new_base": new_base_index,
            "env_changes": changed_env,
            "files_compared": compared,
            "volatile_differences": volatile,
        }

    bases = {(item["old_base"], item["new_base"]) for item in evidence["architectures"].values()}
    envs = {json.dumps(item["env_changes"], sort_keys=True) for item in evidence["architectures"].values()}
    if len(bases) != 1 or len(envs) != 1:
        raise RebuildRejected("architectures disagree on the base image or its environment changes")
    evidence["old_base"], evidence["new_base"] = bases.pop()
    evidence["env_changes"] = json.loads(envs.pop())
    return evidence


def self_test() -> None:
    assert VOLATILE.fullmatch("tmp/yarn--1-0.1/node")
    assert VOLATILE.fullmatch("root/.cache/node-gyp/26.15.0/include/node/config.gypi")
    assert VOLATILE.fullmatch("app/node_modules/better-sqlite3/build/Makefile")
    assert VOLATILE.fullmatch("app/node_modules/@scope/native/build/config.gypi")
    assert not VOLATILE.fullmatch("app/node_modules/better-sqlite3/build/Release/better_sqlite3.node")
    assert not VOLATILE.fullmatch("app/index.js")
    assert not VOLATILE.fullmatch("etc/passwd")
    assert not VOLATILE.fullmatch("usr/bin/node")
    assert not VOLATILE.fullmatch("etc/shadow")
    assert normalise_shadow(b"root:*:20410:0:99999:7:::\n") == normalise_shadow(b"root:*:20432:0:99999:7:::")
    assert normalise_shadow(b"root:*:1:0:::::") != normalise_shadow(b"root:$6$x:1:0:::::")
    old = {"app/a.js": ("0", 0o644, 0, 0, "", "x"), "tmp/y": ("0", 0o644, 0, 0, "", "1")}
    new = {"app/a.js": ("0", 0o644, 0, 0, "", "x"), "tmp/z": ("0", 0o644, 0, 0, "", "2")}
    assert unexpected_changes(old, new) == ([], 2)
    new["app/a.js"] = ("0", 0o755, 0, 0, "", "x")
    assert unexpected_changes(old, new)[0] == ["app/a.js"]
    base = {"config": {"Env": ["OPENRESTY_VERSION=2"]}}
    assert env_changes(
        {"config": {"Env": ["OPENRESTY_VERSION=1", "NPM_BUILD_DATE=a"]}},
        {"config": {"Env": ["OPENRESTY_VERSION=2", "NPM_BUILD_DATE=b"]}},
        base,
    ) == {"OPENRESTY_VERSION": ["1", "2"]}
    try:
        env_changes({"config": {"Env": ["NODE_OPTIONS=a"]}}, {"config": {"Env": ["NODE_OPTIONS=b"]}}, base)
    except RebuildRejected:
        pass
    else:
        raise AssertionError("an environment change outside the base image must be rejected")
    print("verify_npm_rebuild self-test passed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true", help="run the offline checks and exit")
    parser.add_argument("version", nargs="?", help="pinned NPM version, e.g. 2.17.1")
    parser.add_argument("old_digest", nargs="?", help="pinned multi-architecture digest")
    parser.add_argument("new_digest", nargs="?", help="digest the tag points to now")
    parser.add_argument("--evidence", help="write the accepted evidence to this JSON file")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not (args.version and args.old_digest and args.new_digest):
        parser.error("version, old_digest and new_digest are required")
    try:
        evidence = verify(args.version, args.old_digest.removeprefix("@"), args.new_digest.removeprefix("@"))
    except RebuildRejected as error:
        print(f"Not a plain upstream rebuild: {error}", file=sys.stderr)
        return 1
    if args.evidence:
        with open(args.evidence, "w", encoding="utf-8") as handle:
            json.dump(evidence, handle, indent=2, sort_keys=True)
            handle.write("\n")
    print(f"NPM {args.version}: {args.new_digest} is a rebuild of {args.old_digest} from commit {evidence['source_commit']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
