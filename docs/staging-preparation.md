# CivicBridge — Staging Preparation, Runbook & Verification Record

Scope: run **Citizen Portal** (Next.js frontend + FastAPI backend + PostgreSQL 16) and **Scholarship Services**
(FastAPI backend + PostgreSQL 16 / pgvector) together in staging behind an HTTPS ingress.
**Nothing in this document has been deployed.** Values in `<angle brackets>` are placeholders the operator must
supply; everything marked **VERIFIED** was executed locally (see §9).

> Policy: no secrets in Git; `SCHOLARSHIPS_LLM_PROVIDER=none` and `SCHOLARSHIPS_EMBEDDING_PROVIDER=none` are
> hard-wired in `docker-compose.staging.yml`; `.env` / `.env.example` are never edited; no Redis is introduced
> (the unrelated `nyayaai-redis` container is not a CivicBridge dependency).

---

## 1. Artifacts

| File | Status |
| --- | --- |
| `apps/citizen-portal/frontend/Dockerfile` (+ `.dockerignore`) | **VERIFIED** — builds, runs non-root (uid 1001), healthy |
| `docker-compose.staging.yml` | **VERIFIED** `config` (valid with env, fails fast without) — **never started** |
| `deploy/staging/nginx/templates/civicbridge.conf.template` | **VERIFIED** `nginx -t` + routing smoke test in `nginx:1.27-alpine` |
| `deploy/staging/staging.env.template` | Placeholders only; operator copies it outside Git |
| `apps/*/backend/Dockerfile` (existing) | **VERIFIED** — build, non-root, one uvicorn worker |
| TLS certificate (`fullchain.pem`, `privkey.pem`) | **NOT PROVIDED** — operator prerequisite |
| Real hostnames / DNS / staging host | **NOT PROVIDED** — operator prerequisite |

## 2. Architecture

```
Internet ──443──> ingress (nginx, TLS, per-client-IP rate limits)
                    ├─ portal.<domain>            -> citizen-portal-frontend:3000  (Next.js standalone)
                    │      └─ /api/assistant/*    -> (server-side proxy) -> scholarship-services-backend:8001
                    ├─ api-portal.<domain>        -> citizen-portal-backend:8000   -> portal-postgres      (portal_db_net, internal)
                    └─ api-scholarships.<domain>  -> scholarship-services-backend:8001 -> scholarships-postgres (scholarships_db_net, internal)
```

- Only the ingress publishes host ports (80/443). Database networks are `internal: true`; each backend reaches only its own DB.
- Frontend → Scholarship Services traffic is server-to-server on `edge_net` using `SCHOLARSHIPS_INTERNAL_API_BASE=http://scholarship-services-backend:8001` via two same-origin Next.js Route Handlers:
  - `/api/scholarships/*` (credential-free discovery, filters, detail, document guidance, deterministic C1 eligibility evaluation, and health probes — strips all cookies/Authorization).
  - `/api/assistant/*` (anonymous `cb_assistant_session`-scoped conversational assistant with HMAC CSRF and Origin checks).
- The assistant is **not reachable directly**: the ingress returns 404 for `/api/v1/assistant/*` on the scholarships API host, so browsers must use the same-origin proxy.
- **Same-site requirement:** all three hostnames must share one registrable domain (e.g. `portal.`, `api-portal.`, `api-scholarships.` under one apex). Otherwise `SameSite=Lax` portal cookies are not sent on credentialed API calls.
- Scholarship Services runs exactly **one** uvicorn worker (`--workers 1`), because the assistant rate limiter is per-process.

## 3. Frontend runtime configuration

| Variable | Kind | Value | Notes |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_PORTAL_API_BASE` | public, **build arg** | `https://<STAGING_PORTAL_API_HOST>` | Required; build fails if empty. Inlined into the browser bundle. |
| `NEXT_PUBLIC_SCHOLARSHIPS_API_BASE` | public, build arg | `https://<STAGING_SCHOLARSHIPS_API_HOST>` | Optional (currently unused by live code). |
| `SCHOLARSHIPS_INTERNAL_API_BASE` | **server-only, runtime** | `http://scholarship-services-backend:8001` | No localhost default in production; missing => proxy returns 500 `PROXY_CONFIGURATION_ERROR`. Must be `http(s)`, no credentials/query/fragment. |
| `SCHOLARSHIPS_ASSISTANT_SESSION_COOKIE_NAME` | server-only | `cb_assistant_session` | Only this cookie is forwarded upstream. |
| `SCHOLARSHIPS_PROXY_TIMEOUT_MS` | server-only | `25000` | Clamped 1000–60000. |

