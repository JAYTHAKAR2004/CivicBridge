# CivicBridge Phase C2 — Source-to-Field Verification Report

**Verification Date:** `2026-12-23` (UTC)
**Scope:** Initial 6-scheme candidate inventory for Gujarat undergraduate and postgraduate students.
**Deferred:** `GJ-PMS-SEBC` (Post-Matric Scholarship for SEBC Gujarat) — deferred until official Gujarat GR PDF confirming exact sub-scheme income ceiling splits (₹1.5L vs ₹2.5L) is directly archived.
**Rule:** Only fields corroborated by official government portals/guidelines (`.gov.in` / `.nic.in`) are activated. Unverified fields remain `unknown` / `NULL` / `is_active = false`.

---

## 1. Official Source Registry

| Source Key | Portal Name | Authority | Official URL | `source_type` | `last_verified_at` |
|---|---|---|---|---|---|
| `mysy_portal` | MYSY Portal | Government of Gujarat (Higher & Technical Education) | `https://mysy.guj.nic.in` | `portal_page` | `2026-12-23T00:00:00Z` |
| `digital_gujarat` | Digital Gujarat Portal | Government of Gujarat | `https://www.digitalgujarat.gov.in` | `portal_page` | `2026-12-23T00:00:00Z` |
| `nsp_portal` | National Scholarship Portal (NSP) | Government of India | `https://scholarships.gov.in` | `portal_page` | `2026-12-23T00:00:00Z` |
| `aicte_portal` | All India Council for Technical Education (AICTE) | Ministry of Education, Government of India | `https://www.aicte.gov.in` | `portal_page` | `2026-12-23T00:00:00Z` |
| `myscheme_portal` | myScheme National Platform | Digital India Corporation / Government of India | `https://www.myscheme.gov.in` | `portal_page` | `2026-12-23T00:00:00Z` |
| `dosje_portal` | Department of Social Justice & Empowerment | Ministry of Social Justice & Empowerment, Government of India | `https://dosje.gov.in` | `portal_page` | `2026-12-23T00:00:00Z` |
| `tribal_ministry` | Ministry of Tribal Affairs | Government of India | `https://tribal.nic.in` | `portal_page` | `2026-12-23T00:00:00Z` |

*(Note: Deep PDF URLs returned only via search redirectors are intentionally not recorded as static URLs to avoid broken or fabricated links.)*

---

## 2. Field-by-Field Verification Matrix

### 2.1 `GJ-MYSY-UG` — Mukhyamantri Yuva Swavalamban Yojana (MYSY)
- **Status:** `verified` (core criteria) | **Deadline:** `NULL` (`needs_reverification` — Oct 30, 2026 appeared only in secondary sites, not confirmed directly from live portal notice).
- **Verified Fields:**
  - `coverage`: `gujarat_state` (`mysy.guj.nic.in`)
  - `categories`: `["merit", "means"]`
  - `education_levels`: `["ug"]` (diploma also covered externally; UG targeted by CivicBridge MVP)
  - `annual_family_income <= 600000`: Verified (`myscheme.gov.in` / MYSY portal summary)
  - `extra_scheme_attributes.class12_percentile >= 80`: Verified — **percentile, NOT percentage** (`mysy.guj.nic.in` / Surat Municipal / portal summaries)
  - `benefits`: Tuition support up to ₹2,00,000/yr (Medical/Dental), ₹50,000/yr or 50% (Engg/Tech/Pharm/Nursing/etc.), ₹10,000/yr (B.Sc/B.Com/B.A/BCA/BBA); hostel ₹12,000/yr; 1st-year books grant (`mysy.guj.nic.in` / `myscheme.gov.in`).
  - **Exceptions recorded in `exception_notes`:** Medical/Dental uses NEET merit; D2D uses 65% diploma marks; renewal requires 50% marks and 75% attendance.
- **Unverified / Unknown Fields:** Exact 2026–27 deadline; exact updated GR circular PDF URL.

### 2.2 `GJ-PMS-SC` — Post-Matric Scholarship for SC Students (Gujarat)
- **Status:** `verified` (core criteria) | **Deadline:** `NULL` (`needs_reverification`).
- **Verified Fields:**
  - `coverage`: `gujarat_state` (centrally sponsored scheme implemented by Director, Scheduled Caste Welfare, Social Justice & Empowerment Dept., Gujarat)
  - `categories`: `["category_specific", "means"]`
  - `education_levels`: `["ug", "pg"]`
  - `domicile_state == "Gujarat"`: Verified (`myscheme.gov.in`, `scholarships.gov.in`)
  - `reservation_category == "sc"`: Verified (`myscheme.gov.in`, `scholarships.gov.in`)
  - `annual_family_income <= 250000`: **Verified** against official Ministry of Social Justice & Empowerment guidelines on `scholarships.gov.in` / `dosje.gov.in` / `myscheme.gov.in`.
  - `benefits`: Compulsory non-refundable fee reimbursement + academic/maintenance allowance (₹2,500–₹13,500/yr summary per `myscheme.gov.in`).
- **Unverified / Unknown Fields:** Exact 2026–27 Digital Gujarat application deadline; state-specific higher-ceiling top-up sub-scheme rules (noted as exception, not encoded as active threshold).

