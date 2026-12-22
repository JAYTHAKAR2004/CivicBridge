# CivicBridge — Non-Functional Requirements

> **Status:** Target quality baseline synchronized with ACP v1.0 (documentation phase — live verification NOT TESTED)
>
> **Note on metrics:** Targets marked **[Proposed target — requires validation]** are initial engineering benchmarks to confirm via load testing and staging benchmarks during implementation, not guaranteed SLAs.
>
> **Authoritative sources:** [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md), [agentic-web-conformance.md](../architecture/agentic-web-conformance.md), [database-design.md](../architecture/database-design.md)

---

## 1. Quality Attribute Summary

| ID | Category | Requirement | Target / Measurement | Basis |
|---|---|---|---|---|
| **NFR-01** | **Performance** | Responsive internal APIs & hybrid retrieval under normal MVP load | Portal CRUD APIs p95 ≤ 300 ms; Scholarship hybrid search + deterministic rule evaluation p95 ≤ 1.5 s (excluding external LLM inference). Baseline assumption to validate: curated MVP catalogue (tens to low hundreds of schemes / ~1k–5k chunks) at modest concurrent demo load (e.g., 10–25 concurrent users). | Proposed target — requires validation |
| **NFR-02** | **Performance** | Bounded multi-agent chat turn | Browser runtime turn completes within ≤ 90 s start budget (4 partner calls max, 24 agent calls max, depth ≤ 5); `requestText` ≤ 140 chars; UI shows streaming/progress status | Aligned with reference runtime (`linking.md`) |
| **NFR-03** | **Availability** | Independent reliable public availability for live demo & judging | Target ≥ 99% uptime for both HTTPS origins during demo/judging period; no cold-sleep timeouts > 20 s (`check_site.mjs` default timeout is 20 s); no bot-challenge interstitials on public artefacts or `/mcp` | Conformance timeout grounded; uptime is proposed target |
| **NFR-04** | **Reliability & Resilience** | Graceful degradation on peer/provider failure | Unreachable/invalid Origin B, `/mcp` redirect error, or LLM error produces recoverable error in UI without crashing Portal or losing local profile/`saved_scholarships` snapshots; unknown writes never auto-retried | MVP Profile 0.3 §3.1, §5 |
| **NFR-05** | **Security** | Defense-in-depth auth, CSRF, session, CSP, worker isolation, CORS & secrets | 0 API keys in manifests/scripts/logs (`F1`, `P6` target — `NOT TESTED`); HTTPS in prod (`S2`); Argon2id passwords; **DB-backed opaque `user_sessions`** (SHA-256 `token_hash` & `csrf_token_hash` only, rotation on login, instant logout revocation); **CSRF synchronizer token (`X-CSRF-Token`) + `Origin`/`Sec-Fetch-Site`**; **Option A strict `connect-src` allowlist**; **Trusted Types `agentify-website`**; **`runtime/sandbox-worker.js` exact CSP**; **all local Docker ports bound to `127.0.0.1:`**; per-endpoint **rate limiting** (incl. `/consent`, `/admin/*`, optional Mode B proxy); Pydantic `extra="forbid"`; parameterized SQL | Official spec + ACP v1.0 |
| **NFR-06** | **Privacy** | Privacy by design, consent & data minimisation | 0 bytes sent to Origin B prior to explicit consent (`engine.onConsent` + pre-delegation review); `sly_data` export = `false`; server-issued `session_hash`; append-only `consent_records` (`ON DELETE RESTRICT` + partial unique index); 0 Aadhaar/PAN/bank/ID scan fields stored; 180-day loopback cookie warning in dev docs | MVP Profile 0.3 §5 + ACP v1.0 |
| **NFR-07** | **Scalability** | Stateless backends & independent horizontal scaling | Zero in-memory session lock-in on FastAPI containers (`user_sessions` in PostgreSQL); HNSW `pgvector` index supports growth (respecting 2,000-dim `vector` / 4,000-dim `halfvec` caps) | Proposed architecture target |
| **NFR-08** | **Maintainability** | Clean separation, modular services & automated CI gates | Clear `api/`→`services/`→`models/`→`db/` layering; unit tests for `eligibility_engine` (incl. `income_band` `[L, U)` overlap & `all_of`/`any_of` groups) & `rrf_fusion` (target ≥ 85% coverage on rule engine — proposed); docs UTF-8/no-BOM, link, and `git diff --check` CI checks; Alembic migration rollback checks | Proposed target — requires validation |
| **NFR-09** | **Interoperability** | Strict Open Agentic Web MVP Profile 0.3 conformance | Both websites independently pass `conformance/check_site.mjs`, `check_partner.mjs`, and `build_network.mjs --check` (**currently `NOT TESTED`**); MCP `2025-06-18` CORS (`POST`/`OPTIONS`, `MCP-Protocol-Version`, `Mcp-Session-Id` allow/expose, omit `Access-Control-Allow-Credentials`, zero redirects, `X-Accel-Buffering: no`); `Mcp-Session-Id` kept distinct from user auth credentials; unmodified `runtime/`; Gemini browser execution stays `UNVERIFIED` until tested | Verified official spec + ACP v1.0 |
| **NFR-10** | **Accessibility** | Usable by students of diverse abilities and devices | Target WCAG 2.1 Level AA baseline: full keyboard navigation, visible focus rings, screen-reader labels (including consent card focus management), ≥ 4.5:1 text contrast, responsive mobile-first layout (360 px – desktop) | Proposed standard target |
| **NFR-11** | **Internationalisation (i18n)** | Accurate English (`en`), Gujarati (`gu`), and Hindi (`hi`) support | UTF-8 end-to-end (DB, API, JSON, Gujarati & Devanagari fonts); **Unicode NFC normalization** at ingestion and query time; PostgreSQL `'english'` dict for `en` and `'simple'` dict (+ optional `pg_trgm`) for `gu`/`hi`; fallback to official source wording with notice when verified translation is missing | Product requirement + ACP v1.0 |
| **NFR-12** | **Explainability & Grounding** | Auditable, traceable scholarship guidance | 100% of returned schemes include official `source_reference`, `verification_status`, `is_stale`, and `last_verified_at`; 100% of eligibility statuses produced deterministically with rule-group breakdown; 0 claims of official approval | Core product invariant |
| **NFR-13** | **Observability** | Actionable redacted diagnostics across both stacks | Structured JSON logs with `X-Request-ID`, `/health/live` & `/health/ready` probes on both backends, **strict secret redaction** (strips `Authorization`, `Cookie`, `Set-Cookie`, `X-CSRF-Token`, session tokens, API keys, passwords), browser execution trace visible without keys | Engineering standard + ACP v1.0 |

