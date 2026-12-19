# CivicBridge — Low-Level Design (LLD)

> **Status:** Planned component design (documentation phase — no application code implemented)  
> **Related HLD:** [HLD.md](HLD.md)  
> **Preserved Repository Layout:** `apps/citizen-portal/`, `apps/scholarship-services/`, `shared/`, `docs/`

This document details module boundaries, package layouts, interfaces, request/response lifecycles, validation, error handling, logging, and dependency rules for both independently deployable applications without generating implementation code.

---

## 1. Detailed Component Breakdown

```mermaid
flowchart TB
    subgraph CP["apps/citizen-portal/"]
        CP_AN["agent-network/\nSource HOCON, agent-manifest.json,\nlinks.json, generated .network.json, bridge/"]
        CP_FE["frontend/\nNext.js App Router, i18n (en/gu/hi),\nBrowser Runtime Mount, Consent UI,\nProfile/Dashboard/Saved Pages"]
        CP_BE["backend/app/\napi/ -> services/ -> models/ -> db/\nschemas/ | core/ | agents/ (helpers only)"]
        CP_FE -->|"HTTPS JSON (same-origin)"| CP_BE
        CP_FE -->|"Loads static artefacts"| CP_AN
    end

    subgraph SS["apps/scholarship-services/"]
        SS_AN["agent-network/\nSource HOCON, agent-manifest.json,\nlinks.json, generated .network.json, bridge/"]
        SS_FE["frontend/\nNext.js Standalone Explorer & Test Chat\n(mounts Network B browser runtime)"]
        SS_BE["backend/app/\napi/ (REST + /mcp facade) ->\nservices/ (retrieval, rule_engine, documents, curation)\n-> models/ -> db/ | schemas/ | core/ | agents/ (helpers only)"]
        SS_FE -->|"HTTPS JSON (same-origin)"| SS_BE
        SS_FE -->|"Loads static artefacts"| SS_AN
    end

    subgraph SH["shared/ (Design-Time Only, Zero Runtime Coupling)"]
        SH_SC["schemas/\nCanonical JSON Schemas for\nscheme summaries, eligibility results,\ndocument checklists, error envelopes"]
        SH_CM["common/\nConstants (enums, status codes,\nerror codes, language tags)"]
    end

    CP_BE -. "Schema contract alignment" .-> SH_SC
    SS_BE -. "Schema contract alignment" .-> SH_SC
    CP_FE -. "Type alignment" .-> SH_SC
    SS_FE -. "Type alignment" .-> SH_SC
```

> **Important constraint on `backend/app/agents/`:** Per Open Agentic Web MVP Profile 0.3 (`P1 page.runs`), **agent-network execution occurs in the browser**, not inside FastAPI. Therefore, `backend/app/agents/` directories are reserved strictly for non-LLM contract validators, prompt/schema build-time helpers, or deterministic tool adapters invoked by MCP/site actions—never as a hidden server-side replacement for the published browser-executed agent network.

---

## 2. Backend Package Structure

Both backends preserve the existing directory skeleton inside `apps/<app>/backend/app/`.

### 2.1 Citizen Portal Backend (`apps/citizen-portal/backend/app/`)

| Package | Planned Modules | Responsibility |
|---|---|---|
| `core/` | `config`, `security`, `logging`, `exceptions`, `rate_limit`, `cors` | Typed environment settings, password hashing/JWT or session cookie helpers, structured JSON logger with redaction, custom domain exceptions, rate limiter config, strict CORS policy. |
| `db/` | `session`, `base`, `migrations/` | Async SQLAlchemy engine/session factory for `civicbridge_portal_db`, Alembic migration scripts, connection pooling and readiness probe (`SELECT 1`). |
| `models/` | `user`, `student_profile`, `saved_scholarship`, `checklist_item`, `consent_record`, `audit_log` | SQLAlchemy ORM models matching [database-design.md](database-design.md) §3. |
| `schemas/` | `auth`, `profile`, `saved`, `checklist`, `consent`, `common` | Pydantic request/response DTOs, strict field validation, canonical error envelope, pagination models. |
| `services/` | `auth_service`, `profile_service`, `saved_service`, `consent_service`, `audit_service`, `llm_proxy_service` *(optional)* | Business logic enforcing ownership checks, progressive profile minimisation, consent validation, audit recording, and optional strictly isolated default-inference proxy. |
| `agents/` | `payload_sanitizer`, `contract_validator` | Deterministic helper logic to verify minimal payload schemas and validate structured partner responses returned from browser flows (does **not** run agent loops server-side). |
| `api/` | `router`, `dependencies`, `v1/auth`, `v1/profile`, `v1/saved`, `v1/consent`, `v1/health` | FastAPI routers mapping HTTP requests/responses to services (see [api-design.md](../api/api-design.md)). |

