# CivicBridge — Database Design

> **Status:** Planned PostgreSQL + pgvector schema; ACP v1.0 Phase 1 corrections applied (documentation phase — no migrations created)
>
> **Database engine:** PostgreSQL 16 (`pgvector` extension enabled only on Scholarship Services database)
>
> **Architectural rule:** Strict database-per-website isolation. Neither backend reads or writes the other website's database.
>
> **Source of truth for Phase 1 corrections:** [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)

---

## 1. Database Topology Overview

| Database | Owner Service | Extensions | Responsibility |
|---|---|---|---|
| `civicbridge_portal_db` | Citizen Portal Backend (`apps/citizen-portal/backend/`) | `pgcrypto` (optional for UUIDs if needed), `citext` | Optional user accounts, revocable DB-backed sessions, minimized student profiles, saved scholarship snapshots, personal checklist progress, append-only consent audit records, portal audit logs. |
| `civicbridge_scholarships_db` | Scholarship Services Backend (`apps/scholarship-services/backend/`) | `vector` (`pgvector`), `pg_trgm` (optional Indic fuzzy matching) | Official source provenance, scholarship schemes (with structured application steps), normalized eligibility rule groups & deterministic rules, document checklists, normalized chunks with multilingual full-text search vectors, pgvector embeddings, service audit logs. |

### Justification of Entities (Compared to Initial Candidate List)

All nine requested candidate entities are included, partitioned to preserve independent deployability, plus **six justified additions**:

- **`user_sessions`** (Portal DB — ACP v1.0): Enables DB-backed opaque sessions with instant server-side revocation (`logout`), CSRF token hash binding, expiry cleanup, and zero in-memory session state (`NFR-07`).
- **`saved_scholarship_checklist_items`** (Portal DB): Tracks per-document completion status cleanly in 3NF instead of embedding mutable arrays in `saved_scholarships`.
- **`eligibility_rule_groups`** (Scholarships DB — ACP v1.0): Moves `condition_type` (`all_of` / `any_of`) out of individual rule rows so contradictory combinators within a single rule group are structurally impossible.
- **`scholarship_chunks`** (Scholarships DB): Stores provenance-linked passages with PostgreSQL `tsvector` for lexical search, cleanly normalized away from raw scheme rows and embeddings so re-chunking or changing embedding models does not mutate scheme records.
- **`audit_logs`** (Portal DB) & **`scholarship_service_audit_logs`** (Scholarships DB): Satisfies security/operational audit logging requirements without coupling databases or recording secrets.

---

## 2. Entity-Relationship (ER) Diagrams

### 2.1 Citizen Portal Database (`civicbridge_portal_db`)

```mermaid
erDiagram
    users ||--o{ user_sessions : "authenticates"
    users ||--o| student_profiles : "owns"
    users ||--o{ saved_scholarships : "bookmarks"
    users |o--o{ consent_records : "grants_or_declines"
    users |o--o{ audit_logs : "triggers"
    saved_scholarships ||--o{ saved_scholarship_checklist_items : "tracks"
    consent_records |o--o{ consent_records : "revokes"

    users {
        uuid id PK
        citext email UK
        text password_hash
        text preferred_language
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    user_sessions {
        uuid id PK
        uuid user_id FK
        text token_hash UK
        text csrf_token_hash
        timestamptz created_at
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz last_seen_at
        text user_agent_summary
    }

    student_profiles {
        uuid id PK
        uuid user_id FK "unique"
        text study_state
        text study_district
        text education_level
        text course_name
        text institution_type
        numeric academic_percentage
        integer current_year_of_study
        numeric annual_family_income
        text income_band
        text reservation_category
        text gender
        boolean has_disability
        text domicile_state
        boolean is_minority
        jsonb extra_scheme_attributes
        timestamptz updated_at
    }

    saved_scholarships {
        uuid id PK
        uuid user_id FK
        text scheme_code
        text source_network_origin
        text scheme_name
        text provider
        text coverage
        jsonb financial_benefits_snapshot
        text last_eligibility_status
        date application_deadline
        text deadline_status
        text official_scheme_url
        text official_application_url
        text scheme_verification_status
        timestamptz source_verified_at
        text notes
        timestamptz saved_at
        timestamptz updated_at
    }

    saved_scholarship_checklist_items {
        uuid id PK
        uuid saved_scholarship_id FK
        text document_code
        text document_name
        boolean is_mandatory
        boolean is_checked
        text official_instruction_ref
        timestamptz updated_at
    }

    consent_records {
        uuid id PK
        uuid user_id FK "nullable for guest"
        uuid parent_consent_id FK "nullable for original"
        text session_hash
        text request_correlation_id
        text destination_origin
        text destination_network
        text purpose
        jsonb approved_fields
        text decision
        text scope
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }

    audit_logs {
        uuid id PK
        uuid user_id FK "nullable"
        text event_type
        text resource_type
        text resource_id
        text request_id
        jsonb metadata_redacted
        timestamptz created_at
    }
```

### 2.2 Scholarship Services Database (`civicbridge_scholarships_db`)

