# CivicBridge — High-Level Design (HLD)

> **Status:** Planned architecture synchronized with ACP v1.0 (documentation phase — no application code implemented; live conformance testing NOT TESTED)
>
> **Repository:** `JAYTHAKAR2004/CivicBridge` (branch `docs/acp-v1-phase2-sync`)
>
> **Conformance baseline:** [Worldwide Agentic Web MVP Specification — MVP Profile 0.3](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/docs/worldwide_agentic_web_mvp_spec.md) (see [agentic-web-conformance.md](agentic-web-conformance.md) and [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md))

---

## 1. Executive Summary

**CivicBridge** is an AI-powered scholarship discovery and guidance platform for undergraduate (UG) and postgraduate (PG) students studying in Gujarat, India. It curates Gujarat state government scholarships and selected central government scholarships accessible to eligible students in Gujarat across merit-based, means-based, category-specific, and special (including disability-related and gender-specific) schemes.

Architecturally, CivicBridge is structured as **two independently deployable Open Agentic Web websites**:

1. **CivicBridge Citizen Portal** (`apps/citizen-portal/`) — the student-facing website hosting Network A (`civicbridge_citizen_portal`), progressive student profiles, DB-backed revocable opaque sessions, dashboard with saved scholarship snapshots, multilingual AI chat, and consent controls.
2. **CivicBridge Scholarship Services** (`apps/scholarship-services/`) — a separately deployed partner website hosting Network B (`civicbridge_scholarship_services`), curated scholarship knowledge, hybrid retrieval (lexical `ts_rank_cd` BM25-like approximation + `pgvector` + RRF), a deterministic eligibility rule engine, and scheme-specific document guidance.

Cross-website interoperability executes **inside the student's web browser** via an unmodified Open Agentic Web reference runtime—never solely through server-to-server REST calls between FastAPI backends. Private LLM credentials (in Direct BYOK mode) stay strictly inside the caller's browser and are never transmitted to the partner network or CivicBridge backends.

---

## 2. Problem Statement

