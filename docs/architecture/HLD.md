# CivicBridge — High-Level Design (HLD)

> **Status:** Planned architecture (documentation phase — no application code implemented)  
> **Repository:** `JAYTHAKAR2004/CivicBridge` (branch `feature/project-documentation`)  
> **Conformance baseline:** [Worldwide Agentic Web MVP Specification — MVP Profile 0.3](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/docs/worldwide_agentic_web_mvp_spec.md) (see [agentic-web-conformance.md](agentic-web-conformance.md))

---

## 1. Executive Summary

**CivicBridge** is an AI-powered scholarship discovery and guidance platform for undergraduate (UG) and postgraduate (PG) students studying in Gujarat, India. It curates Gujarat state government scholarships and selected central government scholarships accessible to eligible students in Gujarat across merit-based, means-based, category-specific, and special (including disability-related and gender-specific) schemes.

Architecturally, CivicBridge is structured as **two independently deployable Open Agentic Web websites**:

1. **CivicBridge Citizen Portal** (`apps/citizen-portal/`) — the student-facing website hosting Network A (`civicbridge_citizen_portal`), progressive student profiles, dashboard, saved scholarships, multilingual AI chat, and consent controls.
2. **CivicBridge Scholarship Services** (`apps/scholarship-services/`) — a separately deployed partner website hosting Network B (`civicbridge_scholarship_services`), curated scholarship knowledge, hybrid retrieval (BM25 + pgvector + RRF), a deterministic eligibility rule engine, and scheme-specific document guidance.

Cross-website interoperability executes **inside the student's web browser** via a specification-compliant Open Agentic Web runtime—never solely through server-to-server REST calls between FastAPI backends. Private LLM credentials (in Bring-Your-Own-Key mode) stay strictly inside the caller's browser and are never transmitted to the partner network.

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
| **G1 — True Open Agentic Web Interoperability** | Two independently hosted websites discover and execute each other's published agent networks without backend coupling. | Declarative `.network.json`, `agent-manifest.json`, CORS, and browser runtime per MVP Profile 0.3. |
| **G2 — Deterministic Eligibility Integrity** | Eligibility outcomes are reproducible, auditable, and never hallucinated or presented as official approval. | Structured PostgreSQL rules evaluated by a deterministic rule engine returning `potentially_eligible`, `not_eligible`, or `insufficient_information`. |
| **G3 — Grounded & Traceable Guidance** | Every scheme detail, benefit, deadline, and document links to an official source and verification timestamp. | Hybrid retrieval (BM25 + pgvector + RRF) over curated source-linked records. |
| **G4 — Privacy by Design & Minimal Data** | Collect only needed profile fields progressively; require informed consent before external sharing. | Progressive profiling, `sly_data` deny-by-default, explicit pre-contact consent UI. |
| **G5 — Credential Isolation** | Visitor LLM keys (BYOK) are sent only to the selected LLM router, never to partner sites or logs. | Browser-local credential storage and runtime router-only disclosure. |
| **G6 — Independent Deployability** | Monorepo organization does not imply shared runtime, shared database, or tight deployment coupling. | Separate containers, separate PostgreSQL instances, separate HTTPS origins. |
| **G7 — Multilingual Accessibility** | Support English (`en`), Gujarati (`gu`), and Hindi (`hi`) without distorting official criteria. | i18n UI layer + source-anchored translations with official-wording fallback notices. |

---

## 4. System Context Diagram

```mermaid
flowchart TB
    STUDENT["Student (UG / PG in Gujarat)"]
    CURATOR["Scholarship Data Curator"]
    GOV["Official Government Portals\n(Digital Gujarat, NSP, Ministries)"]
    LLM["LLM Router / Provider\n(Gemini / BYOK OpenAI-Compatible Router)"]

    subgraph CB["CivicBridge Platform (Two Independent Origins)"]
        PORTAL["Website A: CivicBridge Citizen Portal\n(Student UI, Browser Runtime, Profile DB)"]
        SERVICES["Website B: CivicBridge Scholarship Services\n(Partner UI, Public Manifest, Knowledge DB)"]
    end

    STUDENT -->|"Interacts (EN / GU / HI),\nsets consent & optional BYOK"| PORTAL
    STUDENT -.->|"Opens official portal\nto apply directly"| GOV
    CURATOR -->|"Verifies & curates official\nguidelines and rules"| SERVICES
    GOV -->|"Official notifications &\nguideline documents"| CURATOR
    PORTAL -->|"Discovers & executes Network B\nin visitor's browser (consent-gated)"| SERVICES
    PORTAL -->|"Direct inference requests\n(visitor key or default router)"| LLM
    SERVICES -.->|"Independent standalone testing\n(own UI & browser runtime)"| LLM
```