```mermaid
erDiagram
    scholarship_sources ||--o{ scholarship_schemes : "backs"
    scholarship_sources ||--o{ eligibility_rules : "evidences"
    scholarship_sources ||--o{ scholarship_documents : "evidences"
    scholarship_sources ||--o{ scholarship_chunks : "originates"
    scholarship_schemes ||--o{ eligibility_rule_groups : "groups_rules"
    scholarship_schemes ||--o{ eligibility_rules : "defines"
    eligibility_rule_groups ||--o{ eligibility_rules : "contains"
    scholarship_schemes ||--o{ scholarship_documents : "requires"
    scholarship_schemes ||--o{ scholarship_chunks : "indexes"
    scholarship_chunks ||--o{ scholarship_embeddings : "embedded_as"

    scholarship_sources {
        uuid id PK
        text portal_name
        text authority
        text official_url UK
        text source_type
        text source_version
        date published_date
        date effective_date
        text content_sha256
        timestamptz last_verified_at
        boolean is_active
    }

    scholarship_schemes {
        uuid id PK
        text scheme_code UK
        text name
        jsonb localized_names
        text provider
        text coverage
        text categories "text array"
        text education_levels "text array"
        jsonb financial_benefits
        text summary
        jsonb localized_summaries
        jsonb application_steps
        date application_start
        date application_deadline
        text deadline_status
        text official_scheme_url
        text official_application_url
        uuid primary_source_id FK
        text verification_status
        timestamptz last_verified_at
        timestamptz updated_at
    }

    eligibility_rule_groups {
        uuid id PK
        uuid scheme_id FK
        text group_code
        text condition_type
        boolean is_mandatory
        text description
        smallint display_order
    }

    eligibility_rules {
        uuid id PK
        uuid scheme_id FK
        uuid rule_group_id FK
        text rule_code
        text profile_field
        text operator
        jsonb expected_value
        boolean is_mandatory
        text description
        text exception_notes
        uuid source_id FK
        integer rule_version
        boolean is_active
        timestamptz last_verified_at
    }

    scholarship_documents {
        uuid id PK
        uuid scheme_id FK
        text document_code
        text document_name
        jsonb localized_names
        boolean is_mandatory
        text condition_note
        text purpose
        text official_instruction_ref
        uuid source_id FK
        timestamptz last_verified_at
    }

    scholarship_chunks {
        uuid id PK
        uuid scheme_id FK
        uuid source_id FK
        text chunk_type
        text language
        text content
        tsvector search_vector
        text content_sha256
        timestamptz updated_at
    }

    scholarship_embeddings {
        uuid id PK
        uuid chunk_id FK
        text embedding_model
        text embedding_version
        vector embedding "dim TBD"
        timestamptz created_at
    }

    scholarship_service_audit_logs {
        uuid id PK
        text event_type
        text request_id
        text scheme_code
        text outcome
        integer latency_ms
        jsonb metadata_redacted
        timestamptz created_at
    }
```

> **Diagram boundary check:** Every foreign key corresponds to an explicit relationship inside its own database. No relationship crosses `civicbridge_portal_db` ↔ `civicbridge_scholarships_db`, and no table is duplicated across both databases.

---

## 3. Citizen Portal Tables (`civicbridge_portal_db`)

### 3.1 `users`
Stores optional authenticated accounts for students who wish to sync profiles, saved scholarships, and checklists across devices. Guest sessions never require a row here.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | Internal identifier |
| `email` | `CITEXT` | `NOT NULL UNIQUE` | Normalized case-insensitive login identifier |
| `password_hash` | `TEXT` | `NOT NULL` | Argon2id hash (never plain text) |
| `preferred_language` | `TEXT` | `NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en','gu','hi'))` | UI & response language |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Account status |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Audit timestamps |

