import pytest
from fastapi import HTTPException
from src.db.courses.activities import ActivitySubTypeEnum, ActivityTypeEnum
from src.db.courses.assignments import AssignmentTaskSubmissionUpdate
from src.services.courses.activities import assignments
from src.services.trail import trail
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


@pytest.mark.asyncio
async def test_private_assignment_requires_admin_grant_and_publication(
    db, org, course, activity, assignment, assignment_task, admin_user, regular_user, mock_request,
):
    course.public = False
    activity.activity_type = ActivityTypeEnum.TYPE_ASSIGNMENT
    activity.activity_sub_type = ActivitySubTypeEnum.SUBTYPE_ASSIGNMENT_ANY
    activity.extra_metadata = {"xpex_journey": {"schema": JOURNEY_SCHEMA, "role": "avaliacao"}}
    db.add(course)
    db.add(activity)
    await db.commit()
    # Existing self-created progress is not an administrative enrollment.
    await trail.check_trail_presence(org.id, regular_user.id, mock_request, regular_user, db)
    await trail.add_course_to_trail(mock_request, regular_user, course.course_uuid, db)
    with pytest.raises(HTTPException) as denied:
        await assignments.read_assignment_tasks(mock_request, assignment.assignment_uuid, regular_user, db)
    assert denied.value.status_code == 403
    with pytest.raises(HTTPException) as denied:
        await assignments.handle_assignment_task_submission(
            mock_request, assignment_task.assignment_task_uuid,
            AssignmentTaskSubmissionUpdate(task_submission={}), regular_user, db,
        )
    assert denied.value.status_code == 403
    await enroll_launch_student(
        StudentEnrollmentRequest(organization_slug=org.slug, email=regular_user.email, course_uuid=course.course_uuid),
        admin_user, db,
    )
    tasks = await assignments.read_assignment_tasks(mock_request, assignment.assignment_uuid, regular_user, db)
    assert tasks and not tasks[0].contents.get("correct_answers")
    with pytest.raises(HTTPException) as denied:
        await trail.add_activity_to_trail(mock_request, regular_user, activity.activity_uuid, db)
    assert denied.value.status_code == 403
    assignment.published = False
    db.add(assignment)
    await db.commit()
    with pytest.raises(HTTPException) as denied:
        await assignments.read_assignment(mock_request, assignment.assignment_uuid, regular_user, db)
    assert denied.value.status_code == 403
    assert await assignments.read_assignment(mock_request, assignment.assignment_uuid, admin_user, db)
