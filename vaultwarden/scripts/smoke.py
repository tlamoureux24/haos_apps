#!/usr/bin/env python3
"""Exercise a built Vaultwarden App image, optionally upgrading from an older one.

Usage: smoke.py NEW_IMAGE [OLD_IMAGE]
With OLD_IMAGE, the account is created there and must survive the upgrade.
Set CONTAINER_ENGINE=podman to run locally.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import pathlib
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

ENGINE = os.environ.get("CONTAINER_ENGINE", "docker")
# A distinct port also isolates parallel runs from each other.
PORT = int(os.environ.get("SMOKE_PORT", "17277"))
NAME = f"ha-vaultwarden-smoke-{PORT}"
BASE = f"https://127.0.0.1:{PORT}"
EMAIL = "smoke@example.test"
PASSWORD_HASH = base64.b64encode(hashlib.sha256(b"smoke-only").digest()).decode()
BLOB = base64.b64encode(b"0" * 32).decode()
IV = base64.b64encode(b"0" * 16).decode()
ENCRYPTED = f"2.{IV}|{BLOB}|{BLOB}"
TLS = ssl._create_unverified_context()  # noqa: S323 - throwaway local certificate


def engine(*args: str, check: bool = True, stdin: str | None = None) -> str:
    result = subprocess.run(
        [ENGINE, *args], text=True, input=stdin, capture_output=True, check=False
    )
    if check and result.returncode:
        raise RuntimeError(f"{ENGINE} {args[0]} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def request(path: str, data: object = None, form: bool = False,
            token: str | None = None) -> tuple[int, str]:
    headers = {"Device-Type": "8", "Bitwarden-Client-Version": "2026.12.0"}
    body = None
    if data is not None:
        body = (urllib.parse.urlencode(data) if form else json.dumps(data)).encode()
        headers["Content-Type"] = (
            "application/x-www-form-urlencoded" if form else "application/json"
        )
    if token:
        headers["Authorization"] = f"Bearer {token}"
    call = urllib.request.Request(BASE + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(call, context=TLS, timeout=10) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(errors="replace")


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)
    print(f"ok: {message}")


def make_certificate(folder: pathlib.Path, algorithm: list[str]) -> str:
    subprocess.run(
        ["openssl", "req", "-x509", "-nodes", "-days", "2", "-subj", "/CN=localhost",
         *algorithm, "-keyout", str(folder / "privkey.pem"),
         "-out", str(folder / "fullchain.pem")],
        check=True, capture_output=True,
    )
    pem = (folder / "fullchain.pem").read_text(encoding="ascii")
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


def served_certificate() -> str:
    pem = ssl.get_server_certificate(("127.0.0.1", PORT), timeout=10)
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


def write_options(image: str, **changes: object) -> None:
    options = {
        "domain": f"https://localhost:{PORT}", "certfile": "fullchain.pem",
        "keyfile": "privkey.pem", "signups_allowed": False, **changes,
    }
    engine("run", "--rm", "--interactive", "--volume", f"{NAME}:/data",
           "--entrypoint", "sh", image, "-c",
           "umask 077; cat > /data/options.json", stdin=json.dumps(options))


def install_certificates(image: str, certs: pathlib.Path) -> None:
    """Store the pair as Home Assistant does: owned by root, key unreadable by others.

    A bind mount would keep the uid of the CI user, which the container root
    cannot bypass without the dac_override capability that the App never gets.
    """
    for name in ("fullchain.pem", "privkey.pem"):
        engine("run", "--rm", "--interactive", "--volume", f"{NAME}-ssl:/ssl",
               "--entrypoint", "sh", image, "-c", f"umask 077; cat > /ssl/{name}",
               stdin=(certs / name).read_text(encoding="ascii"))


def start(image: str) -> None:
    engine("rm", "--force", NAME, check=False)
    engine("run", "--detach", "--name", NAME, "--publish", f"127.0.0.1:{PORT}:7277",
           "--cap-drop", "ALL", "--cap-add", "CHOWN", "--cap-add", "KILL",
           "--cap-add", "SETGID", "--cap-add", "SETUID", "--tmpfs", "/tmp",
           "--env", "CERT_CHECK_SECONDS=5", "--volume", f"{NAME}:/data",
           "--volume", f"{NAME}-ssl:/ssl:ro", image)
    wait_alive()


def wait_alive() -> None:
    for _ in range(60):
        try:
            if request("/alive")[0] == 200:
                return
        except OSError:
            pass
        if engine("inspect", "--format", "{{.State.Running}}", NAME) != "true":
            raise RuntimeError("container stopped during startup")
        time.sleep(1)
    raise RuntimeError("Vaultwarden did not become ready")


def refused(image: str, reason: str) -> bool:
    result = subprocess.run(
        [ENGINE, "run", "--rm", "--name", f"{NAME}-refused", "--tmpfs", "/tmp",
         "--volume", f"{NAME}:/data", "--volume", f"{NAME}-ssl:/ssl:ro", image],
        text=True, capture_output=True, timeout=30, check=False,
    )
    return result.returncode != 0 and reason in result.stdout


def register(email: str) -> tuple[int, str]:
    """Follow the two-step registration used by the official clients."""
    status, body = request("/identity/accounts/register/send-verification-email",
                           {"email": email, "name": "Smoke"})
    if status != 200:
        return status, body
    token = body.strip().strip('"')
    return request("/identity/accounts/register/finish", {
        "email": email, "emailVerificationToken": token,
        "masterPasswordHash": PASSWORD_HASH, "masterPasswordHint": None,
        "userSymmetricKey": ENCRYPTED, "kdf": 0, "kdfIterations": 600000,
        "userAsymmetricKeys": {"publicKey": BLOB, "encryptedPrivateKey": ENCRYPTED},
    })


def login() -> str:
    status, body = request("/identity/connect/token", {
        "grant_type": "password", "username": EMAIL, "password": PASSWORD_HASH,
        "scope": "api offline_access", "client_id": "web", "deviceType": "9",
        "deviceIdentifier": "6f1c7a52-4a3e-4b55-9a39-0f5d3c1d7277",
        "deviceName": "smoke",
    }, form=True)
    if status != 200:
        raise RuntimeError(f"login failed ({status}): {body[:500]}")
    return json.loads(body)["access_token"]


def sync() -> dict:
    status, body = request("/api/sync", token=login())
    if status != 200:
        raise RuntimeError(f"sync failed ({status}): {body[:500]}")
    return json.loads(body)


def item_ids() -> list[str]:
    return [cipher["id"] for cipher in sync()["ciphers"]]


def run(new: str, old: str | None, certs: pathlib.Path) -> None:
    first_certificate = make_certificate(certs, ["-newkey", "rsa:2048"])
    install_certificates(new, certs)

    write_options(new, domain="")
    expect(refused(new, "ERROR: Set domain"), "an empty domain is refused")
    write_options(new, certfile="../data/options.json")
    expect(refused(new, "ERROR: certfile must be"), "a certificate path outside ssl is refused")

    first = old or new
    write_options(first, signups_allowed=True)
    start(first)
    status, body = register(EMAIL)
    expect(status == 200, f"account creation works when enabled ({status} {body[:300]})")
    status, body = request("/api/ciphers", {
        "type": 1, "name": ENCRYPTED, "login": {},
        "encryptedFor": sync()["profile"]["id"],
    }, token=login())
    expect(status == 200, f"a vault item can be stored ({status} {body[:80]})")
    before = item_ids()
    expect(len(before) == 1, "the vault item is synchronized")

    write_options(new)
    start(new)
    expect(item_ids() == before,
           "account and item survive " + ("the upgrade" if old else "a restart"))
    status, _ = register("second@example.test")
    expect(status >= 400, "account creation is refused by default")
    status, body = request("/admin")
    expect("token" not in body.lower() or status >= 400, f"no admin login page ({status})")
    expect(request("/")[0] == 200, "the web vault is served")
    expect(served_certificate() == first_certificate, "the RSA certificate is served")

    owners = engine("exec", NAME, "sh", "-c",
                    "for p in /proc/[0-9]*; do [ \"$(cat $p/comm)\" = vaultwarden ] "
                    "&& awk '/^Uid:/ {print $2}' $p/status; done; true")
    expect(owners == "7277", f"Vaultwarden runs as its own account ({owners})")
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/alive", timeout=5)
        plaintext = True
    except Exception:  # any failure means HTTP is not served
        plaintext = False
    expect(not plaintext, "plain HTTP is not served")

    # A half-renewed pair must not interrupt the service.
    good_key = (certs / "privkey.pem").read_bytes()
    renewed = make_certificate(
        certs, ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1"])
    new_key = (certs / "privkey.pem").read_bytes()
    (certs / "privkey.pem").write_bytes(good_key)
    install_certificates(new, certs)
    time.sleep(12)
    expect(served_certificate() == first_certificate, "a mismatched pair is ignored")
    (certs / "privkey.pem").write_bytes(new_key)
    install_certificates(new, certs)
    for _ in range(30):
        time.sleep(1)
        try:
            if served_certificate() == renewed:
                break
        except OSError:
            continue
    expect(served_certificate() == renewed, "a renewed EC certificate loads by itself")
    expect(item_ids() == before, "the vault is intact after certificate renewal")

    started = time.monotonic()
    engine("stop", "--time", "20", NAME)
    code = engine("inspect", "--format", "{{.State.ExitCode}}", NAME)
    expect(code == "0" and time.monotonic() - started < 15, f"clean stop (exit {code})")


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="vaultwarden-smoke-") as folder:
        certs = pathlib.Path(folder)
        try:
            run(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None, certs)
        except Exception:
            print(engine("logs", NAME, check=False), file=sys.stderr)
            raise
        finally:
            engine("rm", "--force", NAME, f"{NAME}-refused", check=False)
            engine("volume", "rm", "--force", NAME, f"{NAME}-ssl", check=False)
    print("Vaultwarden smoke test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
