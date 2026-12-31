"""Opt-in tests using a disposable PostgreSQL service, never the Academy DB."""
import asyncio
import os
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import SQLModel, select
from sqlmodel.ext.asyncio.session import AsyncSession
from src.db.courses.activities import ActivitySubTypeEnum, ActivityTypeEnum
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentTaskSubmission,
    AssignmentTaskTypeEnum,
    AssignmentUserSubmission,
    AssignmentUserSubmissionStatus,
    GradingTypeEnum,
)
from src.db.courses.certifications import CertificateUser, Certifications
from src.db.courses.chapter_activities import ChapterActivity
from src.db.courses.course_chapters import CourseChapter
from src.db.resource_authors import ResourceAuthor
from src.db.roles import Role
from src.db.trail_steps import TrailStep
from src.db.user_organizations import UserOrganization
from src.db.usergroup_resources import UserGroupResource
from src.db.usergroup_user import UserGroupUser
from src.services.courses import certifications
from src.services.courses.activities import assignments
from src.tests.services.test_certifications_service import (
    _create_certificate_user,
    _create_certification,
    _create_trail_complete_graph,
)

# Re-run the same serial fictional student journey against the disposable
# PostgreSQL fixture (the ordinary API suite runs it against SQLite).
from src.tests.services.test_course001_student_journey import (
    test_course001_learner_enroll_progress_fail_pass_retry_reject as run_course001_journey,
)

