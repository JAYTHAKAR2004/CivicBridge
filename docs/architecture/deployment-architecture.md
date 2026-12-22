# CivicBridge — Deployment Architecture

> **Status:** Planned deployment architecture synchronized with ACP v1.0 (documentation phase — `docker-compose.yml` and `.env.example` remain unpopulated until Phase A)
>
> **Core invariant:** Monorepo for development convenience; **two completely independent production runtimes, databases, and HTTPS origins.**
>
> **Authoritative sources:** [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md), [agentic-web-conformance.md](agentic-web-conformance.md), [database-design.md](database-design.md)

---

## 1. Deployment Principles

1. **Independent deployability:** Citizen Portal (Origin A) and Scholarship Services (Origin B) build, deploy, scale, roll back, and run Open Agentic Web conformance checks independently.
2. **Zero shared production database:** Each application connects solely to its own PostgreSQL instance/database.
3. **HTTPS everywhere in production:** Required by Open Agentic Web MVP Profile 0.3 (`S2`) and browser security policies.
4. **Correct metadata CORS vs. iframe bridge framing:** Public metadata files return `Access-Control-Allow-Origin: *`; `bridge/action-bridge.html` needs no CORS header and MUST allow framing.
5. **Strict secret separation:** Secrets live exclusively in environment/secret managers—never in images, public static assets, Git, or manifests.

---

## 2. Local Development Architecture

```mermaid
flowchart TB
    DEV["Developer Browser"]

    subgraph LOCAL_A["Stack A — Citizen Portal (127.0.0.1)"]
        A_FE["citizen-portal-frontend\nNext.js (127.0.0.1:3000)\nServes Network A static files"]
        A_BE["citizen-portal-backend\nFastAPI (127.0.0.1:8000)"]
        A_DB[("portal-postgres\nPostgreSQL 16 (127.0.0.1:5432)\nVolume: portal_pgdata")]
        A_FE -->|"HTTP API"| A_BE
        A_BE --> A_DB
    end

    subgraph LOCAL_B["Stack B — Scholarship Services (localhost)"]
        B_FE["scholarship-services-frontend\nNext.js (localhost:3001)\nServes Network B static files"]
        B_BE["scholarship-services-backend\nFastAPI + planned /mcp (127.0.0.1:8001)"]
        B_DB[("scholarships-postgres\nPostgreSQL 16 + pgvector (127.0.0.1:5433)\nVolume: scholarships_pgdata")]
        B_FE -->|"HTTP API"| B_BE
        B_BE --> B_DB
    end

    DEV -->|"http://127.0.0.1:3000"| A_FE
    DEV -.->|"Distinct hostname!\nhttp://localhost:3001"| B_FE
    DEV -.->|"CORS GET public artefacts\n+ planned read-only /mcp"| B_FE
```

> **CRITICAL Local Dev Rules:**
> - **Distinct hostnames + 180-day cookie warning (`[SPEC / bundle_and_hosting.md]`):** Open Website A via `http://127.0.0.1:<port>` and Website B via `http://localhost:<port>`. On loopback hosts, `runtime/byok.js` mirrors saved BYOK settings—**keys included**—into a host cookie persisting **180 days**. Use low-limit keys only, and after testing click **Delete setup** in `AI model settings` and close the tab.
> - **Loopback port binding (`SEC-08`):** Every host-mapped port in future `docker-compose.yml` **MUST** bind explicitly to **`127.0.0.1:`** (never `0.0.0.0`), preventing exposure of dev databases/APIs on shared Wi-Fi/LAN.

### Planned Docker Compose Services (Future Phase A Implementation)

