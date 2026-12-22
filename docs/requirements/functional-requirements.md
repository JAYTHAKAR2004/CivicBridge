# CivicBridge — Functional Requirements

> **Status:** Approved MVP specification baseline synchronized with ACP v1.0 (documentation phase — no application code implemented; live conformance testing NOT TESTED)
>
> **Authoritative sources:** [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md), [agentic-web-conformance.md](../architecture/agentic-web-conformance.md), [database-design.md](../architecture/database-design.md)
>
> **Target audience:** Undergraduate (UG) and Postgraduate (PG) students studying in Gujarat, India
>
> **Coverage:** Gujarat state government scholarships and selected central government scholarships accessible to eligible students in Gujarat (merit-based, means-based, category-specific, and special schemes including disability-related and gender-specific schemes).

---

## 1. Product Scope

### In Scope (MVP)
- Progressive student profile collection (guest-first + optional account sync, full profile clearing, and guest-to-account migration).
- Natural-language and profile-assisted scholarship discovery.
- Deterministic eligibility assessment with transparent rule-group and interval-level explanations.
- Scheme-specific document checklists, structured application steps, and official application portal guidance.
- English (`en`), Gujarati (`gu`), and Hindi (`hi`) interface and explanation support.
- AI chat interface (unmodified browser-executed agent network) and student dashboard (powered by saved snapshots).
- Saved scholarship snapshots (`201 Created` / `200 OK` idempotent) and personal document checklist tracking.
- Two independently deployable Open Agentic Web websites with pre-delegation review, `engine.onConsent`, append-only consent revocation, and consent-controlled cross-network invocation.

### Out of Scope (MVP)
- Automatic scholarship application submission.
- Uploading documents to government portals.
- Payment processing.
- Guaranteed eligibility or official scholarship approval claims.
- Nationwide coverage of every Indian state scheme.
- Live government application status tracking.
- Unattended background execution after the browser tab closes.
- Transparent BYOK forwarding proxy (deferred).

---

## 2. Actors & Use Cases

| Actor | Description | Primary Use Cases |
|---|---|---|
| **Guest Student** | Visitor using the Citizen Portal without creating an account | Explore AI chat, build session-scoped profile, grant/revoke consent (`session_hash` server-issued), discover schemes, check eligibility, view document checklists |
| **Registered Student** | Authenticated student with an optional Citizen Portal account (`user_sessions`) | All guest capabilities + optional guest-to-account migration, persist/clear profile, save scholarship snapshots, track document checklists, view/revoke consent history |
| **Scholarship Data Curator / Admin** | Authorized administrator (RBAC) maintaining the Scholarship Services catalogue | Register official sources, create/verify/soft-archive schemes, author `eligibility_rule_groups` and `eligibility_rules`, manage document checklists and `application_steps`, review audit logs |
| **External Agent Caller** | Another conforming Open Agentic Web website or conformance checker | Discover Network A or Network B via `agent-manifest.json`, fetch `.network.json`, invoke published agents with visitor consent |

---

## 3. Detailed Functional Requirements (`FR-01` – `FR-18`)

*(Requirement IDs `FR-01`–`FR-12` preserve exact numbering from the root [README.md](../../README.md).)*

### FR-01: Progressive Student Profile
- **Priority:** Must | **Component:** Citizen Portal UI, Backend (`profile_service`), `student_profiles`
- **Preconditions:** Student opens profile page or begins scholarship chat.
- **Main workflow:** Student enters basic attributes first (study state, education level `ug`/`pg`, course). Additional attributes (institution type, percentage, exact `annual_family_income` or provisional canonical `income_band`, category, gender, disability status) are requested **only when a candidate scheme requires them**, accompanied by an explanation of *why* the field is needed.
- **Alternate workflow:** Student skips optional/sensitive fields → eligibility assessment returns `insufficient_information` for rules needing those fields. Student may remove a single field (`DELETE /api/v1/profile/fields/{field_name}`) or **clear their entire profile while keeping their account** (`DELETE /api/v1/profile`, idempotent `200 OK`).
- **Error scenarios:** Out-of-range values, contradictory `annual_family_income` + `income_band`, or disallowed PII (e.g., `aadhaar_number`) return `422`; unauthorized/missing CSRF requests return `401`/`403`.
- **Acceptance criteria:** Students can create, update, skip optional fields, delete single fields, and clear their entire profile; provisional `income_band` enum keys are labeled as provisional until curated thresholds are validated; system never requests Aadhaar, PAN, bank numbers, or ID scans.

