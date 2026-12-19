# CivicBridge — Database Design

> **Status:** Planned PostgreSQL + pgvector schema (documentation phase — no migrations created)  
> **Database engine:** PostgreSQL 16 (`pgvector` extension enabled only on Scholarship Services database)  
> **Architectural rule:** Strict database-per-website isolation. Neither backend reads or writes the other website's database.

---

## 1. Database Topology Overview

| Database | Owner Service | Extensions | Responsibility |
|---|---|---|---|
| `civicbridge_portal_db` | Citizen Portal Backend (`apps/citizen-portal/backend/`) | `pgcrypto` (optional for UUIDs if needed) | Optional user accounts, minimized student profiles, saved scholarship snapshots, personal checklist progress, consent audit records, portal audit logs. |
| `civicbridge_scholarships_db` | Scholarship Services Backend (`apps/scholarship-services/backend/`) | `vector` (`pgvector`), `pg_trgm` (optional typo tolerance) | Official source provenance, scholarship schemes, deterministic eligibility rules, document checklists, normalized chunks with full-text search vectors, pgvector embeddings, service audit logs. |

### Justification of Entities (Compared to Initial Candidate List)

All nine requested candidate entities are included, partitioned to preserve independent deployability, plus **four justified additions**:

- **`saved_scholarship_checklist_items`** (Portal DB): Tracks per-document completion status cleanly in 3NF instead of embedding mutable arrays in `saved_scholarships`.
- **`scholarship_chunks`** (Scholarships DB): Stores provenance-linked passages with PostgreSQL `tsvector` for BM25-style lexical search, cleanly normalized away from raw scheme rows and embeddings so re-chunking or changing embedding models does not mutate scheme records.
- **`audit_logs`** (Portal DB) & **`scholarship_service_audit_logs`** (Scholarships DB): Satisfies security/operational audit logging requirements without coupling databases or recording secrets.

---

## 2. Entity-Relationship (ER) Diagrams

### 2.1 Citizen Portal Database (`civicbridge_portal_db`)

```mermaid
erDiagram
    users ||--o| student_profiles : "owns"
    users ||--o{ saved_scholarships : "bookmarks"
    users ||--o{ consent_records : "grants_or_declines"
    users ||--o{ audit_logs : "triggers"
    saved_scholarships ||--o{ saved_scholarship_checklist_items : "tracks"

    users {
        uuid id PK
        citext email UK
        text password_hash
        text preferred_language
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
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
        text last_eligibility_status
        text official_application_url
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
        text session_hash
        text request_correlation_id
        text destination_origin
        text destination_network
        text purpose
        jsonb approved_fields
        text decision
        text scope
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
    scholarship_schemes ||--o{ eligibility_rules : "defines"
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

    eligibility_rules {
        uuid id PK
        uuid scheme_id FK
        text rule_code
        text rule_group
        text condition_type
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
        vector embedding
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

### 3.2 `student_profiles`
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
| `annual_family_income` | `NUMERIC(12,2)` | `NULL CHECK (annual_family_income >= 0)` | Optional exact value if user prefers |
| `income_band` | `TEXT` | `NULL` | Alternative range (reduces sensitivity) |
| `reservation_category` | `TEXT` | `NULL` | Collected only when relevant to category-specific schemes |
| `gender` | `TEXT` | `NULL` | Collected only when relevant to gender-specific schemes |
| `has_disability` | `BOOLEAN` | `NULL` | Collected only when relevant to disability schemes |
| `domicile_state` | `TEXT` | `NULL` | Optional domicile check |
| `is_minority` | `BOOLEAN` | `NULL` | Collected only when relevant |
| `extra_scheme_attributes` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Bounded allow-listed scheme-specific flags (validated by Pydantic) |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last modified timestamp |

**Explicitly excluded sensitive data (Data Minimisation Policy):**
Do **NOT** add columns for Aadhaar number, PAN, bank account number, IFSC, ration card number, caste/income certificate files, parent contact numbers, home street address, or exact date of birth unless strictly justified and separately reviewed in a future phase.

### 3.3 `saved_scholarships`
Snapshot bookmark of schemes discovered from Scholarship Services (anti-corruption layer preventing cross-DB foreign keys).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Saved entry ID |
| `user_id` | `UUID` | `NOT NULL REFERENCES users(id) ON DELETE CASCADE` | Owner |
| `scheme_code` | `TEXT` | `NOT NULL` | Stable external identifier from Origin B |
| `source_network_origin` | `TEXT` | `NOT NULL` | HTTPS origin that supplied scheme |
| `scheme_name` | `TEXT` | `NOT NULL` | Display snapshot |
| `provider` | `TEXT` | `NOT NULL` | Provider snapshot |
| `last_eligibility_status` | `TEXT` | `NULL CHECK (last_eligibility_status IN ('potentially_eligible','not_eligible','insufficient_information'))` | Snapshot only — never official approval |
| `official_application_url` | `TEXT` | `NULL CHECK (official_application_url ~ '^https://')` | Safe official portal link |
| `source_verified_at` | `TIMESTAMPTZ` | `NULL` | Snapshot verification timestamp |
| `notes` | `TEXT` | `NULL` | Optional student personal note |
| `saved_at` / `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Timestamps |

