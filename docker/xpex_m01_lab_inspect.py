"""Read-only R2 manifest for the exact private draft; never modifies objects."""
import json
import os
import re
from src.services.xpex.private_r2 import BUCKET, get_private_r2_client


def main():
    org = os.environ.get("XPEX_M01_STAGE_ORG_UUID", "")
    course = os.environ.get("XPEX_M01_STAGE_COURSE_UUID", "")
    if not all(re.fullmatch(r"[A-Za-z0-9_-]{1,120}", value) for value in (org, course)):
        return 2
    prefix = f"xpex-private-m01/v1/{org}/{course}/"
    client = get_private_r2_client()
    try:
        listing = client.list_objects_v2(Bucket=BUCKET, Prefix=prefix, MaxKeys=20)
        objects = []
        for entry in listing.get("Contents", []):
            key = entry["Key"]
            if not key.startswith(prefix):
                return 3
            meta = client.head_object(Bucket=BUCKET, Key=key)
            objects.append({
                "key": key,
                "size": meta.get("ContentLength"),
                "sha256": meta.get("Metadata", {}).get("sha256"),
            })
        print(json.dumps({"objects": objects, "truncated": bool(listing.get("IsTruncated"))}))
        return 0
    except Exception:  # noqa: BLE001 - no upstream credential-bearing tracebacks
        return 4
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
