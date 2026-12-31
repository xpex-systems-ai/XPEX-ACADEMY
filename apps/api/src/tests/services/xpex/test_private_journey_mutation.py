from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlmodel import select
from src.db.courses.activities import (
    Activity,
    ActivitySubTypeEnum,
    ActivityTypeEnum,
    ActivityUpdate,
)
from src.db.courses.assignments import Assignment, AssignmentUserSubmissionCreate
from src.db.courses.courses import Course, CourseUpdate
from src.services.courses import courses
from src.services.courses.activities import activities, assignments
from src.services.courses.transfer.export_service import export_courses_batch
from src.services.xpex.module_journey import JOURNEY_SCHEMA


async def _tag_private(db, course, activity):
    course.public = False
    activity.activity_type = ActivityTypeEnum.TYPE_VIDEO
    activity.activity_sub_type = ActivitySubTypeEnum.SUBTYPE_VIDEO_HOSTED
    activity.extra_metadata = {"xpex_journey": {"schema": JOURNEY_SCHEMA, "role": "aula"}}
    db.add(course)
    db.add(activity)
    await db.commit()


@pytest.mark.asyncio
async def test_private_tag_cannot_be_removed_or_retyped_and_only_admin_publishes(
    db, course, activity, admin_user, regular_user, mock_request,
):
    await _tag_private(db, course, activity)
    before = dict(activity.extra_metadata)
    with patch.object(activities, "check_resource_access", new_callable=AsyncMock):
        for user, changes in [
            (regular_user, ActivityUpdate(extra_metadata={})),
            (regular_user, ActivityUpdate(published=True)),
            (admin_user, ActivityUpdate(extra_metadata=None)),
            (admin_user, ActivityUpdate(activity_type=ActivityTypeEnum.TYPE_CUSTOM)),
            (admin_user, ActivityUpdate(content={"unexpected": "replacement"})),
        ]:
            with pytest.raises(HTTPException) as denied:
                await activities.update_activity(mock_request, changes, activity.activity_uuid, user, db)
            assert denied.value.status_code == 403
        result = await activities.update_activity(
            mock_request, ActivityUpdate(published=False), activity.activity_uuid, admin_user, db,
        )
        assert not result.published and result.extra_metadata == before


@pytest.mark.asyncio
async def test_private_course_cannot_be_exported_cloned_or_made_public(
    db, course, activity, admin_user, regular_user, mock_request,
):
    await _tag_private(db, course, activity)
    for user in [regular_user, admin_user]:
        for attempt in [
            lambda user=user: export_courses_batch(mock_request, [course.course_uuid], user, db),
            lambda user=user: courses.clone_course(mock_request, course.course_uuid, user, db),
        ]:
            with pytest.raises(HTTPException) as denied:
                await attempt()
            assert denied.value.status_code == 403
    with pytest.raises(HTTPException) as denied:
        await courses.update_course(mock_request, CourseUpdate(public=True), course.course_uuid, admin_user, db)
    assert denied.value.status_code == 403
    rows = (await db.execute(select(Course))).scalars().all()
    assert len(rows) == 1 and not rows[0].public


@pytest.mark.asyncio
async def test_legacy_submission_cannot_be_moved_into_private_exam(
    db, org, course, chapter, activity, assignment, user_submission, regular_user, admin_user, mock_request,
):
    course.public = False
    db.add(course)
    data = activity.model_dump(exclude={"id"})
    data.update(activity_uuid="activity_private_target", activity_type=ActivityTypeEnum.TYPE_ASSIGNMENT,
                activity_sub_type=ActivitySubTypeEnum.SUBTYPE_ASSIGNMENT_ANY,
                extra_metadata={"xpex_journey": {"schema": JOURNEY_SCHEMA, "role": "avaliacao"}})
    target_activity = Activity(**data)
    db.add(target_activity)
    await db.flush()
    target_data = assignment.model_dump(exclude={"id"})
    target_data.update(assignment_uuid="assignment_private_target", activity_id=target_activity.id, published=False)
    target = Assignment(**target_data)
    db.add(target)
    await db.commit()
    with (
        patch.object(assignments, "check_resource_access", new_callable=AsyncMock),
        patch.object(assignments, "_is_assignment_instructor", new_callable=AsyncMock, return_value=True),
    ):
        with pytest.raises(HTTPException) as denied:
            await assignments.update_assignment_submission(
                mock_request, regular_user.id, assignment.assignment_uuid,
                AssignmentUserSubmissionCreate(assignment_id=target.id), admin_user, db,
            )
        assert denied.value.status_code == 403
    assert user_submission.assignment_id == assignment.id


@pytest.mark.asyncio
async def test_private_assessment_configuration_and_tasks_immutable(
    db, course, activity, assignment, assignment_task, admin_user, mock_request,
):
    from src.db.courses.assignments import AssignmentTaskUpdate, AssignmentUpdate

    course.public = False
    activity.activity_type = ActivityTypeEnum.TYPE_ASSIGNMENT
    activity.activity_sub_type = ActivitySubTypeEnum.SUBTYPE_ASSIGNMENT_ANY
    activity.extra_metadata = {"xpex_journey": {"schema": JOURNEY_SCHEMA, "role": "avaliacao"}}
    db.add(course)
    db.add(activity)
    await db.commit()
    with pytest.raises(HTTPException) as denied:
        await assignments.update_assignment(mock_request, assignment.assignment_uuid,
                                            AssignmentUpdate(passing_score=1), admin_user, db)
    assert denied.value.status_code == 403
    with pytest.raises(HTTPException) as denied:
        await assignments.update_assignment_task(mock_request, assignment_task.assignment_task_uuid,
                                                 AssignmentTaskUpdate(contents={"correct_answers": ["wrong"]}), admin_user, db)
    assert denied.value.status_code == 403
    result = await assignments.update_assignment(mock_request, assignment.assignment_uuid,
                                                 AssignmentUpdate(published=False), admin_user, db)
    assert result.published is False