### 3.2 `user_sessions` *(NEW — Owner-Approved DB-Backed Opaque Sessions)*
Supports instant server-side revocation on logout, stateless multi-replica FastAPI deployments, and per-session CSRF token binding. **Raw session tokens and raw CSRF tokens MUST NEVER be stored in this table.**

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | Session row identifier |
| `user_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE CASCADE` | Owning user; deleting account revokes/deletes all sessions |
| `token_hash` | `TEXT` | `NOT NULL UNIQUE` | SHA-256 hash of opaque random session cookie token (never raw token) |
| `csrf_token_hash` | `TEXT` | `NOT NULL` | SHA-256 hash of synchronizer CSRF token bound to this session (never raw token) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Session creation time |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Hard expiration timestamp (`CHECK (expires_at > created_at)`) |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Populated on logout or forced revocation; any non-null value invalidates the session immediately |
| `last_seen_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Updated periodically for activity tracking / idle-timeout enforcement |
| `user_agent_summary` | `TEXT` | `NULL` | Optional truncated/normalized device label (no raw PII or full fingerprint) |

**Expiry & revocation semantics:**
- A session is valid **only** when `revoked_at IS NULL AND expires_at > now()` and the linked `users.is_active = TRUE`.
- Rotate (`revoke` old + insert new row) on login to prevent session fixation.
- Scheduled cleanup deletes rows where `expires_at < now()` (or `revoked_at` older than retention window).

### 3.3 `student_profiles`
Implements **progressive profile data minimisation**. Every optional or sensitive attribute is nullable and requested only when a relevant scheme requires it.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Profile ID |
| `user_id` | `UUID` | `NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE` | 1:1 with user |
| `study_state` | `TEXT` | `NULL` | e.g., `'Gujarat'` |
| `study_district` | `TEXT` | `NULL` | Optional district-level scheme filter |
| `education_level` | `TEXT` | `NULL CHECK (education_level IN ('ug','pg'))` | MVP scope |
| `course_name` | `TEXT` | `NULL` | e.g., `'B.Tech'`, `'MBA'` |
| `institution_type` | `TEXT` | `NULL CHECK (institution_type IN ('government','grant_in_aid','self_financed','private','central','unknown'))` | Scheme-dependent criterion |
| `academic_percentage` | `NUMERIC(5,2)` | `NULL CHECK (academic_percentage BETWEEN 0 AND 100)` | Latest qualifying percentage |
| `current_year_of_study` | `SMALLINT` | `NULL CHECK (current_year_of_study BETWEEN 1 AND 6)` | Optional |
| `annual_family_income` | `NUMERIC(12,2)` | `NULL CHECK (annual_family_income >= 0)` | Optional exact INR/year value; **takes precedence over `income_band` when available** |
| `income_band` | `TEXT` | `NULL CHECK (income_band IS NULL OR income_band IN ('below_1_lakh','1_to_2_lakh','2_to_3_lakh','3_to_6_lakh','6_to_8_lakh','8_to_10_lakh','above_10_lakh'))` | **Provisional** canonical INR/year privacy-preserving alternative (see §7.1) |
| `reservation_category` | `TEXT` | `NULL` | Collected only when relevant to category-specific schemes (bounded allow-listed codes enforced in Pydantic/curation) |
| `gender` | `TEXT` | `NULL` | Collected only when relevant to gender-specific schemes |
| `has_disability` | `BOOLEAN` | `NULL` | Collected only when relevant to disability schemes |
| `domicile_state` | `TEXT` | `NULL` | Optional domicile check |
| `is_minority` | `BOOLEAN` | `NULL` | Collected only when relevant |
| `extra_scheme_attributes` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Bounded allow-listed scheme-specific flags (validated by Pydantic) |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last modified timestamp |

**Provisional canonical `income_band` note:** The seven `income_band` enum keys above are **provisional** `[DESIGN]` defaults for ACP v1.0—they are **not** officially mandated government thresholds. Actual Gujarat state and central scheme income cut-offs must be validated during scheme curation before locking production migrations.

**Explicitly excluded sensitive data (Data Minimisation Policy):**
Do **NOT** add columns for Aadhaar number, PAN, bank account number, IFSC, ration card number, caste/income certificate files, parent contact numbers, home street address, or exact date of birth unless strictly justified and separately reviewed in a future phase.

### 3.4 `saved_scholarships`
Snapshot bookmark of schemes discovered from Scholarship Services. **Why snapshots are necessary:** The student dashboard (`FR-14`) needs saved scheme details, financial benefits, and upcoming verified deadlines immediately, **without** querying `civicbridge_scholarships_db` directly or forcing live cross-origin calls on every dashboard load. Snapshots preserve strict database independence (anti-corruption layer) while retaining `source_verified_at` so staleness is always visible.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Saved entry ID |
| `user_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE CASCADE` | Owner |
| `scheme_code` | `TEXT` | `NOT NULL` | Stable external identifier from Origin B |
| `source_network_origin` | `TEXT` | `NOT NULL` | HTTPS origin that supplied scheme |
| `scheme_name` | `TEXT` | `NOT NULL` | Display snapshot |
| `provider` | `TEXT` | `NOT NULL` | Provider snapshot |
| `coverage` | `TEXT` | `NULL CHECK (coverage IS NULL OR coverage IN ('gujarat_state','central'))` | Coverage snapshot (`FR-03`) |
| `financial_benefits_snapshot` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Snapshot of verified benefits JSON |
| `last_eligibility_status` | `TEXT` | `NULL CHECK (last_eligibility_status IN ('potentially_eligible','not_eligible','insufficient_information'))` | Snapshot only — never official approval |
| `application_deadline` | `DATE` | `NULL` | Snapshot deadline (`NULL` when unpublished); powers dashboard upcoming deadlines (`FR-14`) |
| `deadline_status` | `TEXT` | `NOT NULL DEFAULT 'not_published' CHECK (deadline_status IN ('published','not_published','closed','rolling','needs_reverification'))` | Explicit unknown/staleness state |
| `official_scheme_url` | `TEXT` | `NULL CHECK (official_scheme_url IS NULL OR official_scheme_url ~ '^https://')` | Safe official scheme info link |
| `official_application_url` | `TEXT` | `NULL CHECK (official_application_url IS NULL OR official_application_url ~ '^https://')` | Safe official portal link |
| `scheme_verification_status` | `TEXT` | `NULL CHECK (scheme_verification_status IS NULL OR scheme_verification_status IN ('verified','draft','stale','archived'))` | Snapshot verification status at save time |
| `source_verified_at` | `TIMESTAMPTZ` | `NULL` | Snapshot verification timestamp |
| `notes` | `TEXT` | `NULL` | Optional student personal note |
| `saved_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Timestamps |

Constraints:
- `UNIQUE (user_id, source_network_origin, scheme_code)` (supports owner-approved idempotent save: `201 Created` on insert, `200 OK` on existing record).
- `CHECK ((deadline_status = 'published' AND application_deadline IS NOT NULL) OR (deadline_status = 'not_published' AND application_deadline IS NULL) OR deadline_status IN ('closed','rolling','needs_reverification'))`.

