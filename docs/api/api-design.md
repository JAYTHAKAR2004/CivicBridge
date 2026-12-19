# CivicBridge — API Design

> **Status:** Planned internal application API contracts (documentation phase — no endpoints implemented)  
> **Critical architectural separation:**  
> 1. **Internal FastAPI Application APIs** (documented below) serve each website's own frontend, persistence, deterministic rule engine, hybrid retrieval, and curation workflows.  
> 2. **Open Agentic Web Protocol Interfaces** (`agent-manifest.json`, `.network.json`, `links.json`, `bridge/`, browser runtime execution) are **NOT** FastAPI REST endpoints and are defined strictly by the official specification in [agentic-web-conformance.md](../architecture/agentic-web-conformance.md). No protocol endpoints are invented here.

---

## 1. API Conventions

- **Base paths & versioning:** URI path versioning under `/api/v1/` on both independent backends. Breaking changes require `/api/v2/`; additive optional fields remain backwards-compatible within `v1`.
- **Content type:** `application/json; charset=utf-8` (UTF-8 for English, Gujarati, and Hindi).
- **Timestamps & Dates:** ISO 8601 UTC (`2026-12-19T12:00:00Z`) for timestamps; `YYYY-MM-DD` for official dates.
- **Language selection:** Optional query parameter `lang` (`en` | `gu` | `hi`) or `Accept-Language` header; defaults to `en`.
- **Correlation ID:** Every response echoes `X-Request-ID` (accepts caller-supplied UUID or generates one).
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
- **Common HTTP Status Codes:** `200 OK`, `201 Created`, `204 No Content`, `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`, `429 Too Many Requests`, `500 Internal Server Error`, `503 Service Unavailable`.

---

## 2. Authentication Summary

| Backend | Route Group | Auth Requirement |
|---|---|---|
| **Citizen Portal (`Origin A`)** | `/api/v1/health/*`, `/api/v1/auth/*` | Public (auth endpoints rate-limited) |
| **Citizen Portal (`Origin A`)** | `/api/v1/consent` | Public (guest session hash) or authenticated cookie |
| **Citizen Portal (`Origin A`)** | `/api/v1/profile`, `/api/v1/saved/*` | Authenticated session cookie (`HttpOnly`, `Secure`, `SameSite=Lax`) — guests use local browser state |
| **Scholarship Services (`Origin B`)** | `/api/v1/health/*`, `/api/v1/scholarships/*`, `/api/v1/eligibility/*` | Public read-only (rate-limited; no PII stored) |
| **Scholarship Services (`Origin B`)** | `/api/v1/admin/*` | Dedicated admin/curator authentication (isolated from public manifests & MCP) |

---

## 3. Citizen Portal Backend API (`apps/citizen-portal/backend/`)

### 3.1 Authentication Endpoints
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Create optional student account (`email`, `password`, `preferred_language`) | `201`, `409`, `422`, `429` |
| `POST` | `/api/v1/auth/login` | Sign in; sets `HttpOnly` session cookie | `200`, `401`, `422`, `429` |
| `POST` | `/api/v1/auth/logout` | Invalidate session & clear cookie | `204`, `401` |
| `GET` | `/api/v1/auth/me` | Return basic account metadata (`id`, `email`, `preferred_language`) | `200`, `401` |
| `DELETE` | `/api/v1/auth/me` | Delete account and cascade student profile/saved data | `204`, `401` |

### 3.2 Student Profile Endpoints (Progressive & Minimized)
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/profile` | Fetch current student's progressive profile | `200`, `401` |
| `PATCH` | `/api/v1/profile` | Partially update provided fields only (progressive collection) | `200`, `401`, `422` |
| `DELETE` | `/api/v1/profile/fields/{field_name}` | Remove an optional/sensitive profile attribute | `200`, `401`, `404` |

**Example `PATCH /api/v1/profile` request:**
```json
{
  "study_state": "Gujarat",
  "education_level": "ug",
  "course_name": "B.Tech",
  "institution_type": "government",
  "income_band": "2_to_6_lakh"
}
```
*(Strict `extra="forbid"`: attempting to submit disallowed fields like `aadhaar_number` or `bank_account` returns `422`.)*

### 3.3 Saved Scholarships & Personal Checklist Endpoints
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/saved` | List student's saved scholarship snapshots (paginated) | `200`, `401` |
| `POST` | `/api/v1/saved` | Bookmark a scholarship snapshot + initial checklist items | `201`, `401`, `409`, `422` |
| `GET` | `/api/v1/saved/{saved_id}` | Fetch saved scholarship detail and checklist items | `200`, `401`, `403`, `404` |
| `PATCH` | `/api/v1/saved/{saved_id}` | Update personal notes or refreshed snapshot status | `200`, `401`, `403`, `404`, `422` |
| `DELETE` | `/api/v1/saved/{saved_id}` | Remove saved scholarship & cascade checklist items | `204`, `401`, `403`, `404` |
| `PATCH` | `/api/v1/saved/{saved_id}/checklist/{document_code}` | Toggle `is_checked` boolean on a checklist item | `200`, `401`, `403`, `404`, `422` |

