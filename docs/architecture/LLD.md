# CivicBridge — Low-Level Design (LLD)

> **Status:** Planned component design synchronized with ACP v1.0 (documentation phase — no application code implemented; live conformance testing NOT TESTED)
>
> **Related HLD:** [HLD.md](HLD.md)
>
> **Authoritative sources:** [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md), [agentic-web-conformance.md](agentic-web-conformance.md), [database-design.md](database-design.md)
>
> **Preserved Repository Layout:** `apps/citizen-portal/`, `apps/scholarship-services/`, `shared/`, `docs/`

This document details module boundaries, package layouts, interfaces, request/response lifecycles, validation, error handling, logging, and dependency rules for both independently deployable applications without generating implementation code.

---

## 1. Detailed Component Breakdown

```mermaid
flowchart TB
    subgraph CP["apps/citizen-portal/"]
        CP_AN["agent-network/\nSource HOCON, agent-manifest.json,\nagent-mcp.json, optional links.json,\ngenerated .network.json, bridge/"]
        CP_FE["frontend/\nNext.js App Router, i18n (en/gu/hi),\nUnmodified Browser Runtime, onConsent UI,\nTrusted Types (agentify-website),\nProfile/Dashboard/Saved Pages"]
        CP_BE["backend/app/\napi/ -> services/ -> models/ -> db/\nschemas/ | core/ | agents/ (helpers only)"]
        CP_FE -->|"HTTPS JSON (same-origin)"| CP_BE
        CP_FE -->|"Loads static artefacts"| CP_AN
    end

    subgraph SS["apps/scholarship-services/"]
        SS_AN["agent-network/\nSource HOCON, agent-manifest.json,\nagent-mcp.json, optional links.json,\ngenerated .network.json, bridge/"]
        SS_FE["frontend/\nNext.js Standalone Explorer & Test Chat\n(mounts Network B browser runtime)"]
        SS_BE["backend/app/\napi/ (REST + planned /mcp facade) ->\nservices/ (retrieval, rule_engine, documents, curation)\n-> models/ -> db/ | schemas/ | core/ | agents/ (helpers only)"]
        SS_FE -->|"HTTPS JSON (same-origin)"| SS_BE
        SS_FE -->|"Loads static artefacts"| SS_AN
    end

    subgraph SH["shared/ (Design-Time Only, Zero Runtime Coupling)"]
        SH_SC["schemas/\nCanonical JSON Schemas for\nscheme summaries, eligibility results,\ndocument checklists, application steps,\nerror envelopes"]
        SH_CM["common/\nConstants (enums, status codes,\nprovisional income_band intervals,\nerror codes, language tags)"]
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
| `core/` | `config`, `security`, `csrf`, `logging`, `exceptions`, `rate_limit`, `cors` | Typed environment settings, Argon2id password hashing, opaque token hashing (SHA-256 `token_hash` and `csrf_token_hash` only — **never** store raw session or CSRF tokens), CSRF synchronizer validation (`X-CSRF-Token` + `Origin`/`Sec-Fetch-Site`), redacted structured JSON logging, domain exceptions, rate limiter config, strict CORS policy. |
| `db/` | `session`, `base`, `migrations/` | Async SQLAlchemy engine/session factory for `civicbridge_portal_db`, Alembic migration scripts, connection pooling and readiness probe (`SELECT 1`). |
| `models/` | `user`, `user_session`, `student_profile`, `saved_scholarship`, `checklist_item`, `consent_record`, `audit_log` | SQLAlchemy ORM models matching [database-design.md](database-design.md) §3. |
| `schemas/` | `auth`, `profile`, `saved`, `checklist`, `consent`, `llm_proxy` *(optional)*, `common` | Pydantic v2 DTOs (`extra="forbid"`), canonical error envelope, pagination models, provisional `income_band` enum. |
| `services/` | `auth_service`, `session_service`, `profile_service`, `saved_service`, `consent_service`, `audit_service`, `llm_proxy_service` *(optional)* | Opaque DB-backed session creation/rotation/revocation (`user_sessions`), guest cookie `session_hash` minting, guest-to-account migration, profile clearing/minimisation, idempotent saved snapshots (`201 Created` / `200 OK`), append-only consent revocation (`ON DELETE RESTRICT`, cross-row transaction checks), optional `publisher_funded` proxy (never forwards browser `Authorization`). |
| `agents/` | `payload_sanitizer`, `contract_validator` | Deterministic helper logic to verify minimal payload schemas (incl. ≤ 140-char `requestText` budget) and validate structured partner responses returned from browser flows (does **not** run agent loops server-side). |
| `api/` | `router`, `dependencies`, `v1/auth`, `v1/profile`, `v1/saved`, `v1/consent`, `v1/llm` *(optional)*, `v1/health` | FastAPI routers mapping HTTP requests/responses to services (see [api-design.md](../api/api-design.md)). |

### 2.2 Scholarship Services Backend (`apps/scholarship-services/backend/app/`)

| Package | Planned Modules | Responsibility |
|---|---|---|
| `core/` | `config`, `security`, `logging`, `exceptions`, `rate_limit`, `cors` | Settings (`SCHOLARSHIPS_PUBLIC_URL`, DB URL, embedding config, admin RBAC auth, MCP CORS origins/headers), structured redacted logging, error handlers. |
| `db/` | `session`, `base`, `migrations/` | SQLAlchemy session factory for `civicbridge_scholarships_db` (`vector` and optional `pg_trgm` checks), Alembic migrations, health/readiness probes. |
| `models/` | `source`, `scheme`, `eligibility_rule_group`, `eligibility_rule`, `document`, `chunk`, `embedding`, `service_audit_log` | ORM models matching [database-design.md](database-design.md) §4 (including `UNIQUE (id, scheme_id)` on `eligibility_rule_groups` and composite FK on `eligibility_rules`). |
| `schemas/` | `scheme`, `search`, `eligibility`, `document`, `source`, `mcp`, `common` | Pydantic v2 DTOs aligned with `shared/schemas/`, strict input validation (`top_k` `1..20`, default `10`), `verification_status` / `is_stale`, structured `application_steps[]`, canonical `income_band`. |
| `services/` | `retrieval_service`, `lexical_search`, `vector_search`, `rrf_fusion`, `embedding_service`, `eligibility_engine`, `income_interval`, `document_service`, `scheme_service`, `curation_service`, `audit_service` | Hybrid retrieval (`ts_rank_cd` BM25-like approximation + `pgvector` cosine + RRF with Unicode NFC normalization), deterministic rule-group evaluator & interval comparator, structured checklist/steps builder, RBAC-protected curation lifecycle & soft-archive. |
| `agents/` | `mcp_tool_registry`, `output_formatter` | Read-only MCP (`2025-06-18`) tool schemas and output sanitization wrappers exposing `search_scholarships`, `get_scheme_details`, `evaluate_eligibility`, and `get_document_checklist` without leaking secrets or internal fields. |
| `api/` | `router`, `dependencies`, `v1/scholarships`, `v1/eligibility`, `v1/documents`, `v1/admin/curation`, `v1/health`, `mcp_endpoint` | FastAPI REST routes for the standalone frontend & curation, plus the planned CORS-enabled, no-redirect read-only `/mcp` transport facade (`POST`/`OPTIONS`). |

---

## 3. Frontend Component Structure

### 3.1 Citizen Portal Frontend (`apps/citizen-portal/frontend/`)

| Area | Planned Modules / Routes | Responsibility |
|---|---|---|
| **App Routes** | `/` (landing + chat entry), `/chat`, `/dashboard`, `/profile`, `/scholarships/[code]`, `/saved`, `/settings/models` | Next.js App Router pages. `/` and `/chat` remain accessible in **guest mode** without a login wall so Open Agentic Web conformance (`P1 page.runs`) is never blocked. |
| **Layout & i18n** | `components/layout/`, `i18n/` (`en.json`, `gu.json`, `hi.json`), `LanguageSwitcher` | Responsive shell, keyboard navigation, accessible contrast, locale persistence (default `en`, supports `gu` and `hi`). |
| **Agent Runtime Shell** | `runtime/` (**copied verbatim** — never modified), `lib/agent-boot.ts`, `lib/site-actions.ts`, `lib/html-guard.ts` | Loads `civicbridge_citizen_portal.network.json`, registers local `website_*` actions (incl. `website_list_known_services`), wires `engine.onConsent`, enforces UI-layer suppression of partner-supplied CRUSE forms, uses `trustedHtml` from `runtime/trusted-types.js` via **one canonical module URL without `?v=` query** (`trusted-types agentify-website`). |
| **Worker & CSP Config** | Static host / proxy header config | Serves `/runtime/sandbox-worker.js` with exact CSP (`default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'`); applies Option A strict `connect-src` allowlist (see [security-architecture.md](security-architecture.md) §6.3). |
| **Consent & Model Controls** | `components/agent/PreDelegationReview`, `components/agent/ConsentCard`, `components/agent/ModelSettingsPanel`, `components/agent/AgentTraceSummary` | Runs pre-delegation field review outside `runtime/`, renders `engine.onConsent` (`allow` / `always` / `decline`, showing concise ≤ 140-char `requestText`), manages Direct BYOK settings (noting Option A supported providers) and displays transparent execution trace without keys; adds exact `data-agent-check` marks (`key`, `key-save`, `input`, `send`, `start`). |
| **Scholarship UI** | `components/scholarships/SchemeCard`, `EligibilityBadge`, `ConditionBreakdown`, `DocumentChecklist`, `ApplicationSteps`, `SourceProvenanceBar`, `StalenessBadge`, `DisclaimerBanner` | Standardized presentation of all 10 required scholarship result fields, exact status badges, structured `application_steps`, `is_stale` / `verification_status`, official links, `last_verified_at`, and non-approval disclaimer. |
| **Profile & Dashboard** | `components/profile/ProgressiveProfileForm`, `components/dashboard/SummaryCards`, `components/saved/SavedList`, `components/auth/GuestMigrationPrompt` | Stepwise profile form explaining *why* each sensitive/optional field is requested (offering exact income or provisional `income_band`, plus clear-profile action); dashboard powered by `saved_scholarships` snapshots; personal saved checklist toggles; optional guest-to-account migration after login. |