### 3.5 `saved_scholarship_checklist_items`
- `id UUID PK`
- `saved_scholarship_id UUID NOT NULL REFERENCES saved_scholarships(id) ON DELETE CASCADE`
- `document_code TEXT NOT NULL`
- `document_name TEXT NOT NULL`
- `is_mandatory BOOLEAN NOT NULL DEFAULT TRUE`
- `is_checked BOOLEAN NOT NULL DEFAULT FALSE`
- `official_instruction_ref TEXT NULL CHECK (official_instruction_ref IS NULL OR official_instruction_ref ~ '^https://')`
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- Unique constraint: `UNIQUE (saved_scholarship_id, document_code)`.

### 3.6 `consent_records` *(Append-Only Audit & Revocation Model)*
Records explicit student consent decisions before external agent-network contact. **Append-only revocation semantics:** revoking a prior approval **never** overwrites or deletes the original `approved` row; instead, a new row with `decision = 'revoked'`, `revoked_at = now()`, and `parent_consent_id` referencing the original approval row is appended.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Audit record ID |
| `user_id` | `UUID` | `NULL REFERENCES users(id) ON DELETE SET NULL` | Nullable for guest mode |
| `parent_consent_id` | `UUID` | `NULL REFERENCES consent_records(id) ON DELETE RESTRICT` | Links a `revoked` event to the original `approved` row; prevents deletion of an approval record while referenced by a revocation record |
| `session_hash` | `TEXT` | `NOT NULL` | **Server-issued** salted SHA-256 hash of authenticated or server-minted `HttpOnly` guest session ID — **never** accepted from client JSON, never stores raw session token |
| `request_correlation_id` | `TEXT` | `NOT NULL` | Ties consent to turn trace |
| `destination_origin` | `TEXT` | `NOT NULL` | Exact origin (e.g., `https://scholarships.example`) |
| `destination_network` | `TEXT` | `NOT NULL` | Network name (e.g., `civicbridge_scholarship_services`) |
| `purpose` | `TEXT` | `NOT NULL` | Human-readable purpose shown to user |
| `approved_fields` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | Field *names* only (e.g., `["education_level","study_state"]`), never raw sensitive values or API keys |
| `decision` | `TEXT` | `NOT NULL CHECK (decision IN ('approved','declined','revoked'))` | User action |
| `scope` | `TEXT` | `NOT NULL CHECK (scope IN ('single_request','session_origin'))` | Consent lifetime |
| `expires_at` | `TIMESTAMPTZ` | `NULL` | Expiry timestamp for `session_origin`-scoped approvals |
| `revoked_at` | `TIMESTAMPTZ` | `NULL` | Populated on revocation event rows |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Decision timestamp |

**Database-level constraints (single-row / structural):**
- `parent_consent_id UUID NULL REFERENCES consent_records(id) ON DELETE RESTRICT` (links a revocation event to its parent row and blocks deletion of an original `approved` record while any revocation event references it, preserving append-only audit integrity).
- `CHECK (decision != 'revoked' OR (revoked_at IS NOT NULL AND parent_consent_id IS NOT NULL))` — every revocation row must carry both `revoked_at` and `parent_consent_id`.
- `CHECK (decision = 'revoked' OR (revoked_at IS NULL AND parent_consent_id IS NULL))` — ordinary `approved`/`declined` rows must **not** carry `revoked_at` or `parent_consent_id`.
- Partial unique index `UNIQUE (parent_consent_id) WHERE decision = 'revoked' AND parent_consent_id IS NOT NULL` — prevents duplicate revocation rows for the same approval event.

**Application / transaction-level invariants (cross-row — cannot be enforced by a simple `CHECK` constraint):**
- A revocation insert MUST look up the referenced `parent_consent_id` inside the same database transaction and verify that the target row **exists** and has `decision = 'approved'` (never `declined` or `revoked`).
- The revocation row's `session_hash`, `destination_origin`, and `destination_network` (and `user_id` when authenticated) MUST exactly match the referenced original `approved` row.
- The original `approved` row MUST be preserved unmodified (**append-only**: application code MUST never `UPDATE` or `DELETE` original approval rows).

### 3.7 `audit_logs`
Security and compliance audit trail (append-only in application logic).
- Columns: `id UUID PK`, `user_id UUID NULL REFERENCES users(id) ON DELETE SET NULL`, `event_type TEXT NOT NULL`, `resource_type TEXT NULL`, `resource_id TEXT NULL`, `request_id TEXT NOT NULL`, `metadata_redacted JSONB NOT NULL DEFAULT '{}'::jsonb`, `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`.

---

## 4. Scholarship Services Tables (`civicbridge_scholarships_db`)

### 4.1 `scholarship_sources` (Provenance)
Every scheme, rule, document, and chunk traces back to an authoritative source row.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Source ID |
| `portal_name` | `TEXT` | `NOT NULL` | e.g., `'Digital Gujarat'`, `'National Scholarship Portal'` |
| `authority` | `TEXT` | `NOT NULL` | Issuing government department/ministry |
| `official_url` | `TEXT` | `NOT NULL UNIQUE CHECK (official_url ~ '^https://')` | Specific guideline/scheme page (homepage alone discouraged) |
| `source_type` | `TEXT` | `NOT NULL CHECK (source_type IN ('portal_page','official_guideline_pdf','government_notification','faq'))` | Type of evidence |
| `source_version` | `TEXT` | `NULL` | Notification number / academic year |
| `published_date` / `effective_date` | `DATE` | `NULL` | Official publication dates when known |
| `content_sha256` | `TEXT` | `NULL` | Change-detection digest |
| `last_verified_at` | `TIMESTAMPTZ` | `NOT NULL` | Last human/curator check |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Soft deprecation flag |

