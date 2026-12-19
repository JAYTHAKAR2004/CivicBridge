# CivicBridge — Functional Requirements

> **Status:** Approved MVP specification baseline (documentation phase — no application code implemented)  
> **Target audience:** Undergraduate (UG) and Postgraduate (PG) students studying in Gujarat, India  
> **Coverage:** Gujarat state government scholarships and selected central government scholarships accessible to eligible students in Gujarat (merit-based, means-based, category-specific, and special schemes including disability-related and gender-specific schemes).

---

## 1. Product Scope

### In Scope (MVP)
- Progressive student profile collection (guest-first + optional account sync).
- Natural-language and profile-assisted scholarship discovery.
- Deterministic eligibility assessment with transparent rule-level explanations.
- Scheme-specific document checklists and official application portal guidance.
- English (`en`), Gujarati (`gu`), and Hindi (`hi`) interface and explanation support.
- AI chat interface (browser-executed agent network) and student dashboard.
- Saved scholarships and personal document checklist tracking.
- Two independently deployable Open Agentic Web websites with consent-controlled cross-network discovery and invocation.

### Out of Scope (MVP)
- Automatic scholarship application submission.
- Uploading documents to government portals.
- Payment processing.
- Guaranteed eligibility or official scholarship approval claims.
- Nationwide coverage of every Indian state scheme.
- Live government application status tracking.
- Unattended background execution after the browser tab closes.

---

## 2. Actors & Use Cases

| Actor | Description | Primary Use Cases |
|---|---|---|
| **Guest Student** | Visitor using the Citizen Portal without creating an account | Explore AI chat, build session-scoped profile, grant consent, discover schemes, check eligibility, view document checklists |
| **Registered Student** | Authenticated student with an optional Citizen Portal account | All guest capabilities + persist profile, save scholarships, track document checklists across sessions/devices |
| **Scholarship Data Curator** | Authorized administrator maintaining the Scholarship Services catalogue | Register official sources, create/verify schemes, author deterministic rules, manage document checklists, flag stale records |
| **External Agent Caller** | Another conforming Open Agentic Web website or conformance checker | Discover Network A or Network B via `agent-manifest.json`, fetch `.network.json`, invoke published agents with visitor consent |

---

## 3. Detailed Functional Requirements (`FR-01` – `FR-18`)

*(Requirement IDs `FR-01`–`FR-12` preserve exact numbering from the root [README.md](../../README.md).)*

### FR-01: Progressive Student Profile
- **Priority:** Must | **Component:** Citizen Portal UI, Backend (`profile_service`), `student_profiles`
- **Preconditions:** Student opens profile page or begins scholarship chat.
- **Main workflow:** Student enters basic attributes first (study state, education level `ug`/`pg`, course). Additional attributes (institution type, percentage, annual income/band, category, gender, disability status) are requested **only when a candidate scheme requires them**, accompanied by an explanation of *why* the field is needed.
- **Alternate workflow:** Student skips optional/sensitive fields → eligibility assessment returns `insufficient_information` for rules needing those fields.
- **Error scenarios:** Out-of-range values (e.g., percentage > 100, negative income) return inline validation errors (`422`); unauthorized updates rejected (`401`/`403`).
- **Acceptance criteria:** Students can create, update, skip optional fields, and clear their profile; system never requests Aadhaar, PAN, bank numbers, or ID scans.

### FR-02: Scholarship Discovery
- **Priority:** Must | **Component:** Network A → Network B (`scholarship_discovery_agent`), `retrieval_service`
- **Preconditions:** Student submits a natural-language query or triggers search from dashboard.
- **Main workflow:** System executes hybrid retrieval (BM25-style lexical + pgvector semantic + RRF) across active, verified schemes using query text and optional facet filters (`coverage`, `education_levels`, `categories`).
- **Alternate workflow:** Zero exact matches → system suggests relaxing filters or broadening keywords without fabricating schemes.
- **Error scenarios:** Retrieval service error returns a structured recoverable error message (never guessed schemes).
- **Acceptance criteria:** Returns ranked verified schemes relevant to UG/PG students in Gujarat across merit, means, category-specific, and special schemes.

### FR-03: Grounded Scholarship Details & Source Provenance
- **Priority:** Must | **Component:** `scholarship_schemes`, `scholarship_sources`, UI `SchemeCard`
- **Preconditions:** One or more schemes returned from discovery or direct lookup.
- **Main workflow:** Every displayed scholarship result includes all required fields when known: **scheme name**, **provider**, **financial benefits**, **eligibility status**, **eligibility explanation**, **required documents**, **application deadline** (if officially published), **official application URL**, **source reference**, and **last verification date**.
- **Alternate workflow:** Unpublished deadline → explicitly labelled `"Not officially published"` (`deadline_status: "not_published"`); stale record → displays staleness warning badge.
- **Error scenarios:** Missing/unknown `scheme_code` returns `404`.
- **Acceptance criteria:** Zero fabricated deadlines, benefits, or URLs; every factual claim traces to an `https://` official source and `last_verified_at`.

