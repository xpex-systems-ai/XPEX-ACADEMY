#!/bin/sh

# Set environment variables for proper Python logging
export PYTHONUNBUFFERED=1
export PYTHONIOENCODING=utf-8

# Railway injects PORT and sends public traffic directly to that port. Keep the
# three application processes on fixed internal ports and make nginx the only
# process listening on the provider-facing port; otherwise Railway can route
# /api/v1 to Next.js and its public backend URL proxies back to itself.
PUBLIC_PORT="${PORT:-80}"
WEB_PORT="${WEB_PORT:-8000}"

# The opt-in lab profile is for reading lessons and
# assessment validation only; it must never run audiovisual/collab jobs.
if [ "${XPEX_LAB_LEAN_RUNTIME:-0}" = "1" ]; then
    case "${XPEX_WAVE1_MEDIA_CANARY_ON_START:-0}:${XPEX_COURSE001_VIDEO_CANARY_ON_START:-0}:${XPEX_COURSE001_MEDIA_REPAIR_ON_START:-0}:${XPEX_COURSE001_VIDEO_V2_RESET_ON_START:-0}:${XPEX_COURSE001_PREPARE_ON_START-0}:${XPEX_LAUNCH002_ON_START:-0}" in
        0:0:0:0:0:0) ;;
        *) echo "XPEX_LAB_LEAN BLOCKED incompatible media or editorial startup job"; exit 97 ;;
    esac
    echo "XPEX_LAB_LEAN enabled; collaboration unavailable; use only for controlled learning tests"
fi
/app/render-nginx-config.sh \
    /etc/nginx/conf.d/default.conf \
    /tmp/nginx-default.conf \
    "$PUBLIC_PORT" \
    "$WEB_PORT"
mv /tmp/nginx-default.conf /etc/nginx/conf.d/default.conf

# Wait for database and redis if connection strings point to external services
# (In docker-compose, depends_on handles this, but useful for standalone)
if [ -n "$LEARNHOUSE_SQL_CONNECTION_STRING" ]; then
    DB_HOST=$(echo "$LEARNHOUSE_SQL_CONNECTION_STRING" | sed -n 's/.*@\([^:]*\):\([0-9]*\)\/.*/\1/p')
    if [ -n "$DB_HOST" ] && [ "$DB_HOST" != "localhost" ] && [ "$DB_HOST" != "127.0.0.1" ] && [ "$DB_HOST" != "db" ]; then
        echo "Waiting for external database at $DB_HOST..."
        timeout 30 sh -c 'until nc -z '"$DB_HOST"' 5432; do sleep 1; done' || true
    fi
fi

# Production has historical schema drift outside the XPeX student mission. Avoid a
# global Alembic replay here: repair and verify only the assessment schema required
# by the first real student flow, then fail closed before any bootstrap if it is not ready.
echo "XPEX_DB_MIGRATION assessment_schema requested"
if ! (
    cd /app/api || exit 88
    PYTHONPATH=/app/api .venv/bin/python scripts/xpex_assessment_schema_ready.py
); then
    echo "XPEX_DB_MIGRATION BLOCKED assessment_schema_ready=false"
    exit 88
fi

# Optional guarded first-course bootstrap. Disabled by default. It is idempotent,
# refuses ambiguous organization/course/author scope, and keeps startup alive if
# the operation is blocked. Run it before enrollment so the course exists first.
if [ "${XPEX_LAUNCH_COURSE_ON_START:-0}" = "1" ]; then
    echo "XPEX_LAUNCH course bootstrap requested"
    (
        cd /app/api || exit 89
        if [ -n "${XPEX_LAUNCH_AUTHOR_UUID:-}" ]; then
            PYTHONPATH=/app/api .venv/bin/python scripts/xpex_launch_course.py \
                --org-slug "${XPEX_LAUNCH_ORG_SLUG:-default}" \
                --author-uuid "$XPEX_LAUNCH_AUTHOR_UUID" \
                --execute
        else
            PYTHONPATH=/app/api .venv/bin/python scripts/xpex_launch_course.py \
                --org-slug "${XPEX_LAUNCH_ORG_SLUG:-default}" \
                --execute
        fi
    ) || echo "XPEX_LAUNCH course bootstrap blocked; application startup will continue"