### FR-02: Scholarship Discovery
- **Priority:** Must | **Component:** Network A → Network B (`scholarship_discovery_agent`), `retrieval_service`
- **Preconditions:** Student submits a natural-language query or triggers search from dashboard.
- **Main workflow:** System applies Unicode NFC normalization and executes hybrid retrieval (`ts_rank_cd` BM25-like lexical approximation + `pgvector` semantic + RRF) across active, verified schemes using query text (`2..1000` chars), `top_k` (**default `10`, min `1`, max `20`**), and optional facet filters (`coverage`, `education_levels`, `categories`, `include_stale` default `false`).
- **Alternate workflow:** Zero exact matches → system suggests relaxing filters or broadening keywords without fabricating schemes.
- **Error scenarios:** Retrieval service error returns a structured recoverable error message (never guessed schemes).
- **Acceptance criteria:** Returns ranked verified schemes relevant to UG/PG students in Gujarat across merit, means, category-specific, and special schemes.

### FR-03: Grounded Scholarship Details, Verification & Staleness
- **Priority:** Must | **Component:** `scholarship_schemes`, `scholarship_sources`, UI `SchemeCard`, `StalenessBadge`
- **Preconditions:** One or more schemes returned from discovery or direct lookup.
- **Main workflow:** Every displayed scholarship result includes all required fields when known: **scheme name**, **provider**, **financial benefits**, **eligibility status**, **eligibility explanation**, **required documents**, **application deadline** (if officially published), **official application URL**, **source reference**, and **last verification date**, plus **`verification_status`**, **`is_stale`**, and optional **`staleness_warning`**.
- **Alternate workflow:** Unpublished deadline → explicitly labelled `"Not officially published"` (`deadline_status: "not_published"`); stale record (e.g., > 90 days since verification) → displays staleness warning badge.
- **Error scenarios:** Missing/unknown `scheme_code` returns `404`.
- **Acceptance criteria:** Zero fabricated deadlines, benefits, or URLs; every factual claim traces to an `https://` official source, `verification_status`, `is_stale`, and `last_verified_at`.

### FR-04: Deterministic Eligibility Assessment
- **Priority:** Must | **Component:** `eligibility_assessment_agent`, `eligibility_engine`, `eligibility_rule_groups`, `eligibility_rules`
- **Preconditions:** Valid candidate `scheme_code` (1–20 schemes) and optional minimized student attributes.
- **Main workflow:** Pure Python rule engine evaluates normalized `eligibility_rule_groups` (`all_of` / `any_of`, composite FK enforced) and active `eligibility_rules` (`eq`, `neq`, `in`, `not_in`, `gt`, `gte`, `lt`, `lte`, `between`, `boolean_is`, `contains_any`), applying exact `annual_family_income` precedence or provisional half-open `income_band` `[L, U)` intervals, and assigns strictly one status:
  - `potentially_eligible` — **Potentially eligible**
  - `not_eligible` — **Not eligible based on known criteria**
  - `insufficient_information` — **Insufficient information**
- **Alternate workflow:** Scheme has zero active mandatory rules, or a supplied `income_band` overlaps a numeric threshold, or exact income contradicts declared band → returns `insufficient_information` with explanatory note (`income_evaluation_note`).
- **Error scenarios:** Invalid attribute type or unknown `income_band` returns `422`.
- **Acceptance criteria:** Identical inputs always yield identical statuses; LLM cannot alter or override rule-engine statuses; UI never claims official approval.