### FR-04: Deterministic Eligibility Assessment
- **Priority:** Must | **Component:** `eligibility_assessment_agent`, `eligibility_engine`, `eligibility_rules`
- **Preconditions:** Valid candidate `scheme_code` and optional minimized student attributes.
- **Main workflow:** Pure Python rule engine evaluates active structured rules and assigns strictly one status:
  - `potentially_eligible` — **Potentially eligible**
  - `not_eligible` — **Not eligible based on known criteria**
  - `insufficient_information` — **Insufficient information**
- **Alternate workflow:** Scheme has zero active mandatory rules → returns `insufficient_information` with notice.
- **Error scenarios:** Invalid attribute type returns `422` validation error.
- **Acceptance criteria:** Identical inputs always yield identical statuses; LLM cannot alter or override rule-engine statuses; UI never claims official approval.

### FR-05: Eligibility Explanation
- **Priority:** Must | **Component:** `eligibility_engine`, `eligibility_assessment_agent`, `citizen_assistant`, `ConditionBreakdown`
- **Preconditions:** Completed deterministic evaluation (`FR-04`).
- **Main workflow:** System lists every evaluated condition grouped by outcome (`satisfied`, `unmet`, `missing_data`), explains the rule requirement in plain language, and attaches rule-level official source links and exception notes.
- **Alternate workflow:** Student clicks prompt to supply a missing attribute → profile updates (with consent) and re-evaluates deterministically.
- **Error scenarios:** Unavailable translation falls back to verified source wording with notice.
- **Acceptance criteria:** Student can see exact satisfied, failed, and missing criteria for every assessed scheme alongside a non-approval disclaimer.

### FR-06: Scheme-Specific Document Guidance
- **Priority:** Must | **Component:** `document_guidance_agent`, `document_service`, `scholarship_documents`
- **Preconditions:** Valid `scheme_code`.
- **Main workflow:** Returns scheme-specific list of mandatory and conditional documents, including each document's name, purpose (when verified), conditional applicability note, official instruction reference, and `last_verified_at`.
- **Alternate workflow:** If student profile indicates a conditional status (e.g., disability), relevant conditional documents are highlighted.
- **Error scenarios:** No verified documents recorded → explicit message advising student to check the official scheme guideline URL.
- **Acceptance criteria:** Document checklists differ accurately by scheme and reference official sources.

### FR-07: Official Application Portal Guidance
- **Priority:** Must | **Component:** `document_guidance_agent`, `SchemeCard`, `DisclaimerBanner`
- **Preconditions:** Scheme record contains verified `official_scheme_url` and/or `official_application_url`.
- **Main workflow:** Presents direct `https://` link to official application portal (e.g., Digital Gujarat, NSP, ministry page) with high-level verified application steps and explicit notice that the student submits directly on the government portal.
- **Alternate workflow:** Missing application URL → links to `official_scheme_url` and states application link is not yet published.
- **Error scenarios:** Non-HTTPS external URLs are rejected by validation and never rendered.
- **Acceptance criteria:** MVP contains zero auto-submission, upload, or payment actions.

### FR-08: Multilingual Support (English, Gujarati, Hindi)
- **Priority:** Must | **Component:** Frontend i18n, `localized_names` / `localized_summaries`, LLM explanation prompt
- **Preconditions:** Student selects `en`, `gu`, or `hi` via `LanguageSwitcher` or writes a query in any of the three languages.
- **Main workflow:** UI labels, chat responses, and explanations render in the chosen language while preserving exact official scheme meanings and statuses.
- **Alternate workflow:** Verified translation unavailable for a scheme field/criterion → displays original official wording alongside a clear fallback notice.
- **Error scenarios:** Unsupported locale code defaults safely to `en`.
- **Acceptance criteria:** Full core UI navigation and scholarship discovery work in English, Gujarati, and Hindi.

### FR-09: Cross-Network Discovery
- **Priority:** Must | **Component:** `service_discovery_agent`, `links.json`, browser runtime
- **Preconditions:** Citizen Portal configured with Scholarship Services' peer URL and origin in `allowed_peers`.
- **Main workflow:** `service_discovery_agent` resolves the published network reference (`https://<origin-b>/civicbridge_scholarship_services`), fetches `agent-manifest.json` after consent, matches the exact network name, and fetches the resolved `.network.json`.
- **Alternate workflow:** Network name missing from manifest → fail closed (never substitute another network).
- **Error scenarios:** DNS/CORS/TLS/timeout error surfaces recoverable failure message.
- **Acceptance criteria:** Discovery executes from browser against an independently deployed origin without backend-to-backend coupling.