### 2.2 Scholarship Services Backend (`apps/scholarship-services/backend/app/`)

| Package | Planned Modules | Responsibility |
|---|---|---|
| `core/` | `config`, `security`, `logging`, `exceptions`, `rate_limit`, `cors` | Settings (DB URL, Gemini embedding config, admin curation key/auth, allowed CORS origins for `/mcp`), structured redacted logging, error handlers. |
| `db/` | `session`, `base`, `migrations/` | SQLAlchemy session factory for `civicbridge_scholarships_db` (with `pgvector` extension check), Alembic migrations, health/readiness probes. |
| `models/` | `source`, `scheme`, `eligibility_rule`, `document`, `chunk`, `embedding`, `service_audit_log` | ORM models matching [database-design.md](database-design.md) §4. |
| `schemas/` | `scheme`, `search`, `eligibility`, `document`, `source`, `mcp`, `common` | Pydantic DTOs aligned with `shared/schemas/`, strict input validation for public read queries and curator write payloads. |
| `services/` | `retrieval_service`, `lexical_search`, `vector_search`, `rrf_fusion`, `embedding_service`, `eligibility_engine`, `document_service`, `scheme_service`, `curation_service`, `audit_service` | Hybrid retrieval pipeline (BM25-style lexical + pgvector cosine + RRF), deterministic rule evaluator, checklist builder, and provenance-enforced curation lifecycle. |
| `agents/` | `mcp_tool_registry`, `output_formatter` | Read-only MCP tool schemas and output sanitization wrappers exposing `search_scholarships`, `get_scheme_details`, `evaluate_eligibility`, and `get_document_checklist` without leaking secrets or internal fields. |
| `api/` | `router`, `dependencies`, `v1/scholarships`, `v1/eligibility`, `v1/documents`, `v1/admin/curation`, `v1/health`, `mcp_endpoint` | FastAPI REST routes for the standalone frontend & curation, plus the CORS-enabled read-only `/mcp` transport facade. |

---

## 3. Frontend Component Structure

### 3.1 Citizen Portal Frontend (`apps/citizen-portal/frontend/`)

| Area | Planned Modules / Routes | Responsibility |
|---|---|---|
| **App Routes** | `/` (landing + chat entry), `/chat`, `/dashboard`, `/profile`, `/scholarships/[code]`, `/saved`, `/settings/models` | Next.js App Router pages. `/` and `/chat` remain accessible in **guest mode** without login wall so Open Agentic Web conformance checks (`P1 page.runs`) succeed. |
| **Layout & i18n** | `components/layout/`, `i18n/` (`en.json`, `gu.json`, `hi.json`), `LanguageSwitcher` | Responsive shell, keyboard navigation, accessible contrast, locale persistence (default `en`, supports `gu` and `hi`). |
| **Agent Runtime Shell** | `runtime/` (copied verbatim from verified reference runtime), `lib/agent-boot.ts`, `lib/site-actions.ts` | Loads `civicbridge_citizen_portal.network.json`, exposes allow-listed local `website_*` actions (e.g., read minimal profile, propose profile update, save scholarship). |
| **Consent & Model Controls** | `components/agent/ConsentCard`, `components/agent/ModelSettingsPanel`, `components/agent/AgentTraceSummary` | Displays pre-contact consent card (origin, network, purpose, approved fields, preview), manages BYOK provider URL/model/key strictly in browser storage, shows transparent execution trace without keys. |
| **Scholarship UI** | `components/scholarships/SchemeCard`, `EligibilityBadge`, `ConditionBreakdown`, `DocumentChecklist`, `SourceProvenanceBar`, `DisclaimerBanner` | Standardized presentation of all 10 required scholarship result fields, exact status badges, official links, `last_verified_at`, and non-approval disclaimer. |
| **Profile & Dashboard** | `components/profile/ProgressiveProfileForm`, `components/dashboard/SummaryCards`, `components/saved/SavedList` | Stepwise profile form explaining *why* each sensitive/optional field is requested; dashboard overview; personal saved checklist toggles. |