> **Boundary note:** CivicBridge never submits scholarship applications, uploads documents to government portals, processes payments, or claims official approval.

---

## 5. Logical Architecture Diagram

```mermaid
flowchart TB
    subgraph BROWSER["Student's Web Browser (Execution Boundary)"]
        UI_A["Next.js Citizen Portal UI\n(Chat, Dashboard, Profile, Saved, Checklists)"]
        CONSENT["Consent & Review Layer\n(Pre-contact Card + Field Minimisation)"]
        RUNTIME["Open Agentic Web Browser Runtime\n(JS Orchestration, Validation, Execution Limits)"]
        LLM_CLIENT["Pluggable Inference Client\n(BYOK or Publisher Default Router)"]

        subgraph NET_A["Network A: civicbridge_citizen_portal"]
            A1["citizen_assistant\n(front_man)"]
            A2["service_discovery_agent"]
            A3["request_coordinator"]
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
        A2 -.->|"1. Consent-gated fetch"| CONSENT
        CONSENT -.->|"2. Approved cross-origin fetch"| NET_B_LOCAL
        A3 ==>|"3. Delegated minimal query\n(no sly_data, no API key)"| B1
    end

    subgraph HOST_A["Origin A — Citizen Portal Backend (FastAPI)"]
        API_A["Citizen Portal REST API\n(Profiles, Saved, Checklists, Consent, Auth)"]
        DB_A[("PostgreSQL 16\ncivicbridge_portal_db")]
        LLM_PROXY_A["Optional Same-Origin\nDefault LLM Router Proxy"]
        API_A --> DB_A
    end

    subgraph HOST_B["Origin B — Scholarship Services Host"]
        STATIC_B["Public Static Agent Artefacts (CORS *)\nagent-manifest.json, .network.json,\nlinks.json, bridge/"]
        UI_B["Next.js Scholarship Services UI\n(Standalone Explorer & Test Chat)"]
        MCP_B["Read-Only MCP Endpoint (/mcp)\n(CORS-enabled Tool Facade)"]
        API_B["Scholarship Services FastAPI Backend\n(Search, Eligibility, Documents, Curation)"]
        RULE["Deterministic Eligibility\nRule Engine"]
        RET["Hybrid Retrieval Service\n(BM25 + Vector + RRF)"]
        DB_B[("PostgreSQL 16 + pgvector\ncivicbridge_scholarships_db")]

        MCP_B --> API_B
        API_B --> RET
        API_B --> RULE
        RET --> DB_B
        RULE --> DB_B
    end

    LLM_EXT["External LLM Provider\n(Gemini / Otari / OpenRouter)"]

    UI_A <-->|"Same-origin HTTPS JSON API"| API_A
    LLM_CLIENT -->|"BYOK direct HTTPS\n(Authorization header)"| LLM_EXT
    LLM_CLIENT -.->|"Optional publisher-funded\ndefault mode"| LLM_PROXY_A
    LLM_PROXY_A -.->|"Server-side key"| LLM_EXT
    RUNTIME -.->|"GET with CORS (no credentials)"| STATIC_B
    B1 -->|"MCP / bridge read call\n(no LLM key)"| MCP_B
    B2 -->|"MCP / bridge read call\n(no LLM key)"| MCP_B
    B3 -->|"MCP / bridge read call\n(no LLM key)"| MCP_B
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
| **Primary role** | Student-facing discovery, profiling, consent, dashboard, saved checklists | Authoritative scholarship catalogue, hybrid retrieval, deterministic eligibility, documents |
| **Frontend stack** | Next.js + React + TypeScript | Next.js + React + TypeScript (standalone explorer/chat for independent conformance testing) |
| **Backend stack** | Python + FastAPI | Python + FastAPI (+ read-only MCP facade) |
| **Database** | `civicbridge_portal_db` (PostgreSQL 16) | `civicbridge_scholarships_db` (PostgreSQL 16 + pgvector) |
| **Public agent artefacts** | `agent-manifest.json`, `civicbridge_citizen_portal.network.json`, `links.json`, `bridge/` | `agent-manifest.json`, `civicbridge_scholarship_services.network.json`, `links.json`, `bridge/` |
| **Production origin** | Dedicated HTTPS origin (Origin A) | Dedicated HTTPS origin (Origin B) |
| **Local dev hostnames** | `http://127.0.0.1:<portA>` | `http://localhost:<portB>` (distinct hostname prevents key-cookie leakage) |

