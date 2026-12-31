import hashlib
import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlmodel import select
from src.db.courses.activities import Activity
from src.routers.xpex import private_module_media
from src.services.xpex import private_r2
from src.services.xpex.launch_ops import StudentEnrollmentRequest, enroll_launch_student
from src.services.xpex.module_journey import JOURNEY_SCHEMA


class MemoryS3:
    def __init__(self):
        self.files = {}
        self.calls = []

    def put_object(self, **kw):
        assert kw["Bucket"] == private_r2.BUCKET
        assert kw["IfNoneMatch"] == "*"
        assert kw["Key"] not in self.files
        self.calls.append(("PUT", kw["Key"]))
        self.files[kw["Key"]] = (kw["Body"], kw["Metadata"])
        return {}

    def head_object(self, **kw):
        self.calls.append(("HEAD", kw["Key"]))
        data, metadata = self.files[kw["Key"]]
        return {"ContentLength": len(data), "Metadata": metadata, "ETag": '"test"'}

    def get_object(self, **kw):
        self.calls.append(("GET", kw["Key"]))
        data, _ = self.files[kw["Key"]]
        extra = {"ResponseMetadata": {"HTTPStatusCode": 200}}
        if "Range" in kw:
            total = len(data)
            start, end = [int(x) for x in kw["Range"][6:].split("-")]
            data = data[start:end+1]
            extra = {"ResponseMetadata": {"HTTPStatusCode": 206}, "ContentRange": f"bytes {start}-{end}/{total}"}
        return {"ContentLength": len(data), "Body": io.BytesIO(data), **extra}

    def close(self):
        pass


@pytest.fixture
def s3(monkeypatch):
    client = MemoryS3()
    monkeypatch.setattr(private_r2, "get_private_r2_client", lambda: client)
    return client


@pytest.mark.asyncio
async def test_scoped_store_readback_range_head_and_invalid_range(s3):
    payload = b"private test"
    ref = private_r2.object_ref("org_test", "course_test", "activity_test", "aula", len(payload), hashlib.sha256(payload).hexdigest())
    private_r2.readback_and_store(ref, payload)
    assert ref.key.startswith("xpex-private-m01/v1/org_test/course_test/")
    head = await private_r2.serve_private_r2(SimpleNamespace(headers={}), ref, head=True)
    assert head.status_code == 200 and head.headers["Content-Length"] == str(len(payload))
    result = await private_r2.serve_private_r2(SimpleNamespace(headers={"range":"bytes=2-4"}), ref)
    assert result.status_code == 206
    assert b"".join([x async for x in result.body_iterator]) == payload[2:5]
    assert result.headers["cache-control"] == "private, no-store"
    assert "location" not in result.headers
    invalid = await private_r2.serve_private_r2(SimpleNamespace(headers={"range":"bytes=99-"}), ref)
    assert invalid.status_code == 416
    s3.files[ref.key] = (payload, {"sha256": "bad"})
    with pytest.raises(HTTPException) as bad:
        await private_r2.serve_private_r2(SimpleNamespace(headers={}), ref)
    assert bad.value.status_code == 502


def test_reject_invalid_scope_and_payload(s3):
    sha = hashlib.sha256(b"x").hexdigest()
    for scope in ("../other", "", "org/other"):
        with pytest.raises(ValueError):
            private_r2.object_ref(scope, "course_x", "activity_x", "aula", 1, sha)
    ref = private_r2.object_ref("org_test", "course_test", "activity_test", "aula", 1, sha)
    with pytest.raises(ValueError):
        private_r2.readback_and_store(ref, b"y")
    assert not s3.calls


def test_credentials_are_dedicated_and_required(monkeypatch):
    monkeypatch.setenv("XPEX_M01_R2_ENABLED", "true")
    monkeypatch.setenv("XPEX_M01_R2_ENDPOINT", "https://"+("a"*32)+".r2.cloudflarestorage.com")
    monkeypatch.delenv("XPEX_M01_R2_ACCESS_KEY_ID", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "synthetic-global")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "synthetic-global")
    with pytest.raises(ValueError):
        private_r2.get_private_r2_client()
    monkeypatch.setenv("XPEX_M01_R2_ACCESS_KEY_ID", "synthetic-key")
    monkeypatch.setenv("XPEX_M01_R2_SECRET_ACCESS_KEY", "synthetic-secret")
    with patch.object(private_r2.boto3, "client") as client:
        private_r2.get_private_r2_client()
        assert client.call_args.kwargs["region_name"] == "auto"
        assert client.call_args.kwargs["aws_access_key_id"] == "synthetic-key"
    monkeypatch.setenv("XPEX_M01_R2_ENDPOINT", "https://fake.example.com")
    with pytest.raises(ValueError):
        private_r2.get_private_r2_client()


