"""Database-backed regression coverage for the certificate passing gate."""
from unittest.mock import AsyncMock, patch

import pytest
from sqlmodel import select
from src.db.courses.activities import ActivitySubTypeEnum, ActivityTypeEnum
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentTaskTypeEnum,
    AssignmentUserSubmission,
    AssignmentUserSubmissionStatus,
    GradingTypeEnum,
)
from src.db.courses.certifications import CertificateUser
from src.db.trail_steps import TrailStep
from src.services.courses.certifications import (
    check_course_completion_and_create_certificate,
)
from src.tests.services.test_certifications_service import (
    _create_certification,
    _create_trail_complete_graph,
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case,grade,expected",
    [
        ("missing_assignment", None, False),
        ("unpublished_assignment", None, False),
        ("missing_submission", None, False),
        ("other_learner", 100, False),
        ("pending_submission", 100, False),
        ("no_grading_capacity", 100, False),
        ("graded", 0, False),
        ("graded", 69, False),
        ("graded", 70, True),
        ("graded", 100, True),
    ],
)
async def test_certificate_requires_passing_assessment(
    db, course, org, chapter, activity, regular_user, admin_user, mock_request,
    case, grade, expected,
):
    """Even a completed trail cannot certify missing, ungraded or failed work."""
    activity.activity_type = ActivityTypeEnum.TYPE_ASSIGNMENT
    activity.activity_sub_type = ActivitySubTypeEnum.SUBTYPE_ASSIGNMENT_ANY
    activity.published = True
    db.add(activity)
    certification = await _create_certification(db, course, cert_uuid="cert_required_assessment")
    await _create_trail_complete_graph(db, org, course, regular_user)
    db.add(TrailStep(
        complete=True,
        teacher_verified=False,
        grade="",
        data={},
        trailrun_id=1,
        trail_id=1,
        activity_id=activity.id,
        course_id=course.id,
        org_id=org.id,
        user_id=regular_user.id,
        creation_date="2024-01-01T00:00:00",
        update_date="2024-01-01T00:00:00",
    ))
    if case != "missing_assignment":
        assignment = Assignment(
            title="Required assessment",
            description="",
            due_date="",
            published=case != "unpublished_assignment",
            grading_type=GradingTypeEnum.PERCENTAGE,
            passing_score=70,
            org_id=org.id,
            course_id=course.id,
            chapter_id=chapter.id,
            activity_id=activity.id,
            assignment_uuid="assignment_cert_gate",
        )
        db.add(assignment)
        await db.commit()
        await db.refresh(assignment)
        db.add(AssignmentTask(
            title="Quiz",
            description="",
            hint="",
            assignment_type=AssignmentTaskTypeEnum.QUIZ,
            contents={},
            max_grade_value=0 if case == "no_grading_capacity" else 100,
            assignment_task_uuid="assignmenttask_cert_gate",
            assignment_id=assignment.id,
            org_id=org.id,
            course_id=course.id,
            chapter_id=chapter.id,
            activity_id=activity.id,
            creation_date="2024-01-01T00:00:00",
            update_date="2024-01-01T00:00:00",
        ))
        if grade is not None:
            db.add(AssignmentUserSubmission(
                assignment_id=assignment.id,
                user_id=admin_user.id if case == "other_learner" else regular_user.id,
                grade=grade,
                submission_status=(
                    AssignmentUserSubmissionStatus.PENDING
                    if case == "pending_submission"
                    else AssignmentUserSubmissionStatus.GRADED
                ),
                assignmentusersubmission_uuid="assignmentusersubmission_cert_gate",
                creation_date="2024-01-01T00:00:00",
                update_date="2024-01-01T00:00:00",
            ))
    await db.commit()

    with patch(
        "src.services.courses.certifications.track", new_callable=AsyncMock
    ), patch(
        "src.services.courses.certifications.dispatch_webhooks", new_callable=AsyncMock
    ) as webhooks:
        result = await check_course_completion_and_create_certificate(
            mock_request, regular_user.id, course.id, db
        )
    awarded = (await db.execute(
        select(CertificateUser).where(
            CertificateUser.certification_id == certification.id,
            CertificateUser.user_id == regular_user.id,
        )
    )).scalars().all()
    assert result is expected
    assert len(awarded) == int(expected)
    assert webhooks.await_count == int(expected)