### 4.2 `scholarship_schemes`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Internal PK |
| `scheme_code` | `TEXT` | `NOT NULL UNIQUE` | Stable slug (e.g., `gj_mysy_ug`, `in_nsp_csss`) |
| `name` | `TEXT` | `NOT NULL` | Official English name |
| `localized_names` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Allowed keys restricted to `('en','gu','hi')` |
| `provider` | `TEXT` | `NOT NULL` | Department/ministry |
| `coverage` | `TEXT` | `NOT NULL CHECK (coverage IN ('gujarat_state','central'))` | MVP scope |
| `categories` | `TEXT[]` | `NOT NULL` | Allowed elements only (see CHECKs below) |
| `education_levels` | `TEXT[]` | `NOT NULL` | Allowed elements `ug`, `pg` (see CHECKs below) |
| `financial_benefits` | `JSONB` | `NOT NULL` | Structured amount/tuition/stipend breakdown + notes |
| `summary` | `TEXT` | `NOT NULL` | Verified plain-language summary |
| `localized_summaries` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Allowed keys restricted to `('en','gu','hi')` (missing keys trigger fallback notice) |
| `application_steps` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | **NEW (ACP v1.0):** Ordered, provenance-linked steps array: `[{"step_no": 1, "title": "...", "description": "...", "localized": {"gu": {}, "hi": {}}, "official_ref": "https://..."}]` |
| `application_start` | `DATE` | `NULL` | Never guessed from previous year |
| `application_deadline` | `DATE` | `NULL` | `NULL` if not officially published |
| `deadline_status` | `TEXT` | `NOT NULL CHECK (deadline_status IN ('published','not_published','closed','rolling','needs_reverification'))` | Explicit unknown/staleness state |
| `official_scheme_url` | `TEXT` | `NOT NULL CHECK (official_scheme_url ~ '^https://')` | Specific info URL |
| `official_application_url` | `TEXT` | `NULL CHECK (official_application_url IS NULL OR official_application_url ~ '^https://')` | Portal destination |
| `primary_source_id` | `UUID` | `NOT NULL REFERENCES scholarship_sources(id)` | Mandatory provenance |
| `verification_status` | `TEXT` | `NOT NULL CHECK (verification_status IN ('verified','draft','stale','archived'))` | Only `verified` served as active results |
| `last_verified_at` | `TIMESTAMPTZ` | `NOT NULL` | Displayed in every result |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last modified timestamp |

**Table-level `CHECK` constraints (ACP v1.0):**
- `categories`: `CHECK (categories <@ ARRAY['merit','means','category_specific','disability','gender_specific','special']::text[] AND cardinality(categories) >= 1)`
- `education_levels`: `CHECK (education_levels <@ ARRAY['ug','pg']::text[] AND cardinality(education_levels) >= 1)`
- Date ordering: `CHECK (application_deadline IS NULL OR application_start IS NULL OR application_deadline >= application_start)`
- Deadline consistency: `CHECK ((deadline_status = 'published' AND application_deadline IS NOT NULL) OR (deadline_status = 'not_published' AND application_deadline IS NULL) OR deadline_status IN ('closed','rolling','needs_reverification'))`
- Localized JSONB keys: `CHECK (jsonb_typeof(localized_names) = 'object' AND localized_names - ARRAY['en','gu','hi']::text[] = '{}'::jsonb)` and identical check for `localized_summaries` (enforces only `en`, `gu`, `hi` keys).
- Application steps shape: `CHECK (jsonb_typeof(application_steps) = 'array')` (individual element schema — including `https://` `official_ref` and sequential `step_no` — validated by Pydantic at curation time).

### 4.3 `eligibility_rule_groups` *(NEW — Rule-Group Integrity)*
Separates group combinator semantics from individual rule rows so contradictory `all_of` and `any_of` conditions cannot coexist inside the same group.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `gen_random_uuid()` | Group ID |
| `scheme_id` | `UUID` | `NOT NULL REFERENCES scholarship_schemes(id) ON DELETE CASCADE` | Owning scheme |
| `group_code` | `TEXT` | `NOT NULL` | Stable per-scheme group slug (e.g., `'core'`, `'income_or_ews'`) |
| `condition_type` | `TEXT` | `NOT NULL CHECK (condition_type IN ('all_of','any_of'))` | Single authoritative combinator for every rule in this group |
| `is_mandatory` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Controls whether group gates scheme eligibility |
| `description` | `TEXT` | `NULL` | Optional human-readable summary of group purpose |
| `display_order` | `SMALLINT` | `NOT NULL DEFAULT 1` | Deterministic UI display ordering |

Unique constraints:
- `UNIQUE (scheme_id, group_code)`.
- `UNIQUE (id, scheme_id)` — required target for the composite foreign key from `eligibility_rules(rule_group_id, scheme_id)`, enforcing same-scheme membership unconditionally at the database level.

