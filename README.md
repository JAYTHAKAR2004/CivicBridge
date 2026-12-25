# CivicBridge
### Connecting Students with Scholarships Through an Open Network of Intelligent AI Agents

> **Project status:** **Local Hackathon MVP Implemented & Verified (Phases A–D.3 complete)** — Next.js Citizen Portal frontend, dual FastAPI backends (`citizen-portal-backend` & `scholarship-services-backend`), isolated PostgreSQL 16 + `pgvector` databases, `5` verified Gujarat/Central scholarship schemes, deterministic C1 eligibility engine, document guidance checklists, and grounded scholarship assistant (`SCHOLARSHIPS_LLM_PROVIDER=none`, `SCHOLARSHIPS_EMBEDDING_PROVIDER=none`).
>
> **Architecture & Conformance baseline:** [Worldwide Agentic Web MVP Profile 0.3](docs/architecture/agentic-web-conformance.md) (`cognizant-ai-labs/agentic-web`, commit `b33d11b22326668f030ab7496083980b0b6fc5db`). **Live MCP (`/mcp`), Open Agentic Web browser runtime integration, and `check_site.mjs` conformance remain `NOT TESTED` / deferred**, and **Gemini direct browser execution remains `UNVERIFIED`**.

---

## Documentation Navigation

All technical architecture, requirements, API, planning, and conformance documents live under `docs/`. Architecture documents cover both the implemented MVP foundation and the broader planned Open Agentic Web target architecture.

| Area | Document | Description |
|---|---|---|
| **Planning** | [Architecture Correction Plan v1.0](docs/planning/architecture-correction-plan-v1.0.md) | Approved P0/P1 correction baseline governing all docs |
| **Architecture** | [High-Level Design (HLD)](docs/architecture/HLD.md) | System context, two-network architecture, data flows, AI/retrieval overview, trade-offs |
| **Architecture** | [Low-Level Design (LLD)](docs/architecture/LLD.md) | Package/component layouts, `user_sessions`, `eligibility_rule_groups`, interval rules, runtime hooks |
| **Architecture** | [Agent Architecture](docs/architecture/agent-architecture.md) | 6-agent inventory, `website_list_known_services`, `engine.onConsent`, ≤140-char `requestText`, `partner_rules` |
| **Architecture** | [Database Design](docs/architecture/database-design.md) | Isolated PostgreSQL & `pgvector` schemas, ER diagrams, composite FKs, append-only consent, Indic search |
| **Architecture** | [Security Architecture](docs/architecture/security-architecture.md) | Threat model, CSRF, DB-backed opaque sessions, Option A CSP, Trusted Types, worker CSP, MCP CORS |
| **Architecture** | [Open Agentic Web Conformance](docs/architecture/agentic-web-conformance.md) | Verified MVP Profile 0.3 spec, MCP contract, BYOK vs `publisher_funded`, Stage 1 checklist (`NOT TESTED`) |
| **Architecture** | [Deployment Architecture](docs/architecture/deployment-architecture.md) | Local dev (`127.0.0.1:` bound, distinct hostnames), Docker nets, HTTPS/CORS/SSE, backups |
| **Requirements** | [Functional Requirements](docs/requirements/functional-requirements.md) | Product scope, actors, `FR-01`–`FR-18` with workflows/acceptance criteria, traceability matrix |
| **Requirements** | [Non-Functional Requirements](docs/requirements/non-functional-requirements.md) | `NFR-01`–`NFR-13` covering performance, security, privacy, NFC i18n, accessibility, explainability |
| **API** | [API Design](docs/api/api-design.md) | Internal FastAPI REST contracts (`/api/v1/*`), separated from Open Agentic Web protocol interfaces |
| **Submission** | [Devpost Submission Writeup](docs/submission.md) | Project submission narrative (inspiration, features, build, highlights, learnings) |

### Development Status