@pytest.mark.asyncio
async def test_route_denies_unauthorized_and_serves_exact_registered_media(
        db, org, course, admin_user, regular_user, anonymous_user, mock_request, s3):
    from datetime import UTC, datetime

    from src.db.courses.activities import (
        ActivityLockType,
        ActivitySubTypeEnum,
        ActivityTypeEnum,
    )

    now = datetime.now(UTC).isoformat()
    course.public = False
    course.published = True
    db.add(course)
    payload = b"test video"
    sha = hashlib.sha256(payload).hexdigest()
    activity = Activity(name="Synthetic", activity_type=ActivityTypeEnum.TYPE_VIDEO,
                        activity_sub_type=ActivitySubTypeEnum.SUBTYPE_VIDEO_HOSTED,
                        org_id=org.id, course_id=course.id, activity_uuid="activity_r2_example",
                        content={"filename":"aula.mp4","xpex_private_media":private_r2.BACKEND},
                        details={}, published=True, lock_type=ActivityLockType.AUTHENTICATED,
                        creation_date=now, update_date=now,
                        extra_metadata={"xpex_journey":{"schema":JOURNEY_SCHEMA,"role":"aula",
                            "media":{"backend":private_r2.BACKEND,"size":len(payload),"sha256":sha}}})
    db.add(activity)
    await db.commit()
    ref = private_r2.object_ref(org.org_uuid, course.course_uuid, activity.activity_uuid, "aula", len(payload), sha)
    private_r2.readback_and_store(ref, payload)
    s3.calls.clear()
    mock_request.scope["method"] = "GET"
    for user in (anonymous_user, regular_user):
        with pytest.raises(HTTPException) as denied:
            await private_module_media(mock_request, activity.activity_uuid, user, db)
        assert denied.value.status_code == 403
    assert not s3.calls
    await enroll_launch_student(StudentEnrollmentRequest(organization_slug=org.slug,email=regular_user.email,
                                                          course_uuid=course.course_uuid),admin_user,db)
    with patch("src.routers.xpex.ResourceAccessChecker.check_access", new_callable=AsyncMock,
               return_value=SimpleNamespace(allowed=True)):
        result = await private_module_media(mock_request, activity.activity_uuid, regular_user, db)
        assert result.status_code == 200
        assert b"".join([x async for x in result.body_iterator]) == payload
    assert all(x[1] == ref.key for x in s3.calls)


@pytest.mark.asyncio
async def test_approved_package_stages_private_objects_without_global_redirect(
        db, org, course, chapter, admin_user, s3, monkeypatch):
    import os
    from pathlib import Path

    from src.services.xpex import module_stage

    package_path = os.getenv("XPEX_M01_TEST_PACKAGE")
    if not package_path:
        pytest.skip("approved private fixture not distributed in public CI")
    course.public = False
    course.published = False
    db.add(course)
    await db.commit()
    monkeypatch.setenv("XPEX_M01_R2_ENABLED", "true")
    monkeypatch.setattr(module_stage, "get_private_r2_client", lambda: s3)
    package = module_stage.load_module_package(Path(package_path))
    result = await module_stage.stage_native_module(
        db, org_uuid=org.org_uuid, course_uuid=course.course_uuid, chapter_uuid=chapter.chapter_uuid,
        operator_id=admin_user.id, package=package, execute=True,
    )
    assert len(result["activities"]) == 9
    assert len(s3.files) == 2
    for key, (blob, metadata) in s3.files.items():
        assert key.startswith(f"xpex-private-m01/v1/{org.org_uuid}/{course.course_uuid}/")
        name = key.rsplit("/", 1)[1]
        assert hashlib.sha256(blob).hexdigest() == metadata["sha256"] == package["manifest"]["sha256"][name]
    acts = (await db.execute(select(Activity))).scalars().all()
    assert len([a for a in acts if a.content.get("xpex_private_media") == private_r2.BACKEND]) == 2
    assert not any(a.published for a in acts)


@pytest.mark.asyncio
async def test_missing_flag_refuses_stage_before_global_storage(db, org, course, chapter, admin_user, monkeypatch):
    from src.services.xpex import module_stage
    course.public = False
    course.published = False
    db.add(course)
    await db.commit()
    monkeypatch.delenv("XPEX_M01_R2_ENABLED", raising=False)
    with pytest.raises(ValueError, match="no global storage fallback"):
        await module_stage.stage_native_module(
            db, org_uuid=org.org_uuid, course_uuid=course.course_uuid, chapter_uuid=chapter.chapter_uuid,
            operator_id=admin_user.id, package={}, execute=True,
        )


@pytest.mark.asyncio
async def test_range_rejects_provider_response_with_wrong_content_range(s3, monkeypatch):
    data = b"abcdef"
    ref = private_r2.object_ref("org_test", "course_test", "activity_test", "aula", len(data), hashlib.sha256(data).hexdigest())
    private_r2.readback_and_store(ref, data)
    original = s3.get_object
    def wrong(**kwargs):
        result = original(**kwargs)
        if "Range" in kwargs:
            result["ContentRange"] = "bytes 2-4/6"
        return result
    monkeypatch.setattr(s3, "get_object", wrong)
    with pytest.raises(HTTPException) as err:
        await private_r2.serve_private_r2(SimpleNamespace(headers={"range":"bytes=1-3"}), ref)
    assert err.value.status_code == 502
