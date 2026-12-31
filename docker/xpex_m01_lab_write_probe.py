"""One small synthetic conditional PUT/GET using only the temporary stage credential."""
import hashlib
import json
import re
import secrets
import sys

from botocore.exceptions import BotoCoreError, ClientError
from src.services.xpex.private_r2 import PrivateObject, readback_and_store


def main():
    content = b"XPEX-M01-WRITE-20261231"
    digest = hashlib.sha256(content).hexdigest()
    key = "_homologacao/m01-stage-write-probe-" + secrets.token_hex(12) + ".txt"
    try:
        readback_and_store(PrivateObject(key, "text/plain", len(content), digest), content)
        print(json.dumps({"status":"WRITE_READBACK_OK","key":key,"size":len(content),"sha256":digest}))
        return 0
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", "Unknown"))
        http = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", code):
            code = "Unknown"
        print(json.dumps({"status":"S3_CLIENT_ERROR","code":code,"http":http if isinstance(http,int) else None}))
        return 3
    except (BotoCoreError,ValueError) as exc:
        print(json.dumps({"status":"WRITE_PROBE_BLOCKED","type":type(exc).__name__}))
        return 4
    except Exception:  # noqa: BLE001 - do not leak upstream exception content
        print(json.dumps({"status":"WRITE_PROBE_BLOCKED","type":"Unexpected"}))
        return 5

if __name__=="__main__":
    sys.exit(main())