### 3.2 Scholarship Services Frontend (`apps/scholarship-services/frontend/`)

| Area | Planned Modules / Routes | Responsibility |
|---|---|---|
| **App Routes** | `/` (service overview + test assistant), `/schemes`, `/schemes/[code]`, `/eligibility-tester` | Public standalone explorer demonstrating independent usability and passing `check_site.mjs` independently of Citizen Portal. |
| **Agent Runtime Shell** | `runtime/` (reference runtime), `lib/agent-boot.ts`, `lib/site-actions.ts` | Loads `civicbridge_scholarship_services.network.json`; runs Network B standalone in visitor's browser. |
| **Catalogue Components** | `components/SchemeSearch`, `SchemeDetail`, `RuleViewer`, `ChecklistViewer`, `ProvenanceBadge` | Displays verified public scholarship data, structured rule explanations, source links, and verification timestamps. |

---

## 4. Agent Interfaces & Published Network Modules

Each website's `agent-network/` directory stores **design/build artefacts** (never secrets or backend code):

| File / Folder | Purpose | Status in This Phase |
|---|---|---|
| `<network>.hocon` | Canonical authoring source (Neuro SAN HOCON format) | Not created yet (documentation only) |
| `agent-manifest.json` | Public manifest (`networks`, `llm_router`, `allowed_peers`, `peer_policy`, `actions`, `linking`) | Not created yet |
| `<network>.network.json` | Build-time resolved data-only JSON network definition | Generated during implementation via `build_network.mjs` |
| `links.json` | Publisher-owned default bindings for named peer links | Not created yet |
| `bridge/` | `action-bridge.html`, `agent-manifest.json`, optional `bridge-actions.js` | Generated during implementation via `build_network.mjs` |

### Local Site Actions (`website_*` tools — Citizen Portal)

| Action Name | Effect | Input Purpose | Confirmation Behavior |
|---|---|---|---|
| `get_minimal_profile` | `read` | Reads non-sensitive profile summary already entered by student (or guest session) | Executes immediately (same-origin local read) |
| `suggest_profile_fields` | `read` | Identifies missing fields required to refine eligibility | Executes immediately |
| `propose_profile_update` | `write` | Updates student profile fields requested in chat | Shows user what fields change before persisting |
| `save_scholarship` | `write` | Bookmarks a scheme snapshot + checklist into saved list (auth required for server sync; local storage fallback for guests) | Shows scheme title and destination before saving |

*(No `irreversible` external submission or payment actions exist in MVP.)*

---

## 5. Internal Service Boundaries

### 5.1 Deterministic Eligibility Engine (`eligibility_engine`)

Input contract:
- `scheme_code` (or list of candidate scheme codes)
- `student_attributes` (sanitized, minimized key-value map—no PII required)

Evaluation algorithm (pure function, zero LLM calls):
1. Load active `eligibility_rules` for each requested `scheme_code` from `civicbridge_scholarships_db`, joined with `scholarship_sources`.
2. Group rules by `rule_group` (`AND` across groups; `OR` within alternative-criterion groups if tagged).
3. For each rule, inspect `student_attributes[profile_field]`:
   - If the field is absent or `null` → mark rule outcome `missing_data`.
   - Else apply deterministic operator (`eq`, `neq`, `in`, `not_in`, `gte`, `lte`, `between`, `boolean_is`, `contains_any`).
   - Record rule outcome: `satisfied` or `unmet`.
4. Aggregate scheme status:
   - Any mandatory rule `unmet` (where an alternative group cannot satisfy it) → **`not_eligible`** ("Not eligible based on known criteria").
   - Else any mandatory rule `missing_data` → **`insufficient_information`** ("Insufficient information").
   - Else all mandatory rules satisfied → **`potentially_eligible`** ("Potentially eligible").
5. Attach `rule_code`, `operator`, `expected_summary`, `provided_value_masked_or_echoed`, `source_url`, `last_verified_at`, and `exception_notes` for every evaluated condition.

> **Crucial invariant:** Unverified or inactive rules MUST NOT produce `potentially_eligible`. If a scheme has zero active mandatory rules recorded, status MUST be `insufficient_information` with an explanatory note.

### 5.2 Hybrid Retrieval Service (`retrieval_service`)