### FR-05: Eligibility Explanation
- **Priority:** Must | **Component:** `eligibility_engine`, `eligibility_assessment_agent`, `citizen_assistant`, `ConditionBreakdown`
- **Preconditions:** Completed deterministic evaluation (`FR-04`).
- **Main workflow:** System lists every evaluated condition (with `group_code` and `rule_code`) grouped by outcome (`satisfied`, `unmet`, `missing_data`), explains the rule requirement in plain language, explains any overlapping `income_band` threshold, and attaches rule-level official source links and exception notes.
- **Alternate workflow:** Student clicks prompt to supply a missing attribute or exact income → profile updates (with confirmation) and re-evaluates deterministically.
- **Error scenarios:** Unavailable translation falls back to verified source wording with notice.
- **Acceptance criteria:** Student can see exact satisfied, failed, and missing criteria for every assessed scheme alongside a non-approval disclaimer.

### FR-06: Scheme-Specific Document Guidance
- **Priority:** Must | **Component:** `document_guidance_agent`, `document_service`, `scholarship_documents`
- **Preconditions:** Valid `scheme_code`.
- **Main workflow:** Returns scheme-specific list of mandatory and conditional documents, including each document's name, purpose (when verified), conditional applicability note, official instruction reference, `verification_status`, `is_stale`, and `last_verified_at`.
- **Alternate workflow:** If student profile indicates a conditional status (e.g., disability), relevant conditional documents are highlighted.
- **Error scenarios:** No verified documents recorded → explicit message advising student to check the official scheme guideline URL.
- **Acceptance criteria:** Document checklists differ accurately by scheme and reference official sources.

### FR-07: Official Application Portal Guidance
- **Priority:** Must | **Component:** `document_guidance_agent`, `SchemeCard`, `ApplicationSteps`, `DisclaimerBanner`
- **Preconditions:** Scheme record contains verified `official_scheme_url` and/or `official_application_url`.
- **Main workflow:** Presents direct `https://` link to official application portal (e.g., Digital Gujarat, NSP, ministry page) with structured provenance-linked **`application_steps[]`** (from `scholarship_schemes.application_steps JSONB`) and explicit notice that the student submits directly on the government portal.
- **Alternate workflow:** Missing application URL → links to `official_scheme_url` and states application link is not yet published.
- **Error scenarios:** Non-HTTPS external URLs are rejected by validation and never rendered.
- **Acceptance criteria:** MVP contains zero auto-submission, upload, or payment actions.

### FR-08: Multilingual Support (English, Gujarati, Hindi)
- **Priority:** Must | **Component:** Frontend i18n, `localized_names` / `localized_summaries`, `scholarship_chunks`, LLM explanation prompt
- **Preconditions:** Student selects `en`, `gu`, or `hi` via `LanguageSwitcher` or writes a query in any of the three languages.
- **Main workflow:** UI labels, chat responses, and explanations render in the chosen language while preserving exact official scheme meanings and statuses. Search applies **Unicode NFC normalization** at ingestion and query time, using PostgreSQL `'english'` dictionary for `en` and `'simple'` dictionary (plus optional `pg_trgm`) for `gu`/`hi`.
- **Alternate workflow:** Verified translation unavailable for a scheme field/criterion → displays original official wording alongside a clear fallback notice.
- **Error scenarios:** Unsupported locale code defaults safely to `en`.
- **Acceptance criteria:** Core UI navigation, NFC-normalized search, and scholarship discovery work in English, Gujarati, and Hindi.

