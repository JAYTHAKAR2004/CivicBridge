Ran inspect branch state and README encoding
Ran extract exact section headings from all documents
Ran verify upstream agentic-web commit currency · Exited with code 1
Ran verify upstream agentic-web commit currency
Ran extract conformance and DB section headings

# CivicBridge Architecture Correction Plan v1.0

**Mode:** Strictly READ ONLY (planning only — no files modified, created, or deleted)  
**Repository branch inspected:** `feature/architecture-validation` (HEAD `56629e3`, clean working tree)  
**Official upstream specification re-verified:** `https://github.com/cognizant-ai-labs/agentic-web` `main` remains at commit **`b33d11b22326668f030ab7496083980b0b6fc5db`** (`2026-12-19T02:33:30Z`, PR #283), **MVP Profile 0.3** (`18 November 2026`).  
**Convention used throughout:**
- **`[SPEC]`** — Required or enforced by the official MVP Profile 0.3 specification, conformance checker, or unmodified reference runtime.
- **`[DESIGN]`** — CivicBridge architectural decision (not mandated by the Open Agentic Web spec).

---

## 1. Executive Summary

This plan defines the exact, implementation-ready documentation edits required to resolve every approved **P0** (4 blockers) and **P1** (database, API, and security) finding from the Phase 2 Architecture & Open Agentic Web Conformance Audit, while preserving the approved **two-network, browser-executed, isolated-database architecture**.

**README verification result (`feature/architecture-validation`, `56629e3`):**  
The `README.md` encoding repair has **NOT** been merged yet. Direct byte inspection confirms:
- UTF-8 BOM present (`\xEF\xBB\xBF`).
- Mojibake counts: `â€”` (14), `â€“` (3), `â€œ` (1), `â€\x9d` (1), `â”œ` (30), `â”‚` (80), `â””` (10), `â”€` (80).
- All 10 files under `docs/` are clean UTF-8 without BOM and have 0 mojibake.
- Genuine remaining `README.md` content issue: §14 Development Roadmap still lists Phase 3 (*"Verify official challenge specification and reference runtime"*) as future work despite the top status table recording MVP Profile 0.3 verification as complete.

No files have been altered. This plan stops for owner approval before executing any edits.

---

## 2. Approved Scope

### P0 — Critical Architectural Blockers (All 4)
1. **P0-01:** MCP transport, CORS, required headers, SSE buffering, redirect prevention, self-origin `allowed_peers`, `agent-mcp.json`, and `bridge/` header contract.
2. **P0-02:** `service_discovery_agent` responsibilities, fixed peer URL vs. `links.json` / `link_slots`, `request_coordinator` invocation, and `engine.onConsent` boundary (without modifying reference `runtime/`).
3. **P0-03:** `byok_router` vs. `base_url`, `publisher_funded` proxy contract, OpenAI-compatible Chat Completions streaming, `Authorization` header isolation, error-response CORS, model/token/rate limits, peer-network inference cost coverage, and separation from optional transparent BYOK forwarding.
4. **P0-04:** Gemini architecture decision — explicitly documented as **unverified** for direct browser runtime execution pending a separate future experiment; no assumed default provider selection.

### P1 — Database, API, and Security Corrections
- **Database (9 items):** `saved_scholarships` deadline & scheme snapshot fields; `user_sessions` revocation design; canonical `income_band` enum; deterministic interval comparison semantics (`<=`, `<`, `>=`, `>`, `between`); `eligibility_rules` group integrity (preventing mixed `all_of`/`any_of`); scheme table `CHECK` constraints; Gujarati/Hindi search tokenization + BM25 terminology accuracy; `pgvector` dimension / HNSW 2,000-dim cap; structured `application_steps` storage decision.
- **API (9 items):** `DELETE /api/v1/profile`; guest-to-account migration endpoint; saved scholarship idempotency contract; consent revocation endpoint; server-issued `session_hash`; search `top_k` limits; `stale` / `verification_status` response fields; eligibility `income_band` vs. `annual_family_income` contract consistency; optional publisher-funded proxy endpoint contract.
- **Security (9 items):** CSRF protection; `runtime/sandbox-worker.js` CSP; Trusted Types policy (`agentify-website`); BYOK `connect-src` implications; consent endpoint rate limiting; admin endpoint rate limiting & RBAC safeguards; 180-day loopback cookie warning; local Docker port binding to `127.0.0.1:`; consent session identity & spoofing protection.
- **Baseline hygiene:** `README.md` UTF-8 BOM/mojibake repair + Phase 3 roadmap wording alignment (confirmed still unfixed on current branch).

---

## 3. Excluded Scope

Explicitly **out of scope** for this plan and the upcoming documentation patch:
1. Live Gemini browser compatibility experiments.
2. Gemini streaming or tool-calling tests.
3. Live MCP interoperability experiments.
4. Cross-origin `bridge/` runtime experiments.
5. Frontend or backend application code implementation.
6. Database migration creation or database provisioning.
7. Package/runtime installation or modifications to upstream `runtime/` files.

---

## 4. P0 Correction Matrix

### P0-01: MCP Transport, CORS, Headers, Redirects & Self-Peer Contract

| Attribute | Detail |
|---|---|
| **Finding ID** | `P0-01` |
| **Root cause** | Docs treated Origin B `/mcp` like a generic read-only `GET` endpoint without capturing the exact requirements of the official reference runtime's MCP client (`runtime/mcp.js`, protocol `2025-06-18`) and `R1 runtime.reference` checker rules. |
| **Documents & exact sections affected** | • `docs/architecture/deployment-architecture.md` — `## 3. Production Deployment Architecture`, `## 4. Environment Configuration & Secrets Management`, `## 5. HTTPS, CORS & Reverse Proxy Headers`<br>• `docs/architecture/security-architecture.md` — `### 6.2 CORS Matrix`, `### 6.3 Content Security Policy (CSP) & Security Headers`<br>• `docs/architecture/agentic-web-conformance.md` — `## 2. Required Public Artefacts`, `### 5.2 Grounded Backend Capability Binding **[DESIGN]**`, `### 5.3 Cross-Origin & CORS Requirements **[SPEC §3.3, §3.4 / M2, N2, L1]**`<br>• `docs/api/api-design.md` — `## 5. Logical Capability Separation: Internal API vs. Open Agentic Web Interfaces` |
| **Current documented behavior** | • Uses relative path `/mcp` in prose without mandating full HTTPS URL.<br>• Specifies only `Access-Control-Allow-Methods: GET, HEAD, OPTIONS` and omits MCP headers and `Expose-Headers`.<br>• Implies `bridge/` needs `Access-Control-Allow-Origin: *`.<br>• Omits `agent-mcp.json` / `.well-known/*` CORS headers and Origin B self-listing in `allowed_peers`. |
| **Corrected proposed behavior** | • **`[SPEC]` Full HTTPS MCP URL:** Network B's MCP descriptors MUST specify absolute URL `https://<origin-b>/mcp` (never relative path `"/mcp"`). Add `SCHOLARSHIPS_PUBLIC_URL` env var to emit canonical URLs.<br>• **`[SPEC]` Origin B self-origin in `allowed_peers`:** Origin B's `agent-manifest.json` MUST include `"https://<origin-b>"` in top-level `allowed_peers` (required by `R1 runtime.reference`).<br>• **`[SPEC]` MCP HTTP & CORS contract** on `https://<origin-b>/mcp`:<br>&nbsp;&nbsp;– Methods: `POST, OPTIONS` (`Access-Control-Allow-Methods: POST, OPTIONS`)<br>&nbsp;&nbsp;– `Access-Control-Allow-Origin`: exact allowlist (or `*` for public non-personal read)<br>&nbsp;&nbsp;– `Access-Control-Allow-Headers: Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id`<br>&nbsp;&nbsp;– `Access-Control-Expose-Headers: Mcp-Session-Id`<br>&nbsp;&nbsp;– `Access-Control-Allow-Credentials: false` (no cookies/keys)<br>&nbsp;&nbsp;– **No redirects** (`301`/`302`/`307`/`308` disabled, including trailing-slash normalization) because `runtime/mcp.js` sets `redirect: "error"`.<br>• **`[DESIGN]` SSE reverse-proxy rule:** Accept `application/json, text/event-stream`; disable proxy response buffering (`X-Accel-Buffering: no`) on `/mcp` so streamed JSON-RPC responses are not stalled.<br>• **`[SPEC]` Public metadata & `bridge/` distinction:**<br>&nbsp;&nbsp;– Serve `agent-manifest.json`, `<network>.network.json`, `links.json`, `agent-mcp.json`, and generated `.well-known/*` files with `Access-Control-Allow-Origin: *` (`GET, HEAD, OPTIONS`).<br>&nbsp;&nbsp;– Remove CORS `*` claim for `bridge/action-bridge.html`; state instead that `bridge/` needs **no** CORS header and MUST omit `X-Frame-Options` / blocking `frame-ancestors` so hidden iframe loading works.<br>&nbsp;&nbsp;– Clarify that `agent-mcp.json` records `available: false` in static templates; if Origin B hosts a live `/mcp` endpoint, document its actual `agent-mcp.json` metadata accurately (never advertise unavailable endpoints). |
| **Official spec / runtime evidence** | `runtime/mcp.js` (`PROTOCOL_VERSION = "2025-06-18"`, `POST`, `MCP-Protocol-Version`, `Mcp-Session-Id`, `redirect: "error"`, SSE reader); `conformance/README.md` (`R1 runtime.reference`); `skills/agentify-website/references/bundle_and_hosting.md` ("Static hosting"). |
| **Dependencies** | None (foundational contract). Feeds `P0-02` and `deployment-architecture.md` CORS headers. |
| **Acceptance criteria** | All 4 docs state identical MCP URL, self-peer `allowed_peers`, CORS request/expose headers, SSE buffering, no-redirect, `agent-mcp.json` CORS, and `bridge/` framing rules; zero contradictions remain. |
| **Implementation risks** | Reverse proxy/CDN (e.g., Nginx/Vercel/Next.js `trailingSlash`) may silently auto-redirect `/mcp` ↔ `/mcp/`; future implementation must explicitly test zero-redirect behavior. |

---

### P0-02: Service Discovery Agent, Peer Linking, `links.json` & Consent Hook

| Attribute | Detail |
|---|---|
| **Finding ID** | `P0-02` |
| **Root cause** | Existing docs assign `service_discovery_agent` a non-existent passive remote-manifest inspection tool, mix symbolic `links.json` aliases with direct HTTPS URLs without addressing `link_slots` rules, and describe modifying/wrapping the consent card without naming the unmodified runtime's actual `engine.onConsent` callback. |
| **Documents & exact sections affected** | • `docs/architecture/HLD.md` — `## 5. Logical Architecture Diagram`, `## 8. Agent Responsibilities`, `## 9. Cross-Network Communication & End-to-End Data Flow`<br>• `docs/architecture/agent-architecture.md` — `### 2.1 Network A — civicbridge_citizen_portal (Origin A)`, `### 3.1 citizen_assistant`, `### 3.2 service_discovery_agent`, `### 3.3 request_coordinator`, `### 4.1 Discovery, Consent & Cross-Network Invocation Workflow`, `## 5. Discovery Workflow Rules`, `## 6. Consent Workflow Details`, `## 7. Response Validation & Untrusted Content Handling`<br>• `docs/architecture/agentic-web-conformance.md` — `## 2. Required Public Artefacts`, `### 3.1 agent-manifest.json Fields...`, `### 3.2 .network.json Fields...`, `### 5.1 Peer Discovery & Resolution **[SPEC §3.2]**`, `## 6. Consent Behaviour **[SPEC §3.2, §5 / P5 & linking.md]**`<br>• `docs/architecture/LLD.md` — `### 3.1 Citizen Portal Frontend`, `### 6.2 Browser-Side Agent Turn Lifecycle`<br>• `docs/requirements/functional-requirements.md` — `### FR-09: Cross-Network Discovery`, `### FR-10: Explicit Informed Consent Before External Sharing` |
| **Current documented behavior** | • `HLD.md` §8 gives `service_discovery_agent` *"Published peer manifest lookup (consent-gated via runtime)"*.<br>• `agent-architecture.md` §5 uses symbolic alias `scholarship_services` in `links.json` without `link_slots`.<br>• `agent-architecture.md` §6 says CivicBridge *"wraps/extends the runtime consent card"* with field-level details. |
| **Corrected proposed behavior** | • **`[SPEC]` Fixed peer URL strategy:** `request_coordinator.tools` lists the **explicit absolute HTTPS peer network URL** (`https://<origin-b>/civicbridge_scholarship_services`), with `"https://<origin-b>"` in top-level `allowed_peers`, `peer_policy.mode: "closed"`, and a human-readable entry in top-level `link_labels`. **Do NOT use `link_slots`** for the fixed Scholarship Services partner (avoids prompting visitors for a URL and avoids `R1` warnings). Leave `linking.imports` empty.<br>• **`[DESIGN]` `links.json` compatibility:** Keep `links.json` present (`{ "version": 1, "networks": {} }` or omitted for fixed URLs — clarify exact policy: **no undeclared symbolic binding** in `links.json` unless also declared in `link_slots`, so `R1` passes cleanly). Document `linking.exports[0].aliases` (`["civicbridge_citizen_portal", "citizen_assistant"]` on A; `["civicbridge_scholarship_services", "scholarship_discovery_agent"]` on B) per `bundle_and_hosting.md`.<br>• **`[DESIGN]` Truthful `service_discovery_agent` role (no invented tools):** Define `service_discovery_agent` as an **internal planning & local-registry selection agent** backed by a **local same-origin read-only site action** (`website_list_known_services`, reading CivicBridge's configured, reviewed peer catalog + capability metadata). It does **not** fetch arbitrary external manifests before invocation. Actual cross-origin manifest fetch (`agent-manifest.json` → exact `name` match → `.network.json`) happens strictly inside the **browser runtime** when `request_coordinator` invokes the peer network URL after consent.<br>• **`[SPEC]` Consent integration without editing `runtime/`:** Document integration via the unmodified reference runtime's **`engine.onConsent`** callback in `site.js`, noting exact payload `{ kind, peerLabel, peerOrigin, requestText, est }` and return values `'allow' | 'always' | 'decline'`. Because `onConsent` does **not** receive structured `approved_fields`, specify a `[DESIGN]` **pre-delegation review pattern** (or local site-action gate before `request_coordinator` builds `requestText`, keeping `requestText` concise ≤ 140 chars so the full delegated string is visible inside the consent card!).<br>• **`[DESIGN]` Partner CRUSE form containment:** Explicitly specify that CivicBridge's `citizen_assistant` instructions enforce `partner_rules` (never render partner-supplied forms) **plus** a UI-layer guard inside `site.js` / rendering adapter (outside `runtime/`). |
| **Official spec / runtime evidence** | `skills/agentify-website/references/linking.md` ("Never use `link_slots` for a partner", `link_labels`, 140-char preview, `partner_rules`); `conformance/README.md` (`R1 runtime.reference` check for `links.json` vs `link_slots`); `skills/agentify-website/references/bundle_and_hosting.md` (`runtime/` copied unchanged, `engine.onConsent`, `linking.exports[].aliases`). |
| **Dependencies** | Depends on `P0-01` (exact Origin B network URL & origin). Feeds `P1` consent API & security plans (`session_hash`, revocation). |
| **Acceptance criteria** | Zero invented passive manifest-fetch tools; zero `link_slots` conflict with `R1`; `request_coordinator` matches exact reference-runtime invocation model; `onConsent` payload limitations explicitly documented; `FR-09`/`FR-10` aligned. |
| **Implementation risks** | Keeping delegated `requestText` ≤ 140 chars limits how many attributes fit in one plain-text query; mitigate with compact standardized key-value wording (e.g., `level=ug;course=B.Tech;state=Gujarat;income=2-6L`) and pre-call field review. |

---

### P0-03: BYOK vs. `publisher_funded` Router Proxy Contract

| Attribute | Detail |
|---|---|
| **Finding ID** | `P0-03` |
| **Root cause** | Existing docs mention a "default proxy" and a "transparent BYOK forwarding proxy" interchangeably, omitting mandatory `build_network.mjs` constraints (`base_url != byok_router`), streaming wire format, error-CORS rules, cost coverage for peer networks, and exact `Authorization` header isolation rules. |
| **Documents & exact sections affected** | • `docs/architecture/HLD.md` — `## 5. Logical Architecture Diagram`, `## 12. Security Boundaries`<br>• `docs/architecture/agentic-web-conformance.md` — `### 3.1 agent-manifest.json Fields...`, `## 7. Model Credential Isolation & Gemini Router Strategy **[SPEC §4 / F1, P6]**`<br>• `docs/architecture/security-architecture.md` — `## 4. Credential Management & Isolation`, `## 8. Rate Limiting & Abuse Prevention`, `## 10. Threat and Mitigation Table`<br>• `docs/architecture/deployment-architecture.md` — `## 4. Environment Configuration & Secrets Management`, `## 5. HTTPS, CORS & Reverse Proxy Headers`<br>• `docs/api/api-design.md` — `## 3. Citizen Portal Backend API` (new optional `### 3.6 Optional Publisher-Funded LLM Proxy Endpoint`)<br>• `docs/requirements/functional-requirements.md` — `### FR-17: Browser LLM Provider & BYOK Configuration` |
| **Current documented behavior** | • `HLD.md` §12 #2 mixes direct BYOK and optional transparent BYOK proxy.<br>• Does not state `base_url != byok_router`.<br>• Does not define OpenAI-compatible `POST /chat/completions` streaming, no-browser-`Authorization` rule, error-response CORS, `max_tokens`, model allowlist, or peer-network cost coverage. |
| **Corrected proposed behavior** | Explicitly separate **three distinct routing modes**:<br>1. **`[SPEC]` Direct BYOK (default zero-host-cost mode):** Browser sends visitor's `Authorization: Bearer <key>` directly to the user-selected OpenAI-compatible router (`byok_router` or user-entered URL). Neither Origin A nor Origin B backend receives the key.<br>2. **`[SPEC]` Optional `publisher_funded: true` Default Router Proxy (Origin A only):**<br>&nbsp;&nbsp;– In `agent-manifest.json`: `llm_router.base_url` points to proxy URL (e.g., `https://<origin-a>/api/v1/llm`); **`byok_router` MUST be a different URL** (e.g., an external OpenAI-compatible provider URL; `build_network.mjs` **refuses** matching `base_url` and `byok_router`).<br>&nbsp;&nbsp;– Wire contract: accepts `POST <base_url>/chat/completions` (OpenAI format, `model`, `messages`, `tools`, `stream: true`) with **NO `Authorization` header**; streams SSE reply back unchanged; optional `GET <base_url>/models`.<br>&nbsp;&nbsp;– **Strict header isolation:** proxy **MUST NEVER forward** any browser-supplied `Authorization` header; attaches only the server-secret key.<br>&nbsp;&nbsp;– **Error CORS:** sends `Access-Control-Allow-Origin` on **4xx/5xx error replies too** (e.g., `429` with `Content-Type: text/plain` user-readable quota message).<br>&nbsp;&nbsp;– **Abuse & cost controls (`[SPEC]` guidance + `[DESIGN]` limits):** hard provider spending cap, per-IP and/or per-session rate limit, strict **model allowlist** (only models declared in the network graph), server-enforced **`max_tokens`** (since runtime sends none), and request-body size cap.<br>&nbsp;&nbsp;– **Peer-network cost coverage:** Explicitly document that **Origin A's `base_url` pays for Network B's model calls** when Network B executes inside Origin A's visitor browser.<br>3. **`[SPEC §4]` Optional Same-Origin BYOK Forwarding Proxy (deferred / NOT planned for MVP):** If ever added later for a CORS-blocked router, it MUST live at a **separate route** from `publisher_funded`, MUST forward only the visitor's `Authorization` header, and MUST NEVER substitute a publisher key.<br>• **`[DESIGN]` Update `api-design.md`:** Add optional `### 3.6 Optional Publisher-Funded LLM Proxy Endpoint` documenting `POST /api/v1/llm/chat/completions` (clearly marked optional and disabled unless publisher-funded mode is enabled). |
| **Official spec / runtime evidence** | `skills/agentify-website/references/bundle_and_hosting.md` ("Paying for visitors' model calls"); `docs/worldwide_agentic_web_mvp_spec.md` §4 ("Caller-site BYOK proxy option"); `conformance/manifest_rules.mjs` (`M4 manifest.router`). |
| **Dependencies** | Interacts with `P0-04` (provider selection pending experiment) and `P1` security controls (rate limits, CSP `connect-src`). |
| **Acceptance criteria** | All 3 modes clearly separated with zero contradictions across HLD/conformance/security/deployment/API docs; `base_url != byok_router`, streaming, header stripping, error CORS, `max_tokens`, model allowlist, and peer-cost coverage explicitly specified. |
| **Implementation risks** | Public unauthenticated `publisher_funded` endpoint can be called by scripts outside browsers (Origin header is spoofable); mitigate with hard provider key spending cap, rate limiting, and daily quota fallback to BYOK. |

---

### P0-04: Gemini Architecture Decision (Pending Separate Experiment)

| Attribute | Detail |
|---|---|
| **Finding ID** | `P0-04` |
| **Root cause** | Product stack specifies Gemini, while `agentic-web` `docs/providers/providers.md` omits Gemini from its verified browser-CORS OpenAI-compatible table even though `conformance/manifest_rules.mjs` lists `generativelanguage.googleapis.com`. Docs must not assume compatibility or prematurely lock a final default provider. |
| **Documents & exact sections affected** | • `docs/architecture/HLD.md` — `## 10. AI and Retrieval Architecture`, `## 15. Assumptions and Constraints`<br>• `docs/architecture/agentic-web-conformance.md` — `## 7. Model Credential Isolation & Gemini Router Strategy **[SPEC §4 / F1, P6]**`, `## 10. Known Limitations & Unresolved Questions`<br>• `docs/requirements/functional-requirements.md` — `### FR-17: Browser LLM Provider & BYOK Configuration`<br>• `README.md` — `## 5. AI, retrieval and decision architecture`, `## 7. Technology stack` |
| **Current documented behavior** | Lists Gemini as "planned primary" LLM in `HLD.md` §10 and notes `OAW-01` as unresolved in conformance doc; wording could imply Gemini is already chosen as the default browser `llm_router` model/provider. |
| **Corrected proposed behavior** | • **Status label (`[DESIGN]`):** Classify **Gemini browser execution** explicitly as **`UNVERIFIED — pending separate protocol experiment`** (excluded from ACP v1.0).<br>• **Decoupled architecture requirement:** Keep published `.network.json` graphs provider-agnostic (model name is only a hint per `[SPEC §2.1]`). Define **concrete exit criteria** for the future Gemini compatibility experiment: (a) CORS preflight & response on target endpoint, (b) OpenAI-compatible `POST /chat/completions` streaming, (c) reliable multi-step tool calling & agent hand-offs, (d) compatibility with `conformance/check_site.mjs` `P2 page.model` (`CONFORMANCE_GEMINI_API_KEY`).<br>• **No premature lock-in:** Do **not** commit `agent-manifest.json`'s default `llm_router.base_url`, `byok_router`, or `llm_config.model_name` until that experiment completes. Explicitly record fallback architecture: any verified OpenAI-compatible provider from `docs/providers/providers.md` (e.g., Otari, OpenRouter, OpenAI) or a server-side `publisher_funded` proxy (which keeps Gemini server-side while exposing OpenAI-compatible SSE to the browser).<br>• **Separate embedding usage:** Note that backend **Gemini embeddings** (called server-side by Scholarship Services FastAPI, never from browser) do **not** depend on browser CORS—though exact model ID and dimension remain locked during the future backend setup milestone. |
| **Official spec / runtime evidence** | `docs/providers/providers.md` (omits Gemini); `conformance/manifest_rules.mjs` (`KEYED_PROVIDERS` includes `generativelanguage.googleapis.com`); `conformance/README.md` (`CONFORMANCE_GEMINI_API_KEY`). |
| **Dependencies** | Independent of P0-01/P0-02; gates final `agent-manifest.json` defaults and `P0-03` proxy activation decision. |
| **Acceptance criteria** | Zero claims that Gemini works directly from browsers; clear distinction between browser inference (unverified) and server-side embeddings; explicit experiment exit criteria documented. |
| **Implementation risks** | Choosing an untested model/endpoint later may fail tool-calling or `P2 page.model`; keeping the router pluggable mitigates lock-in. |

---

## 5. P1 Database Correction Matrix

*(Target doc: `docs/architecture/database-design.md`, plus ER diagram updates in `## 2.1` / `## 2.2` and algorithm updates in `docs/architecture/LLD.md` `### 5.1` / `### 5.2`.)*

| Table (`DB`) | Existing Fields (Relevant) | Proposed New / Changed Fields | Data Type | Constraints & Nullability | Indexing / FK | Migration Implications |
|---|---|---|---|---|---|---|
| **`user_sessions`** *(NEW — Portal DB)* | *(None)* | `id`, `user_id`, `token_hash`, `csrf_token_hash`, `created_at`, `expires_at`, `revoked_at`, `last_seen_at`, `user_agent_summary` | `UUID`, `UUID`, `TEXT`, `TEXT`, `TIMESTAMPTZ` × 4, `TEXT` | `id PK`; `user_id NOT NULL FK`; `token_hash NOT NULL UNIQUE` (SHA-256 of opaque session token, never raw token); `csrf_token_hash NOT NULL`; `expires_at NOT NULL`; `revoked_at NULL`; `user_agent_summary NULL` | FK `user_id → users(id) ON DELETE CASCADE`; B-tree `(user_id, revoked_at)`, `(expires_at)` for cleanup | Purely additive table (satisfies `NFR-07` stateless replicas + `POST /api/v1/auth/logout` revocation). Alternative: signed stateless JWT + denylist rejected for MVP because opaque DB-backed sessions simplify instant logout & CSRF binding. |
| **`saved_scholarships`** *(Portal DB)* | `id`, `user_id`, `scheme_code`, `source_network_origin`, `scheme_name`, `provider`, `last_eligibility_status`, `official_application_url`, `source_verified_at`, `notes`, `saved_at`, `updated_at` | **Add:** `official_scheme_url`, `financial_benefits_snapshot`, `application_deadline`, `deadline_status`, `scheme_verification_status`, `coverage` | `TEXT`, `JSONB`, `DATE`, `TEXT`, `TEXT`, `TEXT` | `official_scheme_url NULL CHECK (^https://)`; `financial_benefits_snapshot NOT NULL DEFAULT '{}'::jsonb`; `application_deadline NULL`; `deadline_status NOT NULL DEFAULT 'not_published' CHECK (IN ('published','not_published','closed','rolling','needs_reverification'))`; `CHECK` tying `published → deadline IS NOT NULL` and `not_published → deadline IS NULL`; `scheme_verification_status NULL CHECK (IN ('verified','draft','stale','archived'))`; `coverage NULL CHECK (IN ('gujarat_state','central'))` | Existing `UNIQUE (user_id, source_network_origin, scheme_code)`; add partial B-tree `(user_id, application_deadline) WHERE application_deadline IS NOT NULL` for dashboard sorting (`FR-14`) | Additive nullable/defaulted columns; enables `FR-14` upcoming verified deadlines without cross-DB queries. |
| **`student_profiles`** *(Portal DB)* | `annual_family_income`, `income_band` (`TEXT NULL`), `reservation_category`, `gender`, `domicile_state`, `extra_scheme_attributes` | **Tighten:** `income_band` canonical enum; document bounded enums/allowlists for `reservation_category`, `gender`, `domicile_state`, `extra_scheme_attributes` | `TEXT` (with `CHECK`) | Canonical `income_band CHECK (income_band IS NULL OR income_band IN ('below_1_lakh','1_to_2_lakh','2_to_3_lakh','3_to_6_lakh','6_to_8_lakh','8_to_10_lakh','above_10_lakh'))` (INR/year; **proposed bands** covering common Gujarat/central cut-offs — verify exact thresholds during scheme curation!). Optional `CHECK` that `reservation_category` uses canonical curated codes or `NULL`. Keep `extra_scheme_attributes` schema-validated in Pydantic. | Existing unique `user_id` | No breaking change before initial migration; keep both `annual_family_income` (exact optional) and `income_band` (privacy-preserving alternative). |
| **`consent_records`** *(Portal DB)* | `session_hash` (`TEXT NOT NULL`), `decision`, `scope`, `approved_fields`, `created_at` | **Add:** `expires_at`, `revoked_at`; clarify `session_hash` provenance | `TIMESTAMPTZ`, `TIMESTAMPTZ` | `expires_at NULL` (populated for `session_origin` scope); `revoked_at NULL`; `CHECK (decision != 'revoked' OR revoked_at IS NOT NULL)` (or append-only revocation row — **recommended:** keep `consent_records` append-only and add `parent_consent_id UUID NULL FK` so original `approved` row stays auditable!) | Self-FK `parent_consent_id → consent_records(id) ON DELETE SET NULL`; index `(session_hash, created_at DESC)`, `(user_id, created_at DESC)` | Additive; preserves immutable audit trail when student revokes consent. |
| **`eligibility_rule_groups`** *(NEW — Scholarships DB)* | *(None — `condition_type` was duplicated on every row of `eligibility_rules`)* | `id`, `scheme_id`, `group_code`, `condition_type`, `is_mandatory`, `description`, `display_order` | `UUID`, `UUID`, `TEXT`, `TEXT`, `BOOLEAN`, `TEXT`, `SMALLINT` | `id PK`; `scheme_id NOT NULL FK`; `group_code NOT NULL`; `UNIQUE (scheme_id, group_code)`; `condition_type NOT NULL CHECK (IN ('all_of','any_of'))`; `is_mandatory NOT NULL DEFAULT TRUE` | FK `scheme_id → scholarship_schemes(id) ON DELETE CASCADE` | **Eliminates contradictory `all_of`/`any_of` inside one group structurally!** |
| **`eligibility_rules`** *(Scholarships DB)* | `scheme_id`, `rule_code`, `rule_group TEXT`, `condition_type TEXT`, `profile_field`, `operator`, `expected_value`, `is_mandatory`, `rule_version` | **Replace** `rule_group` + `condition_type` with `rule_group_id UUID NOT NULL FK`; tighten `operator` enum to include `<` / `>` (`lt`, `gt`) | `UUID`, `TEXT` | `rule_group_id NOT NULL REFERENCES eligibility_rule_groups(id) ON DELETE CASCADE`; `operator CHECK (IN ('eq','neq','in','not_in','gt','gte','lt','lte','between','boolean_is','contains_any'))`; `profile_field` validated against allow-listed registry; keep `source_id NOT NULL FK` | `UNIQUE (scheme_id, rule_code, rule_version)`; index `(rule_group_id, is_active)` | Guarantees every rule in a group shares a single `all_of` or `any_of` combinator. |
| **`scholarship_schemes`** *(Scholarships DB)* | `categories TEXT[]`, `education_levels TEXT[]`, `application_start`, `application_deadline`, `deadline_status`, `localized_names`, `localized_summaries` | **Add column:** `application_steps JSONB NOT NULL DEFAULT '[]'::jsonb` *(ordered verified steps array `[{step_no, title, description, localized, official_ref}]`)*; **Add `CHECK` constraints** | `JSONB` + `CHECK`s | • `CHECK (categories <@ ARRAY['merit','means','category_specific','disability','gender_specific','special']::text[] AND array_length(categories, 1) >= 1)`<br>• `CHECK (education_levels <@ ARRAY['ug','pg']::text[] AND array_length(education_levels, 1) >= 1)`<br>• `CHECK (application_deadline IS NULL OR application_start IS NULL OR application_deadline >= application_start)`<br>• `CHECK ((deadline_status = 'published' AND application_deadline IS NOT NULL) OR (deadline_status = 'not_published' AND application_deadline IS NULL) OR deadline_status IN ('closed','rolling','needs_reverification'))`<br>• `CHECK (localized_names <@ ...)` — JSONB key validation trigger/check restricting keys to `{'en','gu','hi'}` (same for `localized_summaries`) | Existing GIN on `categories`, `education_levels` + B-tree `(verification_status, coverage, deadline_status)` | Resolves Contradiction **C9** (`application_steps_summary` now backed by structured provenance-linked data, not chunk extraction alone). |
| **`scholarship_chunks`** *(Scholarships DB)* | `language`, `content`, `search_vector TSVECTOR` | **Clarify lexical engine & Indic tokenization:** specify PostgreSQL `to_tsvector` config per language + honest BM25 note | `TSVECTOR` | • For `language = 'en'`: `'english'` dictionary (weighted title/aliases/summary/body).<br>• For `language IN ('gu','hi')`: **`'simple'` dictionary** with **Unicode NFC normalization** at ingestion/query time (avoids English stemming corrupting Gujarati/Devanagari tokens; optionally pair with `pg_trgm` GIN index on `content` for partial/fuzzy Indic matches).<br>• Document explicitly: PostgreSQL `ts_rank_cd` is a **BM25-like lexical approximation**, **not true Okapi BM25** (no corpus IDF saturation / `k1`,`b`). Record true BM25 upgrade option (e.g., lightweight Python `rank-bm25` over curated MVP corpus or `pg_search` extension) as `[DESIGN]` choice for the retrieval build phase. | GIN on `search_vector`; optional GIN `gin_trgm_ops` on normalized title/content for `gu`/`hi` | Prevents silently broken Gujarati/Hindi lexical search. |
| **`scholarship_embeddings`** *(Scholarships DB)* | `embedding VECTOR(768)` | **Parameterize dimension + HNSW compatibility rule** | `VECTOR(<dim>)` (or `HALFVEC(<dim>)`) | Explicitly state: **exact `<dim>` is locked only after Gemini embedding model ID is finalized** (not hardcoded yet). Flag **`pgvector` HNSW 2,000-dimension limit** on standard `vector` (`vector_cosine_ops`): if selected model outputs > 2,000 dims (e.g., 3,072), use either Matryoshka/truncated output dimension ≤ 2,000 (e.g., 768 or 1,536) **or** `halfvec` (`halfvec_cosine_ops`, supports up to 4,000 dims in pgvector ≥ 0.7). Keep `embedding_model` + `embedding_version` unique constraint. | `HNSW` index matching final column type (`vector_cosine_ops` or `halfvec_cosine_ops`) | Prevents migration failure if final Gemini embedding model exceeds 2,000 dimensions. |

### Exact Deterministic `income_band` Interval Comparison Semantics (`LLD.md` §5.1)

Represent each canonical `income_band` as a closed/half-open INR-per-annum interval `[L, U]` (`above_10_lakh` → `[1000000, +∞)`):

| Canonical Band Key | Interval `[L, U]` (INR/year) |
|---|---|
| `below_1_lakh` | `[0, 100000)` |
| `1_to_2_lakh` | `[100000, 200000)` |
| `2_to_3_lakh` | `[200000, 300000)` |
| `3_to_6_lakh` | `[300000, 600000)` |
| `6_to_8_lakh` | `[600000, 800000)` |
| `8_to_10_lakh` | `[800000, 1000000)` |
| `above_10_lakh` | `[1000000, +∞)` |

*(Note: `[L, U)` means `L <= value < U` for finite bands — avoids ambiguous overlap at exact boundaries like `₹2,00,000`. If both `annual_family_income` exact value AND `income_band` are supplied, exact numeric value takes precedence unless contradictory → flag validation warning / `insufficient_information`.)*

For an interval `I = [L, U)` evaluated against rule threshold `T` (or closed rule range `[A, B]`):

| Operator | `satisfied` (holds for **every** `x ∈ I`) | `unmet` (holds for **no** `x ∈ I`) | `insufficient_information` (overlaps boundary) |
|---|---|---|---|
| **`lte` (`x <= T`)** | `U <= T` (for closed upper) or strict half-open `U - ε <= T` → safely **`U <= T`** | **`L > T`** | `L <= T < U` (band straddles `T`) |
| **`lt` (`x < T`)** | **`U <= T`** (since `x < U <= T`) | **`L >= T`** | `L < T < U` |
| **`gte` (`x >= T`)** | **`L >= T`** | **`U <= T`** (since `x < U <= T`) | `L < T < U` |
| **`gt` (`x > T`)** | **`L > T`** | **`U <= T`** (since `x < U <= T`) | `L <= T < U` |
| **`between` (`A <= x <= B`)** | **`L >= A` AND `U <= B`** | **`U <= A` OR `L > B`** | Partial overlap (`I ∩ [A, B] ≠ ∅` and `I ⊄ [A, B]`) |

**Invariant:** Exact `annual_family_income` takes precedence when provided; when only `income_band` is provided and overlaps the threshold, the engine **MUST** return `insufficient_information` and explain the exact threshold needed (requesting exact income or narrowed band only if the student chooses to refine).

**`rule_group` aggregation invariant:**
- Within an `all_of` group: any mandatory `unmet` → group `unmet`; else any mandatory `missing_data` → group `missing_data`; else `satisfied`.
- Within an `any_of` group: any rule `satisfied` → group `satisfied`; else any rule `missing_data` → group `missing_data`; else all rules `unmet` → group `unmet`.
- Across mandatory groups for a scheme: `AND` combination (any mandatory group `unmet` → `not_eligible`; else any mandatory group `missing_data` → `insufficient_information`; else all mandatory groups `satisfied` → `potentially_eligible`).

---

## 6. P1 API Correction Matrix

*(Target doc: `docs/api/api-design.md` — all endpoints remain internal FastAPI `/api/v1/*` contracts, strictly separated from Open Agentic Web protocol files.)*

| Change | Method | Path | Purpose | Auth | Request Schema (Key Fields) | Response Schema (Key Fields) | Errors | Idempotency | Authz Rules | FR Link |
|---|---|---|---|---|---|---|---|---|---|---|
| **ADD** | `DELETE` | `/api/v1/profile` | Clear entire student profile while keeping account intact | Session cookie + CSRF | *(None)* | `200 OK` `{ "cleared": true, "profile": {} }` (or `204`) | `401`, `403` (CSRF) | Idempotent | `user_id == current_user.id` | `FR-01` |
| **ADD** | `POST` | `/api/v1/auth/migrate-guest` | Optionally import student-confirmed guest profile & saved scholarships after signup/login | Session cookie + CSRF | `{ confirm: true, profile?: ProfilePatch, saved_items?: SavedCreate[], merge_strategy: "fill_missing" \| "overwrite" }` | `200 OK` `{ imported_profile_fields[], imported_saved_count, skipped_duplicates[] }` | `401`, `403`, `422`, `429` | Idempotent for saved duplicates (`UNIQUE` key) | Owner only; `extra="forbid"` rejects disallowed PII | `FR-16` |
| **CLARIFY** | `POST` | `/api/v1/saved` | Bookmark scholarship snapshot + initial checklist items (upsert/idempotent contract) | Session cookie + CSRF | Adds `official_scheme_url?`, `financial_benefits_snapshot?`, `application_deadline?`, `deadline_status`, `scheme_verification_status?`, `coverage?` | `201 Created` (new) or `200 OK` (already exists — idempotent return, or `?strict=true` → `409`); explicit choice: **recommend `201` on create / `200` idempotent existing-record return** | `401`, `403`, `422` | **Fully idempotent** on `(user_id, source_network_origin, scheme_code)` | Owner only | `FR-15` |
| **ADD** | `POST` | `/api/v1/consent/{consent_id}/revoke` | Revoke a previously approved consent record (append-only revocation event referencing `parent_consent_id`) | Guest cookie **or** session cookie (+ CSRF if cookie-auth) | `{ reason?: string }` | `200 OK` `{ consent_id, parent_consent_id, decision: "revoked", revoked_at }` | `401`/`403`, `404`, `409` (already revoked/declined) | Idempotent (`409` or return existing revocation) | Matches authenticated `user_id` OR server-issued `session_hash` | `FR-10` |
| **CLARIFY** | `POST` | `/api/v1/consent` | Record explicit consent decision; **server issues/derives `session_hash`** (never trusts client-supplied `session_hash`!) | Public (server-issued `HttpOnly` guest session cookie created on demand) or authenticated session | `{ request_correlation_id, destination_origin, destination_network, purpose, approved_fields[], decision: "approved"\|"declined", scope }` (no `session_hash` in request!) | `201 Created` `{ id, decision, scope, created_at, expires_at? }` | `403` (CSRF for auth), `422`, `429` | Optional `Idempotency-Key` / dedup on `(session_hash, request_correlation_id, destination_origin)` | Rate-limited per IP + session cookie | `FR-10` |
| **CLARIFY** | `POST` | `/api/v1/scholarships/search` | Hybrid retrieval with strict `top_k` bounds & staleness metadata | Public read-only | `top_k: integer` (`default=10, ge=1, le=20`); `query` (`min_length=2, max_length=1000`); `filters`; `lang` | Adds `verification_status`, `is_stale: boolean`, `staleness_warning?`, `deadline_status`, `retrieval_mode: "hybrid"` to each item | `422`, `429`, `503` | Safe read (no side effect) | Rate-limited; returns `verified` (plus flagged `stale` only if `include_stale=true` — default `false`) | `FR-02`, `FR-03` |
| **CLARIFY** | `POST` | `/api/v1/eligibility/evaluate` | Consistent income contract accepting exact numeric **or** canonical `income_band` | Public read-only | `student_attributes` accepts `annual_family_income?: number` **and/or** `income_band?: IncomeBandEnum`; `scheme_codes` (`1..20` items) | Adds `income_evaluation_note?`, `is_stale`, `verification_status`, and exact missing-field rationale when band overlaps threshold | `404`, `422`, `429` | Safe read | Rate-limited | `FR-04`, `FR-05` |
| **CLARIFY** | `GET` | `/api/v1/scholarships/{scheme_code}/documents` | Return structured `application_steps[]` alongside `documents[]` | Public read-only | `?lang=en\|gu\|hi` | Adds `application_steps[]`, `verification_status`, `is_stale`, `last_verified_at` | `404`, `422`, `429` | Safe read | Public read | `FR-06`, `FR-07` |
| **ADD (Optional)** | `POST` | `/api/v1/llm/chat/completions` | **Optional** `publisher_funded` OpenAI-compatible SSE forwarding proxy on Origin A (disabled unless enabled via config) | Public, strict IP/session quota & model allowlist (NEVER reads/forwards browser `Authorization` header!) | OpenAI Chat Completions JSON (`model`, `messages`, `tools?`, `stream: true`); body size capped | Streamed SSE response verbatim; CORS header on **all** responses incl. `429` (`text/plain`) | `400`, `403` (disallowed model), `429`, `502`/`503` | Non-idempotent inference | Disabled if `publisher_funded` off; enforces `max_tokens` & spend cap | `FR-17` |
| **ADD** | `GET` / `PATCH` | `/api/v1/admin/sources`, `/api/v1/admin/schemes/{code}/status`, `/api/v1/admin/audit` | Complete curator lifecycle (view sources, transition `verified`/`stale`/`archived`, review audit logs) | Curator/Admin RBAC auth (not public, not MCP) | Status transition `{ verification_status, reason }` | Paginated sources / updated scheme / redacted audit events | `401`, `403`, `404`, `422`, `429` | `PATCH` idempotent | Strict admin role; rate-limited; audit-logged | `FR-18` |

*(No existing endpoint or functionality is removed; `GET /api/v1/scholarships/{code}` also gains `verification_status`, `is_stale`, and `application_steps[]`.)*

---

## 7. P1 Security Correction Matrix

*(Target docs: `docs/architecture/security-architecture.md`, `docs/architecture/deployment-architecture.md`, `docs/architecture/agentic-web-conformance.md`. **Zero modifications to official `runtime/` files proposed.**)*

| ID | Threat | Attack Scenario | Existing Control | Proposed Additional Control | Enforcement Layer | Acceptance Test |
|---|---|---|---|---|---|---|
| **SEC-01** | **CSRF on cookie-authenticated Portal APIs** | Malicious site triggers state-changing `PATCH /profile`, `POST /saved`, `DELETE /auth/me` via victim's `HttpOnly` cookie | `SameSite=Lax` cookie | Synchronizer CSRF token (bound to `user_sessions.csrf_token_hash`, sent in `X-CSRF-Token` header) **plus** strict `Origin` / `Sec-Fetch-Site` check on all non-safe methods (`POST`, `PATCH`, `PUT`, `DELETE`). | Origin A FastAPI middleware + frontend API client | Cross-origin or missing/mismatched `X-CSRF-Token` returns `403 Forbidden`. |
| **SEC-02** | **Unrestricted Web Worker execution** | Compromised/untrusted code inside runtime worker attempts network exfiltration or nested workers | No coded tools used in MVP | Serve `runtime/sandbox-worker.js` with exact official CSP: `default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'`. | Frontend static host / reverse proxy headers (both Origin A & Origin B) | Response header check confirms exact CSP on `/runtime/sandbox-worker.js`. |
| **SEC-03** | **DOM XSS / script injection into chat & runtime** | Untrusted HTML/markdown in retrieved chunk or partner reply injects scripts | React escaping; no `dangerouslySetInnerHTML` | Document & enable Trusted Types policy matching unmodified runtime: `Content-Security-Policy: require-trusted-types-for 'script'; trusted-types agentify-website`. Any CivicBridge HTML helper uses `trustedHtml` from `runtime/trusted-types.js` (single module URL, no `?v=` query). | Frontend HTTP headers + app UI code | Browser console shows zero Trusted Types violations during chat/rendering; raw `<script>`/`onerror=` strings never execute. |
| **SEC-04** | **CSP `connect-src` blocking custom BYOK routers** | Student enters a valid custom OpenAI-compatible router URL in `AI model settings`, blocked silently by strict static `connect-src` | Static `connect-src` allowlist drafted | Explicitly document the trade-off: **Option A (Strict default):** allow only known verified routers (`api.otari.ai`, `openrouter.ai`, `api.openai.com`, `generativelanguage.googleapis.com` if verified, plus `<Origin B>`); clearly inform user if a custom router is blocked. **Option B (Flexible BYOK):** `connect-src 'self' https:` — wider egress, higher exfiltration risk if XSS occurs. Recommend **Option A** for MVP default and flag trade-off for owner sign-off. | Frontend CSP config + `ModelSettingsPanel` UX note | Test allowed router succeeds; disallowed arbitrary host fails loudly with clear message (Option A). |
| **SEC-05** | **Unauthenticated consent-log spam & `session_hash` spoofing** | Attacker floods `POST /api/v1/consent` or forges another user's `session_hash` | None specified | Issue opaque server-signed `HttpOnly; SameSite=Lax; Secure` guest session cookie; backend computes salted SHA-256 `session_hash` internally (ignores client value); enforce per-IP + per-session rate limit (e.g., 30 req/min/IP — proposed target to tune). | Origin A FastAPI middleware + `consent_service` | Forged `session_hash` in JSON body is rejected (`422 extra="forbid"`); flood triggers `429` with `Retry-After`. |
| **SEC-06** | **Admin curation brute-force & single-admin compromise** | Credential stuffing or accidental deletion of verified Gujarat schemes | Dedicated admin auth separated from `/mcp` | Add strict rate limiting (e.g., 5 req/min/IP + exponential backoff) on `/api/v1/admin/*`; recommend RBAC roles (`curator` vs `reviewer`/`admin`) and **soft-archive only** (no hard `DELETE` of verified schemes with history); log all admin mutations with actor ID & diff metadata. | Origin B FastAPI middleware + `curation_service` | Unauthorized call returns `401`/`403`; repeated failures trigger `429`; verified scheme cannot be hard-deleted without archive workflow. |
| **SEC-07** | **180-day loopback BYOK cookie leak during local dev** | Developer tests two sites on same hostname or leaves test API key in loopback cookie for 180 days | Distinct hostnames (`127.0.0.1` vs `localhost`) | Document explicitly that `runtime/byok.js` persists loopback cookies for **180 days** on `localhost`/`127.0.0.1`; require low-spending-limit keys for local testing, plus mandatory cleanup checklist: **Delete setup** in `AI model settings` + close tab. | Developer runbook (`security-architecture.md` §4 & `deployment-architecture.md` §2) | Runbook & `README.md` document exact 180-day cookie warning and cleanup steps. |
| **SEC-08** | **Local Docker DB/API exposure on LAN** | Unqualified `ports: "5432:5432"` binds `0.0.0.0`, exposing dev DB/API on shared campus/café Wi-Fi | Separate Docker bridge networks | Explicitly mandate `127.0.0.1:` prefix on **every** host-mapped dev port (`127.0.0.1:5432:5432`, `127.0.0.1:5433:5432`, `127.0.0.1:8000:8000`, `127.0.0.1:8001:8001`, etc.). | `deployment-architecture.md` §2 (future `docker-compose.yml`) | Future `docker-compose.yml` review confirms zero `0.0.0.0` bindings on DB/backend ports. |
| **SEC-09** | **Session fixation / un-revocable logout** | Stolen cookie remains valid after user logs out across multi-replica deployments | Cookie clear on client | Store SHA-256 `token_hash` in `user_sessions`; rotate session token on login; mark `revoked_at = now()` on logout; reject expired/revoked tokens server-side. | Origin A `auth_service` + `user_sessions` | Old cookie reused after `POST /api/v1/auth/logout` returns `401`. |

---

## 8. Cross-Document Change Matrix

| Document | Exact Sections to Update | P0 / P1 Items Reflected | Key Consistency Anchor |
|---|---|---|---|
| `README.md` | Whole file (encoding), `## 5. AI, retrieval...`, `## 7. Technology stack`, `## 14. Development roadmap` | Hygiene, `P0-04`, `P1-DB` (BM25 caveat) | Clean UTF-8 (no BOM), Phase 3 marked completed (spec verified), Gemini noted as unverified for browser runtime |
| `docs/architecture/HLD.md` | `## 5. Logical Architecture Diagram`, `## 8. Agent Responsibilities`, `## 9. Cross-Network...`, `## 10. AI and Retrieval...`, `## 12. Security Boundaries`, `## 15. Assumptions and Constraints` | `P0-01`, `P0-02`, `P0-03`, `P0-04`, `P1-DB` (BM25) | Consistent 6-agent responsibilities, 3 routing modes, Gemini unverified label, BM25 approximation note |
| `docs/architecture/LLD.md` | `### 2.1`, `### 3.1`, `## 4. Agent Interfaces...` (`Local Site Actions`), `### 5.1 Deterministic Eligibility Engine`, `### 5.2 Hybrid Retrieval Service`, `### 6.2 Browser-Side Agent Turn Lifecycle` | `P0-02`, `P0-03`, `P1-DB` (income interval, rule_group, Indic search), `P1-SEC` (`onConsent`, `write` vs `irreversible`, Trusted Types) | `income_band` interval table, `all_of`/`any_of` invariants, `'simple'` Indic tokenization, `effect: "write"` confirmation note |
| `docs/architecture/agent-architecture.md` | `### 2.1`, `### 3.1`–`3.3`, `### 3.6`, `### 4.1`, `## 5. Discovery Workflow Rules`, `## 6. Consent Workflow Details`, `## 7. Response Validation...` | `P0-01`, `P0-02`, `P1-DB` (`application_steps`) | Direct HTTPS URL (no `link_slots`), `website_list_known_services`, `engine.onConsent`, `partner_rules`, structured `application_steps` |
| `docs/architecture/agentic-web-conformance.md` | `## 1. Verified Official Spec...`, `## 2. Required Public Artefacts`, `### 3.1`, `### 3.2`, `### 5.1`–`5.3`, `## 6. Consent Behaviour`, `## 7. Model Credential Isolation...`, `## 8. Compliance Checklist`, `## 10. Known Limitations...` | `P0-01`, `P0-02`, `P0-03`, `P0-04`, `P1-SEC` (worker CSP, Trusted Types, `data-agent-check`) | Adds `how_it_works.md` & `bundle_and_hosting.md` to §1, full MCP CORS + self-peer, `base_url != byok_router`, Gemini exit criteria |
| `docs/architecture/database-design.md` | `## 1`, `### 2.1`, `### 2.2`, `### 3.1`–`3.3`, `### 3.5`, `### 4.2`–`4.6`, `## 5. Indexing Strategy` | All 9 `P1-DB` items + `SEC-09` (`user_sessions`) | Canonical `income_band`, `eligibility_rule_groups`, `saved_scholarships` snapshots, `application_steps`, `tsvector` Indic config, HNSW 2,000-dim cap |
| `docs/architecture/deployment-architecture.md` | `## 2. Local Development Architecture`, `## 3. Production Deployment Architecture`, `## 4. Environment Configuration...`, `## 5. HTTPS, CORS & Reverse Proxy Headers`, `## 6. Health Checks...`, `## 8. Independent Deployment Checklist` | `P0-01`, `P0-03`, `P1-SEC` (`sandbox-worker.js` CSP, `127.0.0.1:`, 180-day cookie, staleness job) | Exact MCP CORS/SSE/no-redirect headers, `bridge/` framing rule (no CORS `*`), `SCHOLARSHIPS_PUBLIC_URL`, proxy env vars |
| `docs/architecture/security-architecture.md` | `## 2. Authentication & Authorisation`, `### 3.1`, `## 4. Credential Management...`, `### 6.2 CORS Matrix`, `### 6.3 CSP & Security Headers`, `## 8. Rate Limiting...`, `## 10. Threat and Mitigation Table` | `P0-01`, `P0-03`, all 9 `P1-SEC` items | CSRF token, worker CSP, Trusted Types, BYOK `connect-src` options, consent & admin rate limits, 180-day cookie warning |
| `docs/api/api-design.md` | `## 2`, `### 3.1`–`3.4`, new `### 3.6`, `### 4.1`–`4.4`, `## 5` | All 9 `P1-API` items + `P0-01` + `P0-03` | `DELETE /profile`, `migrate-guest`, idempotent `POST /saved`, `revoke`, server `session_hash`, `top_k`, `is_stale`, optional proxy |
| `docs/requirements/functional-requirements.md` | `FR-01`, `FR-07`, `FR-08`, `FR-09`, `FR-10`, `FR-15`, `FR-16`, `FR-17`, `FR-18`, `## 4. Traceability Matrix` | `P0-02`, `P0-03`, `P0-04`, `P1-API`, `P1-DB` | Aligns consent revocation, clear profile, guest migration, save idempotency, staleness & archive lifecycle, Gemini caveat |
| `docs/requirements/non-functional-requirements.md` | `NFR-01`, `NFR-05`, `NFR-08`, `NFR-11`, `### 2.4 Maintainability & Testing Gates` | `P1-SEC`, `P1-DB` (Indic NFC), `README` encoding | Adds CSRF/worker CSP/Trusted Types to `NFR-05`, load baseline note to `NFR-01`, NFC normalization to `NFR-11`, encoding check to CI gates |

---

## 9. Dependency Ordering

```mermaid
flowchart LR
    P04["P0-04\nGemini Status & Exit Criteria"] --> P03["P0-03\nBYOK & publisher_funded Proxy"]
    P01["P0-01\nMCP Transport, CORS & Self-Peer"] --> P02["P0-02\nAgent Linking, onConsent & links.json"]
    P01 --> P1SEC["P1-SEC\nWorker CSP, Trusted Types,\nCSRF, Rate Limits, Cookies"]
    P02 --> P1API["P1-API\nConsent Revoke, Profile Clear,\nMigrate, Saved Idempotency"]
    P03 --> P1API
    P1DB["P1-DB\nSessions, Snapshots, Income Bands,\nRule Groups, Indic Search, HNSW"] --> P1API
    P1DB --> P1SEC
    P1API --> REQ["FR / NFR / README\nTraceability & Encoding"]
    P1SEC --> REQ
```

**Recommended application order for documentation edits:**
1. Anchor contracts first: **`agentic-web-conformance.md`** + **`database-design.md`**
2. Propagate to core architecture: **`HLD.md`** → **`LLD.md`** → **`agent-architecture.md`**
3. Propagate to interface & ops specs: **`api-design.md`** → **`security-architecture.md`** → **`deployment-architecture.md`**
4. Align requirements & entry point: **`functional-requirements.md`** → **`non-functional-requirements.md`** → **`README.md`** (encoding fix + wording sync)

---

## 10. Risk Assessment

| Risk | Likelihood | Impact | Mitigation in Plan |
|---|---|---|---|
| **R1 — Upstream `agentic-web` spec changes before submission (deadline Jan 11, 2027)** | Medium | High | Keep SHA pinned (`b33d11b22326668f030ab7496083980b0b6fc5db`); schedule upstream diff check before Milestone 3 implementation and before final judging. |
| **R2 — Gemini OpenAI-compatible browser CORS / tool-calling fails in future experiment** | Medium | High | `P0-04` explicitly decouples network definitions from Gemini; fallback to verified providers (`providers.md`) or `publisher_funded` proxy (which keeps Gemini server-side). |
| **R3 — Reverse proxy silently redirects `/mcp` → `/mcp/`** | High | High | `P0-01` explicitly mandates no redirect (`redirect: "error"` in `runtime/mcp.js`) and adds it to acceptance tests. |
| **R4 — Overly strict CSP `connect-src` blocks visitor BYOK routers** | Medium | Medium | `SEC-04` surfaces explicit trade-off (Option A strict allowlist vs. Option B `https:`) for owner decision prior to editing CSP docs. |
| **R5 — Proposed `income_band` brackets don't match real Gujarat scheme cut-offs** | Medium | Medium | Bands are labeled **proposed defaults**; exact thresholds must be validated when curating Digital Gujarat / NSP schemes before locking DB `CHECK` constraint. |
| **R6 — 140-char consent card preview truncates attributes** | High | Medium | `P0-02` mandates compact delegated request string ≤ 140 chars + pre-delegation field-review UI via `site.js` (outside `runtime/`). |
| **R7 — `ts_rank_cd` underperforms on Gujarati/Hindi queries** | Medium | Medium | Pair `'simple'` dictionary + NFC normalization + `pg_trgm` + multilingual `pgvector` embeddings; track benchmark for optional Python `rank-bm25` upgrade. |

---

## 11. Acceptance Criteria for Completing This Documentation Correction Pass

Before moving from documentation corrections to the future **Protocol Experiment Milestone**:

1. **Zero P0 contradictions** across all 11 documents (`MCP` URL/CORS/headers/redirects/self-peer, `link_slots`, `onConsent`, `publisher_funded` vs `byok_router`, Gemini marked unverified).
2. **All 9 P1 DB items** reflected consistently in `database-design.md` (tables + both Mermaid `erDiagram`s + constraints + indexes) and `LLD.md` §5.1–§5.2.
3. **All 9 P1 API items** reflected in `api-design.md` with matching `FR-*` traceability and zero dropped functionality.
4. **All 9 P1 Security items** reflected in `security-architecture.md` and `deployment-architecture.md` with **zero proposed edits to official `runtime/` files**.
5. **`README.md` clean UTF-8 without BOM** (0 mojibake sequences) and Phase 3 roadmap wording aligned.
6. **Automated doc check passes:** 0 broken relative links, 0 Mermaid header/fence errors, 100% canonical agent/status/entity consistency.

---

## 12. Proposed Document-by-Document Implementation Sequence

*(To execute ONLY after your explicit approval of ACP v1.0)*

| Step | File | Edit Scope |
|---|---|---|
| 1 | `docs/architecture/agentic-web-conformance.md` | Add `how_it_works.md` & `bundle_and_hosting.md` to §1; P0-01 MCP/CORS/`agent-mcp.json`/`bridge/` rules; P0-02 direct URL + `onConsent` + `linking.exports[].aliases`; P0-03 `base_url != byok_router` & streaming/error CORS; P0-04 Gemini experiment exit criteria; worker CSP & Trusted Types & `data-agent-check` marks. |
| 2 | `docs/architecture/database-design.md` | Add `user_sessions` and `eligibility_rule_groups`; expand `saved_scholarships`; tighten `student_profiles` (`income_band`), `consent_records` (`parent_consent_id`, `expires_at`, `revoked_at`), `scholarship_schemes` (`application_steps` + `CHECK`s), `eligibility_rules` (`rule_group_id`, `gt`/`lt`), `scholarship_chunks` (Indic `'simple'` + NFC + BM25 note), `scholarship_embeddings` (`VECTOR(<dim>)` + HNSW 2,000-dim cap); update both ER diagrams and indexes. |
| 3 | `docs/architecture/HLD.md` | Sync `service_discovery_agent` description & diagram, 3 LLM routing modes, Gemini unverified status, and BM25-like approximation wording. |
| 4 | `docs/architecture/LLD.md` | Sync `website_list_known_services`, `effect: "write"` confirmation note, `engine.onConsent`, `income_band` interval comparison matrix & `rule_group` aggregation rules, Indic lexical search + NFC, Trusted Types `trustedHtml` rule, and `user_sessions` module. |
| 5 | `docs/architecture/agent-architecture.md` | Sync `service_discovery_agent` (no passive remote-manifest tool), direct HTTPS peer URL (no `link_slots`), compact ≤ 140-char delegated request strategy, `onConsent` workflow diagram/notes, CRUSE blocking enforcement, and structured `application_steps[]`. |
| 6 | `docs/api/api-design.md` | Add `DELETE /api/v1/profile`, `POST /api/v1/auth/migrate-guest`, `POST /api/v1/consent/{id}/revoke`, optional `POST /api/v1/llm/chat/completions`, curator status/sources/audit routes; clarify idempotent `POST /api/v1/saved`, server-issued `session_hash`, `top_k` bounds, `is_stale`/`verification_status`, and `income_band` eligibility contract. |
| 7 | `docs/architecture/security-architecture.md` | Add CSRF synchronizer + `Origin`/`Sec-Fetch-Site`, exact MCP CORS headers, `sandbox-worker.js` CSP, Trusted Types, BYOK `connect-src` trade-off note, consent & admin rate limits, soft-archive RBAC, 180-day loopback cookie warning, `user_sessions` revocation. |
| 8 | `docs/architecture/deployment-architecture.md` | Fix `bridge/` framing vs CORS rule, add MCP CORS/SSE/no-redirect headers, `agent-mcp.json` & `.well-known/*` CORS, `sandbox-worker.js` CSP, `SCHOLARSHIPS_PUBLIC_URL` + proxy env vars, `127.0.0.1:` dev port binding, 180-day cookie note, automated staleness/deadline-expiry job design. |
| 9 | `docs/requirements/functional-requirements.md` | Sync `FR-01`, `FR-07`, `FR-08`, `FR-09`, `FR-10`, `FR-15`, `FR-16`, `FR-17`, `FR-18`, and §4 traceability matrix. |
| 10 | `docs/requirements/non-functional-requirements.md` | Sync `NFR-01` load assumptions, `NFR-05` CSRF/worker CSP/Trusted Types, `NFR-08` encoding check gate, `NFR-11` NFC normalization. |
| 11 | `README.md` | Remove UTF-8 BOM & repair mojibake; update Phase 3 roadmap wording; align Gemini unverified & BM25-approximation phrasing. |
| 12 | *Verification only (no edits)* | Re-run link, Mermaid, encoding, and canonical-name consistency script across all 11 documents. |

---

## 13. Final Approval Checklist (Owner Decisions Needed Before Editing)

Please confirm each item (or note any adjustment) before I modify any files:

- [ ] **Approve P0-01 through P0-04** as specified (including fixed HTTPS peer URL without `link_slots`, `service_discovery_agent` backed by local `website_list_known_services`, and keeping Gemini explicitly `UNVERIFIED`).
- [ ] **Confirm `SEC-04` CSP `connect-src` choice:** **Option A** (strict allowlist of known verified routers — recommended) vs. **Option B** (`https:` for arbitrary custom BYOK routers).
- [ ] **Confirm `POST /api/v1/saved` idempotency choice:** Return `201 Created` on new bookmark / `200 OK` existing record on duplicate (recommended) vs. strict `409 Conflict`.
- [ ] **Confirm `user_sessions` DB-backed opaque sessions** (recommended for instant logout + CSRF token binding) vs. stateless JWT + denylist.
- [ ] **Confirm proposed canonical `income_band` brackets** (INR/year half-open `[L, U)` intervals, flagged as provisional until actual Gujarat/central scheme thresholds are curated).
- [ ] **Confirm inclusion of `README.md` UTF-8 BOM/mojibake repair** (verified still unfixed on branch `feature/architecture-validation`).
- [ ] **Confirm authorization to execute Steps 1–12** as a single documentation-only commit-free patch on `feature/architecture-validation`.

**STOPPING HERE.** Waiting for your explicit approval before making any file changes.