Scholarship information for students in Gujarat is fragmented across portals such as [National Scholarship Portal (NSP)](https://scholarships.gov.in/), [Digital Gujarat](https://www.digitalgujarat.gov.in/), and individual department notifications. Students frequently face:

- Difficulty discovering schemes matching their course, institution, income, and circumstances.
- Complex, inconsistently written eligibility criteria that are easy to misinterpret.
- Missing or outdated document checklists leading to rejected or delayed applications.
- Language barriers across English, Gujarati, and Hindi.
- Lack of verifiable provenance (no source links or last-verified dates).

Traditional monolithic chatbots centralize data, hide reasoning behind opaque prompts, and fail to demonstrate open, cross-site agent interoperability. CivicBridge solves both the student problem and the interoperability problem by separating student experience from authoritative scholarship services behind declarative, browser-executable agent networks.

---

## 3. Architectural Goals

| Goal | Description | Primary Mechanism |
|---|---|---|
| **G1 — True Open Agentic Web Interoperability** | Two independently hosted websites discover and execute each other's published agent networks without backend coupling. | Declarative `.network.json`, `agent-manifest.json`, explicit HTTPS peer URLs, CORS, and unmodified browser runtime per MVP Profile 0.3 (not yet tested live). |
| **G2 — Deterministic Eligibility Integrity** | Eligibility outcomes are reproducible, auditable, and never hallucinated or presented as official approval. | Structured PostgreSQL `eligibility_rule_groups` and `eligibility_rules` evaluated by a deterministic Python rule engine returning `potentially_eligible`, `not_eligible`, or `insufficient_information`. |
| **G3 — Grounded & Traceable Guidance** | Every scheme detail, benefit, deadline, application step, and document links to an official source and verification timestamp. | Hybrid retrieval (`ts_rank_cd` BM25-like lexical approximation + `pgvector` + RRF) over curated source-linked records. |
| **G4 — Privacy by Design & Minimal Data** | Collect only needed profile fields progressively; require informed consent before external sharing. | Progressive profiling, `sly_data` deny-by-default (`false`), pre-delegation review UI, `engine.onConsent`, append-only `consent_records` with `ON DELETE RESTRICT`. |
| **G5 — Credential Isolation** | Visitor LLM keys (BYOK) are sent only to the selected LLM router, never to partner sites, CivicBridge backends, or logs. | Browser-local credential storage, Option A strict `connect-src` allowlist, router-only disclosure, and separation from optional `publisher_funded` proxy. |
| **G6 — Independent Deployability** | Monorepo organization does not imply shared runtime, shared database, or tight deployment coupling. | Separate containers, separate Docker networks, separate PostgreSQL instances, separate HTTPS origins. |
| **G7 — Multilingual Accessibility** | Support English (`en`), Gujarati (`gu`), and Hindi (`hi`) without distorting official criteria. | i18n UI layer, Unicode NFC normalization, source-anchored translations with official-wording fallback notices. |

---

## 4. System Context Diagram

```mermaid
flowchart TB
    STUDENT["Student (UG / PG in Gujarat)"]
    CURATOR["Scholarship Data Curator"]
    GOV["Official Government Portals\n(Digital Gujarat, NSP, Ministries)"]
    LLM["LLM Router / Provider\n(Direct BYOK OpenAI-Compatible;\nGemini Browser Status: UNVERIFIED)"]

    subgraph CB["CivicBridge Platform (Two Independent Origins)"]
        PORTAL["Website A: CivicBridge Citizen Portal\n(Student UI, Browser Runtime, Portal DB)"]
        SERVICES["Website B: CivicBridge Scholarship Services\n(Partner UI, Public Manifest, Knowledge DB)"]
    end

    STUDENT -->|"Interacts (EN / GU / HI),\nsets consent & optional BYOK"| PORTAL
    STUDENT -.->|"Opens official portal\nto apply directly"| GOV
    CURATOR -->|"Verifies & curates official\nguidelines and rules"| SERVICES
    GOV -->|"Official notifications &\nguideline documents"| CURATOR
    PORTAL -->|"Discovers & executes Network B\nin visitor's browser (consent-gated)"| SERVICES
    PORTAL -->|"Direct BYOK inference\n(or optional publisher_funded proxy)"| LLM
    SERVICES -.->|"Independent standalone testing\n(own UI & browser runtime)"| LLM
```

> **Boundary note:** CivicBridge never submits scholarship applications, uploads documents to government portals, processes payments, or claims official approval.

---

## 5. Logical Architecture Diagram

```mermaid
flowchart TB
    subgraph BROWSER["Student's Web Browser (Execution Boundary)"]
        UI_A["Next.js Citizen Portal UI\n(Chat, Dashboard, Profile, Saved, Checklists)"]
        CONSENT["Pre-Delegation Review + engine.onConsent\n(allow / always / decline; <=140-char requestText)"]
        RUNTIME["Unmodified Open Agentic Web Browser Runtime\n(JS Orchestration, Validation, Execution Limits)"]
        LLM_CLIENT["Pluggable Inference Client\n(Direct BYOK or Optional publisher_funded)"]

        subgraph NET_A["Network A: civicbridge_citizen_portal"]
            A1["citizen_assistant\n(front_man; partner_rules)"]
            A2["service_discovery_agent\n(local registry planning)"]
            A3["request_coordinator\n(explicit HTTPS peer URL)"]
            A1 --> A2
            A1 --> A3
        end

        subgraph NET_B_LOCAL["Network B Instantiated Locally (after consent)"]
            B1["scholarship_discovery_agent\n(front_man)"]
            B2["eligibility_assessment_agent"]
            B3["document_guidance_agent"]
            B1 --> B2
            B1 --> B3
        end

        UI_A --> RUNTIME
        RUNTIME --> LLM_CLIENT
        RUNTIME --> NET_A
        A2 -->|"website_list_known_services\n(local read-only)"| UI_A
        A3 -.->|"1. Pre-delegation review +\nengine.onConsent"| CONSENT
        CONSENT -.->|"2. Approved cross-origin fetch\n(by runtime)"| NET_B_LOCAL
        A3 ==>|"3. Minimized requestText (<=140 chars)\n(no sly_data, no API key)"| B1
    end

    subgraph HOST_A["Origin A — Citizen Portal Backend (FastAPI)"]
        API_A["Citizen Portal REST API\n(Auth/Sessions, CSRF, Profiles,\nSaved Snapshots, Consent Audit)"]
        DB_A[("PostgreSQL 16\ncivicbridge_portal_db\n(users, user_sessions, profiles,\nsaved, consent_records, audit)")]
        LLM_PROXY_A["Optional publisher_funded Proxy\nPOST /api/v1/llm/chat/completions\n(no browser Auth forwarding)"]
        API_A --> DB_A
    end

    subgraph HOST_B["Origin B — Scholarship Services Host"]
        STATIC_B["Public Static Agent Artefacts\n(CORS * on metadata; framing allowed on bridge/)"]
        UI_B["Next.js Scholarship Services UI\n(Standalone Explorer & Test Chat)"]
        MCP_B["Planned Read-Only MCP Facade\nhttps://<origin-b>/mcp (POST/OPTIONS, no redirects)"]
        API_B["Scholarship Services FastAPI Backend\n(Search, Eligibility, Documents, Curation)"]
        RULE["Deterministic Eligibility\nRule Engine"]
        RET["Hybrid Retrieval Service\n(ts_rank_cd + pgvector + RRF)"]
        DB_B[("PostgreSQL 16 + pgvector\ncivicbridge_scholarships_db\n(sources, schemes, rule_groups, rules,\ndocs, chunks, embeddings TBD, audit)")]

        MCP_B --> API_B
        API_B --> RET
        API_B --> RULE
        RET --> DB_B
        RULE --> DB_B
    end

    LLM_EXT["External LLM Provider\n(Verified OpenAI-Compatible Router;\nGemini Browser Execution: UNVERIFIED)"]

    UI_A <-->|"Same-origin HTTPS JSON API\n(opaque session cookie + CSRF)"| API_A
    LLM_CLIENT -->|"Mode A: Direct BYOK HTTPS\n(Authorization header)"| LLM_EXT
    LLM_CLIENT -.->|"Mode B: Optional publisher_funded\n(NO Authorization header)"| LLM_PROXY_A
    LLM_PROXY_A -.->|"Server-side secret key only"| LLM_EXT
    RUNTIME -.->|"GET with CORS (no credentials)"| STATIC_B
    B1 -->|"MCP / bridge read call\n(Mcp-Session-Id only; no user creds/keys)"| MCP_B
    B2 -->|"MCP / bridge read call\n(Mcp-Session-Id only; no user creds/keys)"| MCP_B
    B3 -->|"MCP / bridge read call\n(Mcp-Session-Id only; no user creds/keys)"| MCP_B
    UI_B --> STATIC_B
```

---

## 6. Two-Network Architecture & Deployment Independence

Although both applications reside in one monorepo (`JAYTHAKAR2004/CivicBridge`) for development convenience, they operate as **two autonomous web origins**:

| Aspect | Network A — Citizen Portal | Network B — Scholarship Services |
|---|---|---|
| **Repository directory** | `apps/citizen-portal/` | `apps/scholarship-services/` |
| **Network identifier** | `civicbridge_citizen_portal` | `civicbridge_scholarship_services` |
| **Front agent (`front_man`)** | `citizen_assistant` | `scholarship_discovery_agent` |
| **Primary role** | Student-facing discovery, profiling, consent, dashboard, saved snapshots & checklists | Authoritative scholarship catalogue, hybrid retrieval, deterministic eligibility, documents |
| **Frontend stack** | Next.js + React + TypeScript | Next.js + React + TypeScript (standalone explorer/chat for independent conformance testing) |
| **Backend stack** | Python + FastAPI | Python + FastAPI (+ planned read-only MCP facade at `https://<origin-b>/mcp`) |
| **Database** | `civicbridge_portal_db` (PostgreSQL 16) | `civicbridge_scholarships_db` (PostgreSQL 16 + `pgvector`) |
| **Public agent artefacts** | `agent-manifest.json`, `civicbridge_citizen_portal.network.json`, `agent-mcp.json`, optional `links.json` (no undeclared symbolic bindings), `bridge/` | `agent-manifest.json`, `civicbridge_scholarship_services.network.json`, `agent-mcp.json` (`available: false` until `/mcp` is live), optional `links.json`, `bridge/` |
| **Peer policy & linking** | `peer_policy.mode: "closed"`; `allowed_peers`: `["https://<origin-b>"]`; explicit HTTPS peer URL in `request_coordinator.tools` (**no `link_slots`**) | `peer_policy.mode: "closed"`; `allowed_peers`: `["https://<origin-b>"]` (self-origin required for `/mcp` per `R1`) |
| **Production origin** | Dedicated HTTPS origin (Origin A) | Dedicated HTTPS origin (Origin B) |
| **Local dev hostnames** | `http://127.0.0.1:<portA>` | `http://localhost:<portB>` (distinct hostname prevents 180-day loopback key-cookie leakage) |

**Non-coupling rule:** Origin A's FastAPI backend MUST NOT directly query Origin B's PostgreSQL database, import Origin B's Python modules at runtime, or replace browser-mediated agent-network execution with a hidden backend-to-backend REST call.

---

## 7. Major System Components

### 7.1 Citizen Portal (`apps/citizen-portal/`)
- **Student Web Interface (Next.js / React / TypeScript):** Responsive UI supporting English, Gujarati, and Hindi; hosts AI Chat, Progressive Profile editor, Dashboard (reading saved scholarship snapshots), Scholarship Results & Details, Eligibility Breakdown, Saved Scholarships, Document Checklists, and `AI model settings`.
- **Browser Runtime Integration Layer:** Embeds the **unmodified** Open Agentic Web browser runtime, loads `civicbridge_citizen_portal.network.json`, enforces execution budgets, registers local `website_*` actions (including `website_list_known_services`), handles `engine.onConsent`, enforces `partner_rules` and UI-layer partner-form suppression, and uses `trustedHtml` (`agentify-website` Trusted Types policy).
- **Citizen Portal Backend (FastAPI):** Manages optional user accounts, DB-backed revocable opaque sessions (`user_sessions`, hashed tokens only), CSRF synchronizer tokens, progressive student profiles, saved scholarship snapshots, checklist progress, append-only consent audit records (`consent_records`), and (optionally) a strictly isolated `publisher_funded` proxy (`POST /api/v1/llm/chat/completions`).
- **Portal Database (`civicbridge_portal_db`):** Stores student-owned state and saved snapshots only; never directly queries the authoritative scholarship catalogue or stores sensitive IDs (Aadhaar, PAN, bank details).

### 7.2 Scholarship Services (`apps/scholarship-services/`)
- **Standalone Web Interface (Next.js / React / TypeScript):** Allows independent browsing, testing, and automated Open Agentic Web conformance checks (`check_site.mjs`) without relying on the Citizen Portal.
- **Public Agent Network Bundle:** Serves discovery/network metadata (`agent-manifest.json`, `civicbridge_scholarship_services.network.json`, `agent-mcp.json`, optional `.well-known/*`) with `Access-Control-Allow-Origin: *`, and `bridge/action-bridge.html` with framing allowed (no CORS header required).
- **Planned Read-Only MCP Facade (`https://<origin-b>/mcp`):** Exposes typed, schema-validated read capabilities (`search_scholarships`, `get_scheme_details`, `evaluate_eligibility`, `get_document_checklist`) via MCP `2025-06-18` (`POST`/`OPTIONS`, zero redirects, SSE buffering disabled, protocol-level `Mcp-Session-Id` distinct from user auth credentials). *(Fallback option: `bridge/bridge-actions.js` documented in [agentic-web-conformance.md](agentic-web-conformance.md); live interoperability testing deferred.)*
- **Hybrid Retrieval Service:** Combines PostgreSQL lexical search (`ts_rank_cd` BM25-like approximation with `'english'` for `en`, `'simple'` + Unicode NFC normalization + optional `pg_trgm` for `gu`/`hi`), `pgvector` cosine similarity search, and Reciprocal Rank Fusion (RRF).
- **Deterministic Eligibility Rule Engine:** Pure Python rule evaluator operating strictly on normalized `eligibility_rule_groups` (`all_of`/`any_of`) + `eligibility_rules` and sanitized student criteria (including provisional canonical `income_band` interval comparisons).
- **Scholarship Services Backend (FastAPI):** Serves internal explorer APIs, planned MCP backend calls, and RBAC-protected curator ingestion endpoints.
- **Knowledge Database (`civicbridge_scholarships_db`):** Stores authoritative sources, schemes (including structured `application_steps`), rule groups and rules (composite FK enforced), document checklists, normalized chunks, and `pgvector` embeddings (exact model and dimension undecided).

---

## 8. Agent Responsibilities

| Network | Agent Name (Display) | Network Identifier | Role | External Calls / Tools |
|---|---|---|---|---|
| **A** | Citizen Assistant | `citizen_assistant` | **Front agent (`front_man`).** Interprets multilingual queries, guides progressive profiling, applies `partner_rules` (never renders partner-supplied forms), delegates discovery/coordination, formats final cited explanations. | `service_discovery_agent`, `request_coordinator`, local portal site actions |
| **A** | Service Discovery Agent | `service_discovery_agent` | **Internal planning & local-registry selection agent.** Selects candidate scholarship networks from CivicBridge's reviewed local registry. Does **not** passively fetch external manifests before invocation. | `website_list_known_services` (local same-origin read-only action) |
| **A** | Request Coordinator | `request_coordinator` | Enforces minimal payload construction (compact `requestText` ≤ 140 chars, strips sensitive IDs & `sly_data`), invokes the explicit HTTPS peer URL through the browser runtime after pre-delegation review and `engine.onConsent`, validates & consolidates structured results and errors. | Explicit peer URL `https://<origin-b>/civicbridge_scholarship_services` (no `link_slots`) |
| **B** | Scholarship Discovery Agent | `scholarship_discovery_agent` | **Front agent (`front_man`).** Searches curated Gujarat/central schemes via hybrid retrieval, gathers official provenance and staleness metadata, delegates eligibility & document sub-tasks. | `eligibility_assessment_agent`, `document_guidance_agent`, MCP `search_scholarships`, MCP `get_scheme_details` |
| **B** | Eligibility Assessment Agent | `eligibility_assessment_agent` | Invokes deterministic eligibility rule engine; translates satisfied, unmet, and missing conditions (including overlapping `income_band` explanations) into clear grounded language without overriding statuses. | MCP `evaluate_eligibility` |
| **B** | Document Guidance Agent | `document_guidance_agent` | Retrieves scheme-specific required/conditional document checklists, structured `application_steps`, and official portal application instructions. | MCP `get_document_checklist` |

Detailed contracts, step limits, and sequences are specified in [agent-architecture.md](agent-architecture.md).

---

## 9. Cross-Network Communication & End-to-End Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant UI as Portal UI + Unmodified Runtime
    participant NetA as Network A (Browser)
    participant Consent as Pre-Delegation Review + engine.onConsent
    participant HostB as Origin B Static Files
    participant NetB as Network B (In Caller Browser)
    participant MCP as Origin B Read-Only MCP / FastAPI

    Student->>UI: "I'm doing B.Tech in Gujarat. Find scholarships."
    UI->>NetA: Invoke citizen_assistant
    NetA->>NetA: Interpret intent; read minimal local profile
    NetA->>UI: service_discovery_agent calls website_list_known_services
    UI-->>NetA: Known service entry (https://<origin-b>/civicbridge_scholarship_services)
    NetA->>Consent: Pre-delegation field review + compact requestText (<=140 chars)
    Consent-->>Student: Show field review + runtime consent card (allow / always / decline)
    Student-->>Consent: Approve scoped request
    Consent->>UI: Log decision metadata (POST /api/v1/consent; server-issued session_hash)
    UI->>HostB: GET agent-manifest.json & network definition (CORS, no credentials)
    HostB-->>UI: Public declarative JSON artefacts
    UI->>NetB: Validate & instantiate Network B locally (caller's LLM router)
    NetA->>NetB: Delegate compact requestText via request_coordinator (no sly_data, no API key)
    NetB->>MCP: search_scholarships(filters, query) [Mcp-Session-Id only]
    MCP-->>NetB: Verified scheme summaries + source URLs + verification_status + is_stale
    NetB->>MCP: evaluate_eligibility(scheme_codes, approved_attributes)
    MCP-->>NetB: Deterministic statuses + rule-group breakdown
    NetB->>MCP: get_document_checklist(scheme_codes)
    MCP-->>NetB: Scheme-specific checklists + structured application_steps + official links
    NetB-->>NetA: Structured grounded results (validated; partner forms suppressed)
    NetA-->>UI: Plain-language multilingual guidance + citations + disclaimer
    UI-->>Student: Render results, eligibility badges, save snapshot/checklist actions
```

### End-to-End Scholarship Data Flow (Curation → Query)

1. **Official Ingestion (Offline/Curated):** Curator reviews official portals (Digital Gujarat, NSP, ministry circulars) and registers source provenance in `scholarship_sources`.
2. **Normalisation & Structuring:** Scheme fields, deadlines (left `NULL` when unpublished), structured `application_steps`, document checklists, `eligibility_rule_groups`, and machine-evaluable `eligibility_rules` (enforced by composite FK) are validated and persisted in `civicbridge_scholarships_db`.
3. **Chunking & Indexing:** Verified scheme text is Unicode NFC-normalized, split into provenance-linked `scholarship_chunks` (`'english'` dictionary for `en`, `'simple'` dictionary for `gu`/`hi`, optional `pg_trgm`), and embedded into `scholarship_embeddings` (`pgvector`, exact model/dimension undecided).
4. **Hybrid Query Execution:** When `search_scholarships` runs, lexical ranking (`ts_rank_cd`, a BM25-like approximation) and vector similarity run independently, then merge through Reciprocal Rank Fusion (RRF).
5. **Deterministic Evaluation:** For candidate schemes, `evaluate_eligibility` executes the rule engine against the student's approved, minimized attributes (`annual_family_income` or provisional `income_band` interval)—strictly separating evaluation logic from LLM explanation.
6. **Student Persistence (Origin A only):** Only if the student saves a scheme (with confirmation) or updates a checklist item does Origin A persist an independent snapshot in `saved_scholarships` / `saved_scholarship_checklist_items` (`201 Created` on insert, `200 OK` on existing record).

---

## 10. AI and Retrieval Architecture

| Layer | Technology | Role | Guardrail |
|---|---|---|---|
| **LLM Inference (Browser)** | Verified OpenAI-compatible routers (BYOK); **Gemini direct browser execution is `UNVERIFIED` pending separate experiment** | Intent parsing, progressive follow-up phrasing, plain-language explanation, EN/GU/HI translation | Never computes eligibility status, invents deadlines, or overrides rule outputs; network graphs remain provider-agnostic |
| **Orchestration** | Unmodified Open Agentic Web browser runtime (client-side); LangChain in backend only where helpful for retrieval/embedding pipelines | Runtime orchestrates cross-network agent graph; backend uses minimal abstractions for chunking/embeddings/RAG prep | Keep LangChain out of the browser runtime and deterministic rule engine |
| **Lexical Retrieval** | PostgreSQL full-text ranking (`ts_rank_cd`) — **BM25-like approximation, NOT true Okapi BM25** | Exact scheme names, acronyms (e.g., MYSY, NSP, PM-YASASVI), category codes, Gujarat district terms | `'english'` dict for `en`; `'simple'` dict + NFC normalization + optional `pg_trgm` for `gu`/`hi`. True Okapi BM25 (e.g., `rank-bm25` or `pg_search`) remains a future benchmarking decision. |
| **Semantic Retrieval** | `pgvector` cosine similarity (exact embedding model & dimension undecided; standard `vector` HNSW caps at 2,000 dims, `halfvec` at 4,000 dims) | Natural-language queries in English, Gujarati, and Hindi | Only searches active, verified chunks; server-side embeddings do not depend on browser CORS |
| **Rank Fusion** | Reciprocal Rank Fusion (RRF, e.g., constant `k = 60` — tunable) | Merges lexical and vector top-K candidate lists without score calibration fragility | Preserves source provenance, `verification_status`, and `is_stale` |
| **Eligibility Engine** | Pure deterministic Python rule evaluator | Evaluates normalized `eligibility_rule_groups` (`all_of`/`any_of`) and `eligibility_rules` (incl. provisional `income_band` `[L, U)` intervals) | Returns strictly `potentially_eligible`, `not_eligible`, or `insufficient_information` |

---

## 11. Infrastructure Overview & Deployment Boundaries

```mermaid
flowchart LR
    subgraph DEV["Local Development (Docker Compose / Host — 127.0.0.1 bound)"]
        C_FE["citizen-portal-frontend\n127.0.0.1:3000"]
        C_BE["citizen-portal-backend\n127.0.0.1:8000"]
        C_DB[("portal-postgres\n127.0.0.1:5432")]
        S_FE["scholarship-services-frontend\nlocalhost:3001"]
        S_BE["scholarship-services-backend\n127.0.0.1:8001"]
        S_DB[("scholarships-postgres\n(pgvector) 127.0.0.1:5433")]

        C_FE --- C_BE --- C_DB
        S_FE --- S_BE --- S_DB
    end

    subgraph PROD["Production (Separate Origins & Runtimes)"]
        OA["Origin A: Citizen Portal\nHTTPS Static + API + Managed PostgreSQL"]
        OB["Origin B: Scholarship Services\nHTTPS Static (CORS * metadata, framing bridge/)\n+ API/MCP + Managed PostgreSQL+pgvector"]
        OA -. "Browser-mediated cross-origin\nagent execution only" .-> OB
    end
```

Each application stack uses its own Docker bridge network (`portal_net` vs. `scholarships_net`), database volume, environment variables, secrets, and release lifecycle. Full container topology, TLS, MCP CORS, SSE buffering, worker CSP, and backup design live in [deployment-architecture.md](deployment-architecture.md).

---

## 12. Security Boundaries

1. **Browser-to-Origin A Boundary:** Same-origin HTTPS API; DB-backed opaque session cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, hashed token in `user_sessions`) plus CSRF synchronizer token (`X-CSRF-Token` + `Origin`/`Sec-Fetch-Site`); guest mode requires zero login wall.
2. **Browser-to-LLM Router Boundary (Three Distinct Modes):**
   - **Mode A — Direct BYOK:** Visitor's API key travels solely in `Authorization: Bearer` requests directly to their selected OpenAI-compatible router (subject to Option A strict `connect-src` allowlist). Neither CivicBridge backend receives the key.
   - **Mode B — Optional `publisher_funded` Proxy (Origin A only):** `llm_router.base_url` and `byok_router` MUST be different URLs. Browser sends **no** `Authorization` header; proxy **never** forwards any browser `Authorization` header, attaches only its server-side secret, and **pays for Network B model calls** executed in Origin A's browser.
   - **Mode C — Transparent BYOK Forwarding Proxy:** **Deferred — NOT part of MVP.** If ever added later, it must use a separate route, forward only the visitor's `Authorization` header, and never substitute a publisher key.
3. **Origin A-to-Origin B Trust Boundary:** Public Origin B metadata is fetched unauthenticated with CORS. Partner definitions and instructions are treated as **untrusted input** (prompt-injection risk mitigated via strict validation, `sly_data: false`, `partner_rules`, UI-layer partner-form suppression, Trusted Types `agentify-website`, and `sandbox-worker.js` CSP).
4. **Origin B Read-Only Public Surface Boundary:** `https://<origin-b>/mcp` and public search/eligibility endpoints expose **read-only, non-personal** scholarship operations. Protocol-level `Mcp-Session-Id` is permitted and distinct from CivicBridge user session credentials; app cookies, user session tokens, and caller LLM keys MUST NOT be sent to `/mcp`. Curation writes require separate RBAC-protected admin authentication.
5. **Data Minimisation & Append-Only Consent Boundary:** No Aadhaar, PAN, bank account numbers, passwords, or uploaded document scans are stored or transmitted. `consent_records` uses server-issued `session_hash` and append-only revocation (`ON DELETE RESTRICT` + partial unique index).

See [security-architecture.md](security-architecture.md) for the complete threat model and mitigations.

---

## 13. Reliability Considerations

- **Graceful Degradation:** If Origin B is unreachable, times out, returns malformed output, or is declined by the user, Network A displays a recoverable error and preserves access to the student's profile, dashboard (via `saved_scholarships` snapshots), and checklists.
- **No Silent Hallucination on Failure:** If hybrid retrieval or rule evaluation fails, Scholarship Services returns a structured error rather than letting the LLM guess eligibility or deadlines.
- **Bounded Execution:** Unmodified browser runtime enforces finite limits per turn (reference defaults: max 4 partner calls, 1 per partner network, 24 agent calls, 90 s start budget, nesting depth 5).
- **Readiness & Verification Staleness:** Each scholarship record carries `verification_status`, `last_verified_at`, and `is_stale`; stale records are flagged clearly in API and UI responses.

---

## 14. Architectural Trade-Offs

| Decision | Benefit | Trade-Off / Mitigation |
|---|---|---|
| **Browser-executed agent networks (per MVP Profile 0.3)** | True decentralized Open Agentic Web interoperability; zero server-side LLM cost in Direct BYOK mode | Requires CORS-enabled endpoints and verified browser-compatible routers; Gemini browser execution remains `UNVERIFIED` pending experiment |
| **Separate databases + `saved_scholarships` snapshots** | Strict independent deployability and fast dashboard reads without cross-DB queries | Saved snapshots can drift from live catalogue; mitigated by storing `scheme_verification_status`, `source_verified_at`, and refresh support |
| **PostgreSQL `ts_rank_cd` + `pgvector` + RRF** | Strong precision on official names/codes and semantic recall across EN/GU/HI inside one PostgreSQL engine | `ts_rank_cd` is not true Okapi BM25 and Indic text needs `'simple'` + NFC; true BM25 remains a benchmarkable future option |
| **Normalized `eligibility_rule_groups` + deterministic engine** | Reproducible, auditable, structurally consistent `all_of`/`any_of` decisions with composite FK integrity | Requires human curation of structured rules; mitigated by `insufficient_information` fallback for missing/overlapping data |
| **DB-backed opaque sessions (`user_sessions`)** | Instant server-side logout revocation, CSRF binding, stateless FastAPI replicas | Extra indexed DB lookup per authenticated request; negligible for MVP scale |
| **Monorepo with isolated deployments** | Easy coordinated documentation, shared schema specs, and single Git history | Risk of accidental cross-imports; mitigated by strict boundary rules in LLD and separate Dockerfiles/configs |
| **Guest-first UX + optional auth** | Satisfies Open Agentic Web `P1 page.runs` (no sign-in wall blocking chat) and lowers friction | Local guest state is device-scoped until signed in; mitigated by optional guest-to-account migration |

---

## 15. Assumptions and Constraints

- **A1 — Official Spec Baseline:** Architecture targets `cognizant-ai-labs/agentic-web` MVP Profile 0.3 (`b33d11b22326668f030ab7496083980b0b6fc5db`). Upstream changes require re-checking [agentic-web-conformance.md](agentic-web-conformance.md).
- **A2 — Gemini Browser Compatibility (`UNVERIFIED`):** Direct browser execution of Gemini is **not** assumed compatible; it requires a separate protocol experiment (CORS, OpenAI-compatible streaming, multi-step tool calling, `P2 page.model`). Server-side Gemini embeddings remain independent of browser CORS, though exact model ID and vector dimension are undecided.
- **A3 — Curated Catalogue Scope:** MVP covers a curated, officially verified subset of Gujarat state and eligible central schemes—not an exhaustive list of every scheme in India.
- **A4 — Provisional Income Bands:** Canonical `income_band` half-open `[L, U)` intervals are provisional `[DESIGN]` defaults until actual Gujarat/central cut-offs are validated during scheme curation.
- **A5 — No Official Approval or Submission:** MVP provides guidance, checklists, and official links only—never automatic submission or payments.
- **A6 — Tab-Scoped Agent Execution:** Per MVP Profile 0.3 §1.1, agent execution lives only for the lifetime of the browser tab; background monitoring and scheduled deadline notifications are outside MVP scope.

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [Low-Level Design (LLD)](LLD.md)
- [Agent Architecture](agent-architecture.md)
- [Database Design](database-design.md)
- [Security Architecture](security-architecture.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
- [Deployment Architecture](deployment-architecture.md)
- [API Design](../api/api-design.md)
- [Functional Requirements](../requirements/functional-requirements.md)
- [Non-Functional Requirements](../requirements/non-functional-requirements.md)
