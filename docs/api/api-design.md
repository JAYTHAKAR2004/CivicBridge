# CivicBridge — API Design

> **Status:** Planned internal application API contracts synchronized with ACP v1.0 (documentation phase — no endpoints implemented)
>
> **Authoritative sources:** [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md), [database-design.md](../architecture/database-design.md), [agentic-web-conformance.md](../architecture/agentic-web-conformance.md)
>
> **Critical architectural separation:**
> 1. **Internal FastAPI Application APIs** (documented below) serve each website's own frontend, persistence, deterministic rule engine, hybrid retrieval, and curation workflows.
> 2. **Open Agentic Web Protocol Interfaces** (`agent-manifest.json`, `.network.json`, `agent-mcp.json`, `links.json`, `bridge/`, browser runtime execution) are **NOT** FastAPI REST endpoints and are defined strictly by the official specification in [agentic-web-conformance.md](../architecture/agentic-web-conformance.md). No protocol endpoints are invented here.

---

## 1. API Conventions

- **Base paths & versioning:** URI path versioning under `/api/v1/` on both independent backends. Breaking changes require `/api/v2/`; additive optional fields remain backwards-compatible within `v1`.
- **Content type:** `application/json; charset=utf-8` (UTF-8 for English, Gujarati, and Hindi).
- **Timestamps & Dates:** ISO 8601 UTC (`2026-12-19T12:00:00Z`) for timestamps; `YYYY-MM-DD` for official dates.
- **Language selection:** Optional query parameter `lang` (`en` | `gu` | `hi`) or `Accept-Language` header; defaults to `en`.
- **Correlation ID:** Every response echoes `X-Request-ID` (accepts caller-supplied UUID or generates one).
- **CSRF header (Portal cookie-authenticated writes):** `X-CSRF-Token` required alongside `Origin` / `Sec-Fetch-Site` check on all non-safe methods (`POST`, `PATCH`, `PUT`, `DELETE`).
- **Pagination:** Standard offset pagination on list endpoints: `?page=1&page_size=20` (`page_size` capped at `50`).
  ```json
  {
    "items": [],
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 0,
      "total_pages": 0
    }
  }
  ```