Production builds no longer fall back to `127.0.0.1` for public URLs (`src/config/app.ts`): a missing
`NEXT_PUBLIC_PORTAL_API_BASE` aborts `next build`. Local `npm run build` therefore needs the variable, e.g.
`$env:NEXT_PUBLIC_PORTAL_API_BASE="http://127.0.0.1:8000"; npm run build`.

> Build-time network dependency: `next/font/google` downloads fonts during `docker build`. One build here logged
> TLS retries to Google Fonts before succeeding. The build host needs outbound HTTPS; self-hosting fonts
> (`next/font/local`) would remove this dependency but is a design change not made here.

## 4. Rate limiting (verified behaviour, exact limits)

Measured through the Next.js proxy: after one client sent a 30-chat burst, a **brand-new cookie-less session
immediately received `429`**. Behind the proxy every browser shares one peer IP at the backend, and the backend
applies its single `SCHOLARSHIPS_ASSISTANT_RATE_LIMIT_PER_MINUTE` ceiling to that shared IP bucket. Hence:

| Layer | Key | Limit |
| --- | --- | --- |
| Ingress `POST /api/assistant/chat` | real client IP | 20/min, burst 10 → `429` |
| Ingress `GET /api/assistant/conversations[/{id}]` | real client IP | 60/min, burst 20 → `429` |
| Ingress `DELETE /api/assistant/conversations/{id}` | real client IP | 15/min, burst 5 → `429` |
| Backend (chat/read/delete, per scope) | shared proxy IP **and** HMAC session | `SCHOLARSHIPS_ASSISTANT_RATE_LIMIT_PER_MINUTE` — staging compose sets **300** (the allowed maximum) as a stack-wide ceiling |

`X-Forwarded-For` from clients is never trusted (ingress overwrites it; backend ignores it). **Known limitation:**
fair per-client throttling exists only at the ingress; the backend cannot distinguish clients behind the proxy
until a trusted-proxy mode or a separate IP-limit setting is implemented (backend change, not made here).
Redis is not required for one worker.

## 5. Build, migrate, start (PowerShell; placeholders in `<>`)

Prerequisites: Docker Compose v2, a staging host with ports 80/443 free, DNS for the three hostnames, TLS
certificate files in one directory, outbound HTTPS during build.

```powershell
# 0. Create the env file OUTSIDE the repository from the template and fill EVERY value.
Copy-Item deploy\staging\staging.env.template "$HOME\civicbridge-staging.env"
$env_ = "$HOME\civicbridge-staging.env"
$c = "docker compose -f docker-compose.staging.yml --env-file $env_"

# 1. Validate (expect exit 0; with a blank value it fails: "required variable ... is missing a value").
Invoke-Expression "$c config --quiet"; $LASTEXITCODE

# 2. Build the three immutable images (tag = CIVICBRIDGE_RELEASE_TAG from the env file).
Invoke-Expression "$c build"

# 3. Start databases first, wait until healthy.
Invoke-Expression "$c up -d portal-postgres scholarships-postgres"
Invoke-Expression "$c ps"                      # expect both (healthy)

# 4. Back up before migrating (see §7), then run forward-only migrations.
Invoke-Expression "$c --profile migrate run --rm portal-migrate"          # expect: Running upgrade ... (exit 0)
Invoke-Expression "$c --profile migrate run --rm scholarships-migrate"    # expect head: 0003_assistant_conversations

# 5. One-time knowledge-base load for a brand-new Scholarship Services DB (idempotent):
Invoke-Expression "$c run --rm --no-deps scholarship-services-backend python -m app.db.seeds.seed_scholarships"
Invoke-Expression "$c run --rm --no-deps scholarship-services-backend python -m app.db.seeds.ingest_chunks"

# 6. Start everything.
Invoke-Expression "$c up -d"
Invoke-Expression "$c ps"                      # expect all services (healthy)
```

Step 5 note: `run --no-deps` still needs the DB reachable; it is, because step 3 started it. The seed/ingest CLIs were
verified with the production image against an isolated database (§9).

### Health checks