Unique constraint: `UNIQUE (user_id, source_network_origin, scheme_code)`.

### 3.4 `saved_scholarship_checklist_items`
- `id UUID PK`
- `saved_scholarship_id UUID NOT NULL REFERENCES saved_scholarships(id) ON DELETE CASCADE`
- `document_code TEXT NOT NULL`
- `document_name TEXT NOT NULL`
- `is_mandatory BOOLEAN NOT NULL DEFAULT TRUE`
- `is_checked BOOLEAN NOT NULL DEFAULT FALSE`
- `official_instruction_ref TEXT NULL`
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- Unique constraint: `UNIQUE (saved_scholarship_id, document_code)`.

### 3.5 `consent_records`
Records explicit student consent decisions before external agent-network contact.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Audit record ID |
| `user_id` | `UUID` | `NULL REFERENCES users(id) ON DELETE SET NULL` | Nullable for guest mode |
| `session_hash` | `TEXT` | `NOT NULL` | Salted SHA-256 of session ID (never raw cookie) |
| `request_correlation_id` | `TEXT` | `NOT NULL` | Ties consent to turn trace |
| `destination_origin` | `TEXT` | `NOT NULL` | Exact origin (e.g., `https://services.example`) |
| `destination_network` | `TEXT` | `NOT NULL` | Network name (e.g., `civicbridge_scholarship_services`) |
| `purpose` | `TEXT` | `NOT NULL` | Human-readable purpose shown to user |
| `approved_fields` | `JSONB` | `NOT NULL DEFAULT '[]'::jsonb` | Field *names* only (e.g., `["education_level","study_state"]`), never raw sensitive values or API keys |
| `decision` | `TEXT` | `NOT NULL CHECK (decision IN ('approved','declined','revoked'))` | User action |
| `scope` | `TEXT` | `NOT NULL CHECK (scope IN ('single_request','session_origin'))` | Consent lifetime |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Decision timestamp |