| Container Name | Context / Image | Exposed Dev Port (`127.0.0.1`-bound) | Network Segment | Health Check |
|---|---|---|---|---|
| `portal-postgres` | `postgres:16-alpine` | `127.0.0.1:5432:5432` | `portal_net` | `pg_isready -U $PORTAL_DB_USER -d civicbridge_portal_db` |
| `citizen-portal-backend` | `apps/citizen-portal/backend/Dockerfile` | `127.0.0.1:8000:8000` | `portal_net` | `GET /api/v1/health/ready` |
| `citizen-portal-frontend` | `apps/citizen-portal/frontend/Dockerfile` | `127.0.0.1:3000:3000` | `portal_net` | `GET /` (`200 OK`) |
| `scholarships-postgres` | `pgvector/pgvector:pg16` | `127.0.0.1:5433:5432` | `scholarships_net` | `pg_isready -U $SCHOLARSHIPS_DB_USER -d civicbridge_scholarships_db` |
| `scholarship-services-backend` | `apps/scholarship-services/backend/Dockerfile` | `127.0.0.1:8001:8001` | `scholarships_net` | `GET /api/v1/health/ready` |
| `scholarship-services-frontend` | `apps/scholarship-services/frontend/Dockerfile` | `127.0.0.1:3001:3000` | `scholarships_net` | `GET /` (`200 OK`) |

**Network isolation:** `portal_net` and `scholarships_net` are separate Docker bridge networks. Containers on `portal_net` CANNOT reach `scholarships-postgres` or internal backend ports—cross-site communication happens strictly through the browser!

### Shared Package Build Strategy (Approved Decision)
CivicBridge uses **build-context copy per backend**:
1. `shared/common/` and `shared/schemas/` remain in the monorepo.
2. Each backend Docker build context MUST include the required `shared/common/` and `shared/schemas/` directories (copied into each image independently during `docker build`).
3. Each backend installs and packages those shared modules independently inside its own container image.
4. Citizen Portal and Scholarship Services remain independently deployable—no shared runtime container or mounted volume.
5. Do **not** introduce a private Python package registry.
6. Do **not** use an editable local package as the deployment strategy.

---

## 3. Production Deployment Architecture

```mermaid
flowchart TB
    USER["Student Browser\n(Unmodified Open Agentic Web Runtime)"]
    LLM["External LLM Provider\n(Verified OpenAI-Compatible Router;\nGemini Browser Execution: UNVERIFIED)"]
    CURATOR["Scholarship Curator\n(Admin RBAC Access)"]

    subgraph ORIG_A["Origin A — https://portal.<domain> (Independent Deployment)"]
        CDN_A["Frontend Host / CDN (HTTPS)\nNext.js + Public Network A Metadata (CORS *)\n+ bridge/ (framing allowed)\n+ sandbox-worker.js CSP + Trusted Types"]
        API_A["Citizen Portal API Host\nFastAPI + user_sessions + CSRF\n+ Optional publisher_funded proxy (/api/v1/llm/*)"]
        DB_A[("Managed PostgreSQL 16\ncivicbridge_portal_db\nPrivate Subnet + Daily Backups")]
        CDN_A -->|"Same-origin /api/v1/*"| API_A
        API_A --> DB_A
    end

    subgraph ORIG_B["Origin B — https://scholarships.<domain> (Independent Deployment)"]
        CDN_B["Frontend Host / CDN (HTTPS)\nNext.js + Public Network B Metadata (CORS *)\n+ bridge/ (framing allowed)\n+ sandbox-worker.js CSP + Trusted Types"]
        API_B["Scholarship Services API Host\nFastAPI + Planned Read-Only /mcp (no redirect)\n+ Admin Curation RBAC"]
        DB_B[("Managed PostgreSQL 16 + pgvector\ncivicbridge_scholarships_db\nPrivate Subnet + Daily Backups")]
        CDN_B -->|"Same-origin /api/v1/* & /mcp\n(X-Accel-Buffering: no)"| API_B
        API_B --> DB_B
    end

    USER -->|"HTTPS"| CDN_A
    USER -.->|"Consent-gated CORS GET\npublic metadata"| CDN_B
    USER -.->|"Planned read-only /mcp\n(Mcp-Session-Id only; no user creds/keys)"| API_B
    USER -->|"Mode A: Direct BYOK HTTPS\n(Authorization header)"| LLM
    API_A -.->|"Mode B: Optional publisher_funded\n(server secret only)"| LLM
    CURATOR -->|"Authenticated HTTPS RBAC\n(/api/v1/admin/*)"| API_B
```