1. **Query Preprocessing:** Detect language (`en`, `gu`, `hi`), extract explicit facet filters (education level, state, category, coverage), normalize whitespace/Unicode, preserve official acronyms (e.g., `MYSY`, `NSP`, `SC`, `ST`, `SEBC`, `EBC`, `PwD`).
2. **Lexical Search (`lexical_search`):** Query `scholarship_chunks.search_vector` (`tsvector`) using PostgreSQL full-text ranking (BM25-style weighted lexical scoring across scheme title, aliases, category, and body text) filtered by active/verified status and optional facet filters.
3. **Vector Search (`vector_search`):** Embed query with configured embedding model (Gemini embedding model — dimension finalized before implementation) and run `pgvector` cosine distance search (`<=>`) over `scholarship_embeddings` matching the same model version.
4. **RRF Fusion (`rrf_fusion`):** Combine lexical rank $r_{\text{lex}}(d)$ and vector rank $r_{\text{vec}}(d)$ using:
   $$\text{RRF}(d) = \frac{1}{k + r_{\text{lex}}(d)} + \frac{1}{k + r_{\text{vec}}(d)}$$
   with default constant $k = 60$ (configurable and tunable during evaluation).
5. **Evidence Assembly:** Group top chunks back to unique `scheme_code` records, attach source provenance (`source_url`, `last_verified_at`), and truncate safely before returning.

### 5.3 Cross-Service Boundary Rule
- `retrieval_service` and `eligibility_engine` live **only** inside `apps/scholarship-services/backend/`.
- `profile_service`, `saved_service`, and `consent_service` live **only** inside `apps/citizen-portal/backend/`.
- Shared contracts in `shared/schemas/` are JSON Schemas copied or referenced at build/test time—no shared Python package import is required across production containers.

---

## 6. Request & Response Lifecycle

### 6.1 Internal FastAPI Request Lifecycle

```mermaid
flowchart LR
    REQ["HTTPS Request"] --> MW["Middleware\n(Request ID, Security Headers,\nCORS, Rate Limit)"]
    MW --> AUTH["Auth / Scope Guard\n(Guest allowed where public;\nSession/JWT or Admin Key where required)"]
    AUTH --> VAL["Pydantic Schema Validation\n(Reject extra/invalid fields -> 422)"]
    VAL --> SVC["Service Layer\n(Business Rules, Ownership,\nDB Transaction)"]
    SVC --> DB[("PostgreSQL / pgvector")]
    DB --> MAP["Response Mapper\n(Explicit DTO, No ORM Leaks,\nProvenance Attached)"]
    MAP --> LOG["Structured Audit Log\n(Redacted, Latency, Correlation ID)"]
    LOG --> RES["HTTPS JSON Response\n(or Standard Error Envelope)"]
```

### 6.2 Browser-Side Agent Turn Lifecycle

1. User submits message in Citizen Portal UI.
2. Runtime validates turn budgets (max partner calls, agent calls, depth, elapsed budget).
3. `citizen_assistant` calls configured LLM router directly from browser.
4. Tool calls are validated against JSON Schema before dispatch:
   - Local read actions execute immediately.
   - Local write actions prompt confirmation.
   - External peer-network calls pass through the consent gate **before** fetching `agent-manifest.json` or sending any query.
5. Returned partner payload is schema-validated as untrusted data; unrecognized fields, HTML/script tags, or embedded forms from partner are discarded/escaped.
6. Final message renders with structured scholarship cards, citations, verification timestamps, and non-approval disclaimer.

---

## 7. Validation Strategy

| Boundary | Mechanism | Enforcement |
|---|---|---|
| **HTTP request payloads** | Pydantic v2 models (`extra="forbid"`) | Return `422 Unprocessable Entity` with field-level details |
| **Database integrity** | PostgreSQL `CHECK`, `NOT NULL`, `UNIQUE`, foreign keys | Prevents orphan rules, invalid status enums, missing provenance |
| **Agent network artefacts** | `build_network.mjs --check`, `check_partner.mjs`, `conformance/check_site.mjs` | Blocks deployment on invalid manifest, unresolved substitutions, wildcard `sly_data`, missing CORS |
| **Tool arguments (browser runtime)** | JSON Schema per tool/action | Runtime rejects malformed arguments before dispatch |
| **Partner response payloads** | Strict runtime schema validation & output sanitization | Drops unexpected fields, escapes text, strips executable markup / partner-injected forms |
| **Curation ingestion** | URL scheme allowlist (`https://`), enum checks, mandatory `source_id` & `last_verified_at` | Prevents unverified or spoofed official URLs entering catalogue |