```powershell
curl.exe -fsS https://<STAGING_FRONTEND_HOST>/api/health             # {"status":"ok","service":"citizen-portal-frontend"}
curl.exe -fsS https://<STAGING_PORTAL_API_HOST>/ready                # 200, DB check ok
curl.exe -fsS https://<STAGING_PORTAL_API_HOST>/api/v1/health/ready
curl.exe -fsS https://<STAGING_SCHOLARSHIPS_API_HOST>/ready          # 200, DB check ok
curl.exe -fsS https://<STAGING_SCHOLARSHIPS_API_HOST>/api/v1/health/ready
curl.exe -s -o NUL -w "%{http_code}" https://<STAGING_SCHOLARSHIPS_API_HOST>/api/v1/assistant/conversations   # expect 404 (blocked at ingress)
```

## 6. Remaining operator-supplied items (not assumed to exist)

Hostnames and DNS, TLS certificate files (SAN/wildcard covering all three hosts), a staging Docker host, filled env
file with strong secrets (`token_urlsafe(48)`, ≥32 chars, ≥12 distinct, different per service; DB passwords URL-safe
hex), and a decision on the backend IP-limit limitation in §4.

## 7. Backup, restore and rollback (non-destructive first)

**Backup** (binary-safe; never redirect `pg_dump` with PowerShell `>`, which re-encodes to UTF-16). Verified
against the dev database (read-only): produced a valid `PGDMP` archive that `pg_restore --list` reads.

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
$ts = Get-Date -Format yyyyMMdd-HHmmss
Invoke-Expression "$c exec -T scholarships-postgres sh -c 'pg_dump -U ""`$POSTGRES_USER"" -d ""`$POSTGRES_DB"" -Fc -f /tmp/scholarships.dump'"
Invoke-Expression "$c cp scholarships-postgres:/tmp/scholarships.dump backups\scholarships-$ts.dump"
Invoke-Expression "$c exec -T portal-postgres sh -c 'pg_dump -U ""`$POSTGRES_USER"" -d ""`$POSTGRES_DB"" -Fc -f /tmp/portal.dump'"
Invoke-Expression "$c cp portal-postgres:/tmp/portal.dump backups\portal-$ts.dump"
Get-ChildItem backups\*-$ts.dump | Select-Object Name, Length   # non-empty; first bytes are 'PGDMP'
```

(Inside `Invoke-Expression` strings the `$` of the container variables is escaped with a backtick. If this quoting is
awkward, run the plain `docker compose ... exec ... sh -c '...'` commands directly with single quotes.)

**Application rollback (routine, non-destructive):** keep the previous images (`<PREVIOUS_TAG>` stays in the
local image store). Set `CIVICBRIDGE_RELEASE_TAG=<PREVIOUS_TAG>` in the env file and run
`$c up -d --no-build`. Migrations `0001`–`0003` are additive (`0003` only adds the assistant tables), so older
code runs against the migrated schema. Verify with the health checks above.

**Never use `alembic downgrade` as a routine rollback** — downgrading `0003` drops `assistant_conversations` and
`assistant_messages` and destroys their data.

**Disaster recovery only:** restore a verified dump into a *fresh* database first, validate, then repoint:

```powershell
# example for Scholarship Services (placeholders: <FRESH_DB>)
Invoke-Expression "$c exec -T scholarships-postgres createdb -U <DB_USER> <FRESH_DB>"
Invoke-Expression "$c cp backups\scholarships-<ts>.dump scholarships-postgres:/tmp/restore.dump"
Invoke-Expression "$c exec -T scholarships-postgres pg_restore -U <DB_USER> -d <FRESH_DB> --no-owner /tmp/restore.dump"
# verify row counts + /ready against <FRESH_DB>, then change SCHOLARSHIPS_DB_NAME and restart the backend.
```

The restore command sequence above is documented but **was not executed** in this run (only dump + `--list` were).

## 8. Browser smoke-test checklist (run against staging URLs)

1. **Health:** §5 health commands all `200`.
2. **Auth:** register → duplicate `409` → wrong password generic error → login (`HttpOnly; Secure` cookie) → reload stays signed in → protected route → logout → `/dashboard` redirects to `/login`; DevTools shows nothing in `localStorage`/`sessionStorage`.
3. **Discovery (backend):** `GET https://<SCHOLARSHIPS_API>/api/v1/scholarships`, `/{scheme_code}`, `/{scheme_code}/documents`, `/filters`, `POST /{scheme_code}/eligibility/evaluate`.
4. **Discovery, detail, eligibility & documents (UI):** open `/scholarships` (search/filter/paginate live verified schemes, confirm zero draft schemes), open `/scholarships/GJ-MYSY-UG` (verify rule groups, benefit lines, official links), run `/eligibility/GJ-MYSY-UG` (confirm deterministic C1 satisfied/unmet/missing criteria), and open `/documents` (switch schemes, filter mandatory/conditional, toggle session checklist).
5. **Assistant multi-turn:** `/assistant` → ask about MYSY with income → second question about documents; confirm one `conv_*`, deterministic C1 badge shown separately from prose, citations are `https`.
6. **Reload + delete:** reload `/assistant`, click **Delete** (token is recovered via `GET /api/assistant/conversations`); expect success and the conversation gone.
7. **CSRF/Origin:** `curl.exe -X DELETE -H "Origin: https://evil.example" ...` → `403`; missing/invalid `X-CSRF-Token` → `403`.
8. **Cross-session:** second browser profile cannot read/delete the first session's `conv_*` (`404`).
9. **Rate limits:** >20 chats/min from one IP → `429` at the ingress; a second client on another IP is unaffected.
10. **PII:** send `my upi is jay.thakar@oksbi, aadhaar 1234 5678 9012` → response and stored history contain neither.
11. **Draft exclusion:** `GET /api/v1/scholarships/GJ-PMS-SEBC` → `404`; no draft scheme appears in assistant answers.
12. **Mobile (390×844):** `/login`, `/register`, `/dashboard`, `/scholarships`, `/assistant` — no horizontal scroll, input and Send reachable, cards readable.
13. **Provider check:** `docker compose ... exec scholarship-services-backend printenv SCHOLARSHIPS_LLM_PROVIDER SCHOLARSHIPS_EMBEDDING_PROVIDER` → `none` / `none`.