**Non-coupling rule:** Origin A's FastAPI backend MUST NOT directly query Origin B's PostgreSQL database, import Origin B's Python modules at runtime, or replace browser-mediated agent-network execution with a hidden backend-to-backend REST call.

---

## 7. Major System Components

### 7.1 Citizen Portal (`apps/citizen-portal/`)
- **Student Web Interface (Next.js / React / TypeScript):** Responsive UI supporting English, Gujarati, and Hindi; hosts AI Chat, Progressive Profile editor, Dashboard, Scholarship Results & Details, Eligibility Breakdown, Saved Scholarships, Document Checklists, and `AI model settings`.
- **Browser Runtime Integration Layer:** Embeds the verified Open Agentic Web browser runtime, loads `civicbridge_citizen_portal.network.json`, enforces execution budgets, handles site actions (reading/updating approved profile state, saving scholarships), and mounts pre-contact consent cards.
- **Citizen Portal Backend (FastAPI):** Manages optional user authentication, progressive student profiles, saved scholarships, checklist progress, consent audit records, and (optionally) a strictly isolated default-inference forwarding endpoint.
- **Portal Database (`civicbridge_portal_db`):** Stores student-owned state only; never duplicates the authoritative scholarship catalogue or stores sensitive IDs (Aadhaar, PAN, bank details).

### 7.2 Scholarship Services (`apps/scholarship-services/`)
- **Standalone Web Interface (Next.js / React / TypeScript):** Allows independent browsing, testing, and automated Open Agentic Web conformance checks (`check_site.mjs`) without relying on the Citizen Portal.
- **Public Agent Network Bundle:** Serves `agent-manifest.json`, `civicbridge_scholarship_services.network.json`, `links.json`, and `bridge/` with `Access-Control-Allow-Origin: *`.
- **Read-Only MCP Facade (`/mcp`):** Exposes typed, schema-validated read capabilities (search schemes, get scheme details, evaluate eligibility rules, get document checklist) to the browser-executed agents per MVP Profile 0.3 §3.1. *(Fallback option: `bridge/bridge-actions.js` documented in [agentic-web-conformance.md](agentic-web-conformance.md).)*
- **Hybrid Retrieval Service:** Combines PostgreSQL full-text lexical search (BM25-style ranking), pgvector cosine similarity search, and Reciprocal Rank Fusion (RRF).
- **Deterministic Eligibility Rule Engine:** Pure Python rule evaluator operating strictly on structured `eligibility_rules` and sanitized student criteria.
- **Scholarship Services Backend (FastAPI):** Serves internal explorer APIs, MCP backend calls, and authenticated curator ingestion endpoints.
- **Knowledge Database (`civicbridge_scholarships_db`):** Stores authoritative sources, schemes, structured eligibility rules, document checklists, normalized chunks, and pgvector embeddings.

---

## 8. Agent Responsibilities