### 4.4 `eligibility_rules` (Deterministic Rule Representation)

Replaces the previously duplicated `rule_group` + `condition_type` text columns with `rule_group_id` referencing `eligibility_rule_groups`.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Rule ID |
| `scheme_id` | `UUID` | `NOT NULL REFERENCES scholarship_schemes(id) ON DELETE CASCADE` | Owning scheme (paired with `rule_group_id` via composite FK to enforce same-scheme integrity at DB level) |
| `rule_group_id` | `UUID` | `NOT NULL` | Authoritative owning group defining `all_of` / `any_of`; referenced via composite FK below |
| `rule_code` | `TEXT` | `NOT NULL` | Stable per-scheme identifier (e.g., `INCOME_MAX`) |
| `profile_field` | `TEXT` | `NOT NULL` | Must match the allow-listed profile-field registry (see §7.2) |
| `operator` | `TEXT` | `NOT NULL CHECK (operator IN ('eq','neq','in','not_in','gt','gte','lt','lte','between','boolean_is','contains_any'))` | Pure deterministic comparator |
| `expected_value` | `JSONB` | `NOT NULL` | Typed target value or `[min, max]` closed range |
| `is_mandatory` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Distinguishes gating vs. advisory rule inside group |
| `description` | `TEXT` | `NOT NULL` | Human-readable rule wording |
| `exception_notes` | `TEXT` | `NULL` | Official exceptions/relaxations |
| `source_id` | `UUID` | `NOT NULL REFERENCES scholarship_sources(id)` | Mandatory rule-level provenance |
| `rule_version` | `INTEGER` | `NOT NULL DEFAULT 1` | Incremented on guideline updates |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Allows keeping historical versions auditable |
| `last_verified_at` | `TIMESTAMPTZ` | `NOT NULL` | Verification timestamp |

Constraints:
- `UNIQUE (scheme_id, rule_code, rule_version)`.
- **Mandatory composite foreign key:** `FOREIGN KEY (rule_group_id, scheme_id) REFERENCES eligibility_rule_groups(id, scheme_id) ON DELETE CASCADE` — unconditionally guarantees at the PostgreSQL level that a rule can never attach to a group belonging to a different scheme.

**Example structured group + rule records (illustrative only — actual thresholds must be verified from official guidelines before ingestion):**
```json
{
  "group": {
    "group_code": "core",
    "condition_type": "all_of",
    "is_mandatory": true
  },
  "rule": {
    "rule_code": "STUDY_STATE",
    "profile_field": "study_state",
    "operator": "eq",
    "expected_value": "Gujarat",
    "is_mandatory": true
  }
}
```

### 4.5 `scholarship_documents`
- `id UUID PK`
- `scheme_id UUID NOT NULL REFERENCES scholarship_schemes(id) ON DELETE CASCADE`
- `document_code TEXT NOT NULL`
- `document_name TEXT NOT NULL`
- `localized_names JSONB NOT NULL DEFAULT '{}'::jsonb` (keys restricted to `en`, `gu`, `hi`)
- `is_mandatory BOOLEAN NOT NULL DEFAULT TRUE`
- `condition_note TEXT NULL` (e.g., `"Required only if applying under PwD category"`)
- `purpose TEXT NULL`
- `official_instruction_ref TEXT NULL CHECK (official_instruction_ref IS NULL OR official_instruction_ref ~ '^https://')`
- `source_id UUID NOT NULL REFERENCES scholarship_sources(id)`
- `last_verified_at TIMESTAMPTZ NOT NULL`
- Unique constraint: `UNIQUE (scheme_id, document_code)`.

### 4.6 `scholarship_chunks` (Multilingual Lexical Search)
- `id UUID PK`
- `scheme_id UUID NOT NULL REFERENCES scholarship_schemes(id) ON DELETE CASCADE`
- `source_id UUID NOT NULL REFERENCES scholarship_sources(id)`
- `chunk_type TEXT NOT NULL CHECK (chunk_type IN ('overview','eligibility','benefits','documents','application_steps','faq'))`
- `language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en','gu','hi'))`
- `content TEXT NOT NULL` (stored after **Unicode NFC normalization**)
- `search_vector TSVECTOR NOT NULL`
- `content_sha256 TEXT NOT NULL`
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`

**Multilingual tokenization & Unicode normalization:**
- **English (`language = 'en'`):** Populate `search_vector` using PostgreSQL's **`'english'`** text-search dictionary (weighted scheme title/aliases + summary + chunk content).
- **Gujarati (`'gu'`) & Hindi (`'hi'`):** Populate `search_vector` using PostgreSQL's **`'simple'`** text-search dictionary so English stemming rules do not corrupt Gujarati or Devanagari tokens.
- **Unicode NFC normalization:** Apply NFC normalization to text **both at ingestion time and at query time** before tokenization/matching (prevents decomposed vs. composed Indic combining-character mismatches).
- **Optional fuzzy Indic matching:** Enable PostgreSQL `pg_trgm` (`GIN ... gin_trgm_ops`) on normalized chunk/title text to improve partial/misspelled Gujarati and Hindi matches.

> **Terminology accuracy — BM25 vs. PostgreSQL `ts_rank_cd`:** Standard PostgreSQL `ts_rank` / `ts_rank_cd` is a **BM25-like lexical ranking approximation**, **NOT true Okapi BM25** (it lacks corpus-level IDF saturation and configurable `k1`, `b` length normalization). A true Okapi BM25 implementation (e.g., an in-process Python `rank-bm25` index over the curated MVP corpus or a dedicated BM25 PostgreSQL extension such as `pg_search`) is recorded as a **possible future retrieval implementation decision** once retrieval benchmarking begins.

### 4.7 `scholarship_embeddings` (`pgvector` Integration)
- `id UUID PK`
- `chunk_id UUID NOT NULL REFERENCES scholarship_chunks(id) ON DELETE CASCADE`
- `embedding_model TEXT NOT NULL` (exact model ID **undecided** — locked only during embedding model selection)
- `embedding_version TEXT NOT NULL`
- `embedding VECTOR(<dim>)` **or** `HALFVEC(<dim>)` `NOT NULL` *(placeholder — exact type & dimension NOT finalized yet)*
- `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- Unique constraint: `UNIQUE (chunk_id, embedding_model, embedding_version)`.

