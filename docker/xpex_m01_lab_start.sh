#!/bin/sh
set -eu
[ "${XPEX_M01_LAB_LEAN_RUNTIME:-0}" = 1 ] || { echo "XPEX_M01_LAB blocked: explicit isolated runtime required"; exit 99; }
[ "${XPEX_LAB_LEAN_RUNTIME:-0}" = 1 ] || { echo "XPEX_M01_LAB blocked: lean runtime required"; exit 99; }
[ "${#XPEX_M01_LAB_GATE_KEY}" -ge 32 ] || { echo "XPEX_M01_LAB blocked: gate required"; exit 99; }
[ "${PGSSLMODE:-}" = verify-full ] || { echo "XPEX_M01_LAB blocked: strict database TLS required"; exit 99; }
[ "${PGSSLROOTCERT:-}" = /etc/ssl/certs/ca-certificates.crt ] && [ -r "$PGSSLROOTCERT" ] || { echo "XPEX_M01_LAB blocked: CA trust required"; exit 99; }
[ "${PORT:-}" = 10000 ] && [ "${WEB_PORT:-8000}" = 8000 ] && [ "${LEARNHOUSE_PORT:-9000}" = 9000 ] || { echo "XPEX_M01_LAB blocked: unexpected public/internal ports"; exit 99; }
export HOSTNAME=127.0.0.1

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
# A temporary import-only execution mode avoids running a second heavy Python
# process alongside the Academy on the 512 MiB free service. No learner UI,
# API, Redis or frontend is started in this mode. Health describes ONLY the
# import gateway, not Academy application readiness.
if [ "${XPEX_M01_STAGE_MODE:-0}" = 1 ]; then
    cat > /etc/nginx/conf.d/default.conf <<'NGINX'
limit_req_zone $binary_remote_addr zone=xpex_lab_gate:1m rate=1r/s;
server {
    listen 10000;
    listen [::]:10000;
    server_name localhost;
    access_log off;
    error_log /dev/stderr warn;
    auth_request /__xpex_lab_verify;
    location = /__xpex_lab_enter {
        auth_request off;
        client_max_body_size 1k;
        limit_req zone=xpex_lab_gate burst=5 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:9444;
    }
    location = /__xpex_lab_verify {
        internal;
        auth_request off;
        # Nginx auth_request inherits the original Content-Length. Permit the
        # pinned ZIP size in this internal subrequest; NEVER forward its body.
        client_max_body_size 11m;
        proxy_pass http://127.0.0.1:9444;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Cookie $http_cookie;
    }
    location = /api/v1/health {
        auth_request off;
        proxy_pass http://127.0.0.1:9444/__xpex_stage_health;
    }
    location = /__xpex_lab_upload {
        client_max_body_size 11m;
        proxy_request_buffering off;
        proxy_http_version 1.1;
        proxy_pass http://127.0.0.1:9444;
        proxy_read_timeout 60s;
        proxy_send_timeout 180s;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-XPeX-Stage-Key $http_x_xpex_stage_key;
    }
    location = /__xpex_lab_import {
        client_max_body_size 1k;
        proxy_pass http://127.0.0.1:9444;
        proxy_read_timeout 260s;
        proxy_send_timeout 60s;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-XPeX-Stage-Key $http_x_xpex_stage_key;
    }
    location = /__xpex_lab_inspect {
        client_max_body_size 1k;
        proxy_pass http://127.0.0.1:9444;
        proxy_read_timeout 45s;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-XPeX-Stage-Key $http_x_xpex_stage_key;
    }
    location = /__xpex_lab_write_probe {
        client_max_body_size 1k;
        proxy_pass http://127.0.0.1:9444;
        proxy_read_timeout 75s;
        proxy_set_header Cookie $http_cookie;
        proxy_set_header X-XPeX-Stage-Key $http_x_xpex_stage_key;
    }
    location / { return 403; }
}
NGINX
    python /app/xpex_m01_lab_gate.py &
    echo "XPEX_M01_LAB stage-only: Academy UI and API stopped; private import gateway only"
    exec nginx -g 'daemon off;'