### FR-10: Explicit Informed Consent Before External Sharing
- **Priority:** Must | **Component:** Consent Gate UI, `request_coordinator`, `consent_records`
- **Preconditions:** Network A prepares to contact Origin B (or any third-party MCP/peer origin).
- **Main workflow:** Before any bytes are sent to Origin B, student sees a consent card showing partner label, exact origin host, purpose, exact minimized fields to share, request preview, and key-isolation notice. Only after approval does the browser runtime fetch/invoke Origin B. Decision metadata is logged in `consent_records`.
- **Alternate workflow:** Student clicks **Decline** → zero network requests sent to Origin B; portal offers local/saved features.
- **Error scenarios:** Redirect to an unapproved different origin halts and requires new policy/consent check.
- **Acceptance criteria:** Network inspector confirms zero outbound traffic to Origin B before user approval or after user decline.

### FR-11: External Response Validation & Failure Handling
- **Priority:** Must | **Component:** Browser runtime, `request_coordinator`, UI renderers
- **Preconditions:** Response or error received from peer network or MCP tool.
- **Main workflow:** Validate JSON structure, eligibility status enum values, and `https://` URL formats. Escape text; strip executable HTML and untrusted partner-injected input forms.
- **Alternate workflow:** Partial results returned (e.g., discovery succeeded, document checklist timed out) → render valid portion with explicit warning on missing portion.
- **Error scenarios:** Malformed manifest/network, execution budget exceeded, or unreachable host → fail closed with clear user-facing error and retry option.
- **Acceptance criteria:** Invalid or unreachable Origin B never crashes the Citizen Portal UI.

### FR-12: Open Agentic Web Artefact Publication
- **Priority:** Must | **Component:** `apps/citizen-portal/agent-network/`, `apps/scholarship-services/agent-network/`
- **Preconditions:** Network authoring complete (implementation phase).
- **Main workflow:** Each website independently serves `agent-manifest.json`, `<network>.network.json`, `links.json` (where applicable), and `bridge/` artefacts over HTTPS with `Access-Control-Allow-Origin: *`.
- **Alternate workflow:** Optional `.well-known/nsdeploy*.json` discovery metadata may be published.
- **Error scenarios:** Missing CORS header, unresolved `${...}` substitution, wildcard `sly_data`, or embedded secret fails CI/conformance checks.
- **Acceptance criteria:** Both websites independently pass `conformance/check_site.mjs` (`Result: PASS`).

### FR-13: AI Chat Interface (Browser-Executed Network)
- **Priority:** Must | **Component:** Portal & Services Next.js Chat UI, Browser Runtime
- **Preconditions:** User visits `/` or `/chat` (guest or authenticated) with valid default router or BYOK key.
- **Main workflow:** Student sends natural-language scholarship questions; browser runtime executes agent graph directly and displays structured cards, agent step trace summary, citations, and follow-up suggestions.
- **Alternate workflow:** Missing BYOK key (when no publisher-funded default router exists) → clear prompt opening `AI model settings`.
- **Error scenarios:** Provider `401`/`429`/timeout surfaces actionable error without losing chat text.
- **Acceptance criteria:** Model requests carrying published agent instructions originate from the browser (satisfies `P1 page.runs`).

### FR-14: Student Dashboard
- **Priority:** Should | **Component:** Citizen Portal `/dashboard`
- **Preconditions:** Student opens dashboard (guest sees session view; signed-in user sees persisted view).
- **Main workflow:** Displays profile completeness summary (without coercing sensitive fields), quick scholarship search entry, saved scholarship count, upcoming *verified* deadlines (omitting unknown deadlines), and checklist completion progress.
- **Alternate workflow:** Empty state guides student to start chat or fill minimal profile.
- **Error scenarios:** API failure shows retryable banner while preserving navigation.
- **Acceptance criteria:** Dashboard never fabricates deadline countdowns for `not_published` schemes.

### FR-15: Saved Scholarships & Document Checklist Tracking
- **Priority:** Must | **Component:** Citizen Portal `/saved`, `saved_service`, `saved_scholarships`, `saved_scholarship_checklist_items`
- **Preconditions:** Student views a scholarship result.
- **Main workflow:** Student saves/unsaves a scholarship snapshot (with confirmation action if triggered from chat), adds optional personal notes, and checks/unchecks scheme-specific document items.
- **Alternate workflow:** Guest user saves temporarily in browser storage with option to sign in to sync permanently.
- **Error scenarios:** Duplicate save is idempotent (`409` handled gracefully or upsert); cross-user access rejected (`403`/`404`).
- **Acceptance criteria:** Persisted checklist state survives reload for signed-in users and retains `source_verified_at`.