**Dimension & `pgvector` HNSW compatibility rules:**
- **Do NOT hardcode `VECTOR(768)`** before locking the embedding model.
- Standard `pgvector` **`vector`** HNSW indexes enforce a **maximum of 2,000 dimensions** (`vector_cosine_ops`).
- `pgvector` **`halfvec`** HNSW indexes (available in `pgvector` ≥ 0.7) support up to **4,000 dimensions** (`halfvec_cosine_ops`) with reduced memory footprint.
- If the finally selected embedding model outputs > 2,000 dimensions, the migration MUST either configure truncated/Matryoshka output dimensions ≤ 2,000 (for `vector`) or store/index using `halfvec` (`halfvec_cosine_ops`).

> **Re-indexing strategy:** Keeping `embedding_model` and `embedding_version` on each row allows zero-downtime migration to a newer embedding model by generating new vectors alongside existing ones, switching queries atomically, and pruning old rows.

### 4.8 `scholarship_service_audit_logs`
Records anonymized service metrics and curation changes (`id`, `event_type`, `request_id`, `scheme_code`, `outcome`, `latency_ms`, `metadata_redacted`, `created_at`). MUST NOT store student names, emails, session IDs, or caller LLM keys.

---

## 5. Indexing Strategy

### `civicbridge_portal_db`
- `user_sessions(token_hash)` — unique B-tree (auth lookup); `(user_id, revoked_at)` — active session listing/revocation; `(expires_at)` — expiry cleanup job.
- `student_profiles(user_id)` — unique B-tree (1:1 lookup).
- `saved_scholarships(user_id, saved_at DESC)` — dashboard list.
- `saved_scholarships(user_id, application_deadline) WHERE application_deadline IS NOT NULL` — partial B-tree for upcoming verified deadlines (`FR-14`).
- `saved_scholarship_checklist_items(saved_scholarship_id)` — checklist fetch.
- `consent_records(session_hash, created_at DESC)`, `(user_id, created_at DESC)`, and partial unique index `UNIQUE (parent_consent_id) WHERE decision = 'revoked' AND parent_consent_id IS NOT NULL` — audit, session lookup, and duplicate-revocation prevention.
- `audit_logs(created_at DESC)` and `(request_id)` — incident tracing.

### `civicbridge_scholarships_db`
- `scholarship_schemes(verification_status, coverage, deadline_status)` — active catalogue filtering.
- `scholarship_schemes` GIN indexes on `categories` and `education_levels` — fast array containment (`@>`) filtering.
- `eligibility_rule_groups(scheme_id, display_order)` — deterministic group loading.
- `eligibility_rules(rule_group_id, is_active)` and `(scheme_id, is_active)` — deterministic rule loading.
- `scholarship_documents(scheme_id)` — checklist retrieval.
- `scholarship_chunks` **GIN index** on `search_vector` — multilingual lexical retrieval (`'english'` for `en`, `'simple'` for `gu`/`hi`).
- `scholarship_chunks` *(optional)* **GIN index** (`gin_trgm_ops`) on normalized `content` — fuzzy Indic matching when `pg_trgm` is enabled.
- `scholarship_chunks(scheme_id, language)` — provenance and language filtering.
- `scholarship_embeddings` **HNSW index** matching the final column type: `USING hnsw (embedding vector_cosine_ops)` (for `vector`, ≤ 2,000 dims) or `USING hnsw (embedding halfvec_cosine_ops)` (for `halfvec`, ≤ 4,000 dims).

---

## 6. Provenance, Freshness & Retention Policy

1. **No orphan claims:** `primary_source_id` on `scholarship_schemes` and `source_id` on `eligibility_rules`, `scholarship_documents`, and `scholarship_chunks` are `NOT NULL`.
2. **Explicit unknown deadlines:** Never back-fill `application_deadline` from a prior cycle; keep `NULL` with `deadline_status = 'not_published'` or `'needs_reverification'`.
3. **Verification cadence:** Records whose `last_verified_at` exceeds the team's freshness threshold (proposed target: 90 days during active academic cycle) are flagged `stale` / `needs_reverification`.
4. **Student data deletion:** Deleting a row in `users` cascades to `user_sessions`, `student_profiles`, `saved_scholarships`, and `saved_scholarship_checklist_items`. `consent_records` and `audit_logs` set `user_id = NULL` to preserve non-personal audit integrity while removing personal identity linkage.
5. **Retention targets (proposed, pending legal/policy review):** Expired/revoked `user_sessions` purged after 30 days; guest consent logs pruned after 90 days; inactive audit logs rotated/archived after 180–365 days.

