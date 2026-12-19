# CivicBridge — Deployment Architecture

> **Status:** Planned deployment architecture (documentation phase — `docker-compose.yml` and `.env.example` remain unpopulated until implementation phase)  
> **Core invariant:** Monorepo for development convenience; **two completely independent production runtimes, databases, and HTTPS origins.**

---

## 1. Deployment Principles

1. **Independent deployability:** Citizen Portal (Origin A) and Scholarship Services (Origin B) build, deploy, scale, roll back, and pass Open Agentic Web conformance independently.
2. **Zero shared production database:** Each application connects solely to its own PostgreSQL instance/database.
3. **HTTPS everywhere in production:** Required by Open Agentic Web MVP Profile 0.3 (`S2`) and browser security policies.
4. **Public static artefacts with CORS:** Each host serves `agent-manifest.json`, `.network.json`, and `links.json` with `Access-Control-Allow-Origin: *`.
5. **Strict secret separation:** Secrets live exclusively in environment/secret managers—never in images, public static assets, Git, or manifests.

---

## 2. Local Development Architecture

```mermaid
flowchart TB
    DEV["Developer Browser"]

    subgraph LOCAL_A["Stack A — Citizen Portal (127.0.0.1)"]
        A_FE["citizen-portal-frontend\nNext.js (:3000)\nServes Network A static files"]
        A_BE["citizen-portal-backend\nFastAPI (:8000)"]
        A_DB[("portal-postgres\nPostgreSQL 16 (:5432)\nVolume: portal_pgdata")]
        A_FE -->|"HTTP API"| A_BE
        A_BE --> A_DB
    end

    subgraph LOCAL_B["Stack B — Scholarship Services (localhost)"]
        B_FE["scholarship-services-frontend\nNext.js (:3001)\nServes Network B static files"]
        B_BE["scholarship-services-backend\nFastAPI + /mcp (:8001)"]
        B_DB[("scholarships-postgres\nPostgreSQL 16 + pgvector (:5433)\nVolume: scholarships_pgdata")]
        B_FE -->|"HTTP API"| B_BE
        B_BE --> B_DB
    end

    DEV -->|"http://127.0.0.1:3000"| A_FE
    DEV -.->|"Distinct hostname!\nhttp://localhost:3001"| B_FE
    DEV -.->|"CORS GET public artefacts\n+ read-only /mcp"| B_FE
```

> **CRITICAL Local Dev Rule (verified in `agentic-web` `linking.md`):** Open Website A via `http://127.0.0.1:<port>` and Website B via `http://localhost:<port>` (distinct hostnames). The reference runtime mirrors BYOK settings to a loopback host cookie; serving both sites on the same hostname leaks the visitor's API key cookie between sites!

### Planned Docker Compose Services (Future Implementation)

| Container Name | Context / Image | Exposed Dev Port | Network Segment | Health Check |
|---|---|---|---|---|
| `portal-postgres` | `postgres:16-alpine` | `5432` (internal/dev) | `portal_net` | `pg_isready -U $PORTAL_DB_USER -d civicbridge_portal_db` |
| `citizen-portal-backend` | `apps/citizen-portal/backend/Dockerfile` | `8000` | `portal_net` | `GET /api/v1/health/ready` |
| `citizen-portal-frontend` | `apps/citizen-portal/frontend/Dockerfile` | `3000` | `portal_net` | `GET /` (`200 OK`) |
| `scholarships-postgres` | `pgvector/pgvector:pg16` | `5433` (internal/dev) | `scholarships_net` | `pg_isready -U $SCHOLARSHIPS_DB_USER -d civicbridge_scholarships_db` |
| `scholarship-services-backend` | `apps/scholarship-services/backend/Dockerfile` | `8001` | `scholarships_net` | `GET /api/v1/health/ready` |
| `scholarship-services-frontend` | `apps/scholarship-services/frontend/Dockerfile` | `3001` | `scholarships_net` | `GET /` (`200 OK`) |

**Network isolation:** `portal_net` and `scholarships_net` are separate Docker bridge networks. Containers on `portal_net` CANNOT reach `scholarships-postgres` or internal backend ports—cross-site communication happens strictly through the browser!

---

## 3. Production Deployment Architecture