### FR-16: Guest-First Access & Optional Authentication
- **Priority:** Must | **Component:** `auth_service`, `users`
- **Preconditions:** None (public website).
- **Main workflow:** Core discovery, chat, eligibility, and document guidance require **no account login**. Students may optionally register, sign in, sign out, and delete their account to manage synced profile/saved data.
- **Alternate workflow:** Guest signs up and optionally migrates session-local profile/saved items with confirmation.
- **Error scenarios:** Invalid credentials return generic `401` (no user enumeration); repeated failures rate-limited (`429`).
- **Acceptance criteria:** Automated conformance checker can interact with chat without hitting a login wall (`P1`).

### FR-17: Browser LLM Provider & BYOK Configuration
- **Priority:** Must | **Component:** `ModelSettingsPanel`, Browser Runtime
- **Preconditions:** Student opens `AI model settings`.
- **Main workflow:** User selects default router (if offered) or enters/connects their own OpenAI-compatible router URL, model ID, and API key stored strictly in browser storage, with an option to delete stored keys.
- **Alternate workflow:** User switches providers without modifying published agent definitions.
- **Error scenarios:** Invalid model name or CORS-blocked provider displays clear diagnostic message.
- **Acceptance criteria:** Active BYOK key is never transmitted to Origin B, Origin A DB, URLs, prompts, or traces (`P6 page.key`).

### FR-18: Scholarship Catalogue Curation & Verification Lifecycle
- **Priority:** Must (Internal Admin) | **Component:** Origin B `/api/v1/admin/*`, `curation_service`
- **Preconditions:** Authenticated scholarship data curator.
- **Main workflow:** Curator registers `scholarship_sources`, creates/updates schemes, structured `eligibility_rules`, `scholarship_documents`, marks `verification_status = 'verified'`, and triggers chunking + embedding refresh.
- **Alternate workflow:** Outdated scheme marked `stale` or `archived` so discovery stops presenting it as current verified data.
- **Error scenarios:** Reject scheme missing `primary_source_id`, non-HTTPS URL, or invalid rule operator (`422`); unauthenticated access rejected (`401`/`403`).
- **Acceptance criteria:** Only `verified` schemes appear in active student eligibility assessments with valid provenance.

---

## 4. Requirement Traceability Matrix

| FR ID | HLD Component | Agent / Service | Primary DB Table(s) | API / Protocol Interface |
|---|---|---|---|---|
| `FR-01` | Citizen Portal | `profile_service`, `citizen_assistant` | `student_profiles` | Portal `/api/v1/profile` + `website_*` |
| `FR-02` | Scholarship Services | `scholarship_discovery_agent`, `retrieval_service` | `scholarship_schemes`, `scholarship_chunks`, `scholarship_embeddings` | Services `/api/v1/scholarships/search`, MCP `search_scholarships` |
| `FR-03` | Scholarship Services | `scheme_service`, `SchemeCard` | `scholarship_schemes`, `scholarship_sources` | Services `/api/v1/scholarships/{code}`, MCP `get_scheme_details` |
| `FR-04`, `FR-05` | Scholarship Services | `eligibility_assessment_agent`, `eligibility_engine` | `eligibility_rules`, `scholarship_sources` | Services `/api/v1/eligibility/evaluate`, MCP `evaluate_eligibility` |
| `FR-06`, `FR-07` | Scholarship Services | `document_guidance_agent`, `document_service` | `scholarship_documents`, `scholarship_sources` | Services `/api/v1/scholarships/{code}/documents`, MCP `get_document_checklist` |
| `FR-08` | Both Frontends & DB | i18n + `localized_*` fields | `users`, `scholarship_schemes`, `scholarship_documents` | `lang` query param / `Accept-Language` |
| `FR-09`, `FR-10`, `FR-11`, `FR-12` | Browser Runtime & Static Hosts | `service_discovery_agent`, `request_coordinator`, Consent Gate | `consent_records` | MVP Profile 0.3 artefacts + Portal `/api/v1/consent` |
| `FR-13`, `FR-17` | Both Frontends | Browser Runtime + `ModelSettingsPanel` | Browser storage (BYOK) | Direct browser → LLM router |
| `FR-14`, `FR-15` | Citizen Portal | `saved_service` | `saved_scholarships`, `saved_scholarship_checklist_items` | Portal `/api/v1/saved/*` |
| `FR-16` | Citizen Portal | `auth_service` | `users` | Portal `/api/v1/auth/*` |
| `FR-18` | Scholarship Services | `curation_service` | All Scholarships DB tables | Services `/api/v1/admin/*` |

---

## Related Documents

- [Non-Functional Requirements](non-functional-requirements.md)
- [High-Level Design (HLD)](../architecture/HLD.md)
- [API Design](../api/api-design.md)
- [Database Design](../architecture/database-design.md)