### 2.3 `GJ-PMS-ST` — Post-Matric Scholarship for ST Students (Gujarat)
- **Status:** `verified` (core criteria) | **Deadline:** `NULL` (`needs_reverification`).
- **Verified Fields:**
  - `coverage`: `gujarat_state` (centrally sponsored scheme implemented by Tribal Development Dept., Gujarat)
  - `categories`: `["category_specific", "means"]`
  - `education_levels`: `["ug", "pg"]`
  - `domicile_state == "Gujarat"`: Verified (`myscheme.gov.in`, `digitalgujarat.gov.in`)
  - `reservation_category == "st"`: Verified (`myscheme.gov.in`, `tribal.nic.in`)
  - `annual_family_income <= 250000`: **Verified** against official Ministry of Tribal Affairs guidelines (`tribal.nic.in`, `scholarships.gov.in`).
  - `benefits`: Compulsory tuition/non-refundable fee coverage + maintenance allowance (per-group rupee stipend breakdown marked `unknown` pending official Gujarat GR PDF).
- **Unverified / Unknown Fields:** Exact per-group stipend rates; exact 2026–27 Digital Gujarat application deadline.

### 2.4 `IN-PM-USP-CSSS` — PM-USP Central Sector Scheme of Scholarship for College & University Students
- **Status:** `verified` | **Deadline:** **`2026-12-31`** (`published` — supported by official NSP 2026–27 announcement on `scholarships.gov.in`).
- **Verified Fields:**
  - `coverage`: `central`
  - `categories`: `["merit", "means"]`
  - `education_levels`: `["ug", "pg"]`
  - `annual_family_income <= 450000`: Verified (`scholarships.gov.in`)
  - `extra_scheme_attributes.class12_percentile >= 80`: Verified — **above 80th percentile in Class 12 board stream, NOT percentage** (`scholarships.gov.in`)
  - `extra_scheme_attributes.study_mode == "regular"`: Verified (distance/correspondence excluded)
  - `extra_scheme_attributes.is_receiving_other_scholarship == false`: Verified
  - `extra_scheme_attributes.gap_year_after_class12 == false`: Verified (fresh applicants with drop/gap year excluded)
  - `benefits`: ₹12,000/yr (UG first 3 yrs); ₹20,000/yr (4th–5th yr professional/integrated & PG) (`scholarships.gov.in`).
- **Unverified / Unknown Fields:** None for core fresh UG criteria; renewal criteria (50% marks, 75% attendance) recorded in notes.

### 2.5 `IN-AICTE-PRAGATI-DEG` — AICTE Pragati Scholarship Scheme for Girl Students (Degree)
- **Status:** `verified` (core criteria) | **Deadline:** `NULL` (`needs_reverification`).
- **Verified Fields:**
  - `coverage`: `central`
  - `categories`: `["gender_specific", "special", "means"]`
  - `education_levels`: `["ug"]`
  - `gender == "female"`: Verified (`aicte.gov.in`, `scholarships.gov.in`)
  - `annual_family_income <= 800000`: Verified (`aicte.gov.in`, `scholarships.gov.in`)
  - `extra_scheme_attributes.institution_aicte_approved == true`: Verified (`aicte.gov.in`)
  - `extra_scheme_attributes.course_is_technical_degree == true`: Verified (`aicte.gov.in`)
  - `extra_scheme_attributes.is_receiving_other_scholarship == false`: Verified (`aicte.gov.in`)
  - Entry group (`any_of`): `current_year_of_study == 1` OR `extra_scheme_attributes.admission_type == "lateral_entry"` (lateral entry applies to 2nd year; noted in rule description & `exception_notes`).
  - `benefits`: ₹50,000/yr lump sum (up to 4 yrs regular / 3 yrs lateral entry) (`aicte.gov.in`, `scholarships.gov.in`).
  - **Exceptions recorded in `exception_notes`:** Maximum two girl children per family (not auto-evaluated without family-size profile field).
- **Unverified / Unknown Fields:** Exact 2026–27 NSP deadline.

### 2.6 `IN-AICTE-SAKSHAM-DEG` — AICTE Saksham Scholarship Scheme for Specially-Abled Students (Degree)
- **Status:** **`draft`** (CANDIDATE RECORD — **NOT activated** per Phase C2 approval condition #6).
- **Reason:** Applicable official guidelines PDF has not yet been directly archived and audited line-by-line.
- **Activated Eligibility Rules:** **None (`0` active rules).** Candidate rule definitions are persisted with `is_active = false` so Phase C1 fails closed to `insufficient_information`.
- **Activated Benefits / Documents:** Marked `status: "unknown_pending_verification"` in `financial_benefits`; `0` `scholarship_documents` rows activated until official guidelines PDF verification.
- **Deadline:** `NULL` (`needs_reverification`).

---

## 3. Verification Summary

| Scheme | Verification Status | Active Rules | Inactive Candidate Rules | Published Deadline | Documents Seeded |
|---|---|---:|---:|---|---:|
| `GJ-MYSY-UG` | `verified` | 4 | 0 | `NULL` (`needs_reverification`) | 7 |
| `GJ-PMS-SC` | `verified` | 4 | 0 | `NULL` (`needs_reverification`) | 7 |
| `GJ-PMS-ST` | `verified` | 4 | 0 | `NULL` (`needs_reverification`) | 7 |
| `IN-PM-USP-CSSS` | `verified` | 6 | 0 | `2026-12-31` (`published`) | 5 |
| `IN-AICTE-PRAGATI-DEG` | `verified` | 8 | 0 | `NULL` (`needs_reverification`) | 6 |
| `IN-AICTE-SAKSHAM-DEG` | `draft` (candidate) | 0 | 8 | `NULL` (`needs_reverification`) | 0 |
| **Total** | **5 verified, 1 draft** | **26** | **8** | **1 published, 5 NULL** | **32** |