DSN = os.environ.get("XPEX_TEST_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="isolated PostgreSQL lab not configured")


@pytest.fixture
async def engine():
    url = make_url(DSN)
    if (
        url.drivername != "postgresql+asyncpg"
        or url.host not in {"127.0.0.1", "localhost"}
        or url.database != "xpex_certificate_lab"
        or url.username != "lab"
        or url.query
    ):
        pytest.fail("Refuse non-local or non-lab PostgreSQL DSN")
    schema = "xpex_lab_" + uuid4().hex
    bootstrap = create_async_engine(url)
    async with bootstrap.begin() as conn:
        await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    eng = create_async_engine(url, connect_args={"server_settings": {"search_path": schema}})
    models = (
        CertificateUser, Certifications, Assignment, AssignmentTask,
        AssignmentTaskSubmission, AssignmentUserSubmission, TrailStep,
        ChapterActivity, CourseChapter, Role, UserOrganization,
        ResourceAuthor, UserGroupResource, UserGroupUser,
    )
    tables = {model.__table__ for model in models}
    while True:
        expanded = tables | {fk.column.table for table in tables for fk in table.foreign_keys}
        if expanded == tables:
            break
        tables = expanded
    try:
        async with eng.begin() as conn:
            await conn.run_sync(lambda sync: SQLModel.metadata.create_all(sync, tables=list(tables)))
        yield eng
    finally:
        await eng.dispose()
        async with bootstrap.begin() as conn:
            await conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await bootstrap.dispose()


@pytest.fixture
async def passed_exam(db, org, course, chapter, activity, regular_user):
    activity.activity_type = ActivityTypeEnum.TYPE_ASSIGNMENT
    activity.activity_sub_type = ActivitySubTypeEnum.SUBTYPE_ASSIGNMENT_ANY
    db.add(activity)
    cert = await _create_certification(db, course, cert_uuid="pg_cert")
    await _create_trail_complete_graph(db, org, course, regular_user)
    db.add(TrailStep(
        complete=True, teacher_verified=False, grade="", data={}, trailrun_id=1,
        trail_id=1, activity_id=activity.id, course_id=course.id,
        org_id=org.id, user_id=regular_user.id, creation_date="2024-01-01",
        update_date="2024-01-01",
    ))
    assignment = Assignment(
        title="Test exam", description="", due_date="", published=True,
        grading_type=GradingTypeEnum.PERCENTAGE, passing_score=70,
        allow_retries=True, max_retries=3, org_id=org.id, course_id=course.id,
        chapter_id=chapter.id, activity_id=activity.id, assignment_uuid="pg_assignment",
    )
    db.add(assignment)
    await db.commit()
    await db.refresh(assignment)
    db.add(AssignmentTask(
        title="Test task", description="", hint="", assignment_type=AssignmentTaskTypeEnum.QUIZ,
        contents={}, max_grade_value=100, assignment_task_uuid="pg_task",
        assignment_id=assignment.id, org_id=org.id, course_id=course.id,
        chapter_id=chapter.id, activity_id=activity.id, creation_date="2024-01-01",
        update_date="2024-01-01",
    ))
    db.add(AssignmentUserSubmission(
        assignment_id=assignment.id, user_id=regular_user.id, grade=100,
        submission_status=AssignmentUserSubmissionStatus.GRADED,
        assignmentusersubmission_uuid="pg_submission", attempt_number=1,
        creation_date="2024-01-01", update_date="2024-01-01",
    ))
    await db.commit()
    return cert, assignment


@pytest.mark.asyncio
async def test_issue_racing_retry_final_state_revoked(
    engine, db, course, regular_user, admin_user, mock_request, passed_exam,
):
    cert, assignment = passed_exam
    # Other learner's historical certificate must not be removed.
    await _create_certificate_user(db, cert, admin_user, cert_user_id=100)
    # The fixture uses explicit cert PK 100, avoiding collisions with the
    # auto sequence when the issue attempt creates a fresh row.
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    ready, release, retry_started = asyncio.Event(), asyncio.Event(), asyncio.Event()
    eligibility_fn = certifications._required_assessments_passed
    lock_fn = certifications.lock_course_learner

    async with factory() as issuer, factory() as retry_db:
        async def checkpoint(user_id, course_id, session):
            result = await eligibility_fn(user_id, course_id, session)
            if session is issuer:
                ready.set()
                await asyncio.wait_for(release.wait(), 5)
            return result

        async def retry_lock(user_id, course_id, session):
            retry_started.set()
            return await lock_fn(user_id, course_id, session)

        with (
            patch.object(certifications, "_required_assessments_passed", checkpoint),
            patch.object(assignments, "lock_course_learner", retry_lock),
            patch.object(assignments, "check_resource_access", new_callable=AsyncMock),
            patch.object(certifications, "track", new_callable=AsyncMock),
            patch.object(certifications, "dispatch_webhooks", new_callable=AsyncMock),
        ):
            issue_task = asyncio.create_task(certifications.check_course_completion_and_create_certificate(
                mock_request, regular_user.id, course.id, issuer,
            ))
            await asyncio.wait_for(ready.wait(), 5)
            retry_task = asyncio.create_task(assignments.retry_assignment_submission(
                mock_request, assignment.assignment_uuid, regular_user, retry_db,
            ))
            await asyncio.wait_for(retry_started.wait(), 5)
            try:
                done, _ = await asyncio.wait({retry_task}, timeout=0.2)
                assert not done, "Retry must wait while issue holds learner/course lock"
            finally:
                release.set()
            assert await asyncio.wait_for(issue_task, 5) is True
            retry_result = await asyncio.wait_for(retry_task, 5)
            assert retry_result["attempt_number"] == 2

    async with factory() as verify:
        links = (await verify.execute(select(CertificateUser))).scalars().all()
        assert {link.user_id for link in links} == {admin_user.id}
        submission = (await verify.execute(select(AssignmentUserSubmission))).scalars().one()
        assert submission.submission_status == AssignmentUserSubmissionStatus.PENDING
        assert submission.grade == 0


@pytest.mark.asyncio
async def test_parallel_issuance_creates_exactly_one(
    engine, course, regular_user, mock_request, passed_exam,
):
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def issue():
        async with factory() as session:
            return await certifications.check_course_completion_and_create_certificate(
                mock_request, regular_user.id, course.id, session,
            )

    with (
        patch.object(certifications, "track", new_callable=AsyncMock) as track,
        patch.object(certifications, "dispatch_webhooks", new_callable=AsyncMock),
    ):
        results = await asyncio.wait_for(asyncio.gather(issue(), issue()), 10)
        assert sorted(results) == [False, True]
        assert track.await_count == 1
    async with factory() as verify:
        links = (await verify.execute(select(CertificateUser))).scalars().all()
        assert len(links) == 1


@pytest.mark.asyncio
async def test_retry_revokes_all_configurations_and_duplicates(
    engine, db, org, course, regular_user, admin_user, mock_request, passed_exam,
):
    cert, assignment = passed_exam
    another = await _create_certification(db, course, cert_id=2, cert_uuid="pg_cert_other")
    await _create_certificate_user(db, cert, regular_user, cert_user_id=11, user_certification_uuid="PG-001")
    await _create_certificate_user(db, cert, regular_user, cert_user_id=12, user_certification_uuid="PG-002")
    await _create_certificate_user(db, another, regular_user, cert_user_id=13, user_certification_uuid="PG-003")
    await _create_certificate_user(db, another, admin_user, cert_user_id=14, user_certification_uuid="PG-004")
    with patch.object(assignments, "check_resource_access", new_callable=AsyncMock):
        await assignments.retry_assignment_submission(mock_request, assignment.assignment_uuid, regular_user, db)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as verify:
        links = (await verify.execute(select(CertificateUser))).scalars().all()
        assert len(links) == 1
        assert links[0].user_id == admin_user.id


@pytest.mark.asyncio
async def test_stale_grade_waits_for_retry_then_rejects(
    engine, course, regular_user, admin_user, mock_request, passed_exam,
):
    from fastapi import HTTPException

    _, assignment = passed_exam
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    grade_started = asyncio.Event()
    original_lock = assignments.lock_course_learner

    async with factory() as retry_db, factory() as grade_db:
        async def checkpoint(user_id, course_id, session):
            if session is grade_db:
                grade_started.set()
            return await original_lock(user_id, course_id, session)

        await original_lock(regular_user.id, course.id, retry_db)
        with (
            patch.object(assignments, "lock_course_learner", checkpoint),
            patch.object(assignments, "check_resource_access", new_callable=AsyncMock),
            patch.object(assignments, "authorize_assignment_access", new_callable=AsyncMock),
        ):
            stale_grade = asyncio.create_task(assignments.grade_assignment_submission(
                mock_request, regular_user.id, assignment.assignment_uuid,
                admin_user, grade_db, expected_attempt_number=1,
            ))
            await asyncio.wait_for(grade_started.wait(), 5)
            done, _ = await asyncio.wait({stale_grade}, timeout=0.2)
            assert not done
            retry = await assignments.retry_assignment_submission(
                mock_request, assignment.assignment_uuid, regular_user, retry_db,
                expected_attempt_number=1,
            )
            assert retry["attempt_number"] == 2
            with pytest.raises(HTTPException) as err:
                await asyncio.wait_for(stale_grade, 5)
            assert err.value.status_code == 409

    async with factory() as verify:
        submission = (await verify.execute(select(AssignmentUserSubmission))).scalars().one()
        assert submission.attempt_number == 2
        assert submission.submission_status == AssignmentUserSubmissionStatus.PENDING
        assert submission.grade == 0


@pytest.mark.asyncio
async def test_late_submission_webhook_cannot_complete_new_attempt(
    engine, course, regular_user, admin_user, mock_request, passed_exam,
):
    """Hold the submission after its commit while a grade and retry finish."""
    from fastapi import HTTPException

    _, assignment = passed_exam
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    entered, release = asyncio.Event(), asyncio.Event()

    async def webhook(*args, **kwargs):
        if kwargs.get("event_name") == assignments.analytics_events.ASSIGNMENT_SUBMITTED:
            entered.set()
            await asyncio.wait_for(release.wait(), 5)

    with (
        patch.object(assignments, "check_resource_access", new_callable=AsyncMock),
        patch.object(assignments, "authorize_assignment_access", new_callable=AsyncMock),
        patch.object(assignments, "authorization_verify_based_on_roles", new_callable=AsyncMock, return_value=False),
        patch.object(assignments, "track", new_callable=AsyncMock),
        patch.object(assignments, "dispatch_webhooks", webhook),
    ):
        async with factory() as first_retry:
            await assignments.retry_assignment_submission(
                mock_request, assignment.assignment_uuid, regular_user, first_retry, expected_attempt_number=1,
            )
        async with factory() as submit_db:
            submit = asyncio.create_task(assignments.create_assignment_submission(
                mock_request, assignment.assignment_uuid, regular_user, submit_db, expected_attempt_number=2,
            ))
            await asyncio.wait_for(entered.wait(), 5)
            try:
                async with factory() as grade_db:
                    await assignments.grade_assignment_submission(
                        mock_request, regular_user.id, assignment.assignment_uuid, admin_user,
                        grade_db, expected_attempt_number=2,
                    )
                async with factory() as retry_db:
                    result = await assignments.retry_assignment_submission(
                        mock_request, assignment.assignment_uuid, regular_user,
                        retry_db, expected_attempt_number=2,
                    )
                    assert result["attempt_number"] == 3
            finally:
                release.set()
            with pytest.raises(HTTPException) as err:
                await asyncio.wait_for(submit, 5)
            assert err.value.status_code == 409

    async with factory() as verify:
        submission = (await verify.execute(select(AssignmentUserSubmission))).scalars().one()
        step = (await verify.execute(select(TrailStep).where(
            TrailStep.activity_id == assignment.activity_id,
            TrailStep.user_id == regular_user.id,
        ))).scalars().one()
        assert submission.attempt_number == 3
        assert submission.submission_status == AssignmentUserSubmissionStatus.PENDING
        assert submission.grade == 0 and not step.complete
        assert not (await verify.execute(select(CertificateUser))).scalars().all()


@pytest.mark.asyncio
async def test_course001_journey_on_postgresql(
    db, org, course, chapter, activity, regular_user, admin_user, anonymous_user, mock_request,
):
    await run_course001_journey(
        db, org, course, chapter, activity, regular_user, admin_user, anonymous_user, mock_request,
    )


@pytest.mark.asyncio
async def test_native_stage_serializes_and_never_duplicates(engine, db, course, chapter, org, admin_user, tmp_path):
    """Real Postgres row locks; synthetic payload/storage, no real course media."""
    import hashlib

    from src.db.courses.activities import Activity
    from src.services.xpex import module_stage

    course.public = False
    course.published = False
    db.add(course)
    await db.commit()
    blobs = {"aula.mp4": b"synthetic video", "caderno.pdf": b"synthetic document"}
    for name, blob in blobs.items():
        (tmp_path / name).write_bytes(blob)
    package = {
        "directory": tmp_path,
        "manifest": {"sha256": {name: hashlib.sha256(blob).hexdigest() for name, blob in blobs.items()}},
        "diagnostic": [],
        "data": {"map": [], "flashcards": [], "quiz": [], "cases": [],
                 "assessment": [{"q": "Synthetic?", "o": ["Yes", "No"], "a": 0}],
                 "project": {"brief": "Synthetic", "rubric": [["Evidence", 100]]}},
    }
    args = {"org_uuid": org.org_uuid, "course_uuid": course.course_uuid,
            "chapter_uuid": chapter.chapter_uuid, "operator_id": admin_user.id,
            "package": package, "execute": True}
    ready, release = asyncio.Event(), asyncio.Event()
    async def upload_video(*_args):
        ready.set()
        await asyncio.wait_for(release.wait(), 5)
        return "aula.mp4"
    async def upload_pdf(*_args):
        return "caderno.pdf"
    async def read_content(_directory, _type, _org, filename):
        return blobs[filename]
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as first, factory() as second:
        with (
            patch.object(module_stage, "load_module_package", return_value=package),
            patch.object(module_stage, "require_durable_media_storage", return_value="DURABLE_OBJECT_STORAGE"),
            patch.object(module_stage, "upload_video", upload_video),
            patch.object(module_stage, "upload_pdf", upload_pdf),
            patch.object(module_stage, "read_content", read_content),
        ):
            task_one = asyncio.create_task(module_stage.stage_native_module(first, **args))
            await asyncio.wait_for(ready.wait(), 5)
            task_two = asyncio.create_task(module_stage.stage_native_module(second, **args))
            try:
                done, _ = await asyncio.wait({task_two}, timeout=0.2)
                assert not done, "second stage must block on the first transaction"
            finally:
                release.set()
            assert (await asyncio.wait_for(task_one, 5))["status"] == "STAGED_PRIVATE"
            with pytest.raises(ValueError, match="not empty"):
                await asyncio.wait_for(task_two, 5)
            await second.rollback()
    async with factory() as check:
        activities = (await check.execute(select(Activity).where(Activity.course_id == course.id))).scalars().all()
        assert len(activities) == 9
        assert all(not item.published for item in activities)


@pytest.mark.asyncio
async def test_native_stage_rechecks_course_after_waiting_for_publication(engine, db, course, chapter, org, admin_user):
    """If publication wins the course lock, staging must refuse before media access."""
    from src.db.courses.courses import Course
    from src.services.xpex import module_stage

    course.public = False
    course.published = False
    db.add(course)
    await db.commit()
    args = {"org_uuid": org.org_uuid, "course_uuid": course.course_uuid,
            "chapter_uuid": chapter.chapter_uuid, "operator_id": admin_user.id,
            "package": {}, "execute": True}
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as publisher, factory() as staging:
        row = (await publisher.execute(select(Course).where(Course.id == course.id).with_for_update())).scalars().one()
        row.published = True
        publisher.add(row)
        await publisher.flush()
        with patch.object(module_stage, "load_module_package", side_effect=AssertionError("must not access package")):
            task = asyncio.create_task(module_stage.stage_native_module(staging, **args))
            done, _ = await asyncio.wait({task}, timeout=0.2)
            assert not done
            await publisher.commit()
            with pytest.raises(ValueError, match="Refuse live/public course"):
                await asyncio.wait_for(task, 5)
            await staging.rollback()
