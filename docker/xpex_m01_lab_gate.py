"""Loopback-only gate for the explicit M01 review deployment, not production."""
import hashlib
import hmac
import json
import re
import os
import secrets
import socket
import subprocess
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from xpex_m01_lab_import import LOCK, ZIP_SIZE, authorized, import_uploaded, receive_package, stage_target

COOKIE = "xpex_m01_lab"
TTL = 7200
ENTER = "/__xpex_lab_enter"
VERIFY = "/__xpex_lab_verify"
PAGE = b"""<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>XPeX Academy | Homologacao privada</title>
<style>body{background:#090d17;color:#e9f2ff;font:16px system-ui;display:grid;place-items:center;min-height:96vh}main{width:min(88%,400px);border:1px solid #34435e;border-radius:20px;padding:28px}input,button{display:block;box-sizing:border-box;width:100%;padding:13px;margin-top:12px;border-radius:8px}button{background:#f4a33d;color:#080c15;font-weight:bold;border:0}small{color:#b9c3d6}</style>
<main><small>XPeX SYSTEMS AI | ACESSO DE HOMOLOGACAO</small><h1>XPeX Academy</h1><p>Acesso exclusivo para revisao do Modulo 1.</p>
<form action="/__xpex_lab_enter" method="post">
<label for="code">Codigo de acesso</label><input id="code" name="code" type="password" required autocomplete="off" maxlength="128"><button>Entrar</button></form></main></html>"""


def sign(key: str, value: str) -> str:
    return hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()


def make_cookie(key: str, timestamp: int | None = None) -> str:
    expiry = (int(time.time()) if timestamp is None else timestamp) + TTL
    value = f"{expiry}.{secrets.token_hex(12)}"
    return f"{value}.{sign(key, value)}"


def verify_cookie(key: str, value: str, timestamp: int | None = None) -> bool:
    if len(value) > 150:
        return False
    now = int(time.time()) if timestamp is None else timestamp
    try:
        expiry, nonce, signature = value.split(".")
        if not (now < int(expiry) <= now + TTL and len(nonce) == 24 and len(signature) == 64):
            return False
        return hmac.compare_digest(signature, sign(key, f"{expiry}.{nonce}"))
    except (ValueError, TypeError):
        return False


