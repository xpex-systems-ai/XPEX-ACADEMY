"""Regression checks for the opt-in XPeX learning lab runtime."""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = (ROOT / "docker/start.sh").read_text()
EVENTS = (ROOT / "apps/api/src/core/events/events.py").read_text()


def _run_shell_profile(lean, **overrides):
    guard = SCRIPT.split("# The opt-in lab profile", 1)[1].split("/app/render-nginx-config.sh", 1)[0]
    guard = "# The opt-in lab profile" + guard
    start = SCRIPT.split("# Start services.", 1)[1].split("# Check if the services", 1)[0]
    env = {**os.environ, "XPEX_LAB_LEAN_RUNTIME": lean, "WEB_PORT": "8000", **overrides}
    return subprocess.run(["sh", "-c", 'pm2() { echo "$*"; }\n' + guard + "\n" + start], env=env, capture_output=True, text=True, check=False)


def test_default_retains_full_runtime():
    result = _run_shell_profile("0")
    assert result.returncode == 0
    assert "run app.py" in result.stdout
    assert "learnhouse-collab" in result.stdout
    assert "run --no-sync" not in result.stdout


def test_lean_starts_api_without_dependency_sync_and_omits_collab():
    result = _run_shell_profile("1")
    assert result.returncode == 0
    assert "run --no-sync app.py" in result.stdout
    assert "learnhouse-collab" not in result.stdout
    assert "collaboration unavailable" in result.stdout


def test_lean_rejects_conflicting_media_jobs_before_bootstrap():
    result = _run_shell_profile("1", XPEX_COURSE001_PREPARE_ON_START="1")
    assert result.returncode == 97
    assert "learnhouse-api" not in result.stdout
    assert SCRIPT.index("XPEX_LAB_LEAN BLOCKED") < SCRIPT.index("XPEX_LAUNCH course bootstrap requested")


def test_core_learning_bootstrap_and_security_preserved():
    lean_gate = EVENTS.index('if os.environ.get("XPEX_LAB_LEAN_RUNTIME", "0") == "1"')
    for required in ["await connect_to_db(app)", "await auto_install()", "await _ensure_xpex_wave1_schema()", "await _reconcile_xpex_official_catalog()"]:
        assert EVENTS.index(required) < lean_gate
    assert "run_ee_startup(app)" in EVENTS
    assert "await close_database(app)" in EVENTS