### 3.2 Scholarship Services Frontend (`apps/scholarship-services/frontend/`)

| Area | Planned Modules / Routes | Responsibility |
|---|---|---|
| **App Routes** | `/` (service overview + test assistant), `/schemes`, `/schemes/[code]`, `/eligibility-tester` | Public standalone explorer demonstrating independent usability and independent `check_site.mjs` readiness. |
| **Agent Runtime Shell** | `runtime/` (copied verbatim), `lib/agent-boot.ts`, `lib/site-actions.ts` | Loads `civicbridge_scholarship_services.network.json`; runs Network B standalone in visitor's browser with `data-agent-check` marks and `sandbox-worker.js` CSP. |
| **Catalogue Components** | `components/SchemeSearch`, `SchemeDetail`, `RuleViewer`, `ChecklistViewer`, `ApplicationSteps`, `ProvenanceBadge`, `StalenessBadge` | Displays verified public scholarship data, rule-group explanations, structured `application_steps`, source links, and verification timestamps. |

---

## 4. Agent Interfaces & Published Network Modules

Each website's `agent-network/` directory stores **design/build artefacts** (never secrets or backend code):

| File / Folder | Purpose | Status in This Phase |
|---|---|---|
| `<network>.hocon` | Canonical authoring source (Neuro SAN HOCON format) | Not created yet (documentation only) |
| `agent-manifest.json` | Public manifest (`networks`, `llm_router`, `allowed_peers`, `peer_policy`, `actions`, `linking.exports[].aliases`, `linking.imports: []`) | Not created yet |
| `<network>.network.json` | Build-time resolved data-only JSON network definition (`partner_rules`, `link_labels`, `sly_data: false`) | Generated during implementation via `build_network.mjs` |
| `agent-mcp.json` | Discovery metadata (`available: false` until live `/mcp` is verified) | Generated during implementation via `build_network.mjs` |
| `links.json` | Empty/omitted for fixed peer strategy (no undeclared symbolic bindings; no `link_slots`) | Not created yet |
| `bridge/` | `action-bridge.html`, `agent-manifest.json`, optional `bridge-actions.js` | Generated during implementation via `build_network.mjs` |

