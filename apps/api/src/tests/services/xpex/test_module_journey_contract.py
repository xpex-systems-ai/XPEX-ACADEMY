import pytest
from fastapi import HTTPException
from src.db.courses.activities import ActivitySubTypeEnum, ActivityTypeEnum
from src.services.xpex.launch_ops import StudentEnrollmentRequest, enroll_launch_student
from src.services.xpex.module_journey import (
    JOURNEY_SCHEMA,
    journey_role,
    require_journey_access,
)


def test_roles_isolate_raw_metadata_and_require_type():
    meta = {"xpex_journey": {"schema": JOURNEY_SCHEMA, "role": "avaliacao", "private": "never returned"}}
    assert journey_role(meta, "TYPE_ASSIGNMENT", "SUBTYPE_ASSIGNMENT_ANY") == "avaliacao"
    assert journey_role(meta, "TYPE_DYNAMIC", "SUBTYPE_DYNAMIC_PAGE") is None
    assert journey_role({"xpex_journey": {"schema": JOURNEY_SCHEMA, "role": ["invalid"]}}, "TYPE_DYNAMIC", "SUBTYPE_DYNAMIC_PAGE") is None
    assert journey_role({}, "TYPE_VIDEO", "SUBTYPE_VIDEO_HOSTED") is None

@pytest.mark.asyncio
async def test_tagged_journey_private_and_enrolled_only(db, org, course, activity, admin_user, regular_user, anonymous_user):
    activity.activity_type=ActivityTypeEnum.TYPE_VIDEO
    activity.activity_sub_type=ActivitySubTypeEnum.SUBTYPE_VIDEO_HOSTED
    activity.extra_metadata={"xpex_journey":{"schema":JOURNEY_SCHEMA,"role":"aula"}}
    db.add(activity)
    await db.commit()
    with pytest.raises(HTTPException):
        await require_journey_access(activity,course,admin_user,db)
    course.public=False
    db.add(course)
    await db.commit()
    with pytest.raises(HTTPException):
        await require_journey_access(activity,course,regular_user,db)
    await require_journey_access(activity,course,admin_user,db)
    await enroll_launch_student(StudentEnrollmentRequest(organization_slug=org.slug,email=regular_user.email,course_uuid=course.course_uuid),admin_user,db)
    await require_journey_access(activity,course,regular_user,db)
    with pytest.raises(HTTPException):
        await require_journey_access(activity,course,anonymous_user,db)
    activity.published=False
    db.add(activity)
    await db.commit()
    with pytest.raises(HTTPException):
        await require_journey_access(activity,course,regular_user,db)
