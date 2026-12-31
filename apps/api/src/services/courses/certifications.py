import logging
import secrets
from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException, Request
from sqlalchemy import text
from sqlmodel import func, select
from sqlmodel.ext.asyncio.session import AsyncSession
from src.db.courses.activities import Activity, ActivityTypeEnum
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentUserSubmission,
    AssignmentUserSubmissionStatus,
)
from src.db.courses.certifications import (
    CertificateUser,
    CertificateUserRead,
    CertificationCreate,
    CertificationRead,
    Certifications,
    CertificationUpdate,
)
from src.db.courses.chapter_activities import ChapterActivity
from src.db.courses.courses import Course
from src.db.trail_steps import TrailStep
from src.db.users import AnonymousUser, PublicUser
from src.security.rbac import AccessAction, check_resource_access
from src.services.analytics import events as analytics_events
from src.services.analytics.analytics import track
from src.services.webhooks.dispatch import dispatch_webhooks

logger = logging.getLogger(__name__)

async def lock_course_learner(
    user_id: int, course_id: int, db_session: AsyncSession,
) -> None:
    """Serialize certificate eligibility and submission mutations for one learner/course.

    PostgreSQL's two-integer transaction-scoped advisory lock is acquired
    before reading mutable eligibility. Commit/rollback releases it; callers
    with multiple commits must reacquire before their next mutation.
    SQLite tests use their single-writer fixture; do not claim PG concurrency
    coverage from SQLite.
    """
    if db_session.get_bind().dialect.name == "postgresql":
        await db_session.execute(
            text("SELECT pg_advisory_xact_lock(CAST(:course_id AS integer), CAST(:user_id AS integer))"),
            {"course_id": course_id, "user_id": user_id},
        )



####################################################
# CRUD
####################################################


