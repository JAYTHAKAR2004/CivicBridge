# CivicBridge — Non-Functional Requirements

> **Status:** Target quality baseline (documentation phase)  
> **Note on metrics:** Targets marked **[Proposed target — requires validation]** are initial engineering benchmarks to confirm via load testing and staging benchmarks during implementation, not guaranteed SLAs.

---

## 1. Quality Attribute Summary

| ID | Category | Requirement | Target / Measurement | Basis |
|---|---|---|---|---|
| **NFR-01** | **Performance** | Responsive internal APIs & hybrid retrieval under normal MVP load | Portal CRUD APIs p95 ≤ 300 ms; Scholarship hybrid search + deterministic rule evaluation p95 ≤ 1.5 s (excluding external LLM inference) | Proposed target — requires validation |
| **NFR-02** | **Performance** | Bounded multi-agent chat turn | Browser runtime turn completes within ≤ 90 s start budget (4 partner calls max, 24 agent calls max); UI shows streaming/progress status | Aligned with reference runtime (`linking.md`) |
| **NFR-03** | **Availability** | Independent reliable public availability for live demo & judging | Target ≥ 99% uptime for both HTTPS origins during demo/judging period; no cold-sleep timeouts > 20 s (`check_site.mjs` default timeout is 20 s) | Conformance timeout grounded; uptime is proposed target |
| **NFR-04** | **Reliability & Resilience** | Graceful degradation on peer/provider failure | Unreachable/invalid Origin B or LLM error produces recoverable error in UI without crashing Portal or losing local profile/saved data; unknown writes never auto-retried | MVP Profile 0.3 §3.1, §5 |
| **NFR-05** | **Security** | Zero secret leakage, strict CORS/CSP, fail-closed validation | 0 API keys in manifests/scripts/logs (`F1`, `P6` PASS); HTTPS in production (`S2` PASS); Pydantic strict validation; Argon2id password hashing; parameterized SQL | Official spec + security baseline |
| **NFR-06** | **Privacy** | Privacy by design, consent & data minimisation | 0 bytes sent to Origin B prior to explicit consent approval; `sly_data` export = `false`; 0 Aadhaar/PAN/bank/ID scan fields stored | MVP Profile 0.3 §5 + product policy |
| **NFR-07** | **Scalability** | Stateless backends & independent horizontal scaling | Zero in-memory session lock-in on FastAPI containers (PostgreSQL-backed state); HNSW pgvector index supports growth from 10² to 10⁵ chunks without cluster replacement | Proposed architecture target |
| **NFR-08** | **Maintainability** | Clean separation, modular services & automated checks | Clear `api/`→`services/`→`models/`→`db/` layering; unit tests for `eligibility_engine` & `rrf_fusion` (target ≥ 85% coverage on rule engine — proposed); automated schema/conformance checks in CI | Proposed target — requires validation |
| **NFR-09** | **Interoperability** | Strict Open Agentic Web MVP Profile 0.3 conformance | Both websites independently pass `conformance/check_site.mjs` (`Result: PASS`), `check_partner.mjs`, and `build_network.mjs --check`; no backend-only REST shortcut replacing browser execution | Verified official spec |
| **NFR-10** | **Accessibility** | Usable by students of diverse abilities and devices | Target WCAG 2.1 Level AA baseline: full keyboard navigation, visible focus rings, screen-reader labels (including consent card focus management), ≥ 4.5:1 text contrast, responsive mobile-first layout (360 px – desktop) | Proposed standard target |
| **NFR-11** | **Internationalisation (i18n)** | Accurate English (`en`), Gujarati (`gu`), and Hindi (`hi`) support | Unicode UTF-8 end-to-end (database, API, JSON, web fonts for Gujarati & Devanagari scripts); fallback to official source wording with notice when verified translation is missing | Product requirement |
| **NFR-12** | **Explainability & Grounding** | Auditable, traceable scholarship guidance | 100% of returned schemes include official `source_reference` and `last_verified_at`; 100% of eligibility statuses produced deterministically with rule-level breakdown; 0 claims of official approval | Core product invariant |
| **NFR-13** | **Observability** | Actionable redacted diagnostics across both stacks | Structured JSON logs with `X-Request-ID`, `/health/live` & `/health/ready` probes on both backends, secret redaction verified by tests, browser execution trace visible without keys | Engineering standard |

---

## 2. Detailed Non-Functional Specifications

### 2.1 Performance & Resource Considerations
- **Frontend:** Target Core Web Vitals ("Good" range) for landing/dashboard pages; lazy-load secondary pages and Gujarati/Devanagari font subsets where helpful so initial page load stays lightweight on student mobile connections.
- **Database & Vector Search:** Use connection pooling (`SQLAlchemy` async pool), composite B-tree indexes, GIN full-text indexes, and `pgvector` HNSW indexes; enforce hard pagination caps (`limit ≤ 50`).
- **Embedding Cost/Latency Control:** Compute scheme embeddings offline during curation/ingestion (never on every search). At query time, cache short-TTL query embeddings for repeated popular queries if benchmarks show benefit.

### 2.2 Availability & Conformance Host Readiness
- `conformance/check_site.mjs` uses a **20-second default per-request timeout** and classifies hosts returning `402`/`408`/`429`/`5xx`, timeouts, or bot challenges as **DOWN**. Production hosts MUST stay awake (no sleeping free-tier spin-up exceeding 20 s) and MUST NOT put interactive bot-challenge interstitials in front of public agent artefacts.

### 2.3 Privacy, Accuracy & Ethical AI Requirements
- **Bias & fairness transparency:** Eligibility evaluation reflects only published official government rules—never opaque ML scoring.
- **Explicit uncertainty:** Missing profile data or missing official rules always yield `insufficient_information` rather than optimistic guesses.
- **Staleness visibility:** Proposed freshness SLA: verify active scholarship records every ≤ 90 days during admission/scholarship seasons; display `last_verified_at` prominently and flag older records.
- **No dark patterns:** Consent cards must present **Allow** and **Decline** with equal visual clarity and focus safely on the dialog title (avoiding accidental `Enter`-key approval).

### 2.4 Maintainability & Testing Gates
Before promoting changes to `main` or production:
1. Unit tests for `eligibility_engine` covering `potentially_eligible`, `not_eligible`, `insufficient_information`, `OR`/`AND` rule groups, boundary values, and missing data.
2. Unit tests for `rrf_fusion` and URL/payload sanitizers.
3. API contract & authorization tests (`401`/`403`/`422`/IDOR checks).
4. `build_network.mjs --check`, `check_partner.mjs`, and `conformance/check_site.mjs` (both websites independently).
5. Cross-language visual check verifying Gujarati and Hindi glyphs render cleanly with no clipped labels or broken RTL/LTR layout (all three scripts are LTR).

### 2.5 Operational Observability
- Track without collecting personal student PII:
  - Search latency breakdown (lexical, vector, RRF).
  - Rule engine evaluations count per status (`potentially_eligible` / `not_eligible` / `insufficient_information`).
  - Zero-result query rate (helps curators spot missing Gujarat schemes).
  - Partner discovery error rate & consent decline rate (aggregated anonymously).

---

## Related Documents

- [Functional Requirements](functional-requirements.md)
- [High-Level Design (HLD)](../architecture/HLD.md)
- [Security Architecture](../architecture/security-architecture.md)
- [Deployment Architecture](../architecture/deployment-architecture.md)
- [Open Agentic Web Conformance](../architecture/agentic-web-conformance.md)