---

## 2. Detailed Non-Functional Specifications

### 2.1 Performance & Resource Considerations
- **Frontend:** Target Core Web Vitals ("Good" range) for landing/dashboard pages; lazy-load secondary pages and Gujarati/Devanagari font subsets so initial page load stays lightweight on student mobile connections.
- **Database & Vector Search:** Use connection pooling (`SQLAlchemy` async pool), composite B-tree indexes, GIN full-text indexes (`'english'`/`'simple'`), optional `pg_trgm`, and `pgvector` HNSW indexes; enforce hard pagination (`page_size ≤ 50`) and search (`top_k` `1..20`, default `10`) caps.
- **Embedding Cost/Latency Control:** Compute scheme embeddings offline during curation/ingestion (never on every search). Cache query embeddings briefly for repeated popular queries if benchmarks show benefit.

### 2.2 Availability & Conformance Host Readiness
- `conformance/check_site.mjs` uses a **20-second default per-request timeout** and classifies hosts returning `402`/`408`/`429`/`5xx`, timeouts, or bot challenges as **DOWN**. Production hosts MUST stay awake (no sleeping free-tier spin-up exceeding 20 s) and MUST NOT place interactive bot-challenge interstitials in front of public agent artefacts or `/mcp`.

### 2.3 Privacy, Accuracy & Ethical AI Requirements
- **Bias & fairness transparency:** Eligibility evaluation reflects only published official government rules—never opaque ML scoring.
- **Explicit uncertainty:** Missing profile data, missing official rules, or overlapping provisional `income_band` intervals always yield `insufficient_information` rather than optimistic guesses.
- **Staleness visibility:** Proposed freshness SLA: verify active scholarship records every ≤ 90 days during admission/scholarship seasons; display `last_verified_at` and `is_stale` prominently and flag older records.
- **No dark patterns:** Consent cards must present **Allow** and **Decline** with equal visual clarity and focus safely on the dialog title (avoiding accidental `Enter`-key approval).

### 2.4 Maintainability & Testing Gates
Before promoting changes to `main` or production:
1. Unit tests for `eligibility_engine` covering `potentially_eligible`, `not_eligible`, `insufficient_information`, `all_of`/`any_of` rule groups, exact threshold boundaries (`gt`, `gte`, `lt`, `lte`, `between`), `income_band` overlap, exact precedence, contradictions, and zero-rule safeguards.
2. Unit tests for `rrf_fusion`, NFC normalization, and URL/payload sanitizers.
3. API contract & security tests (`401` revoked session, `403` CSRF/IDOR/RBAC, `422` disallowed PII & forged `session_hash`, `429` rate limits, `201`/`200` saved idempotency, append-only consent revocation).
4. MCP CORS header check (`POST`/`OPTIONS`, `MCP-Protocol-Version`, `Mcp-Session-Id` allow/expose, omitted `Access-Control-Allow-Credentials`, zero redirects, `X-Accel-Buffering: no`) and `sandbox-worker.js` CSP + Trusted Types verification.
5. `build_network.mjs --check`, `check_partner.mjs`, and `conformance/check_site.mjs` (both websites independently; Linux CI recommended since Windows is upstream-untested).
6. Documentation hygiene checks: clean UTF-8 (no BOM), `git diff --check`, relative link resolution, and cross-language visual check verifying Gujarati and Hindi glyphs (LTR).

### 2.5 Operational Observability
- Track without collecting personal student PII or secrets:
  - Search latency breakdown (lexical `ts_rank_cd`, vector, RRF).
  - Rule engine evaluations count per status (`potentially_eligible` / `not_eligible` / `insufficient_information`).
  - Zero-result query rate (helps curators spot missing Gujarat schemes).
  - Partner discovery error rate & consent decline/revocation rate (aggregated anonymously).

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [Functional Requirements](functional-requirements.md)
- [High-Level Design (HLD)](../architecture/HLD.md)
- [Security Architecture](../architecture/security-architecture.md)
- [Deployment Architecture](../architecture/deployment-architecture.md)
- [Open Agentic Web Conformance](../architecture/agentic-web-conformance.md)
