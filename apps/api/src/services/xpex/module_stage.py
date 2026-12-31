"""Stage one private, approved module in a draft chapter, never publish it.

Payloads are supplied by the operator outside the public Git repository. The
routine deliberately refuses existing chapter activities. Files may remain as
unreferenced private objects after a failed transaction; never delete shared
storage objects automatically.
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlmodel import select
from src.db.courses.activities import (
    Activity,
    ActivityLockType,
    ActivitySubTypeEnum,
    ActivityTypeEnum,
)
from src.db.courses.assignments import (
    Assignment,
    AssignmentTask,
    AssignmentTaskTypeEnum,
    GradingTypeEnum,
)
from src.db.courses.chapter_activities import ChapterActivity
from src.db.courses.chapters import Chapter
from src.db.courses.course_chapters import CourseChapter
from src.db.courses.courses import Course
from src.db.organizations import Organization
from src.services.courses.activities.uploads.pdfs import upload_pdf
from src.services.courses.activities.uploads.videos import upload_video
from src.services.courses.locks import is_org_admin
from src.services.utils.upload_content import read_content
from src.services.xpex.module_journey import JOURNEY_SCHEMA, ROLE_TYPES
from src.services.xpex.private_r2 import (
    BACKEND,
    dedicated_r2_enabled,
    get_private_r2_client,
    object_ref,
    readback_and_store,
)
from starlette.datastructures import Headers

FILES = ("aula.mp4", "caderno.pdf", "conteudo.json", "diagnostico.json")
ROLE_ORDER = tuple(ROLE_TYPES)
TITLES = {
    "diagnostico": "Diagnóstico inicial",
    "aula": "Videoaula — Caio Luz | Fundamentos de IA",
    "apostila": "Caderno de estudo — Fundamentos de IA",
    "mapa": "Mapa mental interativo",
    "flashcards": "Flashcards — memória ativa",
    "laboratorio": "Laboratório — desafios progressivos",
    "quiz": "Quiz formativo — feedback imediato",
    "avaliacao": "Avaliação independente — Fundamentos de IA",
    "projeto": "Projeto — ficha de evidências",
}
APPROVED_MANIFEST_SHA256 = "e77796f7e1e6b121b08bcb36a366edfca65d40ff66cd8382b4be7bf7f9a63a72"
APPROVED_VIDEO_SHA256 = "252ac2a3957f027c237f7bfd0d2620b33e6c56c6781e6f66188d47fd1418c4c1"


def load_module_package(directory: Path) -> dict:
    """Validate package identity/hash, cardinality and answer structure."""
    directory = directory.resolve()
    manifest_path = directory / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Invalid manifest")
    manifest_bytes = manifest_path.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != APPROVED_MANIFEST_SHA256:
        raise ValueError("Approved package manifest mismatch")
    manifest = json.loads(manifest_bytes)
    if manifest.get("schema") != JOURNEY_SCHEMA or manifest.get("module") != "M01":
        raise ValueError("Wrong module/package schema")
    snapshots = {}
    for filename in FILES:
        p = directory / filename
        if not p.is_file() or p.is_symlink() or p.stat().st_size > 30 * 1024 * 1024:
            raise ValueError(f"Invalid file: {filename}")
        blob = p.read_bytes()
        snapshots[filename] = blob
        if hashlib.sha256(blob).hexdigest() != manifest.get("sha256", {}).get(filename):
            raise ValueError(f"Hash mismatch: {filename}")
    if hashlib.sha256(snapshots["aula.mp4"]).hexdigest() != APPROVED_VIDEO_SHA256:
        raise ValueError("Approved video identity mismatch")
    data = json.loads(snapshots["conteudo.json"])
    diagnostic = json.loads(snapshots["diagnostico.json"])
    for key, count in {"map": 6, "flashcards": 24, "quiz": 20, "assessment": 12, "cases": 8}.items():
        if not isinstance(data.get(key), list) or len(data[key]) != count:
            raise ValueError(f"Unexpected count: {key}")
    if not isinstance(diagnostic, list) or len(diagnostic) != 5:
        raise ValueError("Diagnostic count mismatch")
    for bank in (diagnostic, data["quiz"], data["assessment"]):
        if len({x["q"] for x in bank}) != len(bank):
            raise ValueError("Duplicate questions")
        for x in bank:
            if (
                not isinstance(x.get("o"), list) or len(x["o"]) != 4
                or len(set(x["o"])) != 4 or type(x.get("a")) is not int or not 0 <= x["a"] < 4
                or not all(isinstance(x.get(k), str) and x[k].strip() for k in ("q", "why", "topic"))
            ):
                raise ValueError("Invalid question")
    if {q["q"] for q in data["quiz"]} & {q["q"] for q in data["assessment"]}:
        raise ValueError("Assessment duplicates practice questions")
    if sum(row[1] for row in data["project"]["rubric"]) != 100:
        raise ValueError("Project rubric must total 100")
    return {"directory": directory, "manifest": manifest, "data": data, "diagnostic": diagnostic}


def _activity_payload(role: str, package: dict) -> dict:
    data = package["data"]
    payload = None
    if role == "diagnostico":
        payload = {"kind": role, "items": package["diagnostic"]}
    elif role == "mapa":
        payload = {"kind": role, "items": data["map"]}
    elif role == "flashcards":
        payload = {"kind": role, "items": [{"front": f[0], "back": f[1]} for f in data["flashcards"]]}
    elif role == "laboratorio":
        payload = {"kind": role, "items": data["cases"], "levels": [[0, 1, 2], [4, 5, 6], [3, 7]]}
    elif role == "quiz":
        payload = {"kind": role, "items": data["quiz"]}
    if payload is not None:
        payload["schema"] = "xpex.practice.v1"
        return {"type": "doc", "content": [], "xpex_practice": payload}
    return {}


async def stage_native_module(
    db,
    *,
    org_uuid: str,
    course_uuid: str,
    chapter_uuid: str,
    operator_id: int,
    package: dict,
    execute: bool = False,
    allow_test_filesystem: bool = False,
) -> dict:
    org = (await db.execute(select(Organization).where(Organization.org_uuid == org_uuid))).scalars().one_or_none()
    course_stmt = select(Course).where(Course.course_uuid == course_uuid)
    if execute:
        course_stmt = course_stmt.with_for_update().execution_options(populate_existing=True)
    course = (await db.execute(course_stmt)).scalars().one_or_none()
    chapter_stmt = select(Chapter).where(Chapter.chapter_uuid == chapter_uuid)
    if execute:
        chapter_stmt = chapter_stmt.with_for_update().execution_options(populate_existing=True)
    chapter = (await db.execute(chapter_stmt)).scalars().one_or_none()
    if not org or not course or not chapter or org.id != course.org_id or chapter.org_id != org.id or chapter.course_id != course.id:
        raise ValueError("Target organization, course and chapter must match")
    if course.public or course.published:
        raise ValueError("Refuse live/public course: stage in a private unpublished draft")
    if not await is_org_admin(operator_id, org.id, db):
        raise ValueError("Organization admin required")
    link = (await db.execute(select(CourseChapter).where(CourseChapter.course_id == course.id, CourseChapter.chapter_id == chapter.id, CourseChapter.org_id == org.id))).scalars().first()
    if not link:
        raise ValueError("Chapter not linked to course")
    if (await db.execute(select(ChapterActivity).where(ChapterActivity.chapter_id == chapter.id))).scalars().first():
        raise ValueError("Chapter not empty; never overwrite existing content")
    if not execute:
        return {"status": "DRY_RUN", "roles": list(ROLE_ORDER), "writes": 0}
    # A test-only SQLite path may use local fixtures; never bypass on Postgres.
    dialect = db.bind.dialect.name if db.bind else ""
    use_private_r2 = not allow_test_filesystem
    if use_private_r2:
        if not dedicated_r2_enabled():
            raise ValueError("Native M01 requires the dedicated private R2 bucket; no global storage fallback")
        get_private_r2_client().close()
    else:
        import os
        if os.environ.get("TESTING") != "true" or dialect != "sqlite":
            raise ValueError("Filesystem exception is only allowed in isolated SQLite tests")
    package = load_module_package(package["directory"])
    now = datetime.now(UTC).isoformat()
    staged = []
    package_id = APPROVED_MANIFEST_SHA256
    for order, role in enumerate(ROLE_ORDER, 1):
        type_, subtype = ROLE_TYPES[role]
        uid = f"activity_{uuid4()}"
        metadata = {"xpex_journey": {"schema": JOURNEY_SCHEMA, "role": role, "source_package_sha256": package_id}}
        payload = _activity_payload(role, package)
        details = {}
        if role in {"aula", "apostila"}:
            filename = "aula.mp4" if role == "aula" else "caderno.pdf"
            path = package["directory"] / filename
            mimetype = "video/mp4" if role == "aula" else "application/pdf"
            blob = path.read_bytes()
            expected_sha = package["manifest"]["sha256"][filename]
            if hashlib.sha256(blob).hexdigest() != expected_sha:
                raise ValueError("Media changed after package validation")
            if use_private_r2:
                ref = object_ref(org_uuid, course_uuid, uid, role, len(blob), expected_sha)
                await asyncio.to_thread(readback_and_store, ref, blob)
                metadata["xpex_journey"]["media"] = {"backend": BACKEND, "size": ref.size, "sha256": ref.sha256}
                payload = {"filename": filename, "activity_uuid": uid, "xpex_private_media": BACKEND}
            else:
                with io.BytesIO(blob) as fd:
                    upload = UploadFile(fd, filename=filename, headers=Headers({"content-type": mimetype}))
                    saved = await (upload_video if role == "aula" else upload_pdf)(upload, uid, org_uuid, course_uuid)
                media_dir = "video" if role == "aula" else "documentpdf"
                result = await read_content(f"courses/{course_uuid}/activities/{uid}/{media_dir}", "orgs", org_uuid, saved)
                if hashlib.sha256(result).hexdigest() != expected_sha:
                    raise ValueError("Native media readback hash mismatch")
                payload = {"filename": saved, "activity_uuid": uid}
            if role == "aula":
                payload["xpex_chapters"] = [
                    {"title": "Conceitos e modelos", "start": 0, "end": 81.44},
                    {"title": "Escolha e caso prático", "start": 81.44, "end": 171.64},
                    {"title": "Prompt, verificação e prática", "start": 171.64, "end": 318.76},
                ]
                details = {"autoplay": False, "muted": False}
        act = Activity(name=TITLES[role], activity_type=ActivityTypeEnum(type_), activity_sub_type=ActivitySubTypeEnum(subtype),
                       org_id=org.id, course_id=course.id, activity_uuid=uid,
                       content=payload, details=details, published=False, lock_type=ActivityLockType.AUTHENTICATED,
                       creation_date=now, update_date=now, extra_metadata=metadata)
        db.add(act)
        await db.flush()
        db.add(ChapterActivity(chapter_id=chapter.id, activity_id=act.id, course_id=course.id, org_id=org.id,
                               order=order, creation_date=now, update_date=now))
        if role in {"avaliacao", "projeto"}:
            assessment = Assignment(title=TITLES[role], description="Avaliação independente" if role == "avaliacao" else package["data"]["project"]["brief"],
                                    due_date="", published=False, grading_type=GradingTypeEnum.PERCENTAGE,
                                    auto_grading=role == "avaliacao", passing_score=75, allow_retries=True,
                                    max_retries=3, show_correct_answers=False,
                                    org_id=org.id, course_id=course.id, chapter_id=chapter.id, activity_id=act.id,
                                    assignment_uuid=f"assignment_{uuid4()}", creation_date=now, update_date=now)
            db.add(assessment)
            await db.flush()
            tasks = []
            if role == "avaliacao":
                questions = [
                    {"questionUUID": f"m01-exam-{i}", "questionText": q["q"],
                     "options": [{"optionUUID": f"m01-exam-{i}-{j}", "text": text, "type": "text", "fileID": "", "assigned_right_answer": j == q["a"]}
                                 for j, text in enumerate(q["o"])]}
                    for i, q in enumerate(package["data"]["assessment"])
                ]
                tasks.append(("12 questões", "Selecione uma alternativa por questão", AssignmentTaskTypeEnum.QUIZ,
                              {"grading_mode": "exact_question", "questions": questions}, 100))
            else:
                for title, weight in package["data"]["project"]["rubric"]:
                    tasks.append((title, "Descreva sua evidência fictícia, incluindo o teste e o que foi observado.", AssignmentTaskTypeEnum.SHORT_ANSWER,
                                  {"correct_answers": [], "match_mode": "exact"}, weight))
            for title, desc, type_, contents, max_grade in tasks:
                db.add(AssignmentTask(title=title, description=desc, hint="", assignment_type=type_,
                                      contents=contents, max_grade_value=max_grade,
                                      assignment_task_uuid=f"assignmenttask_{uuid4()}", assignment_id=assessment.id,
                                      org_id=org.id, course_id=course.id, chapter_id=chapter.id, activity_id=act.id,
                                      creation_date=now, update_date=now))
        staged.append({"role": role, "activity_uuid": uid, "published": False})
    await db.commit()
    return {"status": "STAGED_PRIVATE", "activities": staged, "published": False}