### FR-09: Cross-Network Discovery
- **Priority:** Must | **Component:** `service_discovery_agent`, `website_list_known_services`, `request_coordinator`, unmodified browser runtime
- **Preconditions:** Citizen Portal configured with explicit absolute HTTPS peer URL (`https://<origin-b>/civicbridge_scholarship_services`) in `request_coordinator.tools`, `"https://<origin-b>"` in top-level `allowed_peers`, `peer_policy.mode: "closed"`, and empty `linking.imports` (**no `link_slots`**, **no undeclared symbolic `links.json` aliases**).
- **Main workflow:** `service_discovery_agent` calls local read-only **`website_list_known_services`** to select CivicBridge's reviewed known scholarship network entry. Actual cross-origin `agent-manifest.json` fetching, exact network-name matching, and `.network.json` retrieval happen inside the **unmodified browser runtime** when `request_coordinator` invokes the peer URL after consent.
- **Alternate workflow:** Network name missing from manifest → fail closed (never substitute another network).
- **Error scenarios:** DNS/CORS/TLS/timeout error surfaces recoverable failure message.
- **Acceptance criteria:** Zero invented passive external manifest-fetch tools; discovery executes from browser against an independently deployed origin without backend-to-backend coupling.

### FR-10: Explicit Informed Consent & Revocation
- **Priority:** Must | **Component:** Pre-delegation review UI, `engine.onConsent`, `request_coordinator`, `consent_records`
- **Preconditions:** Network A prepares to contact Origin B (or any third-party MCP/peer origin).
- **Main workflow:**
  1. CivicBridge runs a **pre-delegation review UI outside `runtime/`** listing exact minimized attribute names and warning against personal identifiers; `request_coordinator` formats `requestText` ≤ **140 characters** so the full transmitted string fits in the runtime card preview.
  2. Before any bytes are sent to Origin B, the unmodified runtime calls `engine.onConsent({ kind, peerLabel, peerOrigin, requestText, est })`, returning `"allow"`, `"always"` (session-origin until page reload), or `"decline"`.
  3. Non-secret decision metadata (`approved_fields` names only) is recorded via `POST /api/v1/consent` using a **server-issued `session_hash`** (client-supplied `session_hash` rejected with `422`).
- **Revocation workflow:** Authenticated users (or guests with matching server-issued cookie) can revoke a prior `approved` decision via **`POST /api/v1/consent/{consent_id}/revoke`**. Revocation appends a new `revoked` row linked via `parent_consent_id` (`ON DELETE RESTRICT`, partial unique index preventing duplicate revocations); cross-row transaction checks enforce matching `session_hash`, `destination_origin`, `destination_network` (and `user_id` if authenticated). Original `approved` rows remain intact.
- **Alternate workflow:** Student clicks **Decline** (`"decline"`) → zero network requests sent to Origin B; portal offers local/saved features.
- **Error scenarios:** Redirect to an unapproved different origin halts and requires policy/consent check; duplicate revocation returns `409`; consent-log spam returns `429`.
- **Acceptance criteria:** Network inspector confirms zero outbound traffic to Origin B before user approval or after user decline; append-only revocation history preserved.

### FR-11: External Response Validation & Failure Handling
- **Priority:** Must | **Component:** Browser runtime, `request_coordinator`, `partner_rules`, UI renderers
- **Preconditions:** Response or error received from peer network or planned MCP tool.
- **Main workflow:** Validate JSON structure, eligibility status enum values, and `https://` URL formats. Enforce `partner_rules` and a **UI-layer guard suppressing partner-supplied CRUSE input forms**. Escape text and pass any allowed HTML through single-URL `trustedHtml` (`agentify-website`).
- **Alternate workflow:** Partial results returned (e.g., discovery succeeded, document checklist timed out) → render valid portion with explicit warning on missing portion.
- **Error scenarios:** Malformed manifest/network, redirect on `/mcp` (`redirect: "error"`), execution budget exceeded, or unreachable host → fail closed with clear user-facing error and retry option.
- **Acceptance criteria:** Invalid or unreachable Origin B never crashes the Citizen Portal UI.

