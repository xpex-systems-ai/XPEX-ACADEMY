#!/bin/sh
set -eu
[ "${XPEX_M01_LAB_LEAN_RUNTIME:-0}" = 1 ] || { echo "XPEX_M01_LAB blocked: explicit isolated runtime required"; exit 99; }
[ "${XPEX_LAB_LEAN_RUNTIME:-0}" = 1 ] || { echo "XPEX_M01_LAB blocked: lean runtime required"; exit 99; }
[ "${#XPEX_M01_LAB_GATE_KEY}" -ge 32 ] || { echo "XPEX_M01_LAB blocked: gate required"; exit 99; }
[ "${PGSSLMODE:-}" = verify-full ] || { echo "XPEX_M01_LAB blocked: strict database TLS required"; exit 99; }
# The name and branch of the PostgreSQL database must be explicit.
python - <<'PY'
import os
from urllib.parse import urlsplit
u = urlsplit(os.environ.get("LEARNHOUSE_SQL_CONNECTION_STRING", ""))
if (
    u.scheme != "postgresql"
    or u.hostname != os.environ.get("XPEX_M01_NEON_HOST")
    or not (u.hostname or "").endswith(".neon.tech")
    or u.username != "xpex_academy_lab_owner"
    or u.path != "/xpex_academy_lab"
    or not u.password
    or u.query or u.fragment
):
    raise SystemExit("XPEX_M01_LAB blocked: unexpected database target")
PY
# Attach the cookie gate before nginx can accept traffic. Health is the only
# unauthenticated application endpoint; gate itself is loopback-only.
python - <<'PY'
from pathlib import Path
p=Path("/etc/nginx/conf.d/default.conf")
template=p.read_text()
anchor="    server_name localhost;"
if template.count(anchor) != 1:
    raise SystemExit("XPEX_M01_LAB blocked: nginx template mismatch")
gate="""
    auth_request /__xpex_lab_verify;
    location = /__xpex_lab_enter {
        auth_request off;
        client_max_body_size 1k;
        proxy_pass http://127.0.0.1:9444;
        proxy_set_header Host $host;
    }
    location = /__xpex_lab_verify {
        internal;
        auth_request off;
        proxy_pass http://127.0.0.1:9444;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Cookie $http_cookie;
    }
    location = /api/v1/health {
        auth_request off;
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
    }
"""
p.write_text(template.replace(anchor,anchor+"\n"+gate))
PY
python /app/xpex_m01_lab_gate.py &
exec sh /app/start.sh