### 3.6 `audit_logs`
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
| `localized_names` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Optional `{"gu": "...", "hi": "..."}` |
| `provider` | `TEXT` | `NOT NULL` | Department/ministry |
| `coverage` | `TEXT` | `NOT NULL CHECK (coverage IN ('gujarat_state','central'))` | MVP scope |
| `categories` | `TEXT[]` | `NOT NULL` | Subset of `merit`, `means`, `category_specific`, `disability`, `gender_specific`, `special` |
| `education_levels` | `TEXT[]` | `NOT NULL` | Subset of `ug`, `pg` |
| `financial_benefits` | `JSONB` | `NOT NULL` | Structured amount/tuition/stipend breakdown + notes |
| `summary` | `TEXT` | `NOT NULL` | Verified plain-language summary |
| `localized_summaries` | `JSONB` | `NOT NULL DEFAULT '{}'::jsonb` | Verified GU/HI summaries (missing keys trigger fallback notice) |
| `application_start` | `DATE` | `NULL` | Never guessed from previous year |
| `application_deadline` | `DATE` | `NULL` | `NULL` if not officially published |
| `deadline_status` | `TEXT` | `NOT NULL CHECK (deadline_status IN ('published','not_published','closed','rolling','needs_reverification'))` | Explicit unknown/staleness state |
| `official_scheme_url` | `TEXT` | `NOT NULL CHECK (official_scheme_url ~ '^https://')` | Specific info URL |
| `official_application_url` | `TEXT` | `NULL CHECK (official_application_url IS NULL OR official_application_url ~ '^https://')` | Portal destination |
| `primary_source_id` | `UUID` | `NOT NULL REFERENCES scholarship_sources(id)` | Mandatory provenance |
| `verification_status` | `TEXT` | `NOT NULL CHECK (verification_status IN ('verified','draft','stale','archived'))` | Only `verified` served as active results |
| `last_verified_at` | `TIMESTAMPTZ` | `NOT NULL` | Displayed in every result |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` | Last modified timestamp |

### 4.3 `eligibility_rules` (Deterministic Rule Representation)

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `UUID` | `PK` | Rule ID |
| `scheme_id` | `UUID` | `NOT NULL REFERENCES scholarship_schemes(id) ON DELETE CASCADE` | Owning scheme |
| `rule_code` | `TEXT` | `NOT NULL` | Stable per-scheme identifier (e.g., `INCOME_MAX`) |
| `rule_group` | `TEXT` | `NOT NULL DEFAULT 'default'` | Groups alternative `OR` rules; distinct groups `AND` together |
| `condition_type` | `TEXT` | `NOT NULL CHECK (condition_type IN ('all_of','any_of'))` | Group combinator semantics |
| `profile_field` | `TEXT` | `NOT NULL` | Maps to allow-listed student attribute key |
| `operator` | `TEXT` | `NOT NULL CHECK (operator IN ('eq','neq','in','not_in','gte','lte','between','boolean_is','contains_any'))` | Pure deterministic comparator |
| `expected_value` | `JSONB` | `NOT NULL` | Typed target value or `[min, max]` range |
| `is_mandatory` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Distinguishes gating vs. advisory conditions |
| `description` | `TEXT` | `NOT NULL` | Human-readable rule wording |
| `exception_notes` | `TEXT` | `NULL` | Official exceptions/relaxations |
| `source_id` | `UUID` | `NOT NULL REFERENCES scholarship_sources(id)` | Mandatory rule-level provenance |
| `rule_version` | `INTEGER` | `NOT NULL DEFAULT 1` | Incremented on guideline updates |
| `is_active` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Allows keeping historical versions auditable |
| `last_verified_at` | `TIMESTAMPTZ` | `NOT NULL` | Verification timestamp |

Unique constraint: `UNIQUE (scheme_id, rule_code, rule_version)`.

**Example structured rule record (illustrative only — actual thresholds must be verified from official guidelines before ingestion):**
```json
{
  "rule_code": "STUDY_STATE",
  "rule_group": "core",
  "condition_type": "all_of",
  "profile_field": "study_state",
  "operator": "eq",
  "expected_value": "Gujarat",
  "is_mandatory": true
}
```

### 4.4 `scholarship_documents`
- `id UUID PK`
- `scheme_id UUID NOT NULL REFERENCES scholarship_schemes(id) ON DELETE CASCADE`
- `document_code TEXT NOT NULL`
- `document_name TEXT NOT NULL`
- `localized_names JSONB NOT NULL DEFAULT '{}'::jsonb`
- `is_mandatory BOOLEAN NOT NULL DEFAULT TRUE`
- `condition_note TEXT NULL` (e.g., `"Required only if applying under PwD category"`)
- `purpose TEXT NULL`
- `official_instruction_ref TEXT NULL CHECK (official_instruction_ref IS NULL OR official_instruction_ref ~ '^https://')`
- `source_id UUID NOT NULL REFERENCES scholarship_sources(id)`
- `last_verified_at TIMESTAMPTZ NOT NULL`
- Unique constraint: `UNIQUE (scheme_id, document_code)`.

### 4.5 `scholarship_chunks` (Lexical / BM25-Style Search)
- `id UUID PK`
- `scheme_id UUID NOT NULL REFERENCES scholarship_schemes(id) ON DELETE CASCADE`
- `source_id UUID NOT NULL REFERENCES scholarship_sources(id)`
- `chunk_type TEXT NOT NULL CHECK (chunk_type IN ('overview','eligibility','benefits','documents','application_steps','faq'))`
- `language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en','gu','hi'))`
- `content TEXT NOT NULL`
- `search_vector TSVECTOR NOT NULL` (populated via PostgreSQL `to_tsvector` trigger/generated expression with weighted title + summary + content)
- `content_sha256 TEXT NOT NULL`
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`

### 4.6 `scholarship_embeddings` (`pgvector` Integration)
- `id UUID PK`
- `chunk_id UUID NOT NULL REFERENCES scholarship_chunks(id) ON DELETE CASCADE`
- `embedding_model TEXT NOT NULL` (e.g., planned Gemini embedding model — exact model ID pinned before implementation)
- `embedding_version TEXT NOT NULL`
- `embedding VECTOR(768) NOT NULL` *(dimension illustrative; finalized once exact Gemini embedding model output dimension is locked — see Unresolved Questions)*
- `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- Unique constraint: `UNIQUE (chunk_id, embedding_model, embedding_version)`.

