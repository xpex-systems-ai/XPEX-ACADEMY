"""Operator-only staging of an approved, private M01 package; no publish/deploy.

Default only validates local package. To check target use --target-check; to
write an unpublished private draft use --execute and XPEX_M01_STAGE_APPROVED=true
from an authorized local/server runtime with durable storage. Never pass secrets
as arguments. No database, enrollment or publication occurs by default.
"""
import argparse
import asyncio
import os
from pathlib import Path

from config.config import get_learnhouse_config
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession
from src.services.xpex.module_stage import load_module_package, stage_native_module


async def run(args):
    package = load_module_package(Path(args.package))
    if not (args.target_check or args.execute):
        print("M01 PACKAGE_VALID — private files verified; target not accessed; no writes")
        return
    if not all((args.org_uuid, args.course_uuid, args.chapter_uuid, args.operator_id)):
        raise ValueError("Exact target and administrator ID required")
    if args.execute and os.getenv("XPEX_M01_STAGE_APPROVED") != "true":
        raise ValueError("Explicit operator staging authorization is required")
    url = str(get_learnhouse_config().database_config.sql_connection_string)
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)
    if not url.startswith("postgresql+asyncpg://"):
        raise ValueError("Expected authorized PostgreSQL runtime")
    engine = create_async_engine(url, pool_pre_ping=True, connect_args={"statement_cache_size": 0})
    try:
        async with async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)() as db:
            result = await stage_native_module(db, org_uuid=args.org_uuid, course_uuid=args.course_uuid,
                                               chapter_uuid=args.chapter_uuid, operator_id=args.operator_id,
                                               package=package, execute=args.execute)
            print(result["status"], "publication=false")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--package", required=True)
    p.add_argument("--org-uuid")
    p.add_argument("--course-uuid")
    p.add_argument("--chapter-uuid")
    p.add_argument("--operator-id", type=int)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--target-check", action="store_true")
    mode.add_argument("--execute", action="store_true")
    asyncio.run(run(p.parse_args()))