### Separate Deployment Boundaries: Direct BYOK vs. Optional `publisher_funded` Proxy
- **Direct BYOK (Mode A — default zero-host-cost):** Completely decoupled from Origin A backend; browser connects directly to a verified OpenAI-compatible router under Option A `connect-src` allowlist.
- **Optional `publisher_funded` Proxy (Mode B — Origin A only):** Deployed separately behind `/api/v1/llm/chat/completions` (`llm_router.base_url != llm_router.byok_router`). Strips/never forwards browser `Authorization`, attaches server-side secret, sets `max_tokens` and model allowlist, enforces rate limits/spend caps, returns CORS headers on error responses, and **covers inference cost for Network B calls executed in Origin A's visitor browser**.
- **Transparent BYOK Forwarding Proxy (Mode C):** Deferred — **NOT** deployed in MVP.

### Recommended Hosting Archetypes (Provider-Agnostic)
- **Frontends & public static artefacts:** Static/Next.js edge host or containerized Node server behind TLS proxy ensuring exact custom response headers per path (see §5).
- **FastAPI backends:** Containerized ASGI (`uvicorn` behind reverse proxy/managed container service), stateless horizontal scaling ready (sessions stored in `user_sessions`, not process memory).
- **Databases:** Managed PostgreSQL 16 (Portal DB) and Managed PostgreSQL 16 with `pgvector` (Scholarship Services DB) in private network subnets with no public `5432` exposure.

---

## 4. Environment Configuration & Secrets Management

### Citizen Portal Environment Variables (Placeholder Names Only)
| Variable | Purpose | Scope |
|---|---|---|
| `PORTAL_ENV` | `development` / `staging` / `production` | Backend |
| `PORTAL_DATABASE_URL` | PostgreSQL connection URI for `civicbridge_portal_db` | Backend secret |
| `PORTAL_SESSION_SECRET` | Cryptographic secret for cookie signing & salted `session_hash` | Backend secret |
| `PORTAL_ALLOWED_ORIGINS` | Exact CORS origin(s) for Portal API | Backend |
| `PORTAL_COOKIE_SECURE` | `true` in staging/production | Backend |
| `PORTAL_PUBLISHER_FUNDED_ENABLED` | `false` by default (explicit opt-in for Mode B proxy) | Backend |
| `PORTAL_DEFAULT_LLM_API_KEY` | *(Optional, Mode B only)* server-side provider secret | Backend secret |
| `PORTAL_LLM_MODEL_ALLOWLIST` | *(Optional, Mode B only)* comma-separated allowed network models | Backend |
| `PORTAL_LLM_MAX_TOKENS` | *(Optional, Mode B only)* server-enforced output token cap | Backend |
| `PORTAL_LLM_RATE_LIMIT` | *(Optional, Mode B only)* per-IP/session quota | Backend |
| `NEXT_PUBLIC_PORTAL_API_BASE` | Same-origin API base URL | Frontend public |
| `NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL` | Explicit HTTPS peer URL (`https://<origin-b>/civicbridge_scholarship_services`) | Frontend public |

### Scholarship Services Environment Variables (Placeholder Names Only)
| Variable | Purpose | Scope |
|---|---|---|
| `SCHOLARSHIPS_ENV` | `development` / `staging` / `production` | Backend |
| `SCHOLARSHIPS_PUBLIC_URL` | Canonical HTTPS base URL (`https://<origin-b>`) used to emit absolute `https://<origin-b>/mcp` and self-origin `allowed_peers` | Backend & build |
| `SCHOLARSHIPS_DATABASE_URL` | PostgreSQL + `pgvector` URI for `civicbridge_scholarships_db` | Backend secret |
| `SCHOLARSHIPS_EMBEDDING_API_KEY` | Server-side embedding generation key | Backend secret |
| `SCHOLARSHIPS_EMBEDDING_MODEL` | Exact embedding model ID & version (**undecided — do not guess**) | Backend |
| `SCHOLARSHIPS_ADMIN_AUTH_CONFIG` | Curator/admin RBAC secret or IdP verifier for `/api/v1/admin/*` | Backend secret |
| `SCHOLARSHIPS_MCP_ALLOWED_ORIGINS` | Exact CORS origins allowed for `https://<origin-b>/mcp` | Backend |
| `NEXT_PUBLIC_SCHOLARSHIPS_API_BASE` | Same-origin API base URL | Frontend public |