fi

# Optional one-shot completion of Course 001. Disabled by default. It is safe
# for production startup because xpex_course001_prepare.py is idempotent and
# only creates/repairs course activities plus queues 12 video jobs. It never
# calls media providers, approves media, publishes media, enrolls students,
# sends email, or performs payments.
if [ "${XPEX_COURSE001_PREPARE_ON_START:-0}" = "1" ]; then
    echo "XPEX_COURSE001 preparation requested"
    (
        cd /app/api || exit 93
        if [ -n "${XPEX_OPS_USER_UUID:-}" ]; then
            PYTHONPATH=/app/api .venv/bin/python scripts/xpex_course001_prepare.py \
                --org-slug "${XPEX_LAUNCH_ORG_SLUG:-default}" \
                --operator-uuid "$XPEX_OPS_USER_UUID" \
                --execute
        else
            PYTHONPATH=/app/api .venv/bin/python scripts/xpex_course001_prepare.py \
                --org-slug "${XPEX_LAUNCH_ORG_SLUG:-default}" \
                --execute
        fi
    ) || echo "XPEX_COURSE001 preparation blocked; application startup will continue"
fi

# Optional guarded one-shot XPeX enrollment bootstrap. Disabled by default. The
# command blocks on ambiguous org/student/course scope and is idempotent when a
# valid enrollment already exists. XPEX_OPS_AUTO_UNIQUE_LEARNER=1 is an explicit
# repair mode that acts only when the target organization has exactly one learner
# membership with the canonical role_global_user role.
if [ "${XPEX_OPS_ENROLL_ON_START:-0}" = "1" ]; then
    echo "XPEX_OPS bootstrap requested"
    if [ "${XPEX_OPS_AUTO_UNIQUE_LEARNER:-0}" = "1" ]; then
        (
            cd /app/api || exit 90
            PYTHONPATH=/app/api .venv/bin/python scripts/xpex_ops_enroll.py \
                --org-slug "${XPEX_OPS_ORG_SLUG:-default}" \
                --auto-unique-learner \
                --execute
        ) || echo "XPEX_OPS unique-learner bootstrap blocked; application startup will continue"
    elif [ -z "${XPEX_OPS_FIRST_NAME:-}" ] || [ -z "${XPEX_OPS_LAST_NAME:-}" ] || [ -z "${XPEX_OPS_ORG_SLUG:-}" ]; then
        echo "XPEX_OPS BLOCKED missing bootstrap target configuration"
    else
        (
            cd /app/api || exit 90
            if [ -n "${XPEX_OPS_USER_UUID:-}" ]; then
                PYTHONPATH=/app/api .venv/bin/python scripts/xpex_ops_enroll.py \
                    --first-name "$XPEX_OPS_FIRST_NAME" \
                    --last-name "$XPEX_OPS_LAST_NAME" \
                    --org-slug "$XPEX_OPS_ORG_SLUG" \
                    --user-uuid "$XPEX_OPS_USER_UUID" \
                    --execute
            else
                PYTHONPATH=/app/api .venv/bin/python scripts/xpex_ops_enroll.py \
                    --first-name "$XPEX_OPS_FIRST_NAME" \
                    --last-name "$XPEX_OPS_LAST_NAME" \
                    --org-slug "$XPEX_OPS_ORG_SLUG" \
                    --execute
            fi
        ) || echo "XPEX_OPS bootstrap blocked; application startup will continue"
    fi
fi

# First standard student-flow bootstrap/readiness certification. By default this
# follows the existing OPS enrollment switch so environments already using the
# controlled learner bootstrap gain the full guarded course/assessment/certificate
# readiness check without any new secret or credential configuration. Set
# XPEX_FIRST_STUDENT_FLOW_ON_START=0 explicitly to disable it independently.
if [ "${XPEX_FIRST_STUDENT_FLOW_ON_START:-${XPEX_OPS_ENROLL_ON_START:-0}}" = "1" ]; then
    echo "XPEX_FIRST_FLOW bootstrap requested"
    (
        cd /app/api || exit 91
        PYTHONPATH=/app/api .venv/bin/python scripts/xpex_first_student_flow.py --execute
    ) || echo "XPEX_FIRST_FLOW bootstrap blocked; application startup will continue"
