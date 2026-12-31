"""Import ONLY the approved private M01 package into the pre-verified lab draft."""
import hashlib
import hmac
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from zipfile import ZipFile

ZIP_SIZE = 9708525
ZIP_SHA256 = "4dc2347adcec13bdb310e2b812f1e839add8e1b93fdc4cc152b1153cc9553808"
FILES = {
    "M01/manifest.json": 429,
    "M01/aula.mp4": 10154351,
    "M01/caderno.pdf": 76332,
    "M01/conteudo.json": 18327,
    "M01/diagnostico.json": 1468,
    "LEIA-ME.txt": 539,
    "SHA256SUMS.txt": 416,
}
LOCK = threading.Lock()
PACKAGE_DIR = tempfile.TemporaryDirectory(prefix="xpex-m01-stage-upload-")
UPLOADED = Path(PACKAGE_DIR.name) / "approved.zip"


def authorized(token: str) -> bool:
    expected = os.getenv("XPEX_M01_STAGE_OPERATOR_KEY", "")
    return (
        os.getenv("XPEX_M01_IMPORT_ENABLE") == "1"
        and os.getenv("XPEX_M01_STAGE_MODE") == "1"
        and len(expected) >= 32
        and len(token) <= 128
        and hmac.compare_digest(token.encode(), expected.encode())
    )


def stage_target() -> tuple[list[str], dict[str, str]]:
    values = [os.getenv(k, "") for k in (
        "XPEX_M01_STAGE_ORG_UUID",
        "XPEX_M01_STAGE_COURSE_UUID",
        "XPEX_M01_STAGE_CHAPTER_UUID",
        "XPEX_M01_STAGE_OPERATOR_ID",
    )]
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{1,120}", v) for v in values[:3]):
        raise ValueError("Exact lab target required")
    if not re.fullmatch(r"[1-9][0-9]{0,11}", values[3]):
        raise ValueError("Exact lab operator required")
    if os.getenv("XPEX_M01_LAB_LEAN_RUNTIME") != "1" or os.getenv("XPEX_M01_STAGE_MODE") != "1":
        raise ValueError("Standalone stage mode required")
    if os.getenv("XPEX_M01_R2_ENABLED") != "true":
        raise ValueError("Runtime R2 must be configured")
    write_key = os.getenv("XPEX_M01_STAGE_R2_ACCESS_KEY_ID", "")
    write_secret = os.getenv("XPEX_M01_STAGE_R2_SECRET_ACCESS_KEY", "")
    read_key = os.getenv("XPEX_M01_R2_ACCESS_KEY_ID", "")
    read_secret = os.getenv("XPEX_M01_R2_SECRET_ACCESS_KEY", "")
    if not write_key or not write_secret:
        raise ValueError("Temporary scoped staging credential required")
    if not read_key or not read_secret or write_key == read_key or write_secret == read_secret:
        raise ValueError("Serving and staging credentials must be distinct")
    env = os.environ.copy()
    env.update({
        "XPEX_M01_STAGE_APPROVED": "true",
        "XPEX_M01_R2_ACCESS_KEY_ID": write_key,
        "XPEX_M01_R2_SECRET_ACCESS_KEY": write_secret,
        "PYTHONPATH": "/app/api",
    })
    args = [
        "--org-uuid", values[0], "--course-uuid", values[1],
        "--chapter-uuid", values[2], "--operator-id", values[3],
    ]
    return args, env


def extract_exact(path: Path, directory: Path) -> Path:
    if path.stat().st_size != ZIP_SIZE:
        raise ValueError("Incorrect private package size")
    with path.open("rb") as fd:
        if hashlib.file_digest(fd, "sha256").hexdigest() != ZIP_SHA256:
            raise ValueError("Incorrect private package hash")
    with ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) != len(FILES) or {x.filename: x.file_size for x in infos} != FILES:
            raise ValueError("Incorrect private archive layout")
        target = directory / "M01"
        target.mkdir(mode=0o700)
        for info in infos:
            if not info.filename.startswith("M01/"):
                continue
            # Exact names and sizes above are allowlisted. Do not use extractall.
            with archive.open(info) as source, (target / Path(info.filename).name).open("xb") as destination:
                shutil.copyfileobj(source, destination)
    return target


