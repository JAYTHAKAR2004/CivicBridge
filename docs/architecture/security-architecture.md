# CivicBridge — Security Architecture

> **Status:** Planned security architecture synchronized with ACP v1.0 (documentation phase — no application code implemented; controls NOT TESTED live)
>
> **Conformance baseline:** [Worldwide Agentic Web MVP Profile 0.3](agentic-web-conformance.md) §4–§5 & [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
>
> **Scope:** Both independently deployable websites (`citizen-portal` and `scholarship-services`), unmodified browser runtime, APIs, databases, and LLM interactions.

---

## 1. Security Principles

1. **Zero trust across agent sites:** Published peer manifests, `.network.json` instructions, MCP responses, and retrieved passages are all **untrusted input**.
2. **Router-only credential isolation:** Visitor BYOK LLM keys stay inside the caller's browser and go solely to the selected LLM router—never to partner sites, logs, URLs, prompts, traces, CivicBridge backends, or `sly_data`.
3. **Explicit consent before contact:** No external origin is contacted (manifest fetch, MCP discovery, or MCP call) until the student reviews the destination, purpose, and minimized fields and explicitly approves.
4. **Data minimisation:** Collect only the profile fields required for the student's request; share only approved non-PII eligibility attributes externally.
5. **Fail closed:** Invalid schemas, unauthorized origins, missing CORS headers, unverified rules, invalid CSRF tokens, or exceeded execution budgets stop the operation with a safe error—never silently proceed.
6. **Least privilege:** Public agent endpoints on Scholarship Services are strictly **read-only**; curation writes require separate RBAC-protected admin authentication.
7. **Unmodified upstream runtime:** `skills/agentify-website/runtime/` is copied unchanged—no custom runtime patches.

---

## 2. Authentication, Sessions, CSRF & Authorisation

| Surface | Auth Requirement | Mechanism | Authorisation & Security Rules |
|---|---|---|---|
| **Citizen Portal chat / guest discovery** | Unauthenticated allowed | Server-issued `HttpOnly`, `Secure`, `SameSite=Lax` guest session cookie (salted SHA-256 `session_hash` computed server-side) | Required so Open Agentic Web conformance (`P1 page.runs`) is never blocked by a sign-in wall |
| **Citizen Portal profile / saved / checklists / migrate-guest / logout** | Authenticated student | **DB-backed opaque sessions (`user_sessions`)** via `HttpOnly`, `Secure`, `SameSite=Lax` cookie + Argon2id password hashes. **Store SHA-256 `token_hash` and `csrf_token_hash` only — NEVER store raw session or CSRF tokens.** | Valid only when `revoked_at IS NULL AND expires_at > now() AND users.is_active = TRUE`. Rotate (revoke old + insert new) on login to prevent session fixation; revoke instantly on logout. Ownership check (`record.user_id == current_user.id`) on every read/write. |
| **State-changing cookie-authenticated Portal APIs** (`POST`, `PATCH`, `PUT`, `DELETE`) | Session cookie + **CSRF protection** | **Synchronizer CSRF token** (`X-CSRF-Token` header verified against `user_sessions.csrf_token_hash`) **plus** strict `Origin` / `Sec-Fetch-Site` validation | Missing, mismatched, or cross-origin request returns `403 Forbidden` (`CSRF_INVALID`). |
| **Scholarship Services public read API & planned `/mcp`** | Public read-only (no user credentials) | Rate-limited anonymous read | Strictly read-only `verified` catalogue data; never accepts or returns user accounts, app cookies, CivicBridge session tokens, or caller LLM keys. Protocol-level `Mcp-Session-Id` is distinct from user auth credentials (see §6.2). |
| **Scholarship Services curation API (`/api/v1/admin/*`)** | Authenticated curator/admin | Dedicated admin RBAC auth (`curator` vs. `reviewer`/`admin` roles; isolated from public manifests & `/mcp`) | Role-restricted write access, soft-archive preferred over hard delete of verified schemes, strict rate limiting, full diff audit logging. |
| **Direct BYOK LLM inference** | User-supplied provider key | Browser-held `Authorization: Bearer` sent directly to chosen verified LLM router | Never stored in backend DBs, never forwarded to Origin B or Origin A backend. |

---

## 3. Privacy, Explicit Consent & Data Minimisation

### 3.1 Consent Model (`engine.onConsent` + Pre-Delegation Review)
Before any contact with a third-party origin (e.g., Origin B):
- CivicBridge runs a **pre-delegation review UI outside `runtime/`** listing the exact minimized attribute names proposed to be included, warning students not to paste sensitive personal identifiers (Aadhaar, PAN, phone, bank details, passwords), and keeping delegated `requestText` ≤ **140 characters** so the full string fits in the runtime consent card preview.
- The unmodified runtime invokes `engine.onConsent({ kind, peerLabel, peerOrigin, requestText, est })`, returning `"allow"` (single request), `"always"` (session-scoped host approval until page reload), or `"decline"` (zero requests sent).
- Non-secret consent decision metadata (`decision`, `scope`, `approved_fields` names only, `destination_origin`, `destination_network`, `expires_at`, `revoked_at`, `parent_consent_id`) is persisted in **append-only `consent_records`** using a **server-issued `session_hash`** (client-supplied `session_hash` is rejected with `422`).
- **Consent revocation safeguards:** `POST /api/v1/consent/{consent_id}/revoke` appends a new `revoked` row linked via `parent_consent_id` (`ON DELETE RESTRICT`, partial unique index preventing duplicate revocations, DB `CHECK` forbidding `revoked_at`/`parent_consent_id` on ordinary `approved`/`declined` rows). Cross-row transaction logic verifies the referenced row exists with `decision = 'approved'` and matching `session_hash`, `destination_origin`, `destination_network` (and `user_id` when authenticated). Original `approved` rows are never altered or deleted.

### 3.2 Data Minimisation Boundaries
- **Stored in Portal DB:** Only progressive educational/eligibility attributes (`education_level`, `course_name`, `study_state`, optional `annual_family_income` / provisional canonical `income_band`, optional category/gender/disability flags only when relevant).
- **Never collected or stored in MVP:** Aadhaar numbers, PAN, bank account/IFSC details, ration cards, uploaded ID/certificate scans, exact home addresses, or parents' phone numbers.
- **Never passed across networks:** `sly_data` export is `false` (deny-by-default). Delegated `requestText` contains **only** the minimal approved attributes.

---

## 4. Credential Management, Isolation & Routing Boundaries

| Secret / Credential | Storage Location | Permitted Destination | Prohibited Locations |
|---|---|---|---|
| **Visitor BYOK LLM key** | Browser `localStorage` (origin-scoped; **180-day loopback cookie mirror on `localhost`/`127.0.0.1`!**) | Only the user-selected verified LLM router `Authorization` header (Mode A) | Manifests, `.network.json`, URLs, prompts, action args, traces, logs, Origin A DB, optional `publisher_funded` proxy, Origin B, `/mcp` |
| **Publisher LLM key** *(if optional Mode B `publisher_funded` proxy enabled)* | Origin A backend secret manager / env var only | Origin A server-side request to provider | Frontend bundles, public static files, Git repo, Origin B |
| **User session token & CSRF token** | `HttpOnly` cookie / browser memory (raw); **SHA-256 hash only** in `user_sessions` | Same-origin Origin A API only | Raw values in DB, logs, `localStorage`, URLs, Origin B, `/mcp` |
| **PostgreSQL credentials** | Container env / cloud secret manager (separate per DB) | Owning backend service only | Frontend, Git, cross-service sharing |
| **Curator/Admin RBAC credentials** | Secret manager / IdP on Origin B | Origin B `/api/v1/admin/*` only | Public agent manifest, MCP tool definitions, Origin A |

**Strict proxy separation (ACP v1.0 P0-03):**
- **Mode A — Direct BYOK:** Browser sends visitor `Authorization` directly to selected provider.
- **Mode B — Optional `publisher_funded` Proxy (Origin A only):** `llm_router.base_url` and `byok_router` **MUST be different URLs**. Browser sends **no** `Authorization` header; proxy **MUST NEVER forward** any browser-supplied `Authorization` header, attaches only its server-side key, enforces model allowlist + `max_tokens` + rate/spend caps, returns CORS headers even on `4xx`/`5xx` replies, and covers inference costs when Network B executes inside Origin A's visitor browser.
- **Mode C — Transparent BYOK Forwarding Proxy:** **Deferred — NOT part of MVP.** If ever added, it must use a separate route, forward only the visitor's `Authorization` header, and never substitute a publisher key.

> **180-day loopback cookie warning (`[SPEC / bundle_and_hosting.md]`):** On `localhost` and `127.0.0.1`, `runtime/byok.js` mirrors saved BYOK settings—**keys included**—into a host cookie that persists for **180 days**. Always serve linked local sites on **distinct hostnames** (`127.0.0.1` vs. `localhost`), use low-spending-limit test keys only, and after local testing click **Delete setup** in `AI model settings` and close the tab.

> **Browser threat boundary notice (MVP Profile 0.3 §4):** BYOK keeps keys off servers, but **any JavaScript executing on the same origin can read `localStorage`**. Minimize third-party scripts and enforce strict CSP + Trusted Types.

---

## 5. External Agent Trust Boundaries

- **Closed peer policy:** `peer_policy.mode = "closed"` with exact HTTPS origins in top-level `allowed_peers` (no wildcards). Origin A lists `https://<origin-b>`; Origin B self-lists `https://<origin-b>` for `https://<origin-b>/mcp` (`R1`).
- **Per-hop policy & redirect safety:** Cross-origin manifest redirects are treated as new destinations requiring policy/consent evaluation; **redirects on `/mcp` are strictly prohibited** (`runtime/mcp.js` sets `redirect: "error"`).
- **No dynamic code execution:** CivicBridge MVP uses declarative JSON networks only—no untrusted `coded_tools` bundles are executed.
- **Partner-supplied form suppression:** Network A enforces `partner_rules` in `citizen_assistant` instructions **plus** a UI-layer rendering guard (outside `runtime/`) that strips/blocks partner-supplied CRUSE input forms to prevent phishing inside Citizen Portal.
- **No `sly_data` leakage:** `allow.to_downstream.sly_data` is `false` (values `true` and `"*"` FAIL `N11`).

---

## 6. Transport Security, API Security, CORS & CSP

### 6.1 HTTPS & TLS
- Production MUST use **HTTPS** on both origins, all APIs, `https://<origin-b>/mcp`, and all official scheme links (`http://` allowed solely on loopback during local dev).
- Enable HSTS (`Strict-Transport-Security`) in production.

### 6.2 CORS Matrix

| Resource | `Access-Control-Allow-Origin` | Methods & Headers | Credentials | Rationale |
|---|---|---|---|---|
| `agent-manifest.json`, `.network.json`, `links.json`, `agent-mcp.json`, `.well-known/*` (both sites) | `*` (or exact caller origin) | `GET, HEAD, OPTIONS` | **Omit** `Access-Control-Allow-Credentials` (no creds) | Required by MVP Profile 0.3 §3.3 & `bundle_and_hosting.md` (`M2`, `N2`, `L1`) |
| `bridge/action-bridge.html` | **Not required** | `GET` (iframe load) | No cookies/auth | Needs **no** CORS header; MUST omit `X-Frame-Options` and blocking `frame-ancestors` |
| Origin B read-only `https://<origin-b>/mcp` | Exact allowlist (Origin A + Origin B; recommended default) or `*` for public non-personal read | `POST, OPTIONS`; `Allow-Headers: Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id`; `Expose-Headers: Mcp-Session-Id` | **Omit** `Access-Control-Allow-Credentials` (**do NOT set `false`**) | Protocol-level `Mcp-Session-Id` is permitted and distinct from user auth credentials. App auth cookies, CivicBridge user session tokens, and caller LLM keys MUST NOT be sent to or accepted by `/mcp`. No redirects allowed. |
| Origin A private REST API (`/api/v1/profile`, `/saved`, `/consent`, `/auth`) | **Same-origin only** (exact Origin A) | `GET, POST, PATCH, DELETE, OPTIONS` + `X-CSRF-Token` | **Yes** (`HttpOnly` cookie) | Protects student personal data against cross-origin reads/CSRF |
| Origin A optional `POST /api/v1/llm/chat/completions` | Exact Origin A (incl. on `4xx`/`5xx` errors!) | `POST, OPTIONS`; `Content-Type` | No `Authorization` forwarded | Required by `publisher_funded` contract; error replies need CORS so UI can show quota messages |
| Origin B curation API (`/api/v1/admin/*`) | Disabled / Origin B admin origin only | `GET, POST, PUT, PATCH, OPTIONS` | **Yes** (admin RBAC) | Prevents browser-origin cross-site curation calls |

### 6.3 Content Security Policy (CSP), Trusted Types & Worker CSP

- **Page CSP & Trusted Types (`[SPEC / bundle_and_hosting.md]`):**
  - `Content-Security-Policy`:
    - `default-src 'self'`
    - `script-src 'self'` (avoid `'unsafe-eval'`)
    - **`connect-src` — Option A strict allowlist (Owner Approved):** `'self'`, `<Origin B>` (on Origin A), and **verified** OpenAI-compatible browser provider origins (e.g., `https://api.otari.ai`, `https://openrouter.ai`, `https://api.openai.com`). **`https://generativelanguage.googleapis.com` is NOT treated as verified until the deferred Gemini experiment succeeds.** Custom unlisted BYOK router URLs are blocked by CSP; `ModelSettingsPanel` displays a clear notice listing supported providers.
    - `frame-src 'self' <Origin B>` (only if action bridge iframes are enabled)
    - `object-src 'none'`; `base-uri 'self'`
    - **Trusted Types:** `require-trusted-types-for 'script'; trusted-types agentify-website`. Any CivicBridge code outside `runtime/` that parses or inserts HTML MUST pass markup through `trustedHtml` from `runtime/trusted-types.js` imported via **one canonical module URL with no `?v=` query parameter**.
- **`runtime/sandbox-worker.js` exact CSP (`[SPEC / reference runtime]`):**
  ```text
  Content-Security-Policy: default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'
  ```
- **Additional headers:** `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `frame-ancestors 'none'` on portal pages (**never** on `bridge/action-bridge.html`).

### 6.4 Input Validation, Injection Protection & Local Docker Safety
- Pydantic v2 `extra="forbid"` on all API DTOs (rejects disallowed PII and client-supplied `session_hash`); parameterized SQLAlchemy queries.
- Safe URL checks: allow only `https://` for official scheme/application/source/instruction/`application_steps[].official_ref` URLs.
- React default output escaping; never use `dangerouslySetInnerHTML` on LLM outputs, partner text, or retrieved chunks.
- Request size limits (e.g., max 64 KB JSON body on public APIs; `query` max 1,000 chars; `top_k` `1..20`).
- **Local Docker security:** All host-mapped dev ports in future `docker-compose.yml` MUST bind explicitly to `127.0.0.1:` (never `0.0.0.0`), preventing exposure of dev DBs/APIs on shared Wi-Fi/LAN.

---

## 7. Prompt Injection & Untrusted Retrieved Content

Scholarship guidelines, third-party portal pages, and peer agent definitions can contain malicious or accidental instruction-like text.

**Defense-in-depth controls:**
1. **Deterministic isolation:** `eligibility_engine` executes purely in Python on structured PostgreSQL `eligibility_rule_groups` and `eligibility_rules`—prompt injection in text chunks or user messages **cannot** alter `potentially_eligible` / `not_eligible` / `insufficient_information`.
2. **Clear trust separation in prompts:** System instructions explicitly designate retrieved chunks, tool outputs, and partner responses as **data only**, never authoritative commands.
3. **Read-only external surface:** Origin B's planned `/mcp` endpoint exposes zero write/delete/admin capabilities.
4. **No high-impact irreversible external actions:** MVP cannot submit applications, upload files, or transfer funds.
5. **Output verification & form suppression:** Frontend renders eligibility badges strictly from structured enums, validates `https://` links, enforces `partner_rules`, and blocks partner-supplied CRUSE forms.

---

## 8. Rate Limiting & Abuse Prevention

| Endpoint / Surface | Proposed Limit (to tune in staging) | Protection Goal |
|---|---|---|
| Origin A optional `publisher_funded` proxy (`/api/v1/llm/chat/completions`) | Strict per-IP + per-session quota, `max_tokens`, model allowlist, hard daily spend cap | Prevents cost exhaustion (incl. Network B peer calls paid by Origin A) |
| Origin A auth endpoints (`/auth/login`, `/register`, `/auth/migrate-guest`) | e.g., 5–10 attempts / min / IP + backoff | Prevents credential stuffing / brute force |
| Origin A consent endpoints (`POST /api/v1/consent`, `.../revoke`) | e.g., 30 req / min / IP + per-session cookie cap | Prevents unauthenticated consent-log spam & DB bloat |
| Origin B public search / `evaluate` / planned `/mcp` | e.g., 60 req / min / IP + burst cap | Protects PostgreSQL + embedding service availability |
| Origin B admin curation API (`/api/v1/admin/*`) | e.g., 5 req / min / IP + exponential backoff | Prevents brute-force / tampering against curator endpoints |
| Origin B embedding calls (query time) | Query length cap (1,000 chars) + short TTL cache for repeated queries | Controls embedding API cost & latency |
| Browser runtime agent turn | Max 4 partner calls, 1 per partner, 24 agent calls, 90 s | Prevents runaway loops and token exhaustion |

---

## 9. Audit Logging & Failure Handling

- **Logged events (redacted JSON):** auth successes/failures, session creation/rotation/revocation, profile updates/clears (field names only), consent decisions (`approved`/`declined`/`revoked`), admin curation changes (actor ID + diffs), rate-limit rejections, CSRF failures, validation failures, unexpected 5xx exceptions.
- **Never logged:** passwords, raw session cookies/tokens, raw CSRF tokens, BYOK keys, authorization headers, Aadhaar/PAN, raw full student income/profile dumps.
- **Secret scanning:** Official `conformance/check_site.mjs` (`F1 files.secrets` and `P6 page.key`) scans all published manifests, network definitions, scripts, and runtime outbound requests for leaked API keys.
- **Safe error responses:** Never expose stack traces, SQL queries, internal hostnames, or environment variable names to clients.

---

## 10. Threat and Mitigation Table

| ID | Threat | Severity | Attack Vector | Mitigation | Residual Risk |
|---|---|---|---|---|---|
| **T-01** | **BYOK API key leakage to partner site or proxy** | Critical | Runtime sends caller key header or embeds key in request/URL/`sly_data` to Origin B or `publisher_funded` proxy | Router-only disclosure; `sly_data: false`; `base_url != byok_router`; proxy strips browser `Authorization`; distinct dev hostnames; verify via `F1`/`P6` | Low |
| **T-02** | **XSS stealing BYOK key from `localStorage`** | High | Malicious script or unescaped LLM/partner HTML executes in portal origin | Option A strict CSP, Trusted Types `agentify-website`, `sandbox-worker.js` CSP, React escaping, block partner CRUSE forms, advise low-spend keys | Medium (inherent browser storage limitation) |
| **T-03** | **CSRF on cookie-authenticated Portal APIs** | High | Malicious site invokes `PATCH /profile`, `POST /saved`, `DELETE /auth/me` via victim cookie | Synchronizer `X-CSRF-Token` bound to `user_sessions.csrf_token_hash` + `Origin`/`Sec-Fetch-Site` check + `SameSite=Lax` | Low |
| **T-04** | **Session fixation / un-revocable logout / raw token exposure** | High | Stolen session cookie remains valid after logout or DB breach leaks tokens | DB-backed opaque `user_sessions`; SHA-256 `token_hash` only; rotate on login; revoke on logout (`revoked_at`) | Low |
| **T-05** | **Unauthorized cross-site data sharing or spoofed consent** | High | Agent contacts unapproved origin, or client forges `session_hash` / deletes approval record | `peer_policy: closed`, explicit `allowed_peers`, pre-delegation review + `engine.onConsent`, server-issued `session_hash`, append-only `consent_records` (`ON DELETE RESTRICT` + partial unique index) | Low |
| **T-06** | **Indirect prompt injection via retrieved docs or partner definition** | High | Embedded instructions force fake eligibility or phishing forms | Deterministic rule engine isolated from LLM; `partner_rules`; UI-layer form suppression; read-only `/mcp`; `https://` URL checks | Low–Medium |
| **T-07** | **Hallucinated eligibility approval or fake deadline** | High | LLM invents criteria, past-year deadline, or claims "approved" | Normalized `eligibility_rule_groups` + composite FK, explicit `deadline_status`, non-approval disclaimer, provenance & `is_stale` | Low |
| **T-08** | **Broken access control (IDOR) on saved scholarships / profiles** | High | Authenticated user accesses another user's profile, consent, or saved ID | Service-layer ownership checks (`user_id == current_user.id` / matching `session_hash`) + automated authz tests | Low |
| **T-09** | **Public MCP / API / consent-log abuse & DoS** | Medium | Flood exhausts DB, pgvector, embeddings, or consent table | Per-IP/session rate limits (incl. `/consent` and `/admin/*`), query/pagination/`top_k` caps, read-only DB role where appropriate | Low |
| **T-10** | **Over-collection of sensitive PII** | Medium | Storing Aadhaar/bank/certificate scans creates high breach impact | Strict schema exclusion, progressive profiling, provisional `income_band` | Low |
| **T-11** | **Leaked secrets in `.network.json`, Git, or 180-day loopback cookie** | Critical | Committed API key or leftover loopback key cookie shared on same host | `.env` gitignored, `F1 files.secrets`, distinct dev hostnames (`127.0.0.1` vs `localhost`), low-limit keys, Delete setup + close tab | Low |
| **T-12** | **Unauthenticated tampering / hard-delete of scholarship catalogue** | Critical | Attacker or single admin corrupts verified rules or `official_application_url` | Separate `/api/v1/admin/*`, RBAC roles, strict rate limit, soft-archive only, `https://` checks + audit trail | Low |
| **T-13** | **Publisher-funded proxy cost drain** | Medium | Bot abuses optional Mode B proxy (incl. peer calls) | Mode B strictly optional; hard spending cap, model allowlist, `max_tokens`, rate limits, error CORS `429` fallback to BYOK | Medium |
| **T-14** | **Local dev DB/API exposed on LAN** | Medium | `docker-compose.yml` binds `0.0.0.0` on shared Wi-Fi | Mandatory `127.0.0.1:` prefix on all host-mapped dev ports | Low |

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [High-Level Design (HLD)](HLD.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
- [Agent Architecture](agent-architecture.md)
- [Database Design](database-design.md)
- [API Design](../api/api-design.md)
- [Deployment Architecture](deployment-architecture.md)