| Deliverable | Status |
|---|---|
| Technical architecture & ACP v1.0 synchronized documentation | **Completed** |
| Official Open Agentic Web spec verification (`MVP Profile 0.3`) | Verified against commit `b33d11b22326668f030ab7496083980b0b6fc5db` |
| Dual FastAPI backends, isolated PostgreSQL 16 + `pgvector` DBs & Alembic migrations | **Implemented & verified** (Phase A) |
| Student auth (`HttpOnly` / `SameSite=Lax` sessions, CSRF, revocation) & Next.js portal | **Implemented & verified** (Phases B / B.1) |
| Deterministic C1 eligibility engine (`potentially_eligible` / `not_eligible` / `insufficient_information`) | **Implemented & verified** (Phase C1) |
| Official-source scholarship KB (`5` verified schemes; `GJ-PMS-SEBC` draft excluded) | **Implemented & verified** (Phase C2) |
| Scholarship Discovery API, Document Guidance API & Hybrid Retrieval (`ts_rank_cd` + `vector(768)` + RRF) | **Implemented & verified** (Phases C3–C5.1) |
| Grounded Conversational Assistant (PostgreSQL persistence, PII/UPI redaction, CSRF, deterministic fallback) | **Implemented & verified** (Phases C6–C6.15) |
| Local Docker stack & real Chrome Playwright E2E validation (Mobile / Tablet / Desktop) | **Verified** (Phases D.1–D.3) |
| External LLM & embedding providers (`SCHOLARSHIPS_LLM_PROVIDER`, `SCHOLARSHIPS_EMBEDDING_PROVIDER`) | **Disabled by default (`none`)** — deterministic grounded fallback active |
| Portal `/profile`, `/saved`, `/settings` backend persistence endpoints | **Deferred** (honest unavailable notices shown in UI) |
| Gemini direct browser execution compatibility | **`UNVERIFIED`** (deferred separate experiment) |
| Live MCP (`2025-06-18`) vs `bridge/` interoperability & `check_site.mjs` | **Not implemented / `NOT TESTED`** (deferred) |

---

## Implemented MVP Features vs. Deferred Scope

### Implemented & Verified in Current Local MVP

- **Student Authentication & Session Security:** Registration with validation, login with generic errors, `HttpOnly` + `SameSite=Lax` cookies, reload session persistence, logout revocation, and `401` rejection of forged/revoked cookies.
- **Student Dashboard:** Live connectivity indicators for both backend services, published scholarship deadlines (`PM-USP CSSS`), and quick navigation across workflows.
- **Scholarship Discovery & Detail:** Live search, coverage/education-level/category filters, sorting, and detail pages backed by `5` verified Gujarat and Central schemes (with draft scheme `GJ-PMS-SEBC` strictly excluded).
- **Deterministic C1 Eligibility Engine:** Evaluates student inputs against structured rule groups and returns `potentially_eligible`, `not_eligible`, or `insufficient_information` with rule-by-rule explanations (never overridden by an LLM).
- **Document Guidance & Checklist:** Scheme-specific mandatory and conditional document checklists with official instructions and `en` / `gu` / `hi` language switching.
- **Grounded Scholarship Assistant:** Multi-turn conversation with same-origin Next.js proxy (`/api/assistant/*`), PostgreSQL persistence, pre-egress PII & UPI redaction (`[REDACTED_*]`), CSRF token protection and reload recovery, and deterministic C1 cards without requiring external LLM API keys.

### Deferred / Not Active in Current Demo

- **External LLM & Embedding APIs:** Intentionally disabled (`none`) so the hackathon demo runs deterministically without paid API dependencies.
- **Citizen Portal Profile / Saved / Consent Persistence APIs:** `/profile`, `/saved`, and `/settings` render honest unavailable notices while backend persistence endpoints remain deferred.
- **Open Agentic Web Live Runtime & MCP Facade:** Agent manifests, `.network.json`, live `/mcp`, browser runtime integration, and `check_site.mjs` conformance remain planned/untested.
- **Public Cloud Deployment:** Configured for local Docker demonstration (`http://127.0.0.1:3000`); no public DNS or TLS deployment is provisioned.

---

## Screenshots

Captured directly from the live local MVP (`http://127.0.0.1:3000`) using a dedicated non-personal demo account:

| Landing Page | Student Dashboard |
|---|---|
| ![CivicBridge Landing Page](docs/screenshots/01-landing.png) | ![CivicBridge Student Dashboard](docs/screenshots/02-dashboard.png) |

| Scholarship Discovery | Deterministic C1 Eligibility Assessment |
|---|---|
| ![CivicBridge Scholarship Discovery](docs/screenshots/03-scholarships.png) | ![CivicBridge C1 Eligibility Result](docs/screenshots/04-eligibility-c1.png) |

| Document Guidance & Checklist | Grounded Scholarship Assistant |
|---|---|
| ![CivicBridge Document Checklist](docs/screenshots/05-documents.png) | ![CivicBridge Scholarship Assistant](docs/screenshots/06-assistant.png) |

---

## Local Setup & Quickstart

### Prerequisites