### FR-12: Open Agentic Web Artefact Publication
- **Priority:** Must | **Component:** `apps/citizen-portal/agent-network/`, `apps/scholarship-services/agent-network/`
- **Preconditions:** Network authoring complete (implementation phase).
- **Main workflow:** Each website independently serves `agent-manifest.json`, `<network>.network.json`, `agent-mcp.json` (`available: false` until `/mcp` is live), optional `links.json` (no undeclared symbolic bindings), and optional `.well-known/*` metadata over HTTPS with `Access-Control-Allow-Origin: *`, while `bridge/action-bridge.html` allows framing (no CORS header required).
- **Alternate workflow:** Planned Origin B `https://<origin-b>/mcp` handles `POST`/`OPTIONS`, `MCP-Protocol-Version`, `Mcp-Session-Id` allow/expose, omits `Access-Control-Allow-Credentials`, disables SSE buffering (`X-Accel-Buffering: no`), and disables redirects.
- **Error scenarios:** Missing CORS header, unresolved `${...}` substitution, wildcard `sly_data`, undeclared `links.json` alias, missing self-origin `allowed_peers`, or embedded secret fails validation.
- **Acceptance criteria:** Both websites independently pass `conformance/check_site.mjs` (**currently `NOT TESTED`**).

### FR-13: AI Chat Interface (Browser-Executed Network)
- **Priority:** Must | **Component:** Portal & Services Next.js Chat UI, unmodified browser runtime
- **Preconditions:** User visits `/` or `/chat` (guest or authenticated) with valid Direct BYOK key or optional `publisher_funded` proxy.
- **Main workflow:** Student sends natural-language scholarship questions; browser runtime executes agent graph directly and displays structured cards, agent step trace summary, citations, and follow-up suggestions.
- **Alternate workflow:** Missing BYOK key (when `publisher_funded` is off) → clear prompt opening `AI model settings`.
- **Error scenarios:** Provider `401`/`429`/timeout surfaces actionable error without losing chat text.
- **Acceptance criteria:** Model requests carrying published agent instructions originate from the browser (`P1 page.runs`, with exact `data-agent-check` marks: `key`, `key-save`, `input`, `send`, `start`).

### FR-14: Student Dashboard
- **Priority:** Should | **Component:** Citizen Portal `/dashboard`, `saved_scholarships`
- **Preconditions:** Student opens dashboard (guest sees session view; signed-in user sees persisted snapshots).
- **Main workflow:** Displays profile completeness summary (without coercing sensitive fields), quick scholarship search entry, saved scholarship count, upcoming *verified* deadlines from `saved_scholarships` snapshots (omitting `not_published` deadlines; no cross-DB query required), `scheme_verification_status`, and checklist completion progress.
- **Alternate workflow:** Empty state guides student to start chat or fill minimal profile.
- **Error scenarios:** API failure shows retryable banner while preserving navigation.
- **Acceptance criteria:** Dashboard never fabricates deadline countdowns for `not_published` schemes.

### FR-15: Saved Scholarships & Document Checklist Tracking
- **Priority:** Must | **Component:** Citizen Portal `/saved`, `saved_service`, `saved_scholarships`, `saved_scholarship_checklist_items`
- **Preconditions:** Student views a scholarship result.
- **Main workflow:** Student saves/unsaves a scholarship snapshot (with **explicit app-code confirmation gate** when triggered via chat `effect: "write"` action), adds optional personal notes, and checks/unchecks scheme-specific document items. Saving uses owner-approved idempotency: **`201 Created`** for a new record and **`200 OK`** returning the existing record on duplicate `(user_id, source_network_origin, scheme_code)`.
- **Alternate workflow:** Guest user saves temporarily in browser storage with option to sign in and migrate (`FR-16`).
- **Error scenarios:** Cross-user access or invalid CSRF returns `403`/`404`.
- **Acceptance criteria:** Persisted snapshot (`coverage`, `financial_benefits_snapshot`, `application_deadline`, `deadline_status`, `official_scheme_url`, `official_application_url`, `scheme_verification_status`, `source_verified_at`) and checklist state survive reload for signed-in users.