### Local Site Actions (`website_*` tools — Citizen Portal)

| Action Name | Effect | Input Purpose | Confirmation Behavior |
|---|---|---|---|
| `list_known_services` | `read` | Returns CivicBridge's reviewed local registry of known scholarship agent networks for `service_discovery_agent` | Executes immediately (same-origin local read; zero network traffic to external origins) |
| `get_minimal_profile` | `read` | Reads non-sensitive profile summary already entered by student (or guest session) | Executes immediately (same-origin local read) |
| `suggest_profile_fields` | `read` | Identifies missing fields required to refine eligibility | Executes immediately |
| `propose_profile_update` | `write` | Updates student profile fields requested in chat | **Explicit app-code confirmation gate** (see note below) before persisting |
| `save_scholarship` | `write` | Bookmarks a scheme snapshot + checklist into `saved_scholarships` (idempotent `201`/`200`; local storage fallback for guests) | **Explicit app-code confirmation gate** (see note below) before saving |

> **Important `effect: "write"` confirmation requirement (`[SPEC / bundle_and_hosting.md]`):** In the unmodified reference runtime, local `effect: "write"` actions **execute immediately** without the runtime's built-in confirmation dialog—only `effect: "irreversible"` triggers the runtime's native dialog. Therefore, Citizen Portal **MUST** enforce explicit confirmation inside its own action handler/UI code for `propose_profile_update` and `save_scholarship` (or reclassify them as `effect: "irreversible"` if the runtime-owned dialog is desired) so no profile mutation or save occurs silently (`P4`). No automatic government submission or payment actions exist in MVP.