## 9. Verification record

**Executed in this run (2026-12-24):**

| Check | Result |
| --- | --- |
| `npm run typecheck`, `npm run lint` | pass |
| `npm test` | **30 passed** (7 files; +4 new `runtime-config` tests) |
| Frontend `docker build` (3 stages, standalone) | pass; image 442 MB; fail-fast without `NEXT_PUBLIC_PORTAL_API_BASE` confirmed |
| Backend production images `:verify-local` (both) | build pass |
| `docker compose -f docker-compose.staging.yml config` | pass with env; fails without; renders only 80/443 published, `--workers 1`, providers `none`, 2 internal DB networks |
| `nginx -t` + live routing probe | pass (after fixing an unquoted `{1,59}` regex that `nginx -t` rejected) |
| Isolated stack (temp DBs, prod images, ports 3100/8100/8101): **56 checks, 56 passed** | health, 6 page renders, auth (register/dup/bad-login/login/me/logout), discovery/detail/documents/filters, eligibility evaluate, assistant multi-turn, structured C1 (`not_eligible` at 9 lakh), history, CSRF recovery, DELETE 403×4 then 204, cross-session 404, PII/UPI redaction, proxy 404/405/413, upstream-down 502, no secrets in bundles/logs |
| Hardened runtime (`--cap-drop ALL`, `no-new-privileges`) | frontend healthy, proxy 502 on unreachable upstream |
| Production `Settings()` with staging-style secrets | both backends accept; providers `none` |
| `pg_dump -Fc` + `pg_restore --list` (dev DB, read-only) | pass |
| Live dev DBs before/after | unchanged (6 schemes, 0 conversations, `0003`, 1 user); temp DBs/containers removed |

**Previously verified, NOT re-run this turn:** Scholarship Services unit suite (385 passed / 7 skipped), isolated
PostgreSQL integration (34/34 incl. concurrent turn/rollback/delete race).

**Not verified:** a full `docker compose -f docker-compose.staging.yml up` (needs real certs/hostnames), HTTPS
`Secure`-cookie behaviour in a real browser, edge `429` behaviour from a running Nginx, in-browser mobile layout and
accessibility, proxy `504` timeout path end-to-end (unit-level logic only), restore execution.

## 10. Known blockers / limitations

1. **Portal Phase B endpoints not yet implemented on Citizen Portal backend:** `/profile`, `/saved`, and `/settings` (consent revocation / account deletion) remain honestly gated behind Citizen Portal backend endpoints (`GET/PATCH/DELETE /api/v1/profile`, `/api/v1/saved`, `/api/v1/consent`), whereas all Scholarship Services pages (`/scholarships`, `/scholarships/[id]`, `/eligibility/[id]`, `/documents`, `/assistant`) use live backend APIs.
2. **No conversation-history UI.** History endpoints work through the proxy; the page only keeps the current conversation in memory.
3. **Shared backend IP rate bucket** (see §4): ingress-only fairness.
4. **Operator prerequisites** in §6 (certs, DNS, hostnames, secrets) do not exist yet.
5. Single-instance design (one worker, in-memory limiter); scaling out needs a shared limiter.
