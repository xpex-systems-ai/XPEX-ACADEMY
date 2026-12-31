"""Database-backed regression coverage for the certificate passing gate."""
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlmodel import select
from src.db.courses.activities import ActivitySubTypeEnum, ActivityTypeEnum
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentTaskSubmission,
    AssignmentTaskTypeEnum,
    AssignmentUserSubmission,
    AssignmentUserSubmissionCreate,
    AssignmentUserSubmissionStatus,
    GradingTypeEnum,
)
from src.db.courses.certifications import CertificateUser
from src.db.trail_steps import TrailStep
from src.services.courses.activities.assignments import (
    grade_assignment_submission,
    update_assignment_submission,
)
from src.services.courses.certifications import (
    check_course_completion_and_create_certificate,
)
from src.tests.services.test_certifications_service import (
    _create_certificate_user,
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
        ("duplicate_submission", 100, False),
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
        if case == "duplicate_submission":
            db.add(AssignmentUserSubmission(
                assignment_id=assignment.id,
                user_id=regular_user.id,
                grade=100,
                submission_status=AssignmentUserSubmissionStatus.GRADED,
                assignmentusersubmission_uuid="assignmentusersubmission_cert_duplicate",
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



@pytest.mark.asyncio
async def test_manual_grading_and_status_updates_reconcile_only_learner_certificate(
    db, course, org, chapter, activity, regular_user, admin_user, mock_request,
):
    """A manual pass issues, a regrade fails/revokes, and a later pass reissues."""
    activity.activity_type = ActivityTypeEnum.TYPE_ASSIGNMENT
    activity.activity_sub_type = ActivitySubTypeEnum.SUBTYPE_ASSIGNMENT_ANY
    activity.published = True
    db.add(activity)
    certification = await _create_certification(db, course, cert_uuid="cert_manual_gate")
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
    assignment = Assignment(
        title="Manual assessment",
        description="",
        due_date="",
        published=True,
        auto_grading=False,
        grading_type=GradingTypeEnum.PERCENTAGE,
        passing_score=70,
        org_id=org.id,
        course_id=course.id,
        chapter_id=chapter.id,
        activity_id=activity.id,
        assignment_uuid="assignment_manual_cert_gate",
    )
    db.add(assignment)
    await db.commit()
    await db.refresh(assignment)
    task = AssignmentTask(
        title="Manual exercise",
        description="",
        hint="",
        assignment_type=AssignmentTaskTypeEnum.OTHER,
        contents={},
        max_grade_value=100,
        assignment_task_uuid="assignmenttask_manual_cert_gate",
        assignment_id=assignment.id,
        org_id=org.id,
        course_id=course.id,
        chapter_id=chapter.id,
        activity_id=activity.id,
        creation_date="2024-01-01T00:00:00",
        update_date="2024-01-01T00:00:00",
    )
    db.add(task)
    db.add(AssignmentUserSubmission(
        assignment_id=assignment.id,
        user_id=regular_user.id,
        grade=0,
        submission_status=AssignmentUserSubmissionStatus.SUBMITTED,
        assignmentusersubmission_uuid="assignmentusersubmission_manual_cert_gate",
        creation_date="2024-01-01T00:00:00",
        update_date="2024-01-01T00:00:00",
    ))
    await db.commit()
    await db.refresh(task)
    task_submission = AssignmentTaskSubmission(
        assignment_task_submission_uuid="assignmenttasksubmission_manual_cert_gate",
        assignment_task_id=task.id,
        user_id=regular_user.id,
        course_id=course.id,
        chapter_id=chapter.id,
        activity_id=activity.id,
        assignment_type=AssignmentTaskTypeEnum.OTHER,
        task_submission={},
        grade=100,
        manually_graded=True,
        task_submission_grade_feedback="",
        creation_date="2024-01-01T00:00:00",
        update_date="2024-01-01T00:00:00",
    )
    db.add(task_submission)
    await db.commit()
    other_certificate = await _create_certificate_user(
        db, certification, admin_user, cert_user_id=99,
        user_certification_uuid="OTHER-LEARNER-CERT",
    )
    other_uuid = other_certificate.user_certification_uuid

    async def learner_certificates():
        return (await db.execute(
            select(CertificateUser).where(
                CertificateUser.certification_id == certification.id,
                CertificateUser.user_id == regular_user.id,
            )
        )).scalars().all()

    async def assert_other_preserved():
        others = (await db.execute(
            select(CertificateUser).where(
                CertificateUser.certification_id == certification.id,
                CertificateUser.user_id == admin_user.id,
            )
        )).scalars().all()
        assert len(others) == 1
        assert others[0].user_certification_uuid == other_uuid

    with patch(
        "src.services.courses.activities.assignments.authorize_assignment_access",
        new_callable=AsyncMock,
    ), patch(
        "src.services.courses.activities.assignments._is_assignment_instructor",
        new_callable=AsyncMock,
        return_value=True,
    ), patch(
        "src.services.courses.activities.assignments.dispatch_webhooks", new_callable=AsyncMock,
    ), patch(
        "src.services.courses.certifications.track", new_callable=AsyncMock,
    ), patch(
        "src.services.courses.certifications.dispatch_webhooks", new_callable=AsyncMock,
    ):
        assert not await check_course_completion_and_create_certificate(
            mock_request, regular_user.id, course.id, db
        )
        first = await grade_assignment_submission(
            mock_request, regular_user.id, assignment.assignment_uuid, admin_user, db
        )
        assert first["passed"] is True
        first_certs = await learner_certificates()
        assert len(first_certs) == 1
        first_uuid = first_certs[0].user_certification_uuid
        await assert_other_preserved()

        task_submission.grade = 0
        db.add(task_submission)
        await db.commit()
        failed = await grade_assignment_submission(
            mock_request, regular_user.id, assignment.assignment_uuid, admin_user, db
        )
        assert failed["passed"] is False
        assert await learner_certificates() == []
        await assert_other_preserved()

        task_submission.grade = 70
        db.add(task_submission)
        await db.commit()
        passed = await grade_assignment_submission(
            mock_request, regular_user.id, assignment.assignment_uuid, admin_user, db
        )
        assert passed["passed"] is True
        second_certs = await learner_certificates()
        assert len(second_certs) == 1
        assert second_certs[0].user_certification_uuid != first_uuid
        await assert_other_preserved()

        with pytest.raises(HTTPException) as exc:
            await update_assignment_submission(
                mock_request, regular_user.id, assignment.assignment_uuid,
                AssignmentUserSubmissionCreate(assignment_id=assignment.id, user_id=admin_user.id),
                admin_user, db,
            )
        assert exc.value.status_code == 400
        assert len(await learner_certificates()) == 1
        await assert_other_preserved()

        # A finalized attempt cannot be silently reopened by a generic update.
        with pytest.raises(HTTPException) as exc:
            await update_assignment_submission(
                mock_request, regular_user.id, assignment.assignment_uuid,
                AssignmentUserSubmissionCreate(
                    assignment_id=assignment.id, grade=0,
                    submission_status=AssignmentUserSubmissionStatus.PENDING,
                ),
                admin_user, db,
            )
        assert exc.value.status_code == 409
        assert len(await learner_certificates()) == 1
        await assert_other_preserved()

        await update_assignment_submission(
            mock_request, regular_user.id, assignment.assignment_uuid,
            AssignmentUserSubmissionCreate(
                assignment_id=assignment.id, grade=70,
                submission_status=AssignmentUserSubmissionStatus.GRADED,
            ),
            admin_user, db,
        )
        assert len(await learner_certificates()) == 1
        await assert_other_preserved()

        # Preserve invalid/duplicate target rejection and prohibit moving
        # a graded attempt (its assessment evidence must stay intact).
        with pytest.raises(HTTPException) as exc:
            await update_assignment_submission(
                mock_request, regular_user.id, assignment.assignment_uuid,
                AssignmentUserSubmissionCreate(assignment_id=999999),
                admin_user, db,
            )
        assert exc.value.status_code == 400
        assert len(await learner_certificates()) == 1
        target = Assignment(
            title="Replacement assessment",
            description="",
            due_date="",
            published=False,
            grading_type=GradingTypeEnum.PERCENTAGE,
            passing_score=70,
            org_id=org.id,
            course_id=course.id,
            chapter_id=chapter.id,
            activity_id=activity.id,
            assignment_uuid="assignment_replacement_cert_gate",
        )
        db.add(target)
        await db.commit()
        await db.refresh(target)
        duplicate_target = AssignmentUserSubmission(
            assignment_id=target.id,
            user_id=regular_user.id,
            grade=0,
            submission_status=AssignmentUserSubmissionStatus.PENDING,
            assignmentusersubmission_uuid="assignmentusersubmission_replacement_cert_gate",
            creation_date="2024-01-01T00:00:00",
            update_date="2024-01-01T00:00:00",
        )
        db.add(duplicate_target)
        await db.commit()
        with pytest.raises(HTTPException) as exc:
            await update_assignment_submission(
                mock_request, regular_user.id, assignment.assignment_uuid,
                AssignmentUserSubmissionCreate(assignment_id=target.id),
                admin_user, db,
            )
        assert exc.value.status_code == 409
        assert len(await learner_certificates()) == 1
        await db.delete(duplicate_target)
        await db.commit()
        with pytest.raises(HTTPException) as exc:
            await update_assignment_submission(
                mock_request, regular_user.id, assignment.assignment_uuid,
                AssignmentUserSubmissionCreate(
                    assignment_id=target.id, grade=100,
                    submission_status=AssignmentUserSubmissionStatus.GRADED,
                ),
                admin_user, db,
            )
        assert exc.value.status_code == 409
        assert len(await learner_certificates()) == 1
        await assert_other_preserved()