> **Re-indexing strategy:** Keeping `embedding_model` and `embedding_version` on each row allows zero-downtime migration to a newer embedding model by generating new vectors alongside existing ones, switching queries atomically, and pruning old rows.

### 4.7 `scholarship_service_audit_logs`
Records anonymized service metrics and curation changes (`id`, `event_type`, `request_id`, `scheme_code`, `outcome`, `latency_ms`, `metadata_redacted`, `created_at`). MUST NOT store student names, emails, session IDs, or caller LLM keys.

---

## 5. Indexing Strategy

### `civicbridge_portal_db`
- `student_profiles(user_id)` — unique B-tree (1:1 lookup).
- `saved_scholarships(user_id, saved_at DESC)` — dashboard list.
- `saved_scholarship_checklist_items(saved_scholarship_id)` — checklist fetch.
- `consent_records(session_hash, created_at DESC)` and `(user_id, created_at DESC)` — audit & session lookup.
- `audit_logs(created_at DESC)` and `(request_id)` — incident tracing.

### `civicbridge_scholarships_db`
- `scholarship_schemes(verification_status, coverage, deadline_status)` — active catalogue filtering.
- `scholarship_schemes` GIN indexes on `categories` and `education_levels` — fast array containment (`@>`) filtering.
- `eligibility_rules(scheme_id, is_active)` — deterministic rule loading.
- `scholarship_documents(scheme_id)` — checklist retrieval.
- `scholarship_chunks` **GIN index** on `search_vector` — fast lexical retrieval.
- `scholarship_chunks(scheme_id, language)` — provenance and language filtering.
- `scholarship_embeddings` **HNSW index** (`USING hnsw (embedding vector_cosine_ops)`) — low-latency approximate nearest-neighbor cosine search; exact recall tuned for small-to-medium curated MVP catalogue (hundreds to low thousands of chunks).

---

## 6. Provenance, Freshness & Retention Policy

1. **No orphan claims:** `primary_source_id` on `scholarship_schemes` and `source_id` on `eligibility_rules`, `scholarship_documents`, and `scholarship_chunks` are `NOT NULL`.
2. **Explicit unknown deadlines:** Never back-fill `application_deadline` from a prior cycle; keep `NULL` with `deadline_status = 'not_published'` or `'needs_reverification'`.
3. **Verification cadence:** Records whose `last_verified_at` exceeds the team's freshness threshold (proposed target: 90 days during active academic cycle) are flagged `stale` / `needs_reverification`.
4. **Student data deletion:** Deleting a row in `users` cascades to `student_profiles`, `saved_scholarships`, and `saved_scholarship_checklist_items`. `consent_records` and `audit_logs` set `user_id = NULL` to preserve non-personal audit integrity while removing personal identity linkage.
5. **Retention targets (proposed, pending legal/policy review):** Guest consent logs pruned after 90 days; inactive audit logs rotated/archived after 180–365 days.

---

## Related Documents

- [High-Level Design (HLD)](HLD.md)
- [Low-Level Design (LLD)](LLD.md)
- [API Design](../api/api-design.md)
- [Security Architecture](security-architecture.md)