---

## 8. Exception Handling Strategy

All FastAPI backends return a single canonical error envelope:

| Field | Type | Description |
|---|---|---|
| `error.code` | string | Stable machine-readable code (e.g., `VALIDATION_ERROR`, `UNAUTHORIZED`, `NOT_FOUND`, `SCHEME_UNVERIFIED`, `RATE_LIMITED`, `INTERNAL_ERROR`) |
| `error.message` | string | Safe, user-friendly explanation (no stack traces, SQL, or secrets) |
| `error.details` | array/object | Optional structured field errors |
| `error.request_id` | string | Correlation ID for support/debugging |
| `error.retryable` | boolean | Indicates whether client retry is meaningful |

Exception mapping:
- Domain validation errors → `400` / `422`
- Authentication failure → `401`
- Ownership / authorisation failure → `403`
- Missing entity → `404`
- Conflict (duplicate email/scheme code) → `409`
- Rate limit exceeded → `429` (with `Retry-After`)
- Unhandled server/DB error → `500` (logged internally with traceback, sanitized externally)

---

## 9. Logging and Observability

- **Structured JSON logs** to `stdout`/`stderr` on both backends (12-factor compatible).
- **Correlation IDs:** `X-Request-ID` propagated through middleware, service calls, audit logs, and error envelopes.
- **Strict Redaction Filter:** Strips `Authorization`, `Cookie`, `Set-Cookie`, API keys (`AIza...`, `sk-...`, `otk_...`), passwords, and sensitive profile attributes before emitting logs.
- **Key Metrics (planned):** request count/latency by route (`p50`/`p95`), retrieval latency (lexical vs. vector vs. RRF), eligibility evaluations by outcome status, zero-result search rate, stale scheme count, MCP error rate, DB pool utilization.
- **Browser Runtime Transparency:** Citizen Portal displays contacted origins, agent names, consent decisions, and tool status inside the UI without exposing BYOK keys.

---

## 10. Dependency Boundaries

| Allowed | Prohibited |
|---|---|
| Frontend → same-origin FastAPI backend via HTTPS | Frontend → PostgreSQL directly |
| Browser runtime → peer `agent-manifest.json` / `.network.json` via CORS GET | Citizen Portal backend → Scholarship Services PostgreSQL |
| Browser-executed Network B → Origin B read-only MCP / bridge | Placing Python/FastAPI dependencies in `agent-network/` JSON files |
| Backend services → their own SQLAlchemy models & `db/` session | `shared/` importing FastAPI, SQLAlchemy, or React runtime code |
| LangChain (optional) inside backend retrieval/embedding helpers | LLM calls inside `eligibility_engine` |

---

## 11. Design Patterns & Rationale

| Pattern | Where Used | Rationale |
|---|---|---|
| **Ports & Adapters (Service Layer)** | FastAPI `api/` → `services/` → `db/` | Keeps HTTP transport and MCP facade decoupled from business/rule logic for easy unit testing. |
| **Specification / Rule Evaluator Pattern** | `eligibility_engine` | Models each scholarship condition as declarative data evaluated deterministically with full explanation trace. |
| **Rank Fusion Strategy (RRF)** | `retrieval_service` | Cleanly fuses heterogeneous lexical and vector rankings without tuning brittle weight scales. |
| **Snapshot / Anti-Corruption Layer** | `saved_scholarships` on Origin A | Prevents Portal DB from tightly coupling to Scholarship Services DB while preserving source timestamps. |
| **Fail-Closed Policy Gate** | Consent UI, `sly_data` allow rules, MCP read-only registry | Rejects unapproved origins, malformed schemas, and unsafe writes by default. |
| **Guest-First Progressive Disclosure** | Profile & Chat UX | Minimizes sensitive data collection and supports unauthenticated Open Agentic Web conformance checks. |

---

## Related Documents

- [High-Level Design (HLD)](HLD.md)
- [Agent Architecture](agent-architecture.md)
- [Database Design](database-design.md)
- [API Design](../api/api-design.md)
- [Security Architecture](security-architecture.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
