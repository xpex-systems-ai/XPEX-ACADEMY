# M01 dedicated R2 gate

The dedicated bucket `xpex-academy-media` stores only server-staged M01
video/PDF objects under `xpex-private-m01/v1/`. It does not replace global
LearnHouse content storage, Postgres or existing organization media. Never
change `LEARNHOUSE_CONTENT_DELIVERY_TYPE` for this integration.

Set these **only in the authorized isolated runtime**, with secrets entered
directly into the hosting provider or an approved local secret store:

| Variable | Value |
| --- | --- |
| XPEX_M01_R2_ENABLED | true |
| XPEX_M01_R2_ENDPOINT | official account HTTPS S3 endpoint from R2 |
| XPEX_M01_R2_ACCESS_KEY_ID | dedicated bucket-specific S3 access key ID |
| XPEX_M01_R2_SECRET_ACCESS_KEY | dedicated bucket-specific S3 secret |

Use Object Read Only for the serving runtime, and a time-limited Object Read &
Write credential scoped to the same bucket only in the approved staging
process. Do not use account-wide/admin tokens, or copy secrets to Git, logs,
chat or browser code. Region auto, SigV4, path-style addressing. R2 must be
Standard with r2.dev off and no custom public domain. Budget alerts are not a
hard cap; confirm usage and restrict pilot access and request volume.

The stage routine refuses execution without the dedicated backend; the existing
SQLite fixture exception is test-only. It validates the approved manifest and
bytes, unique object identities, conditional PUT and SHA256 readback, then
commits the private unpublished draft. It does not enable courses, public
visibility, billing, enrollment or certificates. New private media is available
only via the authorized GET/HEAD API proxy, including a single valid byte Range.
No direct or presigned R2 URL is returned. Legacy storage remains unchanged.

Before any production publication:
1. Verify bucket settings, cost/usage, real S3 authenticated GET/PUT/Range and anonymous deny.
2. Restore the exact private package, verify complete hashes and backup the exact target DB.
3. Verify durable database target, correct organization/course/chapter/admin, empty unpublished private draft, and approval.
4. Stage without publishing, verify real R2 bytes and all nine activities, then exercise browser video seeking/PDF with enrolled tester, unauthenticated/non-enrolled/cross-org denial, assessment, revocation, and restart persistence.
5. Revoke the temporary write key, use read-only runtime key, preserve rollback.
6. Obtain separate human production approval. No real enrollment or payment before the complete gate.