- **Standard Error Envelope:**
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR",
      "message": "One or more request fields are invalid.",
      "details": [
        { "field": "academic_percentage", "issue": "must be between 0 and 100" }
      ],
      "request_id": "req_01JExampleUUID",
      "retryable": false
    }
  }
  ```
- **Common HTTP Status Codes:** `200 OK`, `201 Created`, `204 No Content`, `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`, `429 Too Many Requests`, `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable`.

---

## 2. Authentication Summary

| Backend | Route Group | Auth Requirement |
|---|---|---|
| **Citizen Portal (`Origin A`)** | `/api/v1/health/*`, `/api/v1/auth/register`, `/api/v1/auth/login` | Public (auth endpoints rate-limited) |
| **Citizen Portal (`Origin A`)** | `/api/v1/consent` (`POST`), `/api/v1/consent/{consent_id}/revoke` | Server-issued `HttpOnly` guest cookie **or** authenticated `user_sessions` cookie (+ CSRF for cookie-auth writes); rate-limited |
| **Citizen Portal (`Origin A`)** | `/api/v1/auth/me`, `/logout`, `/migrate-guest`, `/api/v1/profile*`, `/api/v1/saved*`, `GET /api/v1/consent` | Authenticated DB-backed opaque `user_sessions` cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, hashed token only) + `X-CSRF-Token` on writes |
| **Citizen Portal (`Origin A`)** | `/api/v1/llm/chat/completions` *(optional Mode B)* | Public only when `publisher_funded` is enabled; **never** reads/forwards browser `Authorization`; strict quota & model allowlist |
| **Scholarship Services (`Origin B`)** | `/api/v1/health/*`, `/api/v1/scholarships/*`, `/api/v1/eligibility/*` | Public read-only (rate-limited; no PII stored) |
| **Scholarship Services (`Origin B`)** | `/api/v1/admin/*` | Dedicated curator/admin RBAC auth (isolated from public manifests & `/mcp`; rate-limited) |

---

## 3. Citizen Portal Backend API (`apps/citizen-portal/backend/`)

### 3.1 Authentication, Sessions & Guest Migration Endpoints

> **Phase B status:** `register`, `login`, `me`, `csrf`, and `logout` are **implemented** on Citizen Portal backend and connected to the Next.js frontend. `DELETE /api/v1/auth/me` and `POST /api/v1/auth/migrate-guest` remain planned.

| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Create optional student account (`email` normalized, Argon2id password `10..128` chars with letters + number/symbol, `preferred_language`) | `201`, `409`, `422`, `429` |
| `POST` | `/api/v1/auth/login` | Verify Argon2id password; revoke any prior session cookie (fixation guard); create `user_sessions` row (keyed HMAC-SHA256 `token_hash` & `csrf_token_hash` only); set `HttpOnly` cookie `cb_portal_session` (`Secure` in production, `SameSite=Lax`, `Path=/`, `Cache-Control: no-store`) and return `{ user, csrf_token }` | `200`, `401`, `403`, `422`, `429` |
| `POST` | `/api/v1/auth/logout` | Set `user_sessions.revoked_at = now()` server-side and clear `cb_portal_session` cookie (`X-CSRF-Token` + `Origin`/`Sec-Fetch-Site` required) | `204`, `401`, `403` |
| `GET` | `/api/v1/auth/me` | Return basic account metadata (`id`, `email`, `preferred_language`); rejects missing, expired (`SESSION_EXPIRED`), or revoked (`SESSION_REVOKED`) sessions | `200`, `401` |
| `GET` | `/api/v1/auth/csrf` | Rotate and return a fresh session-bound `csrf_token` (`Cache-Control: no-store`; hash only stored in DB) for recovery after full page refresh without using `localStorage` | `200`, `401` |
| `DELETE` | `/api/v1/auth/me` | Delete account and cascade `user_sessions`, `student_profiles`, `saved_scholarships`, `saved_scholarship_checklist_items` (`consent_records` & `audit_logs` set `user_id = NULL`; CSRF required) *(planned)* | `204`, `401`, `403` |
| `POST` | `/api/v1/auth/migrate-guest` | Optionally import student-confirmed guest profile & saved snapshots after signup/login (idempotent on duplicate saved keys; CSRF required) *(planned)* | `200`, `401`, `403`, `422`, `429` |

*Rate-limiting note:* Local development uses an in-memory per-process sliding-window limiter keyed by direct `request.client.host` (ignores spoofable `X-Forwarded-For`). Multi-replica production deployments must replace this with Redis or reverse-proxy rate limiting.

**Example `POST /api/v1/auth/migrate-guest` request & response:**
```json
{
  "confirm": true,
  "profile": {
    "study_state": "Gujarat",
    "education_level": "ug",
    "course_name": "B.Tech",
    "income_band": "3_to_6_lakh"
  },
  "saved_items": [],
  "merge_strategy": "fill_missing"
}
```
```json
{
  "imported_profile_fields": ["study_state", "education_level", "course_name", "income_band"],
  "imported_saved_count": 0,
  "skipped_duplicates": []
}
```
*(Strict `extra="forbid"` rejects disallowed PII such as `aadhaar_number`.)*

### 3.2 Student Profile Endpoints (Progressive & Minimized)
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/profile` | Fetch current student's progressive profile | `200`, `401` |
| `PATCH` | `/api/v1/profile` | Partially update provided fields only (progressive collection; validates contradiction if both `annual_family_income` and `income_band` are supplied; CSRF required) | `200`, `401`, `403`, `422` |
| `DELETE` | `/api/v1/profile/fields/{field_name}` | Remove a single optional/sensitive profile attribute (CSRF required) | `200`, `401`, `403`, `404` |
| `DELETE` | `/api/v1/profile` | **Clear entire student profile** while keeping the user account intact (idempotent; CSRF required) | `200`, `401`, `403` |

**Example `PATCH /api/v1/profile` request:**
```json
{
  "study_state": "Gujarat",
  "education_level": "ug",
  "course_name": "B.Tech",
  "institution_type": "government",
  "income_band": "3_to_6_lakh"
}
```
*(Canonical **provisional** `income_band` enum: `below_1_lakh`, `1_to_2_lakh`, `2_to_3_lakh`, `3_to_6_lakh`, `6_to_8_lakh`, `8_to_10_lakh`, `above_10_lakh` — see [database-design.md](../architecture/database-design.md) §7.1. Strict `extra="forbid"` rejects disallowed fields like `aadhaar_number` or `bank_account` with `422`.)*

**Example `DELETE /api/v1/profile` response (`200 OK`):**
```json
{
  "cleared": true,
  "profile": {}
}
```

### 3.3 Saved Scholarships & Personal Checklist Endpoints
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/saved` | List student's saved scholarship snapshots (paginated; powers dashboard upcoming verified deadlines) | `200`, `401` |
| `POST` | `/api/v1/saved` | **Idempotent** bookmark of a scholarship snapshot + initial checklist items (`UNIQUE (user_id, source_network_origin, scheme_code)`; CSRF required) | **`201` (new)**, **`200` (existing)**, `401`, `403`, `422` |
| `GET` | `/api/v1/saved/{saved_id}` | Fetch saved scholarship snapshot detail and checklist items | `200`, `401`, `403`, `404` |
| `PATCH` | `/api/v1/saved/{saved_id}` | Update personal notes or refreshed snapshot metadata (CSRF required) | `200`, `401`, `403`, `404`, `422` |
| `DELETE` | `/api/v1/saved/{saved_id}` | Remove saved scholarship snapshot & cascade checklist items (CSRF required) | `204`, `401`, `403`, `404` |
| `PATCH` | `/api/v1/saved/{saved_id}/checklist/{document_code}` | Toggle `is_checked` boolean on a checklist item (CSRF required) | `200`, `401`, `403`, `404`, `422` |

**Owner-approved idempotency contract (`POST /api/v1/saved`):**
- Returns **`201 Created`** when creating a new saved scholarship snapshot.
- Returns **`200 OK`** with the existing saved record when `(user_id, source_network_origin, scheme_code)` already exists (no duplicate created).

**Snapshot fields accepted on `POST /api/v1/saved` (aligned with `database-design.md` §3.4):**
`scheme_code`, `source_network_origin`, `scheme_name`, `provider`, `coverage?`, `financial_benefits_snapshot?`, `last_eligibility_status?`, `application_deadline?`, `deadline_status`, `official_scheme_url?`, `official_application_url?`, `scheme_verification_status?`, `source_verified_at?`, `notes?`, `checklist_items?`.

### 3.4 Consent Audit & Revocation Endpoints
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/consent` | Record explicit consent decision (`approved` \| `declined`). **Backend derives/issues `session_hash`** from authenticated or server-minted `HttpOnly` guest cookie — **client-supplied `session_hash` is rejected (`422`)**. Rate-limited. | `201`, `403`, `422`, `429` |
| `POST` | `/api/v1/consent/{consent_id}/revoke` | Append a `revoked` event row referencing an existing `approved` row via `parent_consent_id` (`ON DELETE RESTRICT`; transaction verifies matching `session_hash`, `destination_origin`, `destination_network`, and `user_id` if authenticated; partial unique index blocks duplicate revocations). Original `approved` row is never modified or deleted. | `200`, `401`/`403`, `404`, `409`, `429` |
| `GET` | `/api/v1/consent` | List current authenticated user's consent history (paginated) | `200`, `401` |

**Example `POST /api/v1/consent` request (no `session_hash` in payload):**
```json
{
  "request_correlation_id": "turn_01JExample",
  "destination_origin": "https://scholarships.example",
  "destination_network": "civicbridge_scholarship_services",
  "purpose": "Discover matching Gujarat/central scholarships, assess eligibility, and retrieve document checklists.",
  "approved_fields": ["study_state", "education_level", "course_name", "income_band"],
  "decision": "approved",
  "scope": "single_request"
}
```

**Example `POST /api/v1/consent/{consent_id}/revoke` response (`200 OK`):**
```json
{
  "consent_id": "c_revoked_uuid",
  "parent_consent_id": "c_original_approved_uuid",
  "decision": "revoked",
  "revoked_at": "2026-12-22T12:00:00Z"
}
```

### 3.5 Health & Readiness Endpoints (Citizen Portal)
- `GET /api/v1/health/live` → `200 OK` `{ "status": "ok", "service": "citizen-portal-backend" }`
- `GET /api/v1/health/ready` → `200 OK` (DB reachable) or `503 Service Unavailable`

### 3.6 Optional `publisher_funded` LLM Proxy Endpoint (Mode B — Disabled by Default)
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/llm/chat/completions` | Optional OpenAI-compatible SSE forwarding proxy for Origin A when `publisher_funded: true` (`llm_router.base_url != llm_router.byok_router`). | `200` (SSE stream), `400`, `403` (disallowed model), `429`, `502`/`503` |

Contract invariants (`[SPEC / bundle_and_hosting.md]` + ACP v1.0 P0-03):
- Browser requests carry **NO `Authorization` header**; proxy **MUST NEVER forward** any browser-supplied `Authorization` header.
- Proxy attaches only its server-side provider secret (`PORTAL_DEFAULT_LLM_API_KEY`).
- Accepts OpenAI Chat Completions payload (`model`, `messages`, `tools?`, `stream: true`); streams SSE reply unchanged.
- Enforces `PORTAL_LLM_MODEL_ALLOWLIST`, server-side `max_tokens`, request-size limit, rate limits, and hard spending cap.
- Returns `Access-Control-Allow-Origin: <Origin A>` on **`4xx`/`5xx` error responses too** (`429` with `Content-Type: text/plain` human-readable quota notice).
- **Disabled** when `PORTAL_PUBLISHER_FUNDED_ENABLED=false`.

---

## 4. Scholarship Services Backend API (`apps/scholarship-services/backend/`)

### 4.1 Scholarship Discovery Endpoints
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/scholarships` | Browse verified schemes with filtering & pagination | `200`, `422`, `429` |
| `POST` | `/api/v1/scholarships/search` | Hybrid retrieval (`ts_rank_cd` BM25-like approximation + `pgvector` + RRF, NFC normalized) | `200`, `422`, `429`, `503` |
| `GET` | `/api/v1/scholarships/{scheme_code}` | Fetch full verified scheme details, `application_steps[]`, `verification_status`, `is_stale`, and provenance | `200`, `404`, `429` |

**Filter parameters on `GET /api/v1/scholarships`:** `coverage` (`gujarat_state`\|`central`), `education_level` (`ug`\|`pg`), `category` (`merit`\|`means`\|`category_specific`\|`disability`\|`gender_specific`\|`special`), `deadline_status`, `include_stale` (default `false`), `lang`, `page`, `page_size`.

**`POST /api/v1/scholarships/search` bounds:**
- `query`: string (`min_length=2`, `max_length=1000`).
- `top_k`: integer (**default `10`, minimum `1`, maximum `20`**).
- `include_stale`: boolean (default `false`; returns `verified` schemes only unless explicitly requested).

**Example `POST /api/v1/scholarships/search` request & response:**
```json
{
  "query": "B.Tech merit and income scholarships in Gujarat",
  "filters": {
    "education_levels": ["ug"],
    "coverage": ["gujarat_state", "central"]
  },
  "lang": "en",
  "top_k": 10
}
```
```json
{
  "items": [
    {
      "scheme_code": "example_gj_ug_scheme",
      "name": "Example Verified Scheme Name (Illustrative Placeholder)",
      "provider": "Example Gujarat Department",
      "coverage": "gujarat_state",
      "categories": ["merit", "means"],
      "financial_benefits": { "summary": "See official guideline for verified amount." },
      "application_deadline": null,
      "deadline_status": "not_published",
      "official_scheme_url": "https://www.digitalgujarat.gov.in/",
      "official_application_url": "https://www.digitalgujarat.gov.in/",
      "source_reference": "https://www.digitalgujarat.gov.in/",
      "verification_status": "verified",
      "is_stale": false,
      "staleness_warning": null,
      "last_verified_at": "2026-12-01T00:00:00Z",
      "retrieval_score": 0.0321,
      "retrieval_mode": "hybrid",
      "translation_fallback": false
    }
  ],
  "disclaimer": "Illustrative schema example only. Real records must be sourced and verified before ingestion."
}
```

### 4.2 Deterministic Eligibility Assessment Endpoint
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/eligibility/evaluate` | Deterministically evaluate 1–20 schemes against sanitized attributes | `200`, `404`, `422`, `429` |

Allowed `eligibility_status` enum values (immutable outputs of the deterministic rule engine):
- `potentially_eligible` — `"Potentially eligible"`
- `not_eligible` — `"Not eligible based on known criteria"`
- `insufficient_information` — `"Insufficient information"`

**Income contract consistency:**
- `student_attributes` accepts optional exact **`annual_family_income`** (INR/year numeric ≥ 0) **and/or** optional provisional canonical **`income_band`** (`below_1_lakh`, `1_to_2_lakh`, `2_to_3_lakh`, `3_to_6_lakh`, `6_to_8_lakh`, `8_to_10_lakh`, `above_10_lakh` — half-open `[L, U)` intervals).
- Exact `annual_family_income` takes precedence when supplied. Contradictory supplied values return `insufficient_information` with explanatory note (or `422` at profile update).
- When an `income_band` overlaps a scheme threshold, status is **`insufficient_information`** with `income_evaluation_note` explaining the exact threshold needed.

**Example request & response:**
```json
{
  "scheme_codes": ["example_gj_ug_scheme"],
  "student_attributes": {
    "study_state": "Gujarat",
    "education_level": "ug",
    "course_name": "B.Tech",
    "income_band": "3_to_6_lakh"
  },
  "lang": "en"
}
```
```json
{
  "results": [
    {
      "scheme_code": "example_gj_ug_scheme",
      "eligibility_status": "insufficient_information",
      "status_label": "Insufficient information",
      "verification_status": "verified",
      "is_stale": false,
      "income_evaluation_note": "Provided income_band (3_to_6_lakh) overlaps the scheme's recorded threshold; exact annual_family_income is needed.",
      "satisfied_conditions": [
        {
          "rule_code": "STUDY_STATE",
          "group_code": "core",
          "description": "Student must be studying in Gujarat",
          "provided_value": "Gujarat",
          "source_reference": "https://www.digitalgujarat.gov.in/",
          "last_verified_at": "2026-12-01T00:00:00Z"
        }
      ],
      "unmet_conditions": [],
      "missing_conditions": [
        {
          "rule_code": "ANNUAL_FAMILY_INCOME",
          "group_code": "means",
          "profile_field": "annual_family_income",
          "description": "Annual family income threshold required by guideline",
          "reason_requested": "Needed to resolve overlap with the means-based eligibility threshold.",
          "source_reference": "https://www.digitalgujarat.gov.in/"
        }
      ],
      "disclaimer": "Guidance only based on recorded criteria — not official scholarship approval."
    }
  ]
}
```

### 4.3 Document Guidance Endpoint
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/scholarships/{scheme_code}/documents` | Return scheme-specific document checklist, structured `application_steps[]`, `verification_status`, `is_stale`, and official instructions (`?lang=en\|gu\|hi`) | `200`, `404`, `422`, `429` |

*(Response includes `documents[]` with `document_code`, `document_name`, `is_mandatory`, `condition_note`, `purpose`, `official_instruction_ref`, `source_reference`, `last_verified_at`; structured `application_steps[]` from `scholarship_schemes.application_steps`; `official_application_url`; `verification_status`; `is_stale`; and `last_verified_at`.)*

### 4.4 Curator / Admin Endpoints (Internal Only — RBAC Protected, Rate-Limited, Never Exposed to Agent Networks)
| Method | Path | Purpose | Auth |
|---|---|---|---|
| `GET` | `/api/v1/admin/sources` | List registered official sources (paginated) | Curator/Admin RBAC |
| `POST` | `/api/v1/admin/sources` | Register verified official source provenance | Curator/Admin RBAC |
| `POST` | `/api/v1/admin/schemes` | Create or update draft/verified scheme (incl. `application_steps[]`) | Curator/Admin RBAC |
| `PATCH` | `/api/v1/admin/schemes/{scheme_code}/status` | Transition `verification_status` (`verified`/`draft`/`stale`/`archived`) with reason (soft-archive preferred over hard delete) | Curator/Admin RBAC |
| `PUT` | `/api/v1/admin/schemes/{scheme_code}/rules` | Replace/add versioned `eligibility_rule_groups` and `eligibility_rules` (composite FK enforced) | Curator/Admin RBAC |
| `PUT` | `/api/v1/admin/schemes/{scheme_code}/documents` | Update scheme-specific document checklist | Curator/Admin RBAC |
| `POST` | `/api/v1/admin/schemes/{scheme_code}/verify` | Mark scheme verified and trigger NFC chunking/embedding refresh | Curator/Admin RBAC |
| `GET` | `/api/v1/admin/audit` | Review redacted curation audit logs (paginated) | Admin RBAC |

### 4.5 Health & Readiness Endpoints (Scholarship Services)
- `GET /api/v1/health/live` → `200 OK` `{ "status": "ok", "service": "scholarship-services-backend" }`
- `GET /api/v1/health/ready` → `200 OK` (DB + `vector` extension reachable) or `503 Service Unavailable`

---

## 5. Logical Capability Separation: Internal API vs. Open Agentic Web Interfaces

| Aspect | Internal FastAPI APIs (This Document) | Open Agentic Web Interfaces ([agentic-web-conformance.md](../architecture/agentic-web-conformance.md)) |
|---|---|---|
| **Purpose** | Backend data persistence, retrieval, deterministic rule engine, curation | Cross-site agent discovery, declarative network loading, browser-side execution |
| **Exposed files / contract** | OpenAPI 3.1 generated by FastAPI (`/openapi.json`) | Official `agent-manifest.json`, `<network>.network.json`, `agent-mcp.json`, optional `links.json`, `bridge/` |
| **Caller** | Same-origin Next.js frontend / authorized curator / planned read-only MCP adapter | Unmodified Open Agentic Web browser runtime (running in visitor's browser) |
| **Interoperability claim** | Internal REST calls **do NOT** prove Open Agentic Web interoperability | Browser runtime executing both published networks proves interoperability (**currently `NOT TESTED`**) |
| **Planned read-only MCP mapping (`https://<origin-b>/mcp`)** | Backed internally by `retrieval_service`, `scheme_service`, `eligibility_engine`, `document_service` | Exposed as MCP `2025-06-18` tools (`search_scholarships`, `get_scheme_details`, `evaluate_eligibility`, `get_document_checklist`); `POST`/`OPTIONS`, zero redirects, `Mcp-Session-Id` distinct from user creds, omit `Access-Control-Allow-Credentials` |

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [Low-Level Design (LLD)](../architecture/LLD.md)
- [Database Design](../architecture/database-design.md)
- [Agent Architecture](../architecture/agent-architecture.md)
- [Open Agentic Web Conformance](../architecture/agentic-web-conformance.md)
- [Security Architecture](../architecture/security-architecture.md)
- [Functional Requirements](../requirements/functional-requirements.md)