async def create_certification(
    request: Request,
    certification_object: CertificationCreate,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> CertificationRead:
    """Create a new certification for a course"""
    
    # Check if course exists
    statement = select(Course).where(Course.id == certification_object.course_id)
    course = (await db_session.execute(statement)).scalars().first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    # RBAC check
    await check_resource_access(request, db_session, current_user, course.course_uuid, AccessAction.CREATE)

    # Create certification
    certification = Certifications(
        course_id=certification_object.course_id,
        config=certification_object.config or {},
        certification_uuid=str(f"certification_{uuid4()}"),
        creation_date=str(datetime.now(UTC).astimezone().replace(tzinfo=None)),
        update_date=str(datetime.now(UTC).astimezone().replace(tzinfo=None)),
    )

    # Insert certification in DB
    db_session.add(certification)
    await db_session.commit()
    await db_session.refresh(certification)

    return CertificationRead(**certification.model_dump())


async def get_certification(
    request: Request,
    certification_uuid: str,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> CertificationRead:
    """Get a single certification by certification_id"""
    
    statement = select(Certifications).where(Certifications.certification_uuid == certification_uuid)
    certification = (await db_session.execute(statement)).scalars().first()

    if not certification:
        raise HTTPException(
            status_code=404,
            detail="Certification not found",
        )

    # Get course for RBAC check
    statement = select(Course).where(Course.id == certification.course_id)
    course = (await db_session.execute(statement)).scalars().first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    # RBAC check
    await check_resource_access(request, db_session, current_user, course.course_uuid, AccessAction.READ)

    return CertificationRead(**certification.model_dump())


async def get_certifications_by_course(
    request: Request,
    course_uuid: str,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> list[CertificationRead]:
    """Get all certifications for a course"""
    
    # Get course for RBAC check
    statement = select(Course).where(Course.course_uuid == course_uuid)
    course = (await db_session.execute(statement)).scalars().first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    # RBAC check
    await check_resource_access(request, db_session, current_user, course_uuid, AccessAction.READ)

    # Get certifications for this course
    statement = select(Certifications).where(Certifications.course_id == course.id)
    certifications = (await db_session.execute(statement)).scalars().all()

    return [CertificationRead(**certification.model_dump()) for certification in certifications]


async def update_certification(
    request: Request,
    certification_uuid: str,
    certification_object: CertificationUpdate,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> CertificationRead:
    """Update a certification"""
    
    statement = select(Certifications).where(Certifications.certification_uuid == certification_uuid)
    certification = (await db_session.execute(statement)).scalars().first()

    if not certification:
        raise HTTPException(
            status_code=404,
            detail="Certification not found",
        )

    # Get course for RBAC check
    statement = select(Course).where(Course.id == certification.course_id)
    course = (await db_session.execute(statement)).scalars().first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    # RBAC check
    await check_resource_access(request, db_session, current_user, course.course_uuid, AccessAction.UPDATE)

    # Update only the fields that were passed in
    for var, value in vars(certification_object).items():
        if value is not None:
            setattr(certification, var, value)

    # Update the update_date
    certification.update_date = str(datetime.now(UTC).astimezone().replace(tzinfo=None))

    db_session.add(certification)
    await db_session.commit()
    await db_session.refresh(certification)

    return CertificationRead(**certification.model_dump())


async def delete_certification(
    request: Request,
    certification_uuid: str,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> dict:
    """Delete a certification"""
    
    statement = select(Certifications).where(Certifications.certification_uuid == certification_uuid)
    certification = (await db_session.execute(statement)).scalars().first()

    if not certification:
        raise HTTPException(
            status_code=404,
            detail="Certification not found",
        )

    # Get course for RBAC check
    statement = select(Course).where(Course.id == certification.course_id)
    course = (await db_session.execute(statement)).scalars().first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    # RBAC check
    await check_resource_access(request, db_session, current_user, course.course_uuid, AccessAction.DELETE)

    await db_session.delete(certification)
    await db_session.commit()

    return {"detail": "Certification deleted successfully"}


####################################################
# Certificate User Functions
####################################################


async def create_certificate_user(
    request: Request,
    user_id: int,
    certification_id: int,
    db_session: AsyncSession,
    current_user: PublicUser | AnonymousUser | None = None,
) -> CertificateUserRead:
    """
    Create a certificate user link
    
    SECURITY NOTES:
    - This function should only be called by authorized users (course owners, instructors, or system)
    - When called from check_course_completion_and_create_certificate, it's a system operation
    - When called directly, requires proper RBAC checks
    """
    
    # Check if certification exists
    statement = select(Certifications).where(Certifications.id == certification_id)
    certification = (await db_session.execute(statement)).scalars().first()

    if not certification:
        raise HTTPException(
            status_code=404,
            detail="Certification not found",
        )

    # SECURITY: If current_user is provided, perform RBAC check
    if current_user:
        # Get course for RBAC check
        statement = select(Course).where(Course.id == certification.course_id)
        course = (await db_session.execute(statement)).scalars().first()

        if not course:
            raise HTTPException(
                status_code=404,
                detail="Course not found",
            )

        # Require course ownership or instructor role for creating certificates
        await check_resource_access(request, db_session, current_user, course.course_uuid, AccessAction.CREATE)

    await lock_course_learner(user_id, certification.course_id, db_session)

    # Check if certificate user already exists
    statement = select(CertificateUser).where(
        CertificateUser.user_id == user_id,
        CertificateUser.certification_id == certification_id
    )
    existing_certificate_user = (await db_session.execute(statement)).scalars().first()

    if existing_certificate_user:
        raise HTTPException(
            status_code=400,
            detail="User already has a certificate for this course",
        )

    # Generate readable certificate user UUID
    current_year = datetime.now(UTC).astimezone().replace(tzinfo=None).year
    current_month = datetime.now(UTC).astimezone().replace(tzinfo=None).month
    current_day = datetime.now(UTC).astimezone().replace(tzinfo=None).day
    
    # Get user to extract user_uuid
    from src.db.users import User
    statement = select(User).where(User.id == user_id)
    user = (await db_session.execute(statement)).scalars().first()
    
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )
    
    # Extract last 4 characters from user_uuid for uniqueness (since all start with "user_")
    user_uuid_short = user.user_uuid[-4:] if user.user_uuid else "USER"
    
    _alpha = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    random_prefix = secrets.choice(_alpha) + secrets.choice(_alpha)

    today_user_prefix = f"{random_prefix}-{current_year}{current_month:02d}{current_day:02d}-{user_uuid_short}-"

    next_number_str = secrets.token_hex(4)  # 8-char hex suffix, collision-safe

    user_certification_uuid = f"{today_user_prefix}{next_number_str}"

    # Create certificate user
    certificate_user = CertificateUser(
        user_id=user_id,
        certification_id=certification_id,
        user_certification_uuid=user_certification_uuid,
        created_at=str(datetime.now(UTC).astimezone().replace(tzinfo=None)),
        updated_at=str(datetime.now(UTC).astimezone().replace(tzinfo=None)),
    )

    db_session.add(certificate_user)
    await db_session.commit()
    await db_session.refresh(certificate_user)

    # Track certificate_claimed event for analytics and webhooks
    try:
        course = (await db_session.execute(
            select(Course).where(Course.id == certification.course_id)
        )).scalars().first()
        if course:
            await track(
                event_name=analytics_events.CERTIFICATE_CLAIMED,
                org_id=course.org_id,
                user_id=user_id,
                properties={
                    "course_uuid": course.course_uuid,
                },
            )
            await dispatch_webhooks(
                event_name=analytics_events.CERTIFICATE_CLAIMED,
                org_id=course.org_id,
                data={
                    "user": {
                        "user_uuid": user.user_uuid,
                        "email": user.email,
                        "username": user.username,
                    },
                    "course": {
                        "course_uuid": course.course_uuid,
                        "name": course.name,
                    },
                    "certificate": {
                        "user_certification_uuid": certificate_user.user_certification_uuid,
                    },
                },
            )
    except Exception as e:  # noqa: BLE001 - telemetry is intentionally best-effort after issuance
        logger.warning("Certificate tracking failed (non-critical): %s", e)

    return CertificateUserRead(**certificate_user.model_dump())


async def get_user_certificates_for_course(
    request: Request,
    course_uuid: str,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> list[dict]:
    """Get all certificates for a user in a specific course with certification details"""
    
    # Check if course exists
    statement = select(Course).where(Course.course_uuid == course_uuid)
    course = (await db_session.execute(statement)).scalars().first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    # RBAC check
    await check_resource_access(request, db_session, current_user, course_uuid, AccessAction.READ)

    # Get all certifications for this course
    statement = select(Certifications).where(Certifications.course_id == course.id)
    certifications = (await db_session.execute(statement)).scalars().all()

    if not certifications:
        return []

    # Get all certificate users for this user and these certifications
    certification_ids = [cert.id for cert in certifications if cert.id]
    if not certification_ids:
        return []

    # Batch fetch all certificate users for this user and these certifications
    statement = select(CertificateUser).where(
        CertificateUser.user_id == current_user.id,
        CertificateUser.certification_id.in_(certification_ids)  # type: ignore
    )
    cert_users = (await db_session.execute(statement)).scalars().all()

    if not cert_users:
        return []

    # Build a map of certification_id -> Certifications (already fetched above)
    cert_map = {cert.id: cert for cert in certifications if cert.id}

    result = []
    for cert_user in cert_users:
        certification = cert_map.get(cert_user.certification_id)
        result.append({
            "certificate_user": CertificateUserRead(**cert_user.model_dump()),
            "certification": CertificationRead(**certification.model_dump()) if certification else None
        })

    return result


async def is_course_fully_completed(
    user_id: int,
    course_id: int,
    db_session: AsyncSession,
) -> bool:
    """
    Pure completion check: returns True iff every activity in the course has
    a completed TrailStep for the given user. No side effects, no certificate
    involvement.

    Uses COUNT aggregates instead of fetching all rows so this stays fast
    even on large courses.
    """
    total_activities = (await db_session.execute(
        select(func.count(ChapterActivity.id)).where(ChapterActivity.course_id == course_id)
    )).scalar_one()
    if not total_activities:
        return False

    completed_activities = (await db_session.execute(
        select(func.count(func.distinct(TrailStep.activity_id)))
        .join(
            ChapterActivity,
            (ChapterActivity.activity_id == TrailStep.activity_id)
            & (ChapterActivity.course_id == TrailStep.course_id),
        )
        .where(
            TrailStep.user_id == user_id,
            TrailStep.course_id == course_id,
            TrailStep.complete == True,
        )
    )).scalar_one()

    return completed_activities >= total_activities


async def _required_assessments_passed(
    user_id: int, course_id: int, db_session: AsyncSession
) -> bool:
    """Require a finalized passing grade for each published assessment in the course.

    Trail steps alone are not proof of passing. Fail closed for a published
    assignment activity with no unique published assessment, no graded
    submission for this learner, or no positive grading capacity.
    """
    # Local import avoids the existing assignment -> certification dependency.
    from src.services.courses.activities.assignments import compute_assignment_grade

    course_org_id = (await db_session.execute(
        select(Course.org_id).where(Course.id == course_id)
    )).scalar_one_or_none()
    if course_org_id is None:
        return False

    activities = (await db_session.execute(
        select(Activity.id, Activity.course_id, Activity.org_id, ChapterActivity.org_id)
        .join(ChapterActivity, ChapterActivity.activity_id == Activity.id)
        .where(
            ChapterActivity.course_id == course_id,
            Activity.published == True,
            Activity.activity_type == ActivityTypeEnum.TYPE_ASSIGNMENT,
        )
    )).all()
    if any(
        activity_course != course_id or activity_org != course_org_id or link_org != course_org_id
        for _, activity_course, activity_org, link_org in activities
    ):
        return False
    activity_ids = {activity_id for activity_id, _, _, _ in activities}
    if not activity_ids:
        return True

    assignments = (await db_session.execute(
        select(Assignment).where(
            Assignment.course_id == course_id,
            Assignment.org_id == course_org_id,
            Assignment.activity_id.in_(activity_ids),
            Assignment.published == True,
        )
    )).scalars().all()
    if (
        len(assignments) != len(activity_ids)
        or {assignment.activity_id for assignment in assignments} != activity_ids
    ):
        return False

    for assignment in assignments:
        submissions = (await db_session.execute(
            select(AssignmentUserSubmission).where(
                AssignmentUserSubmission.assignment_id == assignment.id,
                AssignmentUserSubmission.user_id == user_id,
            ).execution_options(populate_existing=True)
        )).scalars().all()
        if len(submissions) != 1:
            return False
        submission = submissions[0]
        if submission.submission_status != AssignmentUserSubmissionStatus.GRADED:
            return False

        max_grade = (await db_session.execute(
            select(func.coalesce(func.sum(AssignmentTask.max_grade_value), 0)).where(
                AssignmentTask.assignment_id == assignment.id,
                AssignmentTask.course_id == course_id,
                AssignmentTask.org_id == assignment.org_id,
                AssignmentTask.activity_id == assignment.activity_id,
            )
        )).scalar_one()
        if max_grade <= 0:
            return False
        result = compute_assignment_grade(
            submission.grade,
            max_grade,
            assignment.grading_type,
            passing_score=assignment.passing_score,
        )
        if not result["passed"]:
            return False

    return True


async def revoke_all_course_certificates(
    user_id: int, course_id: int, db_session: AsyncSession,
) -> int:
    """Revoke all links for one learner/course, including historical duplicates."""
    await lock_course_learner(user_id, course_id, db_session)
    links = (await db_session.execute(
        select(CertificateUser)
        .join(Certifications, Certifications.id == CertificateUser.certification_id)
        .where(
            CertificateUser.user_id == user_id,
            Certifications.course_id == course_id,
        )
    )).scalars().all()
    for link in links:
        await db_session.delete(link)
    return len(links)


async def revoke_ineligible_course_certificates(
    user_id: int, course_id: int, db_session: AsyncSession
) -> int:
    """Remove only this learner's certificate links if assessment eligibility changed.

    The grading caller must flush its pending changes first and commit the
    revocation in the same transaction as the grade/status mutation. This
    protects a previously issued certificate from a failed or pending regrade.
    """
    links = (await db_session.execute(
        select(CertificateUser)
        .join(Certifications, Certifications.id == CertificateUser.certification_id)
        .where(
            CertificateUser.user_id == user_id,
            Certifications.course_id == course_id,
        )
    )).scalars().all()
    if not links or await _required_assessments_passed(user_id, course_id, db_session):
        return 0
    for link in links:
        await db_session.delete(link)
    return len(links)


async def check_course_completion_and_create_certificate(
    request: Request,
    user_id: int,
    course_id: int,
    db_session: AsyncSession,
) -> bool:
    """
    Issue a certificate only when every activity is complete and each required assessment is passed.

    NOTE: Returns True only when this call *creates a new certificate row*.
    That is False for courses without a certification even when the course is
    actually complete — do NOT use this return value as the trigger for
    ``course_completed`` webhooks. Use :func:`is_course_fully_completed` for
    that, and call this function purely for the certificate side effect.

    SECURITY NOTES:
    - This function is called by the system when activities are completed
    - It should only create certificates for users who have actually completed the course
    - The function is called from mark_activity_as_done_for_user which already has RBAC checks
    """
    
    await lock_course_learner(user_id, course_id, db_session)

    total_activities = (await db_session.execute(
        select(func.count(ChapterActivity.id)).where(ChapterActivity.course_id == course_id)
    )).scalar_one()

    if not total_activities:
        return False  # No activities in course

    completed_count = (await db_session.execute(
        select(func.count(func.distinct(TrailStep.activity_id)))
        .join(
            ChapterActivity,
            (ChapterActivity.activity_id == TrailStep.activity_id)
            & (ChapterActivity.course_id == TrailStep.course_id),
        )
        .where(
            TrailStep.user_id == user_id,
            TrailStep.course_id == course_id,
            TrailStep.complete == True,
        )
    )).scalar_one()

    if completed_count >= total_activities:
        # All activities completed, check if certification exists for this course
        statement = select(Certifications).where(Certifications.course_id == course_id)
        certification = (await db_session.execute(statement)).scalars().first()
        
        if certification and certification.id:
            if not await _required_assessments_passed(user_id, course_id, db_session):
                return False
            # SECURITY: Create certificate user link (system operation, no RBAC needed here)
            # This is called from mark_activity_as_done_for_user which already has proper RBAC checks
            try:
                await create_certificate_user(request, user_id, certification.id, db_session)
                return True  # Newly completed
            except HTTPException as e:
                if e.status_code == 400 and "already has a certificate" in e.detail:
                    # Certificate already exists — course was completed before
                    return False
                else:
                    raise
        
    return False


async def get_certificate_by_user_certification_uuid(
    request: Request,
    user_certification_uuid: str,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> dict:
    """Get a certificate by user_certification_uuid with certification details"""
    
    # Get certificate user by user_certification_uuid
    statement = select(CertificateUser).where(
        CertificateUser.user_certification_uuid == user_certification_uuid
    )
    certificate_user = (await db_session.execute(statement)).scalars().first()

    if not certificate_user:
        raise HTTPException(
            status_code=404,
            detail="Certificate not found",
        )

    # Get the associated certification
    statement = select(Certifications).where(Certifications.id == certificate_user.certification_id)
    certification = (await db_session.execute(statement)).scalars().first()

    if not certification:
        raise HTTPException(
            status_code=404,
            detail="Certification not found",
        )

    # Get course information
    statement = select(Course).where(Course.id == certification.course_id)
    course = (await db_session.execute(statement)).scalars().first()

    if not course:
        raise HTTPException(
            status_code=404,
            detail="Course not found",
        )

    # No RBAC check - allow anyone to access certificates by UUID

    return {
        "certificate_user": CertificateUserRead(**certificate_user.model_dump()),
        "certification": CertificationRead(**certification.model_dump()),
        "course": {
            "id": course.id,
            "course_uuid": course.course_uuid,
            "name": course.name,
            "description": course.description,
            "thumbnail_image": course.thumbnail_image,
        }
    }


async def get_all_user_certificates(
    request: Request,
    current_user: PublicUser | AnonymousUser,
    db_session: AsyncSession,
) -> list[dict]:
    """Get all certificates for the current user with complete linked information"""
    
    # Get all certificate users for this user
    statement = select(CertificateUser).where(CertificateUser.user_id == current_user.id)
    certificate_users = (await db_session.execute(statement)).scalars().all()

    if not certificate_users:
        return []

    # Batch fetch all certifications
    cert_ids = list({cu.certification_id for cu in certificate_users})
    statement = select(Certifications).where(Certifications.id.in_(cert_ids))  # type: ignore
    certifications = (await db_session.execute(statement)).scalars().all()
    cert_map = {cert.id: cert for cert in certifications}

    # Batch fetch all courses
    course_ids = list({cert.course_id for cert in certifications if cert.course_id})
    if course_ids:
        statement = select(Course).where(Course.id.in_(course_ids))  # type: ignore
        courses = (await db_session.execute(statement)).scalars().all()
        course_map = {course.id: course for course in courses}
    else:
        course_map = {}

    # Batch fetch user information (all cert_users belong to current_user, but keep generic)
    from src.db.users import User
    user_ids = list({cu.user_id for cu in certificate_users})
    statement = select(User).where(User.id.in_(user_ids))  # type: ignore
    users = (await db_session.execute(statement)).scalars().all()
    user_map = {user.id: user for user in users}

    result = []
    for cert_user in certificate_users:
        certification = cert_map.get(cert_user.certification_id)
        if not certification:
            continue

        course = course_map.get(certification.course_id)
        if not course:
            continue

        user = user_map.get(cert_user.user_id)

        result.append({
            "certificate_user": CertificateUserRead(**cert_user.model_dump()),
            "certification": CertificationRead(**certification.model_dump()),
            "course": {
                "id": course.id,
                "course_uuid": course.course_uuid,
                "name": course.name,
                "description": course.description,
                "thumbnail_image": course.thumbnail_image,
            },
            "user": {
                "id": user.id if user else None,
                "user_uuid": user.user_uuid if user else None,
                "username": user.username if user else None,
                "email": user.email if user else None,
                "first_name": user.first_name if user else None,
                "last_name": user.last_name if user else None,
            } if user else None
        })

    return result