### FR-16: Guest-First Access, DB-Backed Sessions & Guest Migration
- **Priority:** Must | **Component:** `auth_service`, `session_service`, `users`, `user_sessions`
- **Preconditions:** None (public website).
- **Main workflow:** Core discovery, chat, eligibility, and document guidance require **no account login**. Students may optionally register, sign in (creating/rotating DB-backed opaque `user_sessions` row storing SHA-256 `token_hash` & `csrf_token_hash` only), sign out (instant server-side revocation via `revoked_at`), and delete their account.
- **Guest migration workflow:** After signup/login, students may optionally invoke **`POST /api/v1/auth/migrate-guest`** (with explicit confirmation and `merge_strategy: "fill_missing" | "overwrite"`) to import session-local profile attributes and saved scholarship snapshots idempotently.
- **Error scenarios:** Invalid credentials return generic `401` (no user enumeration); missing/revoked session returns `401`; missing/invalid CSRF returns `403`; repeated failures rate-limited (`429`).
- **Acceptance criteria:** Automated conformance checker can interact with chat without hitting a login wall (`P1`); logged-out cookie cannot be reused across replicas.

### FR-17: Browser LLM Provider & BYOK Configuration
- **Priority:** Must | **Component:** `ModelSettingsPanel`, unmodified browser runtime, optional Mode B proxy
- **Preconditions:** Student opens `AI model settings`.
- **Main workflow:** Supports **Direct BYOK (Mode A)** with verified OpenAI-compatible routers (under Option A strict `connect-src` allowlist; UI clearly lists supported providers) and **optional `publisher_funded` proxy (Mode B)** on Origin A (`llm_router.base_url != llm_router.byok_router`, never forwards browser `Authorization`, covers Network B peer inference costs). Users can delete stored setups anytime.
- **Gemini browser execution status:** **`UNVERIFIED — pending separate protocol experiment`** (do NOT claim Gemini direct browser compatibility or lock a final browser provider/model before testing CORS, OpenAI-compatible streaming, multi-step tool calling/hand-offs, and `P2 page.model`).
- **Alternate workflow:** Transparent BYOK forwarding proxy (Mode C) is **deferred** and out of MVP scope.
- **Error scenarios:** Unlisted custom router blocked by Option A CSP or invalid model displays clear diagnostic message.
- **Acceptance criteria:** Active BYOK key is never transmitted to Origin B, Origin A DB, Mode B proxy, URLs, prompts, or traces (`P6 page.key`).

### FR-18: Scholarship Catalogue Curation & Verification Lifecycle
- **Priority:** Must (Internal Admin) | **Component:** Origin B `/api/v1/admin/*`, `curation_service`
- **Preconditions:** Authenticated curator/admin (RBAC roles: `curator` vs. `reviewer`/`admin`).
- **Main workflow:** Curator lists/registers `scholarship_sources` (`GET`/`POST /api/v1/admin/sources`), creates/updates schemes (incl. structured `application_steps[]`), versioned `eligibility_rule_groups` and `eligibility_rules` (composite FK enforced), `scholarship_documents`, transitions `verification_status` via `PATCH /api/v1/admin/schemes/{code}/status` (soft-archive instead of hard deleting verified schemes), marks verified (`POST .../verify`) triggering NFC chunking/embedding refresh, and reviews redacted audit logs (`GET /api/v1/admin/audit`).
- **Alternate workflow:** Automated staleness job flags `verified` schemes older than 90 days as `stale` and transitions expired published deadlines to `closed`.
- **Error scenarios:** Reject scheme missing `primary_source_id`, non-HTTPS URL, empty `categories`/`education_levels` (`cardinality(...) >= 1`), invalid localized JSONB keys, or cross-scheme `rule_group_id`; unauthenticated/unauthorized calls return `401`/`403`; repeated attempts return `429`.
- **Acceptance criteria:** Only `verified` schemes appear in default active discovery and eligibility assessments with valid provenance.