---

## 7. Deterministic Eligibility & Rule-Group Data Contracts

*(Cross-referenced to [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md) §5; defines the database-level contracts consumed by the deterministic `eligibility_engine` in [LLD.md](LLD.md) §5.1.)*

### 7.1 Provisional Canonical `income_band` Intervals (INR per Annum)

Every finite band uses **half-open interval semantics `[L, U)`**, meaning `L <= annual_income < U` (prevents overlap ambiguity at exact rupee boundaries such as ₹2,00,000):

| Canonical `income_band` | Interval `[L, U)` (INR/year) | Status |
|---|---|---|
| `below_1_lakh` | `[0, 100000)` | Provisional `[DESIGN]` |
| `1_to_2_lakh` | `[100000, 200000)` | Provisional `[DESIGN]` |
| `2_to_3_lakh` | `[200000, 300000)` | Provisional `[DESIGN]` |
| `3_to_6_lakh` | `[300000, 600000)` | Provisional `[DESIGN]` |
| `6_to_8_lakh` | `[600000, 800000)` | Provisional `[DESIGN]` |
| `8_to_10_lakh` | `[800000, 1000000)` | Provisional `[DESIGN]` |
| `above_10_lakh` | `[1000000, +infinity)` | Provisional `[DESIGN]` |

**Precedence & overlap rules:**
- **Exact precedence:** When `annual_family_income` (exact numeric value) is supplied, it takes precedence over `income_band`.
- **Contradiction check:** When both `annual_family_income` and `income_band` are supplied and disagree (exact value falls outside the declared band), validation MUST reject or flag the contradiction (`422` at profile update / `insufficient_information` with explanatory note at evaluation).
- **Overlapping threshold:** When only `income_band` is supplied and the interval straddles a scheme threshold, the deterministic engine MUST return **`insufficient_information`** (never guess `satisfied` or `unmet`).

**Deterministic numeric interval comparisons** (for interval `I = [L, U)` against threshold `T` or closed rule range `[A, B]`):

| Operator | `satisfied` (holds for all `x ∈ I`) | `unmet` (holds for no `x ∈ I`) | `insufficient_information` (overlaps boundary) |
|---|---|---|---|
| `lte` (`x <= T`) | `U <= T` | `L > T` | `L <= T < U` |
| `lt` (`x < T`) | `U <= T` | `L >= T` | `L < T < U` |
| `gte` (`x >= T`) | `L >= T` | `U <= T` | `L < T < U` |
| `gt` (`x > T`) | `L > T` | `U <= T` | `L <= T < U` |
| `between` (`A <= x <= B`) | `L >= A` AND `U <= B` | `U <= A` OR `L > B` | Partial overlap (`I ∩ [A, B] ≠ ∅` and `I ⊄ [A, B]`) |

*(All `eligibility_rules.operator` values permitted by schema: `eq`, `neq`, `in`, `not_in`, `gt`, `gte`, `lt`, `lte`, `between`, `boolean_is`, `contains_any`.)*

### 7.2 Allow-Listed `profile_field` Registry
Only approved, minimized student-profile keys may appear in `eligibility_rules.profile_field`:
- Core attributes: `study_state`, `study_district`, `education_level`, `course_name`, `institution_type`, `academic_percentage`, `current_year_of_study`, `domicile_state`.
- Financial/special attributes (collected progressively only when required): `annual_family_income` (also evaluable via `income_band`), `reservation_category`, `gender`, `has_disability`, `is_minority`, or explicitly registered keys within `extra_scheme_attributes`.
- Disallowed PII (`aadhaar_number`, `pan`, `bank_account`, `ifsc`, ID scans, exact DOB, phone, street address) is strictly excluded.

### 7.3 `all_of` / `any_of` Group Invariants & Mandatory Aggregation
- **Structural single-combinator invariant:** Every rule belongs to exactly one `eligibility_rule_groups` row, which declares a single `condition_type` (`all_of` or `any_of`). Contradictory combinators within one group are impossible.
- **Within an `all_of` group:** any mandatory rule `unmet` → group `unmet`; else any mandatory rule `missing_data` → group `missing_data`; else group `satisfied`.
- **Within an `any_of` group:** any rule `satisfied` → group `satisfied`; else any rule `missing_data` → group `missing_data`; else all rules `unmet` → group `unmet`.
- **Across mandatory groups for a scheme (`AND` combination):**
  - Any mandatory group `unmet` → **`not_eligible`** ("Not eligible based on known criteria").
  - Else any mandatory group `missing_data` → **`insufficient_information`** ("Insufficient information").
  - Else all mandatory groups `satisfied` → **`potentially_eligible`** ("Potentially eligible").
- **Zero-rule safeguard:** If a scheme has zero active mandatory groups/rules, outcome MUST be **`insufficient_information`** (never `potentially_eligible`).

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [High-Level Design (HLD)](HLD.md)
- [Low-Level Design (LLD)](LLD.md)
- [API Design](../api/api-design.md)
- [Security Architecture](security-architecture.md)