- **Docker Desktop** (Linux containers)
- **Node.js 22 LTS** & **npm** (for local Next.js frontend dev server)
- **Python 3.12** (optional, for running local pytest suites outside Docker)

### 1. Configure Environment

Copy `.env.example` to `.env` if you have not already configured local variables:

```powershell
Copy-Item .env.example .env
```

By default, external AI providers remain disabled (`SCHOLARSHIPS_LLM_PROVIDER=none`, `SCHOLARSHIPS_EMBEDDING_PROVIDER=none`).

### 2. Start Backend & Database Services (Docker Compose)

Start both isolated PostgreSQL 16 (`pgvector`) databases and both FastAPI backends with the local frontend origin:

```powershell
$env:SCHOLARSHIPS_ALLOWED_ORIGINS = "http://127.0.0.1:3000"
docker compose up -d portal-postgres scholarships-postgres citizen-portal-backend scholarship-services-backend
```

Verify container health and backend readiness:

```powershell
docker ps --format "table {{.Names}}\t{{.Status}}"
curl.exe -s http://127.0.0.1:8000/ready
curl.exe -s http://127.0.0.1:8001/ready
```

### 3. Start the Next.js Citizen Portal Frontend

```powershell
npm --prefix apps/citizen-portal/frontend install
npm --prefix apps/citizen-portal/frontend run dev
```

Open **`http://127.0.0.1:3000`** in Chrome *(use `127.0.0.1`, not `localhost`, so browser origin and `SameSite=Lax` cookies match `PORTAL_ALLOWED_ORIGINS` and `SCHOLARSHIPS_ALLOWED_ORIGINS`)*.

### 4. Run Verification Suites

```powershell
# Frontend typecheck, lint, and Vitest (44 tests)
npm --prefix apps/citizen-portal/frontend run typecheck
npm --prefix apps/citizen-portal/frontend run lint
npm --prefix apps/citizen-portal/frontend run test

# Backend pytest suites (isolated Docker test runner)
docker compose -f docker-compose.test.yml run --rm citizen-portal-test
docker compose -f docker-compose.test.yml run --rm scholarship-services-test
```

---

CivicBridge is a scholarship discovery and guidance platform for undergraduate (UG) and postgraduate (PG) students studying in Gujarat, India. It aims to connect students with relevant Gujarat state and selected central government scholarship schemes through independently published, interoperable agent networks.

The project is designed to demonstrate cross-website agent discovery and collaboration—not merely a conventional chatbot or internal API calls between services.

---

## 1. Vision and problem statement

Scholarship information is distributed across government portals and scheme-specific guidelines. Students may find it difficult to identify relevant schemes, understand eligibility rules, gather documents, and locate the correct official application portal.

CivicBridge aims to make this process easier by:

- Discovering scholarships based on a student's education and circumstances.
- Explaining published eligibility criteria in accessible language.
- Identifying missing information needed for an assessment.
- Providing scheme-specific document checklists and official application steps.
- Directing students to official application sources.
- Demonstrating how independently hosted agent networks can collaborate through the Open Agentic Web.

CivicBridge provides guidance, not an official eligibility certificate or scholarship approval.

## 2. MVP audience and coverage

### Target audience

- Undergraduate students studying in Gujarat.
- Postgraduate students studying in Gujarat.

Examples of courses include B.Tech, B.E., B.Com, B.Sc., B.A., BCA, M.Tech, M.Sc., MBA and MCA, subject to each scheme's actual rules.

### Scholarship coverage

The MVP focuses on:

1. Gujarat state government scholarships.
2. Selected central government scholarships available to eligible students in Gujarat.

### Scholarship categories

- Merit-based schemes.
- Means-based / income-based schemes.
- Category-specific schemes, where applicable.
- Special schemes, including disability-related and gender-specific schemes, where applicable.

The supported scheme catalogue must be curated from official sources. Coverage must not be described as exhaustive unless it has been verified to be exhaustive.

## 3. Product experience

### 3.1 Student profile

CivicBridge uses a **progressive profile**. It collects basic information first and asks for additional information only when a relevant scheme requires it.

Potential profile fields include:

- State and place of study.
- Education level and course.
- Institution type.
- Academic performance.
- Exact annual family income **or** a provisional canonical income band (INR/year half-open `[L, U)` intervals, validated against real scheme thresholds during curation).
- Category, only when relevant to a scheme.
- Other scheme-specific information, only when necessary.

The application explains why a sensitive or additional field is requested and avoids collecting unnecessary information (never Aadhaar, PAN, bank details, or ID scans in MVP). Students can remove single fields or clear their entire profile while keeping their account.