### 3.4 Consent Audit Endpoint
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/consent` | Record explicit user consent decision (`approved` \| `declined` \| `revoked`) — field *names* only, never secrets | `201`, `422` |
| `GET` | `/api/v1/consent` | List current user's consent history (paginated; auth required) | `200`, `401` |

**Example `POST /api/v1/consent` request:**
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

### 3.5 Health & Readiness Endpoints (Citizen Portal)
- `GET /api/v1/health/live` → `200 OK` `{ "status": "ok", "service": "citizen-portal-backend" }`
- `GET /api/v1/health/ready` → `200 OK` (DB reachable) or `503 Service Unavailable`

---

## 4. Scholarship Services Backend API (`apps/scholarship-services/backend/`)

### 4.1 Scholarship Discovery Endpoints
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/scholarships` | Browse verified schemes with filtering & pagination | `200`, `422` |
| `POST` | `/api/v1/scholarships/search` | Hybrid retrieval (BM25 + pgvector + RRF) with optional facet filters | `200`, `422`, `429`, `503` |
| `GET` | `/api/v1/scholarships/{scheme_code}` | Fetch full verified scheme details + provenance | `200`, `404` |

**Filter parameters on `GET /api/v1/scholarships`:** `coverage` (`gujarat_state`\|`central`), `education_level` (`ug`\|`pg`), `category` (`merit`\|`means`\|`category_specific`\|`disability`\|`gender_specific`\|`special`), `deadline_status`, `lang`, `page`, `page_size`.

**Example `POST /api/v1/scholarships/search` request & response:**
```json
{
  "query": "B.Tech merit and income scholarships in Gujarat",
  "filters": {
    "education_levels": ["ug"],
    "coverage": ["gujarat_state", "central"]
  },
  "lang": "en",
  "top_k": 5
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
      "last_verified_at": "2026-12-01T00:00:00Z",
      "retrieval_score": 0.0321,
      "translation_fallback": false
    }
  ],
  "disclaimer": "Illustrative schema example only. Real records must be sourced and verified before ingestion."
}
```

### 4.2 Deterministic Eligibility Assessment Endpoint
| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/eligibility/evaluate` | Deterministically evaluate one or more schemes against sanitized attributes | `200`, `404`, `422`, `429` |

Allowed `eligibility_status` enum values (immutable outputs of the deterministic rule engine):
- `potentially_eligible` — `"Potentially eligible"`
- `not_eligible` — `"Not eligible based on known criteria"`
- `insufficient_information` — `"Insufficient information"`

**Example request & response:**
```json
{
  "scheme_codes": ["example_gj_ug_scheme"],
  "student_attributes": {
    "study_state": "Gujarat",
    "education_level": "ug",
    "course_name": "B.Tech"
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
      "satisfied_conditions": [
        {
          "rule_code": "STUDY_STATE",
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
          "profile_field": "annual_family_income",
          "description": "Annual family income threshold required by guideline",
          "reason_requested": "Needed to evaluate the means-based eligibility condition.",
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
| `GET` | `/api/v1/scholarships/{scheme_code}/documents` | Return scheme-specific document checklist + official instructions (`?lang=en\|gu\|hi`) | `200`, `404` |

*(Response includes `documents[]` with `document_code`, `document_name`, `is_mandatory`, `condition_note`, `purpose`, `official_instruction_ref`, `source_reference`, `last_verified_at`, plus `official_application_url`.)*

### 4.4 Curator / Admin Endpoints (Internal Only — Never Exposed to Agent Networks)
| Method | Path | Purpose | Auth |
|---|---|---|---|
| `POST` | `/api/v1/admin/sources` | Register verified official source provenance | Curator/Admin |
| `POST` | `/api/v1/admin/schemes` | Create or update draft/verified scheme | Curator/Admin |
| `PUT` | `/api/v1/admin/schemes/{scheme_code}/rules` | Add versioned deterministic rules | Curator/Admin |
| `PUT` | `/api/v1/admin/schemes/{scheme_code}/documents` | Update scheme-specific document checklist | Curator/Admin |
| `POST` | `/api/v1/admin/schemes/{scheme_code}/verify` | Mark scheme verified and trigger chunk/embedding refresh | Curator/Admin |

### 4.5 Health & Readiness Endpoints (Scholarship Services)
- `GET /api/v1/health/live` → `200 OK` `{ "status": "ok", "service": "scholarship-services-backend" }`
- `GET /api/v1/health/ready` → `200 OK` (DB + `pgvector` extension reachable) or `503 Service Unavailable`

---

## 5. Logical Capability Separation: Internal API vs. Open Agentic Web Interfaces

| Aspect | Internal FastAPI APIs (This Document) | Open Agentic Web Interfaces ([agentic-web-conformance.md](../architecture/agentic-web-conformance.md)) |
|---|---|---|
| **Purpose** | Backend data persistence, retrieval, deterministic rule engine, curation | Cross-site agent discovery, declarative network loading, browser-side execution |
| **Exposed files / contract** | OpenAPI 3.1 generated by FastAPI (`/openapi.json`) | Official `agent-manifest.json`, `<network>.network.json`, `links.json`, optional `bridge/` |
| **Caller** | Same-origin Next.js frontend / authorized curator / read-only MCP adapter | Conforming Open Agentic Web browser runtime (running in visitor's browser) |
| **Interoperability claim** | Internal REST calls **do NOT** prove Open Agentic Web interoperability | Browser runtime executing both published networks proves interoperability |
| **Read-only MCP tool mapping (planned on Origin B `/mcp`)** | Backed internally by `retrieval_service`, `scheme_service`, `eligibility_engine`, `document_service` | Exposed as standard MCP tool descriptors (`search_scholarships`, `get_scheme_details`, `evaluate_eligibility`, `get_document_checklist`) — **no custom invented protocol** |

---

## Related Documents

- [Low-Level Design (LLD)](../architecture/LLD.md)
- [Database Design](../architecture/database-design.md)
- [Agent Architecture](../architecture/agent-architecture.md)
- [Open Agentic Web Conformance](../architecture/agentic-web-conformance.md)
- [Security Architecture](../architecture/security-architecture.md)
- [Functional Requirements](../requirements/functional-requirements.md)