| Network | Agent Name (Display) | Network Identifier | Role | External Calls / Tools |
|---|---|---|---|---|
| **A** | Citizen Assistant | `citizen_assistant` | **Front agent (`front_man`).** Interprets multilingual queries, guides progressive profiling, delegates discovery/coordination, formats final cited explanations. | `service_discovery_agent`, `request_coordinator`, local portal site actions |
| **A** | Service Discovery Agent | `service_discovery_agent` | Resolves published peer-network bindings (`links.json`), identifies candidate scholarship networks, prepares discovery metadata for consent review. | Published peer manifest lookup (consent-gated via runtime) |
| **A** | Request Coordinator | `request_coordinator` | Enforces minimal payload construction (strips sensitive IDs & `sly_data`), initiates consent-gated peer network invocation, validates & consolidates structured results and errors. | Peer network URL (`https://<origin-b>/civicbridge_scholarship_services`) |
| **B** | Scholarship Discovery Agent | `scholarship_discovery_agent` | **Front agent (`front_man`).** Searches curated Gujarat/central schemes via hybrid retrieval, gathers official provenance, delegates eligibility & document sub-tasks. | `eligibility_assessment_agent`, `document_guidance_agent`, MCP `search_scholarships`, MCP `get_scheme_details` |
| **B** | Eligibility Assessment Agent | `eligibility_assessment_agent` | Invokes deterministic eligibility rule engine; translates satisfied, unmet, and missing conditions into clear grounded language without overriding statuses. | MCP `evaluate_eligibility` |
| **B** | Document Guidance Agent | `document_guidance_agent` | Retrieves scheme-specific required/conditional document checklists and official portal application instructions. | MCP `get_document_checklist` |

Detailed contracts, step limits, and sequences are specified in [agent-architecture.md](agent-architecture.md).

---