- `.env` is strictly gitignored; only `.env.example` with blank/placeholder values is committed.
- Production secrets are injected via hosting platform secret managers (never baked into Docker images).

---

## 5. HTTPS, CORS, Worker CSP & Reverse Proxy Headers

Every deployment host MUST configure the exact per-path headers below:

1. **HTTPS redirect:** HTTP redirects permanently (`301`/`308`) to HTTPS in staging and production (except `/mcp`, which must be reached directly over HTTPS with zero redirects).
2. **Public discovery/network metadata** (`/agent-manifest.json`, `/*.network.json`, `/links.json`, `/agent-mcp.json`, `/.well-known/*`):
   - `Access-Control-Allow-Origin: *` (or exact caller origin)
   - `Access-Control-Allow-Methods: GET, HEAD, OPTIONS`
   - **Omit** `Access-Control-Allow-Credentials` (credential-free reads)
   - Preserve CORS headers on every redirect hop (`M2`/`N2`).
   - `Cache-Control: public, max-age=300`.
   - `agent-mcp.json` MUST report `available: false` on static sites and on Origin B until `/mcp` is implemented and verified live.
3. **Action bridge (`/bridge/action-bridge.html`):**
   - Needs **NO** `Access-Control-Allow-Origin` header.
   - **MUST omit** `X-Frame-Options` and any blocking `frame-ancestors` CSP directive so external callers can load it inside a hidden iframe (`bundle_and_hosting.md`).
4. **Planned read-only MCP endpoint (`https://<origin-b>/mcp` — exact path, NO trailing-slash redirect):**
   - `Access-Control-Allow-Origin`: exact Origin A + Origin B allowlist (or `*` for strictly public non-personal reads)
   - `Access-Control-Allow-Methods: POST, OPTIONS`
   - `Access-Control-Allow-Headers: Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id`
   - `Access-Control-Expose-Headers: Mcp-Session-Id`
   - **Omit** `Access-Control-Allow-Credentials` (protocol-level `Mcp-Session-Id` is distinct from user auth credentials; cookies/user tokens/LLM keys are prohibited)
   - **Zero redirects (`301`/`302`/`307`/`308` disabled)** because `runtime/mcp.js` sets `redirect: "error"`
   - **Disable SSE proxy buffering:** `X-Accel-Buffering: no` (supports `Accept: application/json, text/event-stream`).
5. **Isolated runtime worker (`/runtime/sandbox-worker.js` — both sites):**
   - `Content-Security-Policy: default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'`
6. **Frontend pages (both sites):**
   - Option A strict `connect-src` allowlist + Trusted Types (`require-trusted-types-for 'script'; trusted-types agentify-website`) + `X-Content-Type-Options: nosniff` + `Referrer-Policy: strict-origin-when-cross-origin` + `frame-ancestors 'none'` (**excluded** on `bridge/`).
7. **Portal private API (`/api/v1/profile`, `/saved`, `/consent`, `/auth`):**
   - NEVER send `Access-Control-Allow-Origin: *`.
8. **Optional `publisher_funded` proxy (`/api/v1/llm/chat/completions`):**
   - Send `Access-Control-Allow-Origin: <Origin A>` on **all** replies including `4xx`/`5xx` error responses (`429` `text/plain` quota notice).
9. **No bot-challenge gates:** Do not place JS/CAPTCHA interstitials in front of public agent artefacts or `/mcp` (causes `conformance/check_site.mjs` to mark the site **DOWN**).

---

## 6. Health Checks, Logging, Scheduled Maintenance & Backup/Recovery

### Health & Readiness
- `GET /api/v1/health/live` — returns `200 OK` if process is alive (no DB call; liveness probe).
- `GET /api/v1/health/ready` — verifies DB connectivity (`SELECT 1`; plus `vector` extension check on Origin B) and returns `503` if degraded (readiness probe).