fi

# Start services.
# Use server-wrapper.js for runtime environment variable injection.
PORT="$WEB_PORT" pm2 start server-wrapper.js --cwd /app/web --name learnhouse-web > /dev/null 2>&1
if [ "${XPEX_LAB_LEAN_RUNTIME:-0}" = "1" ]; then
    # Dependency resolution occurs at image build time; avoid sync and transient
    # resource spikes when this already-built lab image starts.
    pm2 start uv --cwd /app/api --name learnhouse-api -- run --no-sync app.py
else
    pm2 start uv --cwd /app/api --name learnhouse-api -- run app.py
    pm2 start node --cwd /app/collab --name learnhouse-collab -- dist/index.js
fi

# Check if the services are running and log the status
pm2 status

# Start Nginx in the background
nginx -g 'daemon off;' &

# Historical Wave1 media canary is opt-in in production. It used to run on
# every deploy, consuming provider attempts and obscuring normal startup logs.
# Operators can explicitly re-enable the guarded diagnostic/resume sequence with
# XPEX_WAVE1_MEDIA_CANARY_ON_START=1 when a dedicated canary is intended.
if [ "${XPEX_WAVE1_MEDIA_CANARY_ON_START:-0}" = "1" ]; then
    (
        sleep 8
        cd /app/api || exit 92
        PYTHONPATH=/app/api .venv/bin/python scripts/xpex_wave1_media_canary_diagnostic_041.py \
            || echo "XPEX-WAVE1-MEDIA-CANARY-DIAGNOSTIC-041 unavailable; guarded resume continues"
        PYTHONPATH=/app/api .venv/bin/python scripts/xpex_wave1_media_canary_final_043.py --execute
    ) &
else
    echo "XPEX-WAVE1-MEDIA-CANARY disabled by default"
fi

# Optional idempotent repair for the already attached Course 001 video media path.
# It only copies the existing approved draft artifact into LearnHouse's native
# /video and /video/captions layout. No generation, approval or publication occurs.
if [ "${XPEX_COURSE001_MEDIA_REPAIR_ON_START:-0}" = "1" ]; then
    (
        sleep 8
        cd /app/api || exit 95
        PYTHONPATH=/app/api .venv/bin/python scripts/xpex_course001_media_repair.py --execute
    ) &
else
    echo "COURSE001_MEDIA_REPAIR disabled by default"
fi

# Optional one-shot that re-opens only Course 001 / m01-l01 as premium V2.
# It preserves the native course/activity mapping and never publishes media.
if [ "${XPEX_COURSE001_VIDEO_V2_RESET_ON_START:-0}" = "1" ]; then
    (
        sleep 4
        cd /app/api || exit 96
        PYTHONPATH=/app/api .venv/bin/python scripts/xpex_course001_video_v2_reset.py --execute
    ) &
else
    echo "COURSE001_VIDEO_V2_RESET disabled by default"
fi

# Course 001 real-media canary is separately opt-in and processes exactly one queued
# lesson to AWAITING_HUMAN_APPROVAL. It never approves, attaches or publishes media.
# Use "audit" for a no-provider diagnostic and "1" for one real execution attempt.
case "${XPEX_COURSE001_VIDEO_CANARY_ON_START:-0}" in
    audit)
        (
            sleep 10
            cd /app/api || exit 94
            PYTHONPATH=/app/api .venv/bin/python scripts/xpex_course001_video_canary.py
        ) &
        ;;
    1)
        (
            sleep 10
            cd /app/api || exit 94
            PYTHONPATH=/app/api .venv/bin/python scripts/xpex_course001_video_canary.py --execute
        ) &
        ;;
    *)
        echo "COURSE001_VIDEO_CANARY disabled by default"
        ;;
esac

# Tail PM2 logs with proper formatting
pm2 logs --raw