---

## 4. Requirement Traceability Matrix

| FR ID | HLD Component | Agent / Service | Primary DB Table(s) | API / Protocol Interface |
|---|---|---|---|---|
| `FR-01` | Citizen Portal | `profile_service`, `citizen_assistant` | `student_profiles` | Portal `GET`/`PATCH`/`DELETE /api/v1/profile`, `DELETE .../fields/{field}` + `website_*` |
| `FR-02` | Scholarship Services | `scholarship_discovery_agent`, `retrieval_service` | `scholarship_schemes`, `scholarship_chunks`, `scholarship_embeddings` | Services `POST /api/v1/scholarships/search` (`top_k` `1..20`), planned MCP `search_scholarships` |
| `FR-03` | Scholarship Services | `scheme_service`, `SchemeCard`, `StalenessBadge` | `scholarship_schemes`, `scholarship_sources` | Services `GET /api/v1/scholarships/{code}`, planned MCP `get_scheme_details` |
| `FR-04`, `FR-05` | Scholarship Services | `eligibility_assessment_agent`, `eligibility_engine` | `eligibility_rule_groups`, `eligibility_rules`, `scholarship_sources` | Services `POST /api/v1/eligibility/evaluate`, planned MCP `evaluate_eligibility` |
| `FR-06`, `FR-07` | Scholarship Services | `document_guidance_agent`, `document_service` | `scholarship_schemes` (`application_steps`), `scholarship_documents`, `scholarship_sources` | Services `GET /api/v1/scholarships/{code}/documents`, planned MCP `get_document_checklist` |
| `FR-08` | Both Frontends & DB | i18n + NFC + `'simple'`/`'english'` `tsvector` | `users`, `scholarship_schemes`, `scholarship_documents`, `scholarship_chunks` | `lang` param / `Accept-Language` |
| `FR-09` | Citizen Portal Runtime | `service_discovery_agent`, `request_coordinator` | *(Local reviewed registry)* | `website_list_known_services` + explicit HTTPS peer URL |
| `FR-10` | Consent Gate & Portal BE | Pre-delegation review, `engine.onConsent`, `consent_service` | `consent_records` (`ON DELETE RESTRICT`) | Portal `POST /api/v1/consent`, `POST .../{id}/revoke`, `GET /api/v1/consent` |
| `FR-11`, `FR-12` | Browser Runtime & Static Hosts | `partner_rules`, UI form guard, `sandbox-worker.js` | — | MVP Profile 0.3 artefacts + planned `/mcp` (`NOT TESTED`) |
| `FR-13`, `FR-17` | Both Frontends | Browser Runtime + `ModelSettingsPanel` + optional Mode B proxy | Browser storage (BYOK; 180-day loopback note) | Direct BYOK (Option A `connect-src`) or optional `POST /api/v1/llm/chat/completions` |
| `FR-14`, `FR-15` | Citizen Portal | `saved_service` | `saved_scholarships` (snapshots), `saved_scholarship_checklist_items` | Portal `/api/v1/saved/*` (`201`/`200` idempotent) |
| `FR-16` | Citizen Portal | `auth_service`, `session_service` | `users`, `user_sessions` (hashed tokens) | Portal `/api/v1/auth/*` + `POST /api/v1/auth/migrate-guest` |
| `FR-18` | Scholarship Services | `curation_service` | All Scholarships DB tables | Services `/api/v1/admin/*` (RBAC, rate-limited) |

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [Non-Functional Requirements](non-functional-requirements.md)
- [High-Level Design (HLD)](../architecture/HLD.md)
- [API Design](../api/api-design.md)
- [Database Design](../architecture/database-design.md)
- [Open Agentic Web Conformance](../architecture/agentic-web-conformance.md)
