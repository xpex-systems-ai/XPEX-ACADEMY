"""Allowlisted metadata contract for the native XPeX module journey.

No assessment answers, storage keys, or arbitrary metadata enter the dashboard.
A module is rendered as a guided journey only when every role is available.
"""
from __future__ import annotations

from typing import Any

JOURNEY_SCHEMA = "xpex.module-journey.v1"
ENROLLMENT_MARKER = "xpex_admin_enrollment_v1"


def admin_enrollment_marker(course, user_id: int) -> dict:
    """Server-authored grant; never accept this value from a student payload."""
    return {"course_id": course.id, "org_id": course.org_id, "user_id": user_id}


def has_admin_enrollment(run, course, user_id: int) -> bool:
    return isinstance(run.data, dict) and run.data.get(ENROLLMENT_MARKER) == admin_enrollment_marker(course, user_id)

ROLE_TYPES: dict[str, tuple[str, str | None]] = {
    "diagnostico": ("TYPE_DYNAMIC", "SUBTYPE_DYNAMIC_PAGE"),
    "aula": ("TYPE_VIDEO", "SUBTYPE_VIDEO_HOSTED"),
    "apostila": ("TYPE_DOCUMENT", "SUBTYPE_DOCUMENT_PDF"),
    "mapa": ("TYPE_DYNAMIC", "SUBTYPE_DYNAMIC_PAGE"),
    "flashcards": ("TYPE_DYNAMIC", "SUBTYPE_DYNAMIC_PAGE"),
    "laboratorio": ("TYPE_DYNAMIC", "SUBTYPE_DYNAMIC_PAGE"),
    "quiz": ("TYPE_DYNAMIC", "SUBTYPE_DYNAMIC_PAGE"),
    "avaliacao": ("TYPE_ASSIGNMENT", "SUBTYPE_ASSIGNMENT_ANY"),
    "projeto": ("TYPE_ASSIGNMENT", "SUBTYPE_ASSIGNMENT_ANY"),
}


def journey_role(metadata: Any, activity_type: Any, activity_sub_type: Any) -> str | None:
    """Return a single validated role, never the raw metadata."""
    if not isinstance(metadata, dict):
        return None
    journey = metadata.get("xpex_journey")
    if not isinstance(journey, dict) or journey.get("schema") != JOURNEY_SCHEMA:
        return None
    role = journey.get("role")
    if not isinstance(role, str) or role not in ROLE_TYPES:
        return None
    expected = ROLE_TYPES[role]
    actual = (
        getattr(activity_type, "value", activity_type),
        getattr(activity_sub_type, "value", activity_sub_type),
    )
    return role if actual == expected else None


async def require_journey_access(activity, course, current_user, db_session) -> None:
    """Fail closed for tagged courseware; keep legacy content behavior unchanged."""
    from fastapi import HTTPException
    from sqlmodel import select
    from src.db.trail_runs import StatusEnum, TrailRun
    from src.db.user_organizations import UserOrganization
    from src.db.users import AnonymousUser, APITokenUser
    from src.services.courses.locks import is_org_admin

    metadata = activity.extra_metadata
    if not isinstance(metadata, dict) or "xpex_journey" not in metadata:
        return
    if (
        journey_role(metadata, activity.activity_type, activity.activity_sub_type) is None
        or activity.org_id != course.org_id
        or activity.course_id != course.id
        or course.public
    ):
        raise HTTPException(status_code=403, detail="Private journey content is not available")
    if isinstance(current_user, (AnonymousUser, APITokenUser)) or not getattr(current_user, "id", None):
        raise HTTPException(status_code=403, detail="Private journey membership required")
    if await is_org_admin(current_user.id, course.org_id, db_session):
        return
    if not activity.published or not course.published:
        raise HTTPException(status_code=403, detail="Private journey content is not published")
    membership = (await db_session.execute(select(UserOrganization).where(
        UserOrganization.org_id == course.org_id,
        UserOrganization.user_id == current_user.id,
    ))).scalars().first()
    if membership is None:
        raise HTTPException(status_code=403, detail="Private journey membership required")
    run = (await db_session.execute(select(TrailRun).where(
        TrailRun.course_id == course.id,
        TrailRun.org_id == course.org_id,
        TrailRun.user_id == current_user.id,
        TrailRun.status != StatusEnum.STATUS_CANCELLED,
    ))).scalars().first()
    if run is None or not has_admin_enrollment(run, course, current_user.id):
        raise HTTPException(status_code=403, detail="Private journey administrator enrollment required")