---

## 5. Internal Service Boundaries

### 5.1 Deterministic Eligibility Engine (`eligibility_engine`)

Input contract:
- `scheme_code` (or list of 1–20 candidate scheme codes)
- `student_attributes` (sanitized, minimized map: optional `annual_family_income`, optional canonical provisional `income_band`, plus allow-listed attributes from [database-design.md](database-design.md) §7.2)

Evaluation algorithm (pure Python function, zero LLM calls):
1. Load active `eligibility_rule_groups` and active `eligibility_rules` (joined via mandatory composite FK `(rule_group_id, scheme_id)`) and `scholarship_sources` for each requested `scheme_code`.
2. **Zero-rule safeguard:** If a scheme has zero active mandatory groups/rules, return **`insufficient_information`** with an explanatory note.
3. **Income precedence & contradiction handling:**
   - If `annual_family_income` (exact numeric value) is provided, it **takes precedence** over `income_band`.
   - If both `annual_family_income` and `income_band` are provided and disagree (exact value falls outside the declared half-open `[L, U)` band), flag contradiction (`insufficient_information` with explanation at evaluation; `422` at profile update).
4. **Canonical provisional `income_band` intervals (INR/year, half-open `[L, U)`):**
   - `below_1_lakh`: `[0, 100000)`
   - `1_to_2_lakh`: `[100000, 200000)`
   - `2_to_3_lakh`: `[200000, 300000)`
   - `3_to_6_lakh`: `[300000, 600000)`
   - `6_to_8_lakh`: `[600000, 800000)`
   - `8_to_10_lakh`: `[800000, 1000000)`
   - `above_10_lakh`: `[1000000, +infinity)`
   *(Provisional `[DESIGN]` defaults—validate exact Gujarat/central thresholds during scheme curation.)*
5. **Deterministic rule evaluation (`eq`, `neq`, `in`, `not_in`, `gt`, `gte`, `lt`, `lte`, `between`, `boolean_is`, `contains_any`):**
   - Missing/`null` attribute → `missing_data`.
   - For numeric rules evaluated against an `income_band` interval `I = [L, U)` and threshold `T` (or closed range `[A, B]`):
     - `lte` (`x <= T`): `U <= T` → `satisfied`; `L > T` → `unmet`; `L <= T < U` → `insufficient_information`.
     - `lt` (`x < T`): `U <= T` → `satisfied`; `L >= T` → `unmet`; `L < T < U` → `insufficient_information`.
     - `gte` (`x >= T`): `L >= T` → `satisfied`; `U <= T` → `unmet`; `L < T < U` → `insufficient_information`.
     - `gt` (`x > T`): `L > T` → `satisfied`; `U <= T` → `unmet`; `L <= T < U` → `insufficient_information`.
     - `between` (`A <= x <= B`): `L >= A` and `U <= B` → `satisfied`; `U <= A` or `L > B` → `unmet`; partial overlap → `insufficient_information`.