### Logging
- Redacted JSON logs emitted to `stdout`/`stderr` with `X-Request-ID`; aggregated by hosting platform log drain.
- Alerting targets (proposed): 5xx rate spikes, readiness failures, disk/storage utilization, stale verification count, embedding API failures, Mode B proxy quota alerts.

### Scheduled Operational Jobs (Planned)
- **Session cleanup (Origin A):** Delete expired/revoked `user_sessions` past 30-day retention window.
- **Scheme staleness & deadline closure (Origin B):** Periodically mark `verified` schemes whose `last_verified_at` exceeds 90 days as `stale`, and transition `deadline_status = 'published'` rows where `application_deadline < CURRENT_DATE` to `'closed'`, flagging for curator review.

### Backup & Recovery Considerations
- **Automated daily snapshots** + Point-In-Time Recovery (PITR) on managed PostgreSQL instances in production.
- **Proposed targets (to validate before launch):**
  - `civicbridge_portal_db`: RPO ≤ 24 h (PITR preferred ≤ 1 h), RTO ≤ 2 h.
  - `civicbridge_scholarships_db`: RPO ≤ 24 h, RTO ≤ 2 h; **reproducible rebuild** from versioned curated source exports + re-embedding script.
- **Restore drills:** Verify backup restoration into a staging DB prior to public launch.

---

## 7. Environments: Development, Staging & Production

| Aspect | Development | Staging | Production |
|---|---|---|---|
| **Purpose** | Local engineering & rapid iteration | Pre-release QA, security, and conformance dry-run | Public student demo & official judging |
| **Origins** | `http://127.0.0.1:3000` & `http://localhost:3001` (all ports `127.0.0.1:`-bound) | Dedicated HTTPS staging subdomains | Dedicated stable HTTPS production origins (no ephemeral Codespaces URLs — `site.url` WARN!) |
| **Data** | Synthetic/seeded test accounts + verified sample Gujarat schemes | Staging accounts + full curated verified catalogue | Real curated catalogue; minimal student data |
| **Conformance run** | `check_site.mjs --local-site` (not yet run) | Full `check_site.mjs` with test `CONFORMANCE_*` key (Linux CI recommended) | Full `check_site.mjs` post-deploy + uptime monitor |
| **Migrations** | Manual/scripted Alembic upgrade | Automated CI/deploy migration gate | Reviewed, backed-up migration step before traffic switch |
| **TLS / Cookies** | HTTP loopback (`Secure=false`) | HTTPS (`Secure=true`, HSTS) | HTTPS (`Secure=true`, HSTS) |

---

## 8. Independent Deployment Checklist (Before Live Demo)

- [ ] Origin A and Origin B run on separate, persistent HTTPS URLs (no sleeping cold starts > 20 s; no bot challenges).
- [ ] Both databases are isolated in private subnets with automated backups enabled and no public port exposure.
- [ ] Public metadata files return `200 OK` + `Access-Control-Allow-Origin: *`; `bridge/action-bridge.html` omits blocking framing headers.
- [ ] `runtime/sandbox-worker.js` serves exact worker CSP; pages enforce Option A `connect-src` and Trusted Types `agentify-website`.
- [ ] `https://<origin-b>/mcp` handles `POST`/`OPTIONS`, returns `Mcp-Session-Id` allow/expose headers, omits `Access-Control-Allow-Credentials`, disables SSE buffering (`X-Accel-Buffering: no`), and performs zero redirects.
- [ ] Origin A `allowed_peers` lists `https://<origin-b>`; Origin B `allowed_peers` self-lists `https://<origin-b>`.
- [ ] `agent-mcp.json` accurately reflects live `/mcp` status (never `available: true` unless verified).
- [ ] Both sites pass `conformance/check_site.mjs` independently with `Result: PASS` (currently `NOT TESTED`).
- [ ] Zero secrets appear in Docker images, frontend bundles, Git history, or public manifests.

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [High-Level Design (HLD)](HLD.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
- [Security Architecture](security-architecture.md)
- [Database Design](database-design.md)
- [API Design](../api/api-design.md)