```mermaid
flowchart TB
    USER["Student Browser\n(Open Agentic Web Runtime)"]
    LLM["External LLM Provider\n(Gemini / Otari / OpenRouter)"]
    CURATOR["Scholarship Curator\n(Admin Access)"]

    subgraph ORIG_A["Origin A — https://portal.<domain> (Independent Deployment)"]
        CDN_A["Frontend Host / CDN (HTTPS)\nNext.js + Public Network A Artefacts\n(CORS * on manifest/.network.json/links.json)"]
        API_A["Citizen Portal API Host\nFastAPI Container + Reverse Proxy"]
        DB_A[("Managed PostgreSQL 16\ncivicbridge_portal_db\nPrivate Subnet + Daily Backups")]
        CDN_A -->|"Same-origin /api/v1/*"| API_A
        API_A --> DB_A
    end

    subgraph ORIG_B["Origin B — https://scholarships.<domain> (Independent Deployment)"]
        CDN_B["Frontend Host / CDN (HTTPS)\nNext.js + Public Network B Artefacts\n(CORS * on manifest/.network.json/links.json/bridge/)"]
        API_B["Scholarship Services API Host\nFastAPI + Read-Only /mcp + Admin Curation"]
        DB_B[("Managed PostgreSQL 16 + pgvector\ncivicbridge_scholarships_db\nPrivate Subnet + Daily Backups")]
        CDN_B -->|"Same-origin /api/v1/* & /mcp"| API_B
        API_B --> DB_B
    end

    USER -->|"HTTPS"| CDN_A
    USER -.->|"Consent-gated CORS GET\npublic artefacts"| CDN_B
    USER -.->|"Read-only MCP / bridge\n(no LLM key)"| API_B
    USER -->|"BYOK HTTPS\n(Authorization header)"| LLM
    CURATOR -->|"Authenticated HTTPS\n(/api/v1/admin/*)"| API_B
```