6. **`ALL_OF` / `ANY_OF` group evaluation (single combinator per `eligibility_rule_groups` row):**
   - `all_of`: any mandatory `unmet` → group `unmet`; else any mandatory `missing_data` → group `missing_data`; else `satisfied`.
   - `any_of`: any rule `satisfied` → group `satisfied`; else any rule `missing_data` → group `missing_data`; else all rules `unmet` → group `unmet`.
7. **Scheme aggregation across mandatory groups (`AND`):**
   - Any mandatory group `unmet` → **`not_eligible`** ("Not eligible based on known criteria").
   - Else any mandatory group `missing_data` → **`insufficient_information`** ("Insufficient information").
   - Else all mandatory groups `satisfied` → **`potentially_eligible`** ("Potentially eligible").
8. Attach `rule_code`, `group_code`, `operator`, `expected_summary`, `provided_value`, `income_evaluation_note` (when applicable), `source_url`, `last_verified_at`, and `exception_notes`.

### 5.2 Hybrid Retrieval Service (`retrieval_service`)

1. **Query Preprocessing:** Detect language (`en`, `gu`, `hi`), apply **Unicode NFC normalization** (matching ingestion), extract explicit facet filters, preserve official acronyms (`MYSY`, `NSP`, `SC`, `ST`, `SEBC`, `EBC`, `PwD`).
2. **Lexical Search (`lexical_search`):** Query `scholarship_chunks.search_vector` (`'english'` dictionary for `en`; **`'simple'` dictionary** for `gu`/`hi`, optionally supplemented with `pg_trgm` GIN fuzzy matching) using PostgreSQL `ts_rank_cd`.
   - **Accuracy note:** `ts_rank_cd` is a **BM25-like lexical approximation, NOT true Okapi BM25** (no corpus IDF saturation or `k1`/`b` length normalization). True Okapi BM25 remains a possible future retrieval upgrade after benchmarking.
3. **Vector Search (`vector_search`):** Embed query with the finally selected embedding model (**model ID and dimension undecided** — respect `pgvector` HNSW limits: 2,000 dims for `vector`, 4,000 dims for `halfvec`) and run cosine distance search over `scholarship_embeddings` matching the same `embedding_model` and `embedding_version`.
4. **RRF Fusion (`rrf_fusion`):** Combine lexical rank $r_{\text{lex}}(d)$ and vector rank $r_{\text{vec}}(d)$ using:
   $$\text{RRF}(d) = \frac{1}{k + r_{\text{lex}}(d)} + \frac{1}{k + r_{\text{vec}}(d)}$$
   with default constant $k = 60$ (configurable and tunable during evaluation).
5. **Evidence Assembly:** Group top chunks back to unique `scheme_code` records, enforce `top_k` bounds (default `10`, min `1`, max `20`), attach `verification_status`, `is_stale`, `source_url`, and `last_verified_at`.

### 5.3 Cross-Service Boundary Rule & Shared Packaging Strategy
- `retrieval_service` and `eligibility_engine` live **only** inside `apps/scholarship-services/backend/`.
- `auth_service`, `session_service`, `profile_service`, `saved_service`, and `consent_service` live **only** inside `apps/citizen-portal/backend/`.
- **Approved shared package strategy — Build-context copy per backend:**
  1. `shared/common/` and `shared/schemas/` remain in the monorepo as the single source of canonical enums, constants, and schemas.
  2. Each backend Docker build context MUST include the required `shared/common/` and `shared/schemas/` directories (e.g., copying them into the image at build time).
  3. Each backend installs and packages these shared modules independently inside its own image and runtime environment.
  4. Citizen Portal and Scholarship Services remain completely independently deployable with zero runtime coupling.
  5. Do **not** introduce a private Python package registry (e.g., private PyPI).
  6. Do **not** use an editable local package as the deployment strategy.

---

## 6. Request & Response Lifecycle

### 6.1 Internal FastAPI Request Lifecycle