### 3.2 Scholarship discovery

Students can ask questions in natural language, for example:

> “I'm pursuing B.Tech in Gujarat. Find scholarships for which I might qualify.”

A scholarship result should show, when known and verified:

- Scholarship name and provider.
- Financial benefits.
- Key eligibility criteria.
- Eligibility assessment status.
- Explanation of satisfied, unmet, and missing conditions.
- Required documents and structured application steps.
- Application deadline or period, if officially published.
- Official scheme and application URLs.
- Source references, verification status, staleness indicator, and last-verified date.

Unknown or unpublished information must be labelled as unknown—not guessed.

### 3.3 Eligibility assessment

Eligibility is evaluated by a **deterministic Python rule engine** using normalized `eligibility_rule_groups` (`all_of` / `any_of`) and `eligibility_rules` enforced by a mandatory composite foreign key in PostgreSQL.

Allowed result statuses:

- **Potentially eligible** — the known profile appears to satisfy the recorded criteria, subject to official verification.
- **Not eligible based on known criteria** — at least one recorded mandatory condition/group is not met.
- **Insufficient information** — required profile information, reliable scheme criteria, or disambiguation for an overlapping income band is missing.

An LLM may explain the result in plain language, but it must not invent criteria or override the deterministic assessment. CivicBridge does not guarantee selection or approval.

### 3.4 Document guidance

Provide a checklist specific to the selected scheme, structured official application steps, the purpose of each listed document when reliable information is available, and links to official instructions.

### 3.5 Application assistance

Guide students to the official application portal and explain published instructions. The MVP does **not** automatically submit applications, upload documents, make payments, or claim to complete an application on the student's behalf.

### 3.6 Languages

Planned student-facing languages:

- English (`en`).
- Gujarati (`gu`).
- Hindi (`hi`).

Search and ingestion apply Unicode NFC normalization; Gujarati and Hindi lexical indexing uses PostgreSQL's `'simple'` dictionary so English stemming does not corrupt Indic tokens. Where a reliable translation is unavailable, show the original official wording alongside a clear notice.

### 3.7 Interface

The planned interface includes:

- AI Scholarship Assistant (guest-first, browser-executed agent network).
- Student dashboard (powered by saved scholarship snapshots).
- Progressive student profile.
- Scholarship results and details.
- Eligibility explanations.
- Saved scholarships (idempotent `201 Created` / `200 OK`).
- Document checklists.
- `AI model settings` (Direct BYOK + optional `publisher_funded` mode).

---

## 4. System architecture

CivicBridge is planned as **two independently deployable websites**, each publishing its own agent-network entry point and network definition in the format required by Open Agentic Web MVP Profile 0.3.

### Network A — CivicBridge Citizen Portal

The primary student-facing website (`civicbridge_citizen_portal`).

| Agent | Responsibility |
|---|---|
| Citizen Assistant (`front_man`) | Understands student requests, enforces `partner_rules` (no partner-supplied forms), manages conversation and presents consolidated guidance. |
| Service Discovery Agent | Selects candidate scholarship services from CivicBridge's reviewed local registry via `website_list_known_services` (no passive external manifest lookup tool). |
| Request Coordinator | Builds compact `requestText` (≤ 140 chars), runs pre-delegation review + `engine.onConsent`, invokes explicit HTTPS peer URL (`https://<origin-b>/civicbridge_scholarship_services`; no `link_slots`), validates results. |

### Network B — CivicBridge Scholarship Services

A separately deployed partner website providing scholarship capabilities (`civicbridge_scholarship_services`).

| Agent | Responsibility |
|---|---|
| Scholarship Discovery Agent (`front_man`) | Finds relevant schemes in the curated scholarship catalogue and retrieves supporting provenance and staleness metadata. |
| Eligibility Assessment Agent | Applies deterministic eligibility rules (`eligibility_rule_groups` / `eligibility_rules`) and returns explainable structured outcomes. |
| Document Guidance Agent | Returns scheme-specific document checklists, structured `application_steps[]`, and official instructions. |

The two networks share one source repository for development convenience, but have separate deployment boundaries, separate Docker networks, separate PostgreSQL databases, and independently accessible public HTTPS origins.

### System architecture diagram