### Recommended Hosting Archetypes (Provider-Agnostic)
- **Frontends & public static artefacts:** Static/Next.js edge host or containerized Node server behind TLS proxy (e.g., Vercel / Cloudflare / Nginx reverse proxy on cloud VM/container service) ensuring custom response headers (`Access-Control-Allow-Origin: *`, CSP, HSTS) on `agent-manifest.json`, `.network.json`, `links.json`, and `bridge/`.
- **FastAPI backends:** Containerized ASGI (`uvicorn` behind reverse proxy/managed container service such as Cloud Run / ECS / Render / Fly.io / VM with Nginx + Let's Encrypt), stateless horizontal scaling ready.
- **Databases:** Managed PostgreSQL 16 for Portal DB; Managed PostgreSQL 16 with `pgvector` extension enabled for Scholarship Services DB, in private network subnets with no public `5432` exposure.

*(Final hosting vendor selection is pending team budget/cloud preference — see Unresolved Questions.)*

---

## 4. Environment Configuration & Secrets Management

### Citizen Portal Environment Variables (Placeholder Names Only)
| Variable | Purpose | Scope |
|---|---|---|
| `PORTAL_ENV` | `development` / `staging` / `production` | Backend |
| `PORTAL_DATABASE_URL` | PostgreSQL connection URI for `civicbridge_portal_db` | Backend secret |
| `PORTAL_SESSION_SECRET` | Cryptographic secret for sessions/cookies | Backend secret |
| `PORTAL_ALLOWED_ORIGINS` | Exact CORS origin(s) for Portal API | Backend |
| `PORTAL_COOKIE_SECURE` | `true` in staging/production | Backend |
| `PORTAL_DEFAULT_LLM_API_KEY` | *(Optional, only if publisher-funded proxy enabled)* Gemini key | Backend secret |
| `NEXT_PUBLIC_PORTAL_API_BASE` | Same-origin API base URL | Frontend public |
| `NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL` | Full HTTPS peer URL (`https://<origin-b>/civicbridge_scholarship_services`) | Frontend public |

### Scholarship Services Environment Variables (Placeholder Names Only)
| Variable | Purpose | Scope |
|---|---|---|
| `SCHOLARSHIPS_ENV` | `development` / `staging` / `production` | Backend |
| `SCHOLARSHIPS_DATABASE_URL` | PostgreSQL+pgvector URI for `civicbridge_scholarships_db` | Backend secret |
| `GEMINI_EMBEDDING_API_KEY` | Embedding generation key for ingestion & query-time vector search | Backend secret |
| `SCHOLARSHIPS_EMBEDDING_MODEL` | Exact Gemini embedding model ID & version | Backend |
| `SCHOLARSHIPS_ADMIN_AUTH_KEY` | Curator/admin auth credential for `/api/v1/admin/*` | Backend secret |
| `SCHOLARSHIPS_MCP_ALLOWED_ORIGINS` | Exact CORS origins allowed for `/mcp` | Backend |
| `NEXT_PUBLIC_SCHOLARSHIPS_API_BASE` | Same-origin API base URL | Frontend public |

- `.env` is strictly gitignored; only `.env.example` with blank/placeholder values is committed.
- Production secrets are injected via hosting platform secret managers (never baked into Docker images).

---

## 5. HTTPS, CORS & Reverse Proxy Headers

Every deployment host MUST ensure:
1. HTTP redirects permanently (`301`/`308`) to HTTPS in staging and production.
2. Public agent artefact paths (`/agent-manifest.json`, `/*.network.json`, `/links.json`, `/bridge/agent-manifest.json`, `/bridge/action-bridge.html`) return:
   - `Access-Control-Allow-Origin: *`
   - `Access-Control-Allow-Methods: GET, HEAD, OPTIONS`
   - `Cache-Control: public, max-age=300` (short TTL so updates propagate rapidly without breaking demos; re-validate before submission checks).
3. Portal API private routes (`/api/v1/profile`, `/saved`, `/consent`) NEVER send `Access-Control-Allow-Origin: *`.
4. Redirects to manifest/network files preserve `Access-Control-Allow-Origin: *` (`M2`/`N2` checks inspect every redirect hop).
5. Avoid deploying behind bot-challenge gates (e.g., Cloudflare interstitials returning 403/JS challenge), which cause `conformance/check_site.mjs` to mark the site **DOWN**.

---

## 6. Health Checks, Logging & Backup/Recovery

### Health & Readiness
- `GET /api/v1/health/live` — returns `200 OK` if process is alive (no DB call; used by container liveness probe).
- `GET /api/v1/health/ready` — verifies DB connectivity (`SELECT 1`; plus `pgvector` extension check on Origin B) and returns `503` if degraded (used by load balancer/readiness probe).

### Logging
- JSON logs emitted to `stdout`/`stderr` with request correlation IDs and strict secret redaction; aggregated by hosting platform log drain.
- Alerting targets (proposed): 5xx rate spikes, readiness probe failures, disk/storage utilization, stale verification count, embedding API failures.

### Backup & Recovery Considerations
- **Automated daily snapshots** + Point-In-Time Recovery (PITR) on managed PostgreSQL instances in production.
- **Proposed targets (to validate before launch):**
  - `civicbridge_portal_db`: RPO ≤ 24 h (PITR preferred ≤ 1 h), RTO ≤ 2 h.
  - `civicbridge_scholarships_db`: RPO ≤ 24 h, RTO ≤ 2 h; **reproducible rebuild** from versioned curated source exports + re-embedding script (so embeddings are always reconstructible from `scholarship_chunks`).
- **Restore drills:** Verify backup restoration into a staging DB prior to public launch.

---

## 7. Environments: Development, Staging & Production

| Aspect | Development | Staging | Production |
|---|---|---|---|
| **Purpose** | Local engineering & rapid iteration | Pre-release QA, security, and conformance dry-run | Public student demo & official judging |
| **Origins** | `http://127.0.0.1:3000` & `http://localhost:3001` | Dedicated HTTPS staging subdomains | Dedicated stable HTTPS production origins (no ephemeral Codespaces URLs — `site.url` WARN!) |
| **Data** | Synthetic/seeded test accounts + verified sample Gujarat schemes | Staging accounts + full curated verified catalogue | Real curated catalogue; minimal student data |
| **Conformance run** | `check_site.mjs --local-site` | Full `check_site.mjs` with test `CONFORMANCE_*` key | Full `check_site.mjs` post-deploy + uptime monitor |
| **Migrations** | Manual/scripted Alembic upgrade | Automated CI/deploy migration gate | Reviewed, backed-up migration step before traffic switch |
| **TLS / Cookies** | HTTP loopback (`Secure=false`) | HTTPS (`Secure=true`, HSTS) | HTTPS (`Secure=true`, HSTS) |

---

## 8. Independent Deployment Checklist (Before Live Demo)

- [ ] Origin A and Origin B run on separate, persistent HTTPS URLs (not Codespaces/temporary tunnels).
- [ ] Both databases are isolated with automated backups enabled and no public port exposure.
- [ ] Public agent files return `200 OK` + `Access-Control-Allow-Origin: *` without bot challenges.
- [ ] Origin A's `allowed_peers` and `links.json` point to Origin B's HTTPS URL (no `localhost` leftovers!).
- [ ] Both sites pass `conformance/check_site.mjs` independently with `Result: PASS`.
- [ ] No secrets appear in Docker images, frontend bundles, Git history, or public manifests.

---

## Related Documents

- [High-Level Design (HLD)](HLD.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
- [Security Architecture](security-architecture.md)
- [Database Design](database-design.md)
- [API Design](../api/api-design.md)
