"""Fictional Course 001 journey: real enrollment, learning and grading services.

Only artificial fixture accounts and a disposable database are used.
The 12 activities model the course structure; this is not a lesson-media review.
"""
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlmodel import select
from src.db.courses.activities import Activity, ActivitySubTypeEnum, ActivityTypeEnum
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentTaskSubmissionUpdate,
    AssignmentTaskTypeEnum,
    AssignmentUserSubmissionStatus,
    GradingTypeEnum,
)
from src.db.courses.certifications import CertificateUser
from src.db.courses.chapter_activities import ChapterActivity
from src.db.trail_runs import TrailRun
from src.db.trail_steps import TrailStep
from src.services.courses import certifications
from src.services.courses.activities import assignments
from src.services.trail import trail
from src.services.xpex.launch_ops import StudentEnrollmentRequest, enroll_launch_student
from src.tests.services.test_certifications_service import _create_certification


@pytest.mark.asyncio
async def test_course001_learner_enroll_progress_fail_pass_retry_reject(
    db, org, course, chapter, activity, regular_user, admin_user, anonymous_user, mock_request,
):
    course.name = "Inteligência Artificial — do Básico ao Avançado (LAB)"
    db.add(course)
    timestamp = "2026-12-31T00:00:00Z"
    lessons = [activity]
    for i in range(2, 13):
        exam = i == 12
        node = Activity(
            id=i, name=f"LAB {i}", org_id=org.id, course_id=course.id,
            activity_uuid=f"activity_course001_lab_{i}", published=True,
            activity_type=ActivityTypeEnum.TYPE_ASSIGNMENT if exam else ActivityTypeEnum.TYPE_DYNAMIC,
            activity_sub_type=ActivitySubTypeEnum.SUBTYPE_ASSIGNMENT_ANY if exam else ActivitySubTypeEnum.SUBTYPE_DYNAMIC_PAGE,
            content={"type": "doc", "content": []},
        )
        db.add(node)
        db.add(ChapterActivity(
            order=i, chapter_id=chapter.id, activity_id=i, course_id=course.id,
            org_id=org.id, creation_date=timestamp, update_date=timestamp,
        ))
        if not exam:
            lessons.append(node)
    assessment = Assignment(
        id=1, title="Prova final LAB", description="Fictícia", due_date="", published=True,
        grading_type=GradingTypeEnum.PERCENTAGE, passing_score=70,
        allow_retries=True, max_retries=3, auto_grading=True,
        org_id=org.id, course_id=course.id, chapter_id=chapter.id,
        activity_id=12, assignment_uuid="assignment_course001_lab",
    )
    db.add(assessment)
    await db.commit()
    for i, weight, answer in [(1, 70, "modelo"), (2, 30, "evidência")]:
        db.add(AssignmentTask(
            title=f"Questão {i}", description="Sintética", hint="",
            assignment_type=AssignmentTaskTypeEnum.SHORT_ANSWER,
            contents={"correct_answers": [answer], "match_mode": "case_insensitive"},
            max_grade_value=weight, assignment_task_uuid=f"assignmenttask_course001_lab_{i}",
            assignment_id=assessment.id, org_id=org.id, course_id=course.id,
            chapter_id=chapter.id, activity_id=12, creation_date=timestamp, update_date=timestamp,
        ))
    await db.commit()
    await _create_certification(db, course, cert_uuid="certification_course001_lab")

    async def certificates():
        return (await db.execute(select(CertificateUser).where(
            CertificateUser.user_id == regular_user.id,
        ))).scalars().all()

    payload = StudentEnrollmentRequest(
        organization_slug=org.slug, email=regular_user.email, course_uuid=course.course_uuid,
    )
    assert not (await db.execute(select(TrailRun))).scalars().all()
    # Actual native launch enrollment (not a fake TrailRun or mocked grade).
    enrolled = await enroll_launch_student(payload, admin_user, db)
    assert enrolled["status"] == "enrolled"
    assert (await enroll_launch_student(payload, admin_user, db))["status"] == "already_enrolled"
    assert len((await db.execute(select(TrailRun))).scalars().all()) == 1

    with (
        patch.object(trail, "track", new_callable=AsyncMock),
        patch.object(trail, "dispatch_webhooks", new_callable=AsyncMock),
        patch.object(assignments, "track", new_callable=AsyncMock),
        patch.object(assignments, "dispatch_webhooks", new_callable=AsyncMock),
        patch.object(certifications, "track", new_callable=AsyncMock),
        patch.object(certifications, "dispatch_webhooks", new_callable=AsyncMock),
    ):
        for lesson in lessons:
            await trail.add_activity_to_trail(mock_request, regular_user, lesson.activity_uuid, db)
        steps = (await db.execute(select(TrailStep))).scalars().all()
        assert len(steps) == 11 and all(s.complete for s in steps)
        assert not await certificates()

        async def submit_and_check(attempt, a, b, grade, version=None):
            version = attempt if version is None else version
            for i, answer in [(1, a), (2, b)]:
                await assignments.handle_assignment_task_submission(
                    mock_request, f"assignmenttask_course001_lab_{i}",
                    AssignmentTaskSubmissionUpdate(
                        task_submission={"answer": answer}, expected_submission_version=version,
                    ),
                    regular_user, db,
                )
            result = await assignments.create_assignment_submission(
                mock_request, assessment.assignment_uuid, regular_user, db,
                expected_attempt_number=version,
            )
            assert result.attempt_number == attempt
            assert result.submission_version == version
            assert result.submission_status == AssignmentUserSubmissionStatus.GRADED
            assert result.grade == grade
            assert len(await certificates()) == int(grade >= 70)

        await submit_and_check(1, "errado", "errado", 0)
        attempt2 = await assignments.retry_assignment_submission(
            mock_request, assessment.assignment_uuid, regular_user, db, expected_attempt_number=1,
        )
        assert attempt2["attempt_number"] == 2 and not await certificates()
        with pytest.raises(HTTPException) as stale:
            await assignments.handle_assignment_task_submission(
                mock_request, "assignmenttask_course001_lab_1",
                AssignmentTaskSubmissionUpdate(
                    task_submission={"answer": "modelo"}, expected_attempt_number=1,
                ),
                regular_user, db,
            )
        assert stale.value.status_code == 409
        await submit_and_check(2, "modelo", "errado", 70)
        first_certificate = (await certificates())[0].user_certification_uuid
        proof = await certifications.get_certificate_by_user_certification_uuid(
            mock_request, first_certificate, anonymous_user, db,
        )
        assert proof["course"]["course_uuid"] == course.course_uuid
        attempt3 = await assignments.retry_assignment_submission(
            mock_request, assessment.assignment_uuid, regular_user, db, expected_attempt_number=2,
        )
        assert attempt3["attempt_number"] == 3 and not await certificates()
        with pytest.raises(HTTPException) as revoked:
            await certifications.get_certificate_by_user_certification_uuid(
                mock_request, first_certificate, anonymous_user, db,
            )
        assert revoked.value.status_code == 404
        await submit_and_check(3, "modelo", "evidência", 100)
        assert (await certificates())[0].user_certification_uuid != first_certificate
        with pytest.raises(HTTPException) as cap:
            await assignments.retry_assignment_submission(
                mock_request, assessment.assignment_uuid, regular_user, db, expected_attempt_number=3,
            )
        assert cap.value.status_code == 403
        rejected = await assignments.delete_assignment_submission(
            mock_request, regular_user.id, assessment.assignment_uuid, admin_user, db,
            expected_attempt_number=3,
        )
        assert rejected["attempt_number"] == 3 and rejected["submission_version"] == 4
        assert not await certificates()
        current = (await assignments.read_user_assignment_submissions_me(
            mock_request, assessment.assignment_uuid, regular_user, db,
        ))[0]
        assert current.attempt_number == 3 and current.submission_version == 4
        assert current.returned_for_review and current.submission_status == AssignmentUserSubmissionStatus.PENDING
        with pytest.raises(HTTPException) as stale_final:
            await assignments.create_assignment_submission(
                mock_request, assessment.assignment_uuid, regular_user, db,
                expected_attempt_number=3,
            )
        assert stale_final.value.status_code == 409
        await submit_and_check(3, "modelo", "evidência", 100, version=4)
        assert len(await certificates()) == 1
        steps = (await db.execute(select(TrailStep))).scalars().all()
        assert len(steps) == 12 and all(s.complete for s in steps)