```mermaid
flowchart TB
    STUDENT["Student"]

    subgraph CITIZEN["Website A — CivicBridge Citizen Portal"]
        UI["Next.js Student Interface"]
        RUNTIME["Unmodified Open Agentic Web Browser Runtime"]
        ASSISTANT["Citizen Assistant"]
        DISCOVERY["Service Discovery Agent\n(website_list_known_services)"]
        COORDINATOR["Request Coordinator\n(onConsent + <=140-char requestText)"]
        UI --> RUNTIME
        RUNTIME --> ASSISTANT
        ASSISTANT --> DISCOVERY
        ASSISTANT --> COORDINATOR
    end

    subgraph SCHOLARSHIP["Website B — CivicBridge Scholarship Services"]
        MANIFEST["Public Agent Manifest (CORS *)"]
        NETWORK["Published Scholarship Network Definition"]
        SCHOLARSHIP_AGENT["Scholarship Discovery Agent"]
        ELIGIBILITY_AGENT["Eligibility Assessment Agent"]
        DOCUMENT_AGENT["Document Guidance Agent"]
        MANIFEST --> NETWORK
        NETWORK --> SCHOLARSHIP_AGENT
        NETWORK --> ELIGIBILITY_AGENT
        NETWORK --> DOCUMENT_AGENT
    end

    subgraph KNOWLEDGE["Scholarship Knowledge Infrastructure (Origin B)"]
        SOURCES["Official Government Sources"]
        PIPELINE["Collection, NFC Normalisation & Verification"]
        POSTGRES[("PostgreSQL — Schemes, Rule Groups, Rules, Steps")]
        VECTOR[("pgvector — Embeddings (dim TBD)")]
        RETRIEVAL["Hybrid Retrieval — ts_rank_cd + Vector + RRF"]
        RULE_ENGINE["Deterministic Eligibility Rule Engine"]
        SOURCES --> PIPELINE
        PIPELINE --> POSTGRES
        PIPELINE --> VECTOR
        POSTGRES --> RETRIEVAL
        VECTOR --> RETRIEVAL
        POSTGRES --> RULE_ENGINE
    end

    STUDENT --> UI
    COORDINATOR == "Pre-delegation review + engine.onConsent\nvia explicit HTTPS peer URL" ==> NETWORK
    SCHOLARSHIP_AGENT --> RETRIEVAL
    ELIGIBILITY_AGENT --> RULE_ENGINE
    DOCUMENT_AGENT --> POSTGRES
    NETWORK -. "Structured results (partner forms suppressed)" .-> COORDINATOR
    COORDINATOR --> ASSISTANT
```

**Diagram note:** This is the intended logical architecture—not a claim that the runtime, MCP endpoint, or cross-network integration has been implemented or tested.

### Cross-network request flow

1. A student submits a scholarship request to the Citizen Portal.
2. The Citizen Assistant interprets the request and reads minimal local profile state.
3. The Service Discovery Agent selects the known Scholarship Services entry via local `website_list_known_services`.
4. Before contacting Origin B, CivicBridge displays a pre-delegation field review, keeps `requestText` ≤ 140 characters, logs consent (`POST /api/v1/consent` with server-issued `session_hash`), and triggers the runtime's `engine.onConsent` (`allow` / `always` / `decline`).
5. On approval, the unmodified browser runtime fetches Origin B's `agent-manifest.json` and `.network.json` (CORS, no credentials), validates them, and instantiates Network B locally in the student's browser.
6. Network B calls its planned read-only MCP facade (`https://<origin-b>/mcp`, `Mcp-Session-Id` only — no user creds/keys; `bridge/bridge-actions.js` fallback) to retrieve schemes, evaluate deterministic eligibility rules, and fetch document checklists + structured `application_steps[]`.
7. Results return to Network A, where `partner_rules` and UI-layer guards suppress any partner-supplied forms.
8. The Citizen Assistant explains the results with official source links, `verification_status`, `is_stale`, and non-approval disclaimer.

A normal backend-to-backend REST call alone does not demonstrate Open Agentic Web interoperability.

---

## 5. AI, retrieval and decision architecture

CivicBridge uses **AI/RAG for scholarship discovery and explanations**, and **deterministic Python logic for eligibility decisions**.

### Planned AI components

- **Browser LLM routing:** Direct BYOK via verified OpenAI-compatible routers (Option A strict `connect-src` allowlist) or optional Origin A `publisher_funded` proxy (`base_url != byok_router`). **Gemini direct browser execution is `UNVERIFIED` pending a separate protocol experiment**—do not lock a final browser provider before testing.
- **Backend embeddings:** Server-side `pgvector` embeddings (exact model ID and vector dimension **undecided**; standard `vector` HNSW caps at 2,000 dims, `halfvec` at 4,000 dims).
- **LangChain:** Used only in backend ingestion/retrieval helpers where useful—never inside the browser runtime or deterministic rule engine.