def receive_package(stream, length: int) -> str:
    if length != ZIP_SIZE:
        return "PACKAGE_SIZE_MISMATCH"
    if not LOCK.acquire(blocking=False):
        return "IMPORT_BUSY"
    temporary = UPLOADED.with_suffix(".partial")
    try:
        stage_target()
        if UPLOADED.exists():
            with UPLOADED.open("rb") as f:
                if UPLOADED.stat().st_size == ZIP_SIZE and hashlib.file_digest(f, "sha256").hexdigest() == ZIP_SHA256:
                    return "PACKAGE_READY"
            return "PACKAGE_INTEGRITY_BLOCKED"
        remaining = length
        digest = hashlib.sha256()
        with temporary.open("xb") as destination:
            while remaining:
                data = stream.read(min(256 * 1024, remaining))
                if not data:
                    return "PACKAGE_TRUNCATED"
                destination.write(data)
                digest.update(data)
                remaining -= len(data)
        if digest.hexdigest() != ZIP_SHA256:
            return "PACKAGE_INTEGRITY_BLOCKED"
        os.replace(temporary, UPLOADED)
        return "PACKAGE_READY"
    except (ValueError, OSError):
        return "PACKAGE_UPLOAD_BLOCKED"
    finally:
        temporary.unlink(missing_ok=True)
        LOCK.release()


def import_uploaded() -> str:
    if not UPLOADED.is_file():
        return "PACKAGE_NOT_READY"
    with UPLOADED.open("rb") as source:
        result = import_package(source, UPLOADED.stat().st_size)
    if result == "STAGED_PRIVATE":
        UPLOADED.unlink(missing_ok=True)
    return result


def stage_failure(stderr: str) -> str:
    # Return only a narrow allowlist of exception classifications. Raw stderr
    # may include connection details and must never leave the isolated process.
    for code in ("AccessDenied", "InvalidAccessKeyId", "SignatureDoesNotMatch", "InvalidArgument", "InvalidRequest", "NotImplemented", "PreconditionFailed", "NoSuchBucket", "BadDigest", "ExpiredToken", "InvalidToken", "RequestTimeout"):
        if re.search(r"\(" + re.escape(code) + r"\) when calling ", stderr):
            return "STAGE_S3_" + code
    for name in ("ParamValidationError", "EndpointConnectionError", "ConnectTimeoutError", "ReadTimeoutError", "NoCredentialsError", "InvalidRequestError", "IntegrityError", "OperationalError", "DBAPIError", "ValueError", "TypeError", "ImportError", "ModuleNotFoundError", "PermissionError", "OSError"):
        if re.search(r"(?:^|\n)[^\n:]*" + re.escape(name) + r":", stderr):
            return "STAGE_ERROR_" + name
    return "STAGE_EXECUTION_BLOCKED"


def import_package(stream, length: int) -> str:
    if length != ZIP_SIZE:
        return "PACKAGE_SIZE_MISMATCH"
    if not LOCK.acquire(blocking=False):
        return "IMPORT_BUSY"
    try:
        args, environment = stage_target()
        with tempfile.TemporaryDirectory(prefix="xpex-m01-private-") as raw:
            directory = Path(raw)
            path = directory / "approved.zip"
            remaining = length
            with path.open("xb") as destination:
                while remaining:
                    data = stream.read(min(256 * 1024, remaining))
                    if not data:
                        return "PACKAGE_TRUNCATED"
                    destination.write(data)
                    remaining -= len(data)
            target = extract_exact(path, directory)
            base = ["/app/api/.venv/bin/python", "scripts/xpex_stage_m01_native.py", "--package", str(target), *args]
            dry = subprocess.run(
                [*base, "--target-check"], cwd="/app/api", env=environment,
                capture_output=True, text=True, timeout=45, check=False,
            )
            if dry.returncode or "DRY_RUN publication=false" not in dry.stdout:
                return "STAGE_TARGET_BLOCKED"
            run = subprocess.run(
                [*base, "--execute"], cwd="/app/api", env=environment,
                capture_output=True, text=True, timeout=180, check=False,
            )
            if run.returncode or "STAGED_PRIVATE publication=false" not in run.stdout:
                return stage_failure(run.stderr)
            return "STAGED_PRIVATE"
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return "STAGE_VALIDATION_BLOCKED"
    finally:
        LOCK.release()