fi
# Isolated ephemeral cache for authentication rate limits and sessions.
# Learning records remain in Neon. Do not connect to any other product's cache.
[ "${LEARNHOUSE_REDIS_CONNECTION_STRING:-}" = redis://127.0.0.1:6379/0 ] || { echo "XPEX_M01_LAB blocked: isolated Redis required"; exit 99; }
redis-server --bind 127.0.0.1 --port 6379 --protected-mode yes --save "" --appendonly no --maxmemory 32mb --maxmemory-policy noeviction --daemonize yes
[ "$(redis-cli -h 127.0.0.1 -p 6379 ping)" = PONG ] || { echo "XPEX_M01_LAB blocked: Redis unavailable"; exit 99; }
echo "XPEX_M01_LAB Redis loopback ready"

# Ensure direct internal API traffic cannot bypass nginx. This modifies only
# the runtime container copy for the explicit isolated review service.
python - <<'PY'
from pathlib import Path
p=Path("/app/api/app.py")
source=p.read_text()
anchor='host="0.0.0.0"'
if source.count(anchor) != 1:
    raise SystemExit("XPEX_M01_LAB blocked: API bind anchor mismatch")
p.write_text(source.replace(anchor, 'host="127.0.0.1"'))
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
        limit_req zone=xpex_lab_gate burst=5 nodelay;
        limit_req_status 429;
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
    location = /__xpex_lab_ready {
        internal;
        auth_request off;
        proxy_pass http://127.0.0.1:9444;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
    }
    location = /api/v1/health {
        auth_request /__xpex_lab_ready;
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
    }
    # The login page intentionally requests public org metadata with no LH
    # session. Verify the outer gate cookie first, then remove cookies only
    # from the indicated public metadata request sent to LearnHouse.
    location = /api/v1/orgs/slug/default {
        auth_request /__xpex_lab_verify;
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Cookie $xpex_lab_org_cookie;
        proxy_set_header X-XPeX-Lab-Public-Org "";
    }
    # Import operations exist only in stage-only mode. Do not send them to Next.
    location = /__xpex_lab_upload { return 403; }
    location = /__xpex_lab_import { return 403; }
    location = /__xpex_lab_inspect { return 403; }
    location = /__xpex_lab_write_probe { return 403; }
"""
configured = template.replace(anchor, anchor+"\n"+gate)
# Render terminates TLS before Nginx. Pin upstream host and forwarding headers:
# trustHostHeader must never rely on a client-supplied Host/Forwarded value.
if configured.count("proxy_set_header Host $host;") < 4:
    raise SystemExit("XPEX_M01_LAB blocked: upstream host anchors missing")
configured = configured.replace("proxy_set_header Host $host;", """proxy_set_header Host xpex-academy-m01-lab.onrender.com;
        proxy_set_header X-Forwarded-Host xpex-academy-m01-lab.onrender.com;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header Forwarded "";""")
configured = configured.replace("proxy_set_header X-Forwarded-Proto $scheme;", "proxy_set_header X-Forwarded-Proto https;")
# This map affects only the exact org metadata location, not the gate
# verification subrequest, media, sessions or any other API path.
p.write_text("limit_req_zone $binary_remote_addr zone=xpex_lab_gate:1m rate=1r/s;\n"+
             'map "$request_method:$http_x_xpex_lab_public_org" $xpex_lab_org_cookie { default $http_cookie; "GET:1" ""; }\n'+configured)
PY
# Fix Next.js private SSR routing only in this container: the public gateway
# remains cookie-protected; server-to-API calls use the existing loopback API.
python - <<'PY'
import json, re
from pathlib import Path
p = Path("/app/web/server.js")
source = p.read_text()
pattern = r"(?m)^const nextConfig = (\{[^\n]+\})$"
matches = list(re.finditer(pattern, source))
if len(matches) != 1:
    raise SystemExit("XPEX_M01_LAB blocked: standalone config anchor mismatch")
m = matches[0]
config = json.loads(m.group(1))
if not isinstance(config.get("experimental"), dict):
    raise SystemExit("XPEX_M01_LAB blocked: Next experimental config missing")
config["experimental"]["trustHostHeader"] = True
source = source[:m.start(1)] + json.dumps(config,separators=(",",":")) + source[m.end(1):]
p.write_text(source)
# Next 16.2.9 router-utils prioritizes trustHostHeader, while NextNodeServer
# attachRequestMeta prioritizes fetchHostname. That mismatch caused the
# observed external rewrite to https://localhost:8000 on the protected lab.
package = Path("/app/web/node_modules/next/package.json")
if json.loads(package.read_text()).get("version") != "16.2.9":
    raise SystemExit("XPEX_M01_LAB blocked: Next version changed; review routing patch")
server = Path("/app/web/node_modules/next/dist/server/next-server.js")
text = server.read_text()
old = "const initUrl = this.fetchHostname && this.port ? `${protocol}://${this.fetchHostname}:${this.port}${req.url}` : this.nextConfig.experimental.trustHostHeader ? `https://${req.headers.host || 'localhost'}${req.url}` : req.url;"
new = "const initUrl = this.nextConfig.experimental.trustHostHeader ? `https://xpex-academy-m01-lab.onrender.com${req.url}` : this.fetchHostname && this.port ? `${protocol}://${this.fetchHostname}:${this.port}${req.url}` : req.url;"
# runMiddleware independently constructs a URL from fetchHostname. Keep
# its normalized locale, path and query, changing only the pinned origin.
old_middleware = "url = `${(0, _requestmeta.getRequestMeta)(params.request, 'initProtocol')}://${this.fetchHostname || 'localhost'}:${this.port}${locale ? `/${locale}` : ''}${params.parsed.pathname}${query ? `?${query}` : ''}`;"
new_middleware = "const middlewareOrigin = this.nextConfig.experimental.trustHostHeader ? 'https://xpex-academy-m01-lab.onrender.com' : `${(0, _requestmeta.getRequestMeta)(params.request, 'initProtocol')}://${this.fetchHostname || 'localhost'}:${this.port}`;\n            url = `${middlewareOrigin}${locale ? `/${locale}` : ''}${params.parsed.pathname}${query ? `?${query}` : ''}`;"
if text.count(old) != 1 or text.count(old_middleware) != 1:
    raise SystemExit("XPEX_M01_LAB blocked: Next request metadata or middleware anchor mismatch")
server.write_text(text.replace(old, new).replace(old_middleware, new_middleware))
PY
node --check /app/web/node_modules/next/dist/server/next-server.js
cat > /app/xpex_m01_lab_local_api.cjs <<'NODE'
"use strict";
const publicOrigin = "https://xpex-academy-m01-lab.onrender.com";
if (process.env.XPEX_M01_LAB_LEAN_RUNTIME !== "1" ||
    process.env.XPEX_M01_STAGE_MODE !== "0" ||
    (process.env.NEXT_PUBLIC_LEARNHOUSE_BACKEND_URL || "").replace(/\/+$/, "") !== publicOrigin) {
  throw new Error("XPEX_M01_LAB blocked: unexpected server API configuration");
}
const originalFetch = globalThis.fetch.bind(globalThis);
globalThis.fetch = function labLocalApiFetch(input, init) {
  let url;
  try {
    url = new URL(input instanceof Request ? input.url : input);
  } catch {
    return originalFetch(input, init);
  }
  // No host suffixes, no arbitrary URL, no client-side runtime config changes.
  if (url.origin !== publicOrigin || url.username || url.password || url.hash ||
      !url.pathname.startsWith("/api/v1/")) {
    return originalFetch(input, init);
  }
  const target = new URL("http://127.0.0.1:9000");
  target.pathname = url.pathname;
  target.search = url.search;
  const mapped = input instanceof Request ? new Request(target, input) : target;
  // Preserve native credentials, method, body, signal, headers, Next init.
  // Do not follow a backend redirect to another host with credentials.
  return originalFetch(mapped, { ...init, redirect: "manual" });
};
NODE
cat > /app/xpex_m01_lab_client_gate.js <<'BROWSER'
(() => {
  "use strict";
  const origin = "https://xpex-academy-m01-lab.onrender.com";
  if (window.location.origin !== origin) return;
  const nativeFetch = window.fetch.bind(window);
  window.fetch = function labPublicOrganizationFetch(input, init) {
    const requestInput = input instanceof Request;
    let url;
    try { url = new URL(requestInput ? input.url : input, origin); }
    catch { return nativeFetch(input, init); }
    const method = (init?.method || (requestInput ? input.method : "GET")).toUpperCase();
    const credentials = init?.credentials || (requestInput ? input.credentials : "same-origin");
    if (url.origin !== origin || url.username || url.password || url.hash || url.search ||
        url.pathname !== "/api/v1/orgs/slug/default" || method !== "GET" || credentials !== "omit") {
      return nativeFetch(input, init);
    }
    const headers = new Headers(init?.headers ?? (requestInput ? input.headers : undefined));
    if (headers.has("Authorization")) return nativeFetch(input, init);
    // Include the outer private gate cookie for this same-origin GET only.
    // Nginx strips cookies before LearnHouse's intentionally public lookup.
    headers.set("X-XPeX-Lab-Public-Org", "1");
    return nativeFetch(input, { ...init, credentials: "same-origin", headers });
  };
})();
BROWSER
node --check /app/xpex_m01_lab_client_gate.js
python - <<'PY'
from pathlib import Path
p=Path("/app/web/server-wrapper.js")
s=p.read_text()
anchor = '`window.__RUNTIME_CONFIG__ = ${JSON.stringify(runtimeConfig)};`,'
replacement = '`window.__RUNTIME_CONFIG__ = ${JSON.stringify(runtimeConfig)};\\n` + fs.readFileSync("/app/xpex_m01_lab_client_gate.js", "utf8"),'
if s.count(anchor) != 1:
    raise SystemExit("XPEX_M01_LAB blocked: public runtime script anchor mismatch")
p.write_text(s.replace(anchor, replacement))
PY
node --check /app/web/server-wrapper.js
# Only the explicit lab runtime uses a lean supervisor. Keep the upstream
# startup/migration/disabled-job logic intact. No PM2/uv subprocess wrappers.
python - <<'PY'
from pathlib import Path
import re
nginx = Path("/etc/nginx/nginx.conf")
text = nginx.read_text()
text, count = re.subn(r"(?m)^worker_processes\s+auto;", "worker_processes 1;", text)
if count != 1:
    raise SystemExit("XPEX_M01_LAB blocked: nginx worker anchor mismatch")
nginx.write_text(text)
p = Path("/app/start.sh")
source = p.read_text()
begin = "# Start services.\n"
end = "# Historical Wave1 media canary"
tail = "# Tail PM2 logs with proper formatting\npm2 logs --raw"
if source.count(begin) != 1 or source.count(end) != 1 or source.count(tail) != 1:
    raise SystemExit("XPEX_M01_LAB blocked: supervisor anchors mismatch")
start = source.index(begin)
stop = source.index(end)
if stop <= start:
    raise SystemExit("XPEX_M01_LAB blocked: invalid supervisor anchors")
lean = """# Start services under the isolated lab's lightweight shell supervisor.
export MALLOC_ARENA_MAX=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python /app/xpex_m01_lab_gate.py &
gate_pid=$!
(cd /app/web && exec env PORT=8000 HOSTNAME=127.0.0.1 NODE_OPTIONS='--max-old-space-size=160 --max-semi-space-size=8 --require=/app/xpex_m01_lab_local_api.cjs' node server-wrapper.js) &
web_pid=$!
(cd /app/api && exec .venv/bin/uvicorn app:app --host 127.0.0.1 --port 9000 --workers 1 --timeout-keep-alive 5) &
api_pid=$!
nginx -g 'daemon off;' &
nginx_pid=$!
cleanup_lab() {
    kill "$web_pid" "$api_pid" "$nginx_pid" "$gate_pid" 2>/dev/null || true
    wait "$web_pid" "$api_pid" "$nginx_pid" "$gate_pid" 2>/dev/null || true
}
trap cleanup_lab EXIT
trap 'exit 143' TERM INT
echo "XPEX_M01_LAB lean supervisor: API, web, Nginx single worker"
"""
source = source[:start] + lean + source[stop:]
source = source.replace(tail, """# Restart the isolated container if any required process exits.
wait -n "$web_pid" "$api_pid" "$nginx_pid" "$gate_pid"
echo "XPEX_M01_LAB required process exited; restarting"
exit 1""")
p.write_text(source)
PY
exec bash /app/start.sh