### Hybrid retrieval

The planned retrieval pipeline is:

1. Collect and verify official scheme information with source provenance.
2. Convert scheme information into structured records, `application_steps[]`, and NFC-normalized chunks (`scholarship_chunks`).
3. Populate PostgreSQL `search_vector` (`'english'` dictionary for `en`; `'simple'` dictionary + optional `pg_trgm` for `gu`/`hi`).
4. Generate embeddings for suitable text passages and store them in `pgvector` (`scholarship_embeddings`).
5. Retrieve candidates using **PostgreSQL `ts_rank_cd` (a BM25-like lexical ranking approximation, NOT true Okapi BM25)** and vector similarity. *(True Okapi BM25 remains a possible future retrieval upgrade after benchmarking.)*
6. Combine rankings using Reciprocal Rank Fusion (RRF).
7. Pass retrieved evidence to the language model for a grounded explanation.

### Deterministic eligibility engine

Eligibility rules live in normalized `eligibility_rule_groups` (`all_of` / `any_of`) and `eligibility_rules` (mandatory composite FK guaranteeing same-scheme integrity). Every rule retains official source provenance, `rule_version`, `exception_notes`, and `last_verified_at`. Overlapping provisional `income_band` intervals produce `insufficient_information`.

---

## 6. Scholarship data and official sources

Initial source locations to investigate and verify:

- [National Scholarship Portal](https://scholarships.gov.in/)
- [Digital Gujarat](https://www.digitalgujarat.gov.in/)
- Relevant official Gujarat government department websites.
- Official central government ministry and scheme guideline pages.
- Official notifications and updates.

A portal homepage is not sufficient evidence for every scheme. Each scheme record must link to the specific official page, guideline or notification that supports its details whenever available.

Do not infer a deadline from an earlier application cycle. Expired, unverified, stale, or conflicting information must be clearly flagged.

---

## 7. Technology stack

The following reflects the implemented MVP stack alongside deferred Open Agentic Web target components:

| Layer | Technology | Purpose & Current State |
|---|---|---|
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS | Citizen Portal UI + same-origin API proxies (`/api/assistant/*`, `/api/scholarships/*`) |
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic | Dual independent services (`citizen-portal-backend`, `scholarship-services-backend`), auth/sessions, deterministic C1 engine, discovery, documents, assistant |
| Relational database | PostgreSQL 16 (two isolated DBs) | `civicbridge_portal_db` (users, `user_sessions`, `consent_records`) & `civicbridge_scholarships_db` (schemes, rule groups/rules, documents, chunks, assistant conversations) |
| Vector search | `pgvector` (`vector(768)`) | Schema & ingestion pipeline implemented; embedding provider defaults to `none` |
| Retrieval | PostgreSQL `ts_rank_cd` (BM25-like lexical ranking) + `pgvector` + RRF | Hybrid multilingual retrieval (NFC normalized); BM25 lexical path active when embeddings are `none` |
| LLM / Assistant | Deterministic grounded fallback (`SCHOLARSHIPS_LLM_PROVIDER=none`) | LangChain Gemini adapter implemented but disabled by default; **Gemini browser execution: `UNVERIFIED`** |
| Testing | Vitest, Pytest, Playwright (real Chrome) | Automated unit/API/proxy suites + 3-viewport browser E2E validation |
| Containers | Docker, Docker Compose (`127.0.0.1:` dev ports) | Isolated local services, health checks, non-root runtime images |
| Source control | Git and GitHub | Version control and collaboration |
| Agent interoperability | Official Open Agentic Web MVP Profile 0.3 | Target architecture documented; live runtime, `/mcp`, and `check_site.mjs` remain **`NOT TESTED`** / deferred |

---

## 8. Privacy, security and trust

CivicBridge follows privacy-by-design and defense-in-depth principles:

1. **Explicit consent & append-only revocation:** Pre-delegation field review + `engine.onConsent` before external contact; append-only `consent_records` with server-issued `session_hash` and `ON DELETE RESTRICT`.
2. **Data minimisation:** Collect only needed fields progressively; no Aadhaar, PAN, bank details, or ID scans in MVP.
3. **Credential & session protection:** DB-backed opaque `user_sessions` (SHA-256 `token_hash` & `csrf_token_hash` only); CSRF synchronizer token + `Origin`/`Sec-Fetch-Site`; BYOK keys stay in browser (note: **180-day loopback cookie** on `localhost`/`127.0.0.1`—use distinct hostnames and low-limit test keys!).
4. **No partner access to caller secrets:** Protocol-level `Mcp-Session-Id` is distinct from user credentials; app cookies, user session tokens, and caller LLM keys are never sent to Origin B or `/mcp`.
5. **External response validation:** Treat partner outputs as untrusted; enforce `partner_rules`, suppress partner-supplied CRUSE forms, Option A strict `connect-src`, Trusted Types `agentify-website`, and `sandbox-worker.js` CSP.
6. **Transport & local dev security:** HTTPS in production, strict metadata CORS vs. `bridge/` framing, zero redirects on `/mcp`, `X-Accel-Buffering: no`, and `127.0.0.1:`-bound local Docker ports.
7. **Access control & rate limiting:** RBAC admin curation, soft-archive, rate limits on auth/consent/search/admin/optional proxy, redacted JSON logs.
8. **No automated submissions or payments:** Out of MVP scope.

---

## 9. Functional requirements

| ID | Requirement |
|---|---|
| FR-01 | Students can create, update, and clear a progressive profile. |
| FR-02 | Students can search for scholarships using natural language and profile information. |
| FR-03 | The system returns scholarship details with official source references and staleness status. |
| FR-04 | The system assesses eligibility using deterministic rules. |
| FR-05 | The system explains satisfied, failed, and unevaluated conditions. |
| FR-06 | The system provides scheme-specific document checklists. |
| FR-07 | The system guides students to official application portals with structured steps. |
| FR-08 | The interface supports English, Gujarati, and Hindi. |
| FR-09 | The Citizen Portal resolves known external scholarship networks via `website_list_known_services` and explicit HTTPS peer URLs. |
| FR-10 | External information sharing requires informed consent and supports append-only revocation. |
| FR-11 | The system validates and handles external network responses, partner-form suppression, and failures. |
| FR-12 | Each website publishes the network artefacts required by MVP Profile 0.3. |

Extended requirements (`FR-13`–`FR-18`, covering browser-executed chat, dashboard snapshots, idempotent saved scholarships, DB-backed sessions & guest migration, BYOK / optional `publisher_funded` proxy, and RBAC curation) plus full workflows and acceptance criteria are documented in [docs/requirements/functional-requirements.md](docs/requirements/functional-requirements.md).

## 10. Non-functional requirements

Summarized in [docs/requirements/non-functional-requirements.md](docs/requirements/non-functional-requirements.md) (`NFR-01`–`NFR-13`): performance, availability, reliability, security (CSRF, opaque sessions, worker CSP, Trusted Types, Option A `connect-src`, loopback Docker ports), privacy, scalability, maintainability, interoperability, accessibility, i18n (Indic NFC normalization), explainability, and redacted observability.

---

## 11. MVP scope

### Included

- UG and PG student audience in Gujarat.
- Gujarat and selected central scholarship catalogue.
- Merit, means, category-specific, and special scholarship categories.
- Progressive student profile (with clear-profile & guest migration).
- Hybrid scholarship discovery (`ts_rank_cd` BM25-like + `pgvector` + RRF).
- Deterministic eligibility assessment (`eligibility_rule_groups`, provisional `income_band`).
- Document guidance & structured `application_steps[]`.
- Official source links, `verification_status`, `is_stale`, and verification dates.
- English, Gujarati, and Hindi support (NFC normalized).
- Guest-first AI chat and snapshot-backed dashboard.
- Two independently deployable agentic websites with consent-controlled cross-network interaction (`NOT TESTED` yet).

### Excluded

- Automatic application submission.
- Document upload to government portals.
- Payment processing.
- Guaranteed eligibility or scholarship approval.
- Nationwide coverage of every state scheme.
- Full application status tracking.
- Unattended background execution after the browser session ends.
- Transparent BYOK forwarding proxy (deferred).

---

## 12. Acceptance criteria

| ID | Acceptance criterion |
|---|---|
| AC-01 | A student can submit a scholarship query through the Citizen Portal. |
| AC-02 | Scholarship results include traceable official sources, `verification_status`, and `is_stale`. |
| AC-03 | Eligibility results explain satisfied, failed, and missing conditions deterministically. |
| AC-04 | Document checklists and `application_steps[]` are scheme-specific and source-backed. |
| AC-05 | The Citizen Portal discovers and invokes the independently deployed Scholarship Services network via explicit HTTPS peer URL. |
| AC-06 | The user can review fields, approve/decline via `engine.onConsent`, and revoke prior consent. |
| AC-07 | An unavailable, redirecting, or invalid partner network produces a recoverable error. |
| AC-08 | Both websites can be accessed and tested independently. |
| AC-09 | Published network artefacts pass the official validators (`check_site.mjs` — currently `NOT TESTED`). |
| AC-10 | The visitor's private model-provider credential is never disclosed to Origin B, `/mcp`, or any `publisher_funded` proxy. |
| AC-11 | No unsupported deadline, benefit, or eligibility claim is presented as verified fact. |

---

## 13. Repository structure

```text
CivicBridge/
├── apps/
│   ├── citizen-portal/
│   │   ├── frontend/
│   │   ├── backend/
│   │   │   ├── app/
│   │   │   │   ├── api/
│   │   │   │   ├── agents/
│   │   │   │   ├── services/
│   │   │   │   ├── models/
│   │   │   │   ├── schemas/
│   │   │   │   ├── core/
│   │   │   │   └── db/
│   │   │   └── tests/
│   │   └── agent-network/
│   │
│   └── scholarship-services/
│       ├── frontend/
│       ├── backend/
│       │   ├── app/
│       │   │   ├── api/
│       │   │   ├── agents/
│       │   │   ├── services/
│       │   │   ├── models/
│       │   │   ├── schemas/
│       │   │   ├── core/
│       │   │   └── db/
│       │   └── tests/
│       └── agent-network/
│
├── shared/
│   ├── schemas/
│   └── common/
├── docs/
│   ├── architecture/
│   ├── planning/
│   ├── requirements/
│   ├── api/
│   ├── security/
│   └── research/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

The source repository is a monorepo for development convenience. The Citizen Portal and Scholarship Services remain independently deployable with isolated runtimes and PostgreSQL databases.

---

## 14. Development roadmap

| Phase | Deliverable | Status |
|---|---|---|
| 1–4 | Architecture documentation, HLD/LLD, MVP Profile 0.3 verification (`b33d11b22326668f030ab7496083980b0b6fc5db`), ACP v1.0 sync | **Complete** |
| Phase A | Dual-backend FastAPI foundation, shared schemas, Docker Compose, DB migrations, health & security hardening | **Complete** |
| Phase B / B.1 | Auth, `HttpOnly` opaque sessions, CSRF, Citizen Portal frontend, responsive UI & accessibility polish | **Complete** |
| Phase C1–C5.1 | Deterministic C1 eligibility engine, `5` verified scholarship schemes, Discovery API, Document Guidance API, Hybrid RAG (`ts_rank_cd` + `vector(768)` + RRF) | **Complete** |
| Phase C6 (C6-01–C6-15) | Grounded Conversational Assistant, PII/UPI redaction, slot-extraction & prompt-injection hardening, PostgreSQL concurrency | **Complete** |
| Phase D.1–D.3 | Local Docker MVP startup, full-stack live integration, automated test suites & real Chrome Playwright E2E validation | **Complete** |
| Future (Deferred) | Portal `/profile`, `/saved`, `/settings` backend persistence, optional live LLM/embedding providers, Open Agentic Web runtime / `/mcp` / `check_site.mjs` live conformance, public HTTPS deployment | **Planned / Deferred** |

---

## 15. Development principles

- Official-source-first scholarship information.
- Explainable, deterministic eligibility decisions.
- Progressive collection of student information.
- Explicit consent and append-only revocation for external sharing.
- Independent agent-network deployments and isolated databases.
- Standards-based interoperability (never fake or unverified claims).
- No fabricated scholarship details.
- Clear separation between LLM explanations and rule-engine decisions.
- Testable, documented, and maintainable components.

---

## 16. Official references

- [Cognizant AI Labs — Agentic Web repository](https://github.com/cognizant-ai-labs/agentic-web)
- [National Scholarship Portal](https://scholarships.gov.in/)
- [Digital Gujarat](https://www.digitalgujarat.gov.in/)

The verified challenge profile (`MVP Profile 0.3`), pinned specification commit (`b33d11b22326668f030ab7496083980b0b6fc5db`), reference runtime details, and validator commands are recorded in [docs/architecture/agentic-web-conformance.md](docs/architecture/agentic-web-conformance.md). Re-verify against upstream before final submission.

---

## CivicBridge

**Connecting Students with Scholarships Through an Open Network of Intelligent AI Agents.**

Built to make educational opportunities easier to discover, understand and access.