async def require_journey_assignment_access(assignment, current_user, db_session) -> bool:
    """Apply the same private journey boundary to the native assignment API."""
    from fastapi import HTTPException
    from sqlmodel import select
    from src.db.courses.activities import Activity
    from src.db.courses.courses import Course
    from src.services.courses.locks import is_org_admin

    activity = (await db_session.execute(select(Activity).where(
        Activity.id == assignment.activity_id
    ))).scalars().first()
    if activity is None or not isinstance(activity.extra_metadata, dict) or "xpex_journey" not in activity.extra_metadata:
        return False
    course = (await db_session.execute(select(Course).where(
        Course.id == assignment.course_id
    ))).scalars().first()
    if course is None or assignment.org_id != activity.org_id or assignment.course_id != activity.course_id:
        raise HTTPException(status_code=403, detail="Private assignment scope mismatch")
    await require_journey_access(activity, course, current_user, db_session)
    if not assignment.published and not await is_org_admin(current_user.id, course.org_id, db_session):
        raise HTTPException(status_code=403, detail="Private assignment is not published")
    return True


async def require_journey_file_access(parts, course, current_user, db_session) -> None:
    """Guard native file routes at the actual course/activity identity."""
    from fastapi import HTTPException
    from sqlmodel import select
    from src.db.courses.activities import Activity
    from src.db.organizations import Organization

    if len(parts) < 6:
        return
    activity = (await db_session.execute(
        select(Activity).where(Activity.activity_uuid == parts[5])
    )).scalars().first()
    if activity is None or activity.course_id != course.id or activity.org_id != course.org_id:
        raise HTTPException(status_code=403, detail="Activity file has no matching course activity")
    org = (await db_session.execute(select(Organization).where(Organization.id == course.org_id))).scalars().first()
    if org is None or org.org_uuid != parts[1]:
        raise HTTPException(status_code=403, detail="Private journey organization mismatch")
    if is_private_journey(activity.extra_metadata):
        await require_journey_access(activity, course, current_user, db_session)
        # The pilot project uses text responses. Until per-submission file
        # ownership is implemented, never allow classmates to fetch uploads.
        if "assignments" in parts and "subs" in parts:
            from src.services.courses.locks import is_org_admin
            if not await is_org_admin(current_user.id, course.org_id, db_session):
                raise HTTPException(status_code=403, detail="Private submission file ownership not verified")


def is_private_journey(metadata) -> bool:
    return isinstance(metadata, dict) and "xpex_journey" in metadata


async def require_private_journey_editor(metadata, course, current_user, db_session) -> None:
    """Only a user administrator of this private course may administer tagged resources."""
    from fastapi import HTTPException
    from src.db.users import AnonymousUser, APITokenUser
    from src.services.courses.locks import is_org_admin

    if not is_private_journey(metadata):
        return
    if (
        course.public
        or isinstance(current_user, (AnonymousUser, APITokenUser))
        or not getattr(current_user, "id", None)
        or not await is_org_admin(current_user.id, course.org_id, db_session)
    ):
        raise HTTPException(status_code=403, detail="Private journey administration is restricted")


async def course_contains_private_journey(course, db_session) -> bool:
    from sqlmodel import select
    from src.db.courses.activities import Activity
    from src.db.courses.chapter_activities import ChapterActivity

    metadata_rows = (await db_session.execute(select(Activity.extra_metadata).where(
        (Activity.course_id == course.id)
        | Activity.id.in_(select(ChapterActivity.activity_id).where(ChapterActivity.course_id == course.id))
    ))).scalars().all()
    return any(is_private_journey(meta) for meta in metadata_rows)


async def forbid_private_journey_transfer(course, db_session) -> None:
    """Generic export/clone is not the controlled private package/backup workflow."""
    from fastapi import HTTPException

    if await course_contains_private_journey(course, db_session):
        raise HTTPException(status_code=403, detail="Private journey requires controlled package transfer")