class GateHandler(BaseHTTPRequestHandler):
    key: str = ""

    def log_message(self, format, *args):
        # Do not log authorization, cookies, request bodies, or access codes.
        return

    def respond(self, status: int, body: bytes = b"", headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == ENTER:
            self.respond(200, PAGE, {"Content-Type": "text/html; charset=utf-8"})
        elif self.path == "/__xpex_stage_health":
            try:
                stage_target()
                if os.getenv("XPEX_M01_IMPORT_ENABLE") != "1" or len(os.getenv("XPEX_M01_STAGE_OPERATOR_KEY", "")) < 32:
                    raise ValueError("Stage not configured")
                self.respond(200, b'{"mode":"stage","ready":true}', {"Content-Type": "application/json"})
            except ValueError:
                self.respond(503)
        elif self.path == "/__xpex_lab_ready":
            try:
                with socket.create_connection(("127.0.0.1", 6379), timeout=1) as redis:
                    redis.sendall(b"*1\r\n$4\r\nPING\r\n")
                    with redis.makefile("rb") as response:
                        pong = response.readline(16)
                self.respond(204 if hmac.compare_digest(pong, b"+PONG\r\n") else 503)
            except OSError:
                self.respond(503)
        elif self.path == VERIFY:
            try:
                cookie = SimpleCookie()
                cookie.load(self.headers.get("Cookie", ""))
                token = cookie[COOKIE].value if COOKIE in cookie else ""
                self.respond(204 if verify_cookie(self.key, token) else 403)
            except Exception:  # noqa: BLE001 - malformed headers must deny access
                self.respond(403)
        else:
            self.respond(404)

    def do_POST(self) -> None:
        if self.path == "/__xpex_lab_upload":
            self.do_upload()
            return
        if self.path == "/__xpex_lab_import":
            self.do_import()
            return
        if self.path == "/__xpex_lab_inspect":
            self.do_inspect()
            return
        if self.path == "/__xpex_lab_write_probe":
            self.do_write_probe()
            return
        if self.path != ENTER:
            self.respond(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 512 or self.headers.get_content_type() != "application/x-www-form-urlencoded":
                self.respond(400)
                return
            form = parse_qs(self.rfile.read(length).decode("utf-8"), max_num_fields=2)
            supplied = form.get("code", [""])[0]
        except (ValueError, UnicodeError):
            self.respond(400)
            return
        if not hmac.compare_digest(supplied.encode(), self.key.encode()):
            self.respond(403, b"Codigo invalido. Volte e tente novamente.")
            return
        value = make_cookie(self.key)
        self.respond(303, headers={
            "Location": "/",
            "Set-Cookie": f"{COOKIE}={value}; Max-Age={TTL}; Path=/; Secure; HttpOnly; SameSite=Strict",
        })


    def stage_authorized(self) -> bool:
        try:
            cookie = SimpleCookie()
            cookie.load(self.headers.get("Cookie", ""))
            token = cookie[COOKIE].value if COOKIE in cookie else ""
            return verify_cookie(self.key, token) and authorized(self.headers.get("X-XPeX-Stage-Key", ""))
        except Exception:  # noqa: BLE001
            return False

    def do_inspect(self) -> None:
        if not self.stage_authorized():
            self.respond(403)
            return
        if not LOCK.acquire(blocking=False):
            self.respond(409, b"IMPORT_BUSY")
            return
        try:
            if self.headers.get("Content-Length", "0") != "0":
                self.respond(400)
                return
            stage_target()
            proc = subprocess.run(
                ["/app/api/.venv/bin/python", "/app/xpex_m01_lab_inspect.py"],
                cwd="/app/api", env={**os.environ, "PYTHONPATH": "/app/api"},
                capture_output=True, timeout=40, check=False,
            )
            if proc.returncode or len(proc.stdout) > 8192:
                self.respond(409, b"INSPECTION_BLOCKED")
                return
            self.respond(200, proc.stdout, {"Content-Type": "application/json"})
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.respond(409, b"INSPECTION_BLOCKED")
        finally:
            LOCK.release()

    def do_write_probe(self) -> None:
        if not self.stage_authorized():
            self.respond(403)
            return
        if not LOCK.acquire(blocking=False):
            self.respond(409, b"IMPORT_BUSY")
            return
        try:
            if self.headers.get("Content-Length", "0") != "0":
                self.respond(400)
                return
            _, environment = stage_target()
            proc = subprocess.run(
                ["/app/api/.venv/bin/python", "/app/xpex_m01_lab_write_probe.py"],
                cwd="/app/api", env=environment, capture_output=True, timeout=65, check=False,
            )
            if len(proc.stdout) > 2048 or not proc.stdout:
                self.respond(409, b"WRITE_PROBE_BLOCKED")
                return
            # Only a structured allowlist leaves the process, never raw output.
            payload = json.loads(proc.stdout)
            state = payload.get("status")
            if state == "WRITE_READBACK_OK":
                key = payload.get("key", "")
                sha = payload.get("sha256", "")
                size = payload.get("size")
                if not re.fullmatch(r"_homologacao/m01-stage-write-probe-[0-9a-f]{24}\.txt", key) or not re.fullmatch(r"[0-9a-f]{64}", sha) or size != 23:
                    raise ValueError("Unexpected write probe result")
                result = {"status": state, "key": key, "sha256": sha, "size": size}
            elif state == "S3_CLIENT_ERROR":
                code = payload.get("code", "")
                result = {"status":state, "code":code if re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",code) else "Unknown",
                          "http": payload.get("http") if isinstance(payload.get("http"),int) else None}
            elif state == "WRITE_PROBE_BLOCKED":
                result = {"status": state}
            else:
                raise ValueError("Unexpected write probe result")
            self.respond(200 if proc.returncode == 0 and result["status"] == "WRITE_READBACK_OK" else 409,
                         json.dumps(result).encode(), {"Content-Type": "application/json"})
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.respond(409, b"WRITE_PROBE_BLOCKED")
        finally:
            LOCK.release()

    def do_upload(self) -> None:
        try:
            if not self.stage_authorized():
                self.respond(403)
                return
            length = int(self.headers.get("Content-Length", "0"))
            if length != ZIP_SIZE or self.headers.get_content_type() != "application/zip":
                self.respond(400)
                return
            outcome = receive_package(self.rfile, length)
            self.respond(200 if outcome == "PACKAGE_READY" else 409, outcome.encode("ascii"))
        except (ValueError, OSError, TypeError):
            self.respond(400)

    def do_import(self) -> None:
        try:
            if not self.stage_authorized():
                self.respond(403)
                return
            if self.headers.get("Content-Length", "0") != "0":
                self.respond(400)
                return
            outcome = import_uploaded()
            self.respond(200 if outcome == "STAGED_PRIVATE" else 409, outcome.encode("ascii"))
        except (ValueError, OSError, TypeError):
            self.respond(400)


def main():
    key = os.environ.get("XPEX_M01_LAB_GATE_KEY", "")
    if len(key) < 32 or len(key) > 128 or not key.isascii():
        raise SystemExit("XPEX_M01_LAB_GATE blocked: invalid configuration")
    GateHandler.key = key
    ThreadingHTTPServer(("127.0.0.1", 9444), GateHandler).serve_forever()


if __name__ == "__main__":
    main()
