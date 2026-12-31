"""Private package acceptance; skipped in public CI unless a private fixture was supplied."""
import os
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from sqlmodel import select
from src.db.courses.activities import Activity
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentTaskSubmissionUpdate,
    AssignmentUserSubmissionStatus,
)
from src.db.courses.certifications import CertificateUser
from src.db.trail_steps import TrailStep
from src.services.courses import certifications
from src.services.courses.activities import activities, assignments
from src.services.trail import trail
from src.services.utils import upload_content
from src.services.xpex.dashboard import get_student_dashboard
from src.services.xpex.launch_ops import StudentEnrollmentRequest, enroll_launch_student
from src.services.xpex.module_journey import require_journey_access
from src.services.xpex.module_stage import load_module_package, stage_native_module


@pytest.mark.asyncio
async def test_real_private_module_stage_and_learner(db, org, course, chapter, admin_user, regular_user, anonymous_user, mock_request, tmp_path):
    path = os.getenv("XPEX_M01_TEST_PACKAGE")
    if not path:
        pytest.skip("private M01 file package not in public CI")
    package=load_module_package(Path(path))
    course.public=False
    course.published=False
    db.add(course)
    await db.commit()
    args={"org_uuid":org.org_uuid,"course_uuid":course.course_uuid,"chapter_uuid":chapter.chapter_uuid,"operator_id":admin_user.id,"package":package}
    assert (await stage_native_module(db,**args))["status"]=="DRY_RUN"
    assert not (await db.execute(select(Activity))).scalars().all()
    with patch.object(upload_content,"_CONTENT_ROOT",str(tmp_path/"content")):
        result=await stage_native_module(db,**args,execute=True,allow_test_filesystem=True)
    assert len(result["activities"])==9
    nodes=(await db.execute(select(Activity).where(Activity.course_id==course.id))).scalars().all()
    role={a.extra_metadata["xpex_journey"]["role"]:a for a in nodes}
    assert len(role)==9 and all(not a.published for a in nodes)
    with pytest.raises(ValueError,match="not empty"):
        await stage_native_module(db,**args)
    with pytest.raises(HTTPException) as no:
        await require_journey_access(role["aula"],course,regular_user,db)
    assert no.value.status_code==403
    assert "questions" not in role["avaliacao"].content and "xpex_practice" not in role["avaliacao"].content
    assert len(role["quiz"].content["xpex_practice"]["items"])==20
    assert len(role["mapa"].content["xpex_practice"]["items"])==6
    assert len(role["flashcards"].content["xpex_practice"]["items"])==24
    # Only fictional fixture: switch local course and activities to visible.
    course.published=True
    db.add(course)
    for a in nodes:
        a.published=True
        db.add(a)
    asmt=(await db.execute(select(Assignment))).scalars().all()
    for a in asmt:
        a.published=True
        db.add(a)
    await db.commit()
    with pytest.raises(HTTPException) as not_enrolled:
        await require_journey_access(role["aula"],course,regular_user,db)
    assert not_enrolled.value.status_code==403
    with pytest.raises(HTTPException):
        await require_journey_access(role["apostila"],course,anonymous_user,db)
    enrollment=await enroll_launch_student(StudentEnrollmentRequest(organization_slug=org.slug,email=regular_user.email,course_uuid=course.course_uuid),admin_user,db)
    assert enrollment["status"]=="enrolled"
    for a in nodes:
        read=await activities.get_activity(mock_request,a.activity_uuid,regular_user,db)
        assert read.published and not read.is_locked
    dash=await get_student_dashboard(regular_user,org.slug,db)
    assert len(dash["courses"][0]["activities"])==9
    assert {a["journey_role"] for a in dash["courses"][0]["activities"]}==set(role)
    exam=next(a for a in asmt if a.auto_grading)
    exam_tasks=(await db.execute(select(AssignmentTask).where(AssignmentTask.assignment_id==exam.id))).scalars().all()
    learner_tasks=await assignments.read_assignment_tasks(mock_request,exam.assignment_uuid,regular_user,db)
    assert len(learner_tasks)==1
    assert not any(o.get("assigned_right_answer") for q in learner_tasks[0].contents["questions"] for o in q["options"])
    with patch.object(trail,"track",new_callable=AsyncMock),patch.object(trail,"dispatch_webhooks",new_callable=AsyncMock),patch.object(assignments,"track",new_callable=AsyncMock),patch.object(assignments,"dispatch_webhooks",new_callable=AsyncMock),patch.object(certifications,"track",new_callable=AsyncMock),patch.object(certifications,"dispatch_webhooks",new_callable=AsyncMock):
        for k in ["diagnostico","aula","apostila","mapa","flashcards","laboratorio","quiz"]:
            await trail.add_activity_to_trail(mock_request,regular_user,role[k].activity_uuid,db)
        task=exam_tasks[0]
        for attempt,right,expected in [(1,False,0),(2,True,100)]:
            entries=[]
            for q in task.contents["questions"]:
                for o in q["options"]:
                    entries.append({"questionUUID":q["questionUUID"],"optionUUID":o["optionUUID"],"answer":o["assigned_right_answer"] if right else not o["assigned_right_answer"]})
            await assignments.handle_assignment_task_submission(mock_request,task.assignment_task_uuid,AssignmentTaskSubmissionUpdate(task_submission={"submissions":entries},expected_submission_version=attempt),regular_user,db)
            graded=await assignments.create_assignment_submission(mock_request,exam.assignment_uuid,regular_user,db,expected_attempt_number=attempt)
            assert graded.grade==expected and graded.submission_status==AssignmentUserSubmissionStatus.GRADED
            if attempt==1:
                await assignments.retry_assignment_submission(mock_request,exam.assignment_uuid,regular_user,db,expected_attempt_number=1)
        steps=(await db.execute(select(TrailStep))).scalars().all()
        assert len([s for s in steps if s.complete])==8
        # Project requires manual evaluation: no invented completion or certificate.
        assert not (await db.execute(select(CertificateUser))).scalars().all()