## 9. Cross-Network Communication & End-to-End Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant UI as Citizen Portal UI & Runtime
    participant NetA as Network A (Browser)
    participant Consent as Consent Gate
    participant HostB as Origin B Static Files
    participant NetB as Network B (In Caller Browser)
    participant MCP as Origin B Read-Only MCP / FastAPI

    Student->>UI: "I'm doing B.Tech in Gujarat. Find scholarships."
    UI->>NetA: Invoke citizen_assistant
    NetA->>NetA: Interpret intent; inspect minimal local profile
    NetA->>NetA: service_discovery_agent selects Network B URL
    NetA->>Consent: Request approval (origin, label, purpose, fields & query preview)
    Consent-->>Student: Display consent card (before any external fetch)
    Student-->>Consent: Approve scoped request
    Consent->>UI: Record consent locally via Citizen Portal API
    UI->>HostB: GET agent-manifest.json & network definition (CORS, no credentials)
    HostB-->>UI: Public declarative JSON artefacts
    UI->>NetB: Validate & instantiate Network B locally (caller's LLM router)
    NetA->>NetB: Delegate minimized query via request_coordinator (no sly_data, no API key)
    NetB->>MCP: search_scholarships(filters, query)
    MCP-->>NetB: Verified scheme summaries + source URLs + verified_at
    NetB->>MCP: evaluate_eligibility(scheme_codes, approved_attributes)
    MCP-->>NetB: Deterministic statuses + rule-level breakdown
    NetB->>MCP: get_document_checklist(scheme_codes)
    MCP-->>NetB: Scheme-specific checklists + official portal links
    NetB-->>NetA: Structured grounded results (validated before rendering)
    NetA-->>UI: Plain-language multilingual guidance + citations + disclaimer
    UI-->>Student: Render results, eligibility badges, save/checklist actions
```

### End-to-End Scholarship Data Flow (Curation → Query)

1. **Official Ingestion (Offline/Curated):** Curator reviews official portals (Digital Gujarat, NSP, ministry circulars) and registers source provenance in `scholarship_sources`.
2. **Normalisation & Structuring:** Scheme fields, deadlines (left `NULL` when unpublished), document checklists, and machine-evaluable `eligibility_rules` are validated and persisted in `civicbridge_scholarships_db`.
3. **Chunking & Indexing:** Verified scheme text is split into provenance-linked `scholarship_chunks` (indexed for lexical BM25-style retrieval) and embedded into `scholarship_embeddings` (`pgvector`).
4. **Hybrid Query Execution:** When `search_scholarships` runs, lexical ranking and vector similarity run independently, then merge through Reciprocal Rank Fusion (RRF).
5. **Deterministic Evaluation:** For candidate schemes, `evaluate_eligibility` executes the rule engine against the student's approved, minimized attributes—strictly separating evaluation logic from LLM explanation.
6. **Student Persistence (Origin A only):** Only if the student clicks Save or updates a checklist item does Origin A store a snapshot in `saved_scholarships` / `saved_scholarship_checklist_items`.

---

## 10. AI and Retrieval Architecture

| Layer | Technology | Role | Guardrail |
|---|---|---|---|
| **LLM Inference** | Gemini (planned primary); OpenAI-compatible BYOK routers | Intent parsing, progressive follow-up phrasing, plain-language explanation, EN/GU/HI translation | Never computes eligibility status, invents deadlines, or overrides rule outputs |
| **Orchestration** | Open Agentic Web browser runtime (client-side); LangChain in backend only where helpful for retrieval/embedding pipelines | Runtime orchestrates cross-network agent graph; backend uses minimal abstractions for chunking/embeddings/RAG prep | Keep LangChain out of the browser runtime and deterministic rule engine |
| **Lexical Retrieval** | BM25 / PostgreSQL full-text ranking (`tsvector`) | Exact scheme names, acronyms (e.g., MYSY, NSP, PM-YASASVI), category codes, Gujarat district terms | Prevents semantic drift on official scheme titles |
| **Semantic Retrieval** | `pgvector` cosine similarity | Natural-language queries in English, Gujarati, and Hindi (with multilingual embeddings or query normalization) | Only searches active, verified chunks |
| **Rank Fusion** | Reciprocal Rank Fusion (RRF, e.g., constant `k = 60` — tunable) | Merges lexical and vector top-K candidate lists without score calibration fragility | Preserves source provenance and verification dates |
| **Eligibility Engine** | Pure deterministic Python rule evaluator | Evaluates structured boolean/numeric/set rules from PostgreSQL | Returns strictly `potentially_eligible`, `not_eligible`, or `insufficient_information` |

---

## 11. Infrastructure Overview & Deployment Boundaries

```mermaid
flowchart LR
    subgraph DEV["Local Development (Docker Compose / Host)"]
        C_FE["citizen-portal-frontend\n127.0.0.1:3000"]
        C_BE["citizen-portal-backend\n127.0.0.1:8000"]
        C_DB[("portal-postgres\n5432")]
        S_FE["scholarship-services-frontend\nlocalhost:3001"]
        S_BE["scholarship-services-backend\nlocalhost:8001"]
        S_DB[("scholarships-postgres\n(pgvector) 5433")]

        C_FE --- C_BE --- C_DB
        S_FE --- S_BE --- S_DB
    end

    subgraph PROD["Production (Separate Origins & Runtimes)"]
        OA["Origin A: Citizen Portal\nHTTPS Static + API + Managed PostgreSQL"]
        OB["Origin B: Scholarship Services\nHTTPS Static (CORS *) + API/MCP + Managed PostgreSQL+pgvector"]
        OA -. "Browser-mediated cross-origin\nagent execution only" .-> OB
    end
```

Each application stack uses its own network segment, database volume, environment variables, secrets, and release lifecycle. Full container topology, TLS, CORS, and backup design live in [deployment-architecture.md](deployment-architecture.md).

---

## 12. Security Boundaries

1. **Browser-to-Origin A Boundary:** Same-origin HTTPS API; session cookies (`HttpOnly`, `Secure`, `SameSite=Lax`) for optional signed-in accounts; guest mode requires zero login wall.
2. **Browser-to-LLM Router Boundary:** In BYOK mode, the visitor's API key travels solely in `Authorization: Bearer` requests to the chosen LLM router and is never sent to Origin A APIs (except an explicit transparent BYOK forwarding proxy if ever enabled) or Origin B.
3. **Origin A-to-Origin B Trust Boundary:** All public Origin B files are fetched unauthenticated with CORS. Partner definitions and instructions are treated as **untrusted input** (prompt-injection risk mitigated via strict validation, `sly_data` denial, and UI disclaimers).
4. **Origin B Read-Only Public Surface Boundary:** `/mcp` and public search/eligibility endpoints expose **read-only, non-personal** scholarship operations. Curation/ingestion write endpoints require separate admin authentication and are never exposed to agent networks.
5. **Data Minimisation Boundary:** No Aadhaar, PAN, bank account numbers, passwords, or uploaded document scans are stored in either database or transmitted across networks.

See [security-architecture.md](security-architecture.md) for the complete threat model and mitigations.

---

## 13. Reliability Considerations

- **Graceful Degradation:** If Origin B is unreachable, times out, returns malformed output, or is declined by the user, Network A displays a recoverable error and preserves access to the student's profile, dashboard, and saved scholarships.
- **No Silent Hallucination on Failure:** If hybrid retrieval or rule evaluation fails, Scholarship Services returns a structured error rather than letting the LLM guess eligibility or deadlines.
- **Bounded Execution:** Browser runtime enforces finite limits per turn (reference runtime defaults: max 4 partner calls, 1 per partner network, 24 agent calls, 90 s start budget, nesting depth 5).
- **Readiness & Verification Staleness:** Each scholarship record carries `last_verified_at`; stale records are flagged clearly in API and UI responses.

---

## 14. Architectural Trade-Offs

| Decision | Benefit | Trade-Off / Mitigation |
|---|---|---|
| **Browser-executed agent networks (per MVP Profile 0.3)** | True decentralized Open Agentic Web interoperability; zero server-side LLM cost in BYOK mode | Requires CORS-enabled endpoints and client-side LLM router compatibility; mitigated by explicit router verification & optional default proxy |
| **Separate databases per website** | Strict independent deployability and blast-radius isolation | Saved scholarship snapshots in Portal DB can drift from live catalogue; mitigated by storing `scheme_code`, `source_verified_at`, and offering refresh |
| **Hybrid BM25 + pgvector + RRF** | Strong precision on official names/codes and semantic recall across EN/GU/HI inside one PostgreSQL engine | Slightly more ingestion work than vector-only; avoids deploying a separate search cluster (Elasticsearch/Qdrant) |
| **Deterministic rule engine separate from LLM** | Reproducible, auditable, explainable eligibility decisions with zero hallucinated approvals | Requires human curation of structured rules; mitigated by versioned curation workflow and `insufficient_information` fallback |
| **Monorepo with isolated deployments** | Easy coordinated documentation, shared schema specs, and single Git history | Risk of accidental cross-imports; mitigated by strict boundary rules in LLD and separate Dockerfiles/configs |
| **Guest-first UX + optional auth** | Satisfies Open Agentic Web `P1 page.runs` (no sign-in wall blocking chat) and lowers friction | Local guest state is device-scoped until signed in; mitigated by clear UX prompt to sign in for persistence |

---

## 15. Assumptions and Constraints

- **A1 — Official Spec Baseline:** Architecture targets `cognizant-ai-labs/agentic-web` MVP Profile 0.3 (`b33d11b22326668f030ab7496083980b0b6fc5db`). Any future breaking spec update requires revising [agentic-web-conformance.md](agentic-web-conformance.md) before coding.
- **A2 — Gemini Browser Compatibility:** Direct browser OpenAI-compatible calls to Gemini (`generativelanguage.googleapis.com`) must be tested against CORS and tool-calling requirements; alternative OpenAI-compatible routers (Otari/OpenRouter) or a site-hosted default router proxy remain available options.
- **A3 — Curated Catalogue Scope:** MVP covers a curated, officially verified subset of Gujarat state and eligible central schemes—not an exhaustive list of every scheme in India.
- **A4 — No Official Approval or Submission:** MVP provides guidance, checklists, and official links only.
- **A5 — Tab-Scoped Agent Execution:** Per MVP Profile 0.3 §1.1, agent execution lives only for the lifetime of the browser tab; background monitoring and scheduled deadline notifications are outside MVP scope.

---

## Related Documents

- [Low-Level Design (LLD)](LLD.md)
- [Agent Architecture](agent-architecture.md)
- [Database Design](database-design.md)
- [Security Architecture](security-architecture.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
- [Deployment Architecture](deployment-architecture.md)
- [API Design](../api/api-design.md)
- [Functional Requirements](../requirements/functional-requirements.md)
- [Non-Functional Requirements](../requirements/non-functional-requirements.md)