```mermaid
flowchart LR
    REQ["HTTPS Request"] --> MW["Middleware\n(Request ID, Security Headers,\nCORS, Rate Limit)"]
    MW --> AUTH["Auth / CSRF / Scope Guard\n(Guest allowed where public;\nOpaque user_sessions cookie + X-CSRF-Token;\nor Admin RBAC where required)"]
    AUTH --> VAL["Pydantic v2 Validation\n(extra='forbid' -> 422)"]
    VAL --> SVC["Service Layer\n(Business Rules, Ownership,\nCross-Row Transactions)"]
    SVC --> DB[("PostgreSQL / pgvector")]
    DB --> MAP["Response Mapper\n(Explicit DTO, No ORM Leaks,\nProvenance & is_stale Attached)"]
    MAP --> LOG["Structured Audit Log\n(Redacted, Latency, Correlation ID)"]
    LOG --> RES["HTTPS JSON Response\n(or Standard Error Envelope)"]
```

### 6.2 Browser-Side Agent Turn Lifecycle

1. User submits message in Citizen Portal UI.
2. Unmodified runtime validates turn budgets (max 4 partner calls, 1 per distinct partner, 24 agent calls, 90 s start budget, depth ≤ 5).
3. `citizen_assistant` calls configured LLM router (Direct BYOK under Option A `connect-src` allowlist, or optional `publisher_funded` proxy with no `Authorization` header).
4. Tool calls are validated against JSON Schema before dispatch:
   - Local read actions (`website_list_known_services`, `website_get_minimal_profile`, `website_suggest_profile_fields`) execute immediately.
   - Local write actions (`website_propose_profile_update`, `website_save_scholarship`) pass through explicit app-code confirmation.
   - Cross-origin peer call (`request_coordinator` → `https://<origin-b>/civicbridge_scholarship_services`) runs CivicBridge's **pre-delegation review UI**, formats concise `requestText` ≤ 140 chars, logs decision via `POST /api/v1/consent` (server-issued `session_hash`), and invokes the runtime's **`engine.onConsent`** (`allow` / `always` / `decline`) **before** fetching `agent-manifest.json`.
5. Returned partner payload is validated as untrusted data; `partner_rules` and UI-layer guards suppress partner-supplied CRUSE forms; any allowed HTML rendering passes through single-URL `trustedHtml` (`agentify-website`).
6. Final message renders with structured scholarship cards, `application_steps`, `is_stale` badges, citations, verification timestamps, and non-approval disclaimer.

---

## 7. Validation Strategy

| Boundary | Mechanism | Enforcement |
|---|---|---|
| **HTTP request payloads** | Pydantic v2 models (`extra="forbid"`) | Return `422 Unprocessable Entity` with field-level details (rejects disallowed PII and forged `session_hash`) |
| **Database integrity** | PostgreSQL `CHECK` (`cardinality(...) >= 1`, `income_band`, `deadline_status`, localized JSONB keys), `UNIQUE (id, scheme_id)`, composite FK on `eligibility_rules`, `ON DELETE RESTRICT` + partial unique index on `consent_records` | Structural integrity enforced unconditionally by PostgreSQL |
| **Cross-row invariants** | Service-layer database transactions (consent revocation referencing an existing `approved` row with matching `session_hash`, `destination_origin`, `destination_network`, `user_id`) | Rejected atomically before commit; never misrepresented as simple `CHECK` constraints |
| **Agent network artefacts** | `build_network.mjs --check`, `check_partner.mjs`, `conformance/check_site.mjs` | Blocks deployment on invalid manifest, unresolved substitutions, wildcard `sly_data`, undeclared `links.json` bindings, missing CORS, or embedded secrets |
| **Tool arguments (browser runtime)** | JSON Schema per tool/action | Runtime rejects malformed arguments before dispatch |
| **Partner response payloads** | Strict runtime schema validation, `partner_rules`, UI-layer form suppression | Drops unexpected fields, escapes text, strips executable markup / partner-injected forms |
| **Curation ingestion** | URL scheme allowlist (`https://`), enum checks, mandatory `source_id` & `last_verified_at`, Unicode NFC normalization | Prevents unverified or spoofed official URLs entering catalogue |

---

## 8. Exception Handling Strategy

All FastAPI backends return a single canonical error envelope:

| Field | Type | Description |
|---|---|---|
| `error.code` | string | Stable machine-readable code (e.g., `VALIDATION_ERROR`, `UNAUTHORIZED`, `CSRF_INVALID`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `SCHEME_UNVERIFIED`, `RATE_LIMITED`, `INTERNAL_ERROR`) |
| `error.message` | string | Safe, user-friendly explanation (no stack traces, SQL, or secrets) |
| `error.details` | array/object | Optional structured field errors |
| `error.request_id` | string | Correlation ID for support/debugging |
| `error.retryable` | boolean | Indicates whether client retry is meaningful |

Exception mapping:
- Domain validation errors → `400` / `422`
- Authentication failure (missing/expired/revoked `user_sessions` row) → `401`
- Ownership / CSRF / RBAC failure → `403`
- Missing entity → `404`
- Conflict (e.g., duplicate account email, already-revoked consent) → `409`
- Rate limit exceeded → `429` (with `Retry-After`)
- Unhandled server/DB error → `500` (logged internally with traceback, sanitized externally)

*(Note: optional `POST /api/v1/llm/chat/completions` returns `text/plain` quota/error messages with CORS headers on `4xx`/`5xx` per reference runtime `publisher_funded` contract.)*

---

## 9. Logging and Observability

- **Structured JSON logs** to `stdout`/`stderr` on both backends (12-factor compatible).
- **Correlation IDs:** `X-Request-ID` propagated through middleware, service calls, audit logs, and error envelopes.
- **Strict Redaction Filter:** Strips `Authorization`, `Cookie`, `Set-Cookie`, `X-CSRF-Token`, session tokens, API keys (`AIza...`, `sk-...`, `otk_...`), passwords, and sensitive profile values before emitting logs.
- **Key Metrics (planned):** request count/latency by route (`p50`/`p95`), retrieval latency (lexical vs. vector vs. RRF), eligibility evaluations by outcome status, zero-result search rate, stale scheme count, MCP error rate, DB pool utilization.
- **Browser Runtime Transparency:** Citizen Portal displays contacted origins, agent names, consent decisions, and tool status inside the UI without exposing BYOK keys.

---

## 10. Dependency Boundaries

| Allowed | Prohibited |
|---|---|
| Frontend → same-origin FastAPI backend via HTTPS | Frontend → PostgreSQL directly |
| Browser runtime → peer `agent-manifest.json` / `.network.json` via CORS GET | Citizen Portal backend → Scholarship Services PostgreSQL |
| Browser-executed Network B → `https://<origin-b>/mcp` (or `bridge-actions.js`) with `Mcp-Session-Id` only | Sending user auth cookies, session tokens, or BYOK keys to `/mcp` or Origin B |
| Backend services → their own SQLAlchemy models & `db/` session | Modifying/patching upstream `runtime/` files |
| LangChain (optional) inside backend retrieval/embedding helpers | LLM calls inside `eligibility_engine` |

---

## 11. Design Patterns & Rationale

| Pattern | Where Used | Rationale |
|---|---|---|
| **Ports & Adapters (Service Layer)** | FastAPI `api/` → `services/` → `db/` | Keeps HTTP transport and planned MCP facade decoupled from business/rule logic for unit testing. |
| **Specification / Normalized Rule-Group Evaluator** | `eligibility_engine` | Prevents mixed `all_of`/`any_of` inside one group; evaluates intervals deterministically with full explanation trace. |
| **Rank Fusion Strategy (RRF)** | `retrieval_service` | Cleanly fuses heterogeneous lexical and vector rankings without tuning brittle weight scales. |
| **Snapshot / Anti-Corruption Layer** | `saved_scholarships` on Origin A | Powers dashboard deadlines & checklists independently of Origin B DB while retaining `source_verified_at`. |
| **Append-Only Audit Log** | `consent_records` (`ON DELETE RESTRICT`) | Preserves immutable proof of approval and revocation history. |
| **Fail-Closed Policy Gate** | `engine.onConsent`, `sly_data: false`, `peer_policy: closed`, Option A `connect-src` | Rejects unapproved origins, malformed schemas, and unsafe writes by default. |
| **Guest-First Progressive Disclosure** | Profile & Chat UX | Minimizes sensitive data collection and supports unauthenticated Open Agentic Web conformance checks (`P1`). |

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [High-Level Design (HLD)](HLD.md)
- [Agent Architecture](agent-architecture.md)
- [Database Design](database-design.md)
- [API Design](../api/api-design.md)
- [Security Architecture](security-architecture.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
