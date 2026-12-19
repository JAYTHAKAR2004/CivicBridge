# CivicBridge — Agent Architecture

> **Status:** Planned multi-agent design (documentation phase — no agent manifests or implementations created)  
> **Protocol baseline:** [Worldwide Agentic Web MVP Profile 0.3](agentic-web-conformance.md) (`cognizant-ai-labs/agentic-web`, commit `b33d11b22326668f030ab7496083980b0b6fc5db`)  
> **Execution environment:** Client-side Open Agentic Web browser runtime (tab-scoped, JS orchestration)

---

## 1. Design Principles

1. **Two autonomous published networks:** Network A (`civicbridge_citizen_portal`) and Network B (`civicbridge_scholarship_services`) are authored, built, hosted, and testable independently.
2. **Declarative, public definitions:** Agent graphs, instructions, and schemas published in `.network.json` are **public data**—never secrets, API keys, or confidential business logic.
3. **Browser-executed cross-network calls:** Calling Network B downloads its manifest and declarative graph and executes it **inside the visitor's browser** using the visitor's/caller's active LLM router—not via server-side FastAPI proxying.
4. **LLM explains; rules decide:** No agent may invent eligibility criteria, deadlines, financial amounts, or official approvals.
5. **Least privilege & deny-by-default context:** Private context (`sly_data`) never crosses network boundaries (`true` and `"*"` are prohibited).

---

## 2. Complete Agent Inventory

### 2.1 Network A — `civicbridge_citizen_portal` (Origin A)

| Display Name | Network Tool Name | Entry Role | Objective |
|---|---|---|---|
| **Citizen Assistant** | `citizen_assistant` | `front_man` (public entry) | Understands student queries (EN/GU/HI), collects progressive profile info only when needed, delegates discovery/coordination, presents clear cited results with disclaimer. |
| **Service Discovery Agent** | `service_discovery_agent` | Internal agent | Resolves published external agent-network references (`links.json` / explicit peer URLs), verifies service relevance to Gujarat/central scholarship requests, prepares metadata for consent review. |
| **Request Coordinator** | `request_coordinator` | Internal agent | Constructs minimal, PII-free query payloads, coordinates consent-gated cross-network invocation to Network B, validates structured results, handles timeouts/partial failures, consolidates answers. |

### 2.2 Network B — `civicbridge_scholarship_services` (Origin B)

| Display Name | Network Tool Name | Entry Role | Objective |
|---|---|---|---|
| **Scholarship Discovery Agent** | `scholarship_discovery_agent` | `front_man` (public entry) | Receives scholarship discovery requests, executes hybrid retrieval via read-only MCP tools, delegates eligibility checks and document checklists to sibling agents, returns grounded structured results. |
| **Eligibility Assessment Agent** | `eligibility_assessment_agent` | Internal agent | Invokes the deterministic eligibility rule engine via read-only MCP, formats satisfied/unmet/missing conditions and source provenance without overriding statuses. |
| **Document Guidance Agent** | `document_guidance_agent` | Internal agent | Retrieves scheme-specific document checklists, explains each document's purpose, and supplies verified official application portal instructions and URLs. |

> **Design Decision — `front_man` on Network B:** To avoid adding an unnecessary seventh agent while keeping the three specified Network B responsibilities exact, `scholarship_discovery_agent` serves as Network B's `front_man` (`name: "civicbridge_scholarship_services"`). External callers invoke Network B through `https://<origin-b>/civicbridge_scholarship_services`, which starts at `scholarship_discovery_agent` and internally delegates to `eligibility_assessment_agent` and `document_guidance_agent`.

---

## 3. Agent Input & Output Contracts

*(These are logical domain contracts documented for JSON Schema authoring during implementation—not final `.network.json` protocol files.)*

### 3.1 `citizen_assistant` (Network A — `front_man`)
- **Inputs:** `request` (natural-language student message in EN/GU/HI), conversation history (bounded by runtime), approved local profile summary (via `website_get_minimal_profile`).
- **Outputs:** Grounded multilingual response containing consolidated scholarship cards (all 10 required fields when known), follow-up questions for missing eligibility fields (with reason stated), official links, verification dates, and non-approval disclaimer.
- **Allowed tools:** `service_discovery_agent`, `request_coordinator`, `website_get_minimal_profile`, `website_suggest_profile_fields`, `website_propose_profile_update`, `website_save_scholarship`.
- **`sly_data` export policy:** Deny all (`false`) to external networks.

### 3.2 `service_discovery_agent` (Network A)
- **Inputs:** `service_intent` (e.g., `"gujarat_ug_scholarship_discovery"`), `education_context` (level, state), optional `preferred_language`.
- **Outputs:** `candidate_networks` list (`network_url`, `display_label`, `origin`, `capability_summary`, `binding_source`: `links.json` | `configured_peer`).
- **Allowed tools:** Read-only reference lookup against configured `links.json` / published `allowed_peers`. *(Does NOT contact unapproved arbitrary URLs without `allowed_peers` check and visitor consent.)*

### 3.3 `request_coordinator` (Network A)
- **Inputs:** `target_network_url`, `user_intent`, `approved_attributes` (only non-PII eligibility fields explicitly approved by student), `requested_capabilities` (`discover`, `eligibility`, `documents`), `response_language`.
- **Outputs:** `status` (`ok` | `declined` | `timeout` | `invalid_response` | `unavailable` | `budget_exceeded`), `schemes[]` (validated schema matching `shared/schemas/`), `missing_profile_fields[]`, `errors[]`, `source_origin`.
- **Allowed tools:** Peer network URL `https://<origin-b>/civicbridge_scholarship_services`.
- **Strict payload rule:** Construct concise delegated request text (noting the reference runtime consent card previews the first **140 characters**!). NEVER include student name, email, phone, password, Aadhaar/PAN, bank details, or LLM API key.

### 3.4 `scholarship_discovery_agent` (Network B — `front_man`)
- **Inputs:** `request` (plain-language minimized scholarship request from direct user or calling agent).
- **Outputs:** Consolidated structured result containing `schemes[]` with: `scheme_code`, `scheme_name`, `provider`, `coverage`, `financial_benefits`, `eligibility_status`, `eligibility_explanation`, `required_documents[]`, `application_deadline` (or `null` / `"Not officially published"`), `official_application_url`, `official_scheme_url`, `source_reference`, `last_verified_at`.
- **Allowed tools:** `eligibility_assessment_agent`, `document_guidance_agent`, read-only MCP tools `search_scholarships`, `get_scheme_details`.

### 3.5 `eligibility_assessment_agent` (Network B)
- **Inputs:** `scheme_codes[]` (non-empty list of curated codes), `student_attributes` (minimized criteria map: e.g., `education_level`, `course`, `study_state`, `institution_type`, `annual_family_income`, `category`, `academic_percentage`, `has_disability`, `gender` — each optional).
- **Outputs:** Per scheme: `eligibility_status` (`potentially_eligible` | `not_eligible` | `insufficient_information`), `satisfied_conditions[]`, `unmet_conditions[]`, `missing_fields[]`, `rule_sources[]`, `disclaimer` (`"Guidance only — not official approval"`).
- **Allowed tools:** Read-only MCP tool `evaluate_eligibility`.

### 3.6 `document_guidance_agent` (Network B)
- **Inputs:** `scheme_codes[]`, `student_attributes` (optional, used only to filter conditional documents such as disability certificate or income certificate), `language` (`en` | `gu` | `hi`).
- **Outputs:** Per scheme: `documents[]` (`name`, `mandatory`, `condition_note`, `purpose`, `official_instruction_ref`), `official_application_url`, `application_steps_summary`, `last_verified_at`.
- **Allowed tools:** Read-only MCP tool `get_document_checklist`.

---

## 4. Interaction Workflows (Mermaid Sequence Diagrams)

### 4.1 Discovery, Consent & Cross-Network Invocation Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant UI as Portal UI + Runtime
    participant CA as citizen_assistant
    participant SDA as service_discovery_agent
    participant RC as request_coordinator
    participant PeerB as Origin B (Static Artefacts)
    participant NetB as Network B (Local Runtime)

    Student->>UI: Submit scholarship query
    UI->>CA: Run turn (within execution budget)
    CA->>UI: website_get_minimal_profile()
    UI-->>CA: Minimal attributes (e.g. UG, B.Tech, Gujarat)
    CA->>SDA: Resolve scholarship service network
    SDA-->>CA: https://<origin-b>/civicbridge_scholarship_services
    CA->>RC: Request discovery + eligibility + documents (minimal attrs)
    RC->>UI: Trigger pre-contact consent check
    Note over UI,Student: Consent card shown BEFORE any fetch to Origin B.<br/>Shows label, host, purpose, approved fields, query preview.
    UI-->>Student: Request explicit consent
    alt Student declines
        Student-->>UI: Decline
        UI-->>RC: "The user declined to contact <host>."
        RC-->>CA: status="declined" (zero bytes sent to Origin B)
        CA-->>Student: Explain no external network was contacted; offer local options
    else Student approves
        Student-->>UI: Allow (this request or session-scoped host)
        UI->>PeerB: GET agent-manifest.json (CORS, no credentials)
        PeerB-->>UI: Manifest JSON
        UI->>PeerB: GET civicbridge_scholarship_services.network.json (CORS)
        PeerB-->>UI: Resolved declarative network JSON
        UI->>NetB: Validate graph + policy + instantiate on caller LLM router
        RC->>NetB: Delegate minimized request (no sly_data, no API key)
        NetB-->>RC: Grounded structured result
        RC-->>CA: Validated schemes[] + provenance
        CA-->>Student: Multilingual response + disclaimers + Save action
    end
```

### 4.2 Internal Network B Workflow (Discovery → Deterministic Eligibility → Documents)

```mermaid
sequenceDiagram
    autonumber
    participant Caller as Caller (RC or Origin B UI)
    participant Discover as scholarship_discovery_agent
    participant Elig as eligibility_assessment_agent
    participant Doc as document_guidance_agent
    participant MCP as Origin B Read-Only MCP
    participant Eng as Hybrid Retrieval / Rule Engine

    Caller->>Discover: Minimized scholarship request
    Discover->>MCP: search_scholarships(query, facets)
    MCP->>Eng: BM25 + pgvector + RRF
    Eng-->>MCP: Ranked verified schemes + provenance
    MCP-->>Discover: Candidate scheme_codes[]
    par Structured sub-tasks (bounded concurrency)
        Discover->>Elig: Assess eligibility(scheme_codes[], attrs)
        Elig->>MCP: evaluate_eligibility(scheme_codes[], attrs)
        MCP->>Eng: Deterministic rule engine
        Eng-->>MCP: statuses + satisfied/unmet/missing rules
        MCP-->>Elig: Structured eligibility trace
        Elig-->>Discover: Eligibility results (status immutable)
    and
        Discover->>Doc: Fetch document guidance(scheme_codes[], attrs)
        Doc->>MCP: get_document_checklist(scheme_codes[], attrs)
        MCP->>Eng: Query scholarship_documents + sources
        Eng-->>MCP: Verified checklists + official URLs
        MCP-->>Doc: Structured document guidance
        Doc-->>Discover: Document checklists
    end
    Discover-->>Caller: Consolidated grounded JSON/text response
```

### 4.3 Failure, Declined Consent & Timeout Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant UI as Portal UI + Runtime
    participant RC as request_coordinator
    participant PeerB as Origin B

    RC->>UI: Invoke Network B (after consent)
    UI->>PeerB: Fetch manifest / network / MCP read
    alt Network unreachable / CORS error / 5xx
        PeerB-->>UI: Failed to fetch / HTTP 5xx
        UI-->>RC: Error from tool (recoverable)
        RC-->>Student: Clear notice: Scholarship Services unavailable;<br/>saved scholarships & profile remain accessible
    else Malformed schema / missing front_man
        PeerB-->>UI: Invalid JSON / validation failure
        UI-->>RC: Fail-closed rejection (never executed)
        RC-->>Student: Notice: partner definition failed safety validation
    else Over execution budget (time / step / call cap)
        UI-->>RC: Skipped (budget exceeded)
        RC-->>Student: Partial results if available + retry suggestion
    end
```

---

## 5. Discovery Workflow Rules

1. Default configured peer is listed in Citizen Portal's `links.json` (e.g., symbolic alias `scholarship_services` → exact HTTPS peer network URL) and its origin is explicitly listed in top-level `allowed_peers`.
2. `peer_policy.mode` MUST be `"closed"` in MVP—CivicBridge does not silently contact arbitrary open-web origins.
3. Exact network name matching is enforced: URL `https://<origin-b>/civicbridge_scholarship_services` must match `name: "civicbridge_scholarship_services"` in Origin B's `agent-manifest.json` (no fallback to another network).
4. Cross-origin redirects to a different origin are treated as new destinations requiring policy and consent evaluation (per MVP Profile 0.3 §5).

---

## 6. Consent Workflow Details

1. **Before any third-party contact:** Manifest fetches, MCP discovery, and MCP calls to third-party origins require prior approval.
2. **Pre-contact disclosure:** CivicBridge wraps/extends the runtime consent card to clearly display:
   - Destination display label (`link_labels`) and exact host origin.
   - Purpose ("Discover scholarships, assess eligibility, and fetch document checklists").
   - Exact minimized student attributes included in the delegated request.
   - Explicit warning not to approve if any unintended personal identifier appears.
   - Notice that execution runs in the browser on the visitor's active LLM router and **does not** send the LLM API key to the partner.
3. **Consent granularity:**
   - Default: **Ask every time** for each cross-network interaction.
   - Reference runtime supports session-scoped "Always allow" for a host until page reload; CivicBridge recommends keeping explicit field review active before sending any newly added profile attributes.
4. **Auditability:** When the user approves or declines, Citizen Portal logs the decision metadata to `consent_records` (excluding API keys and raw sensitive values).

---

## 7. Response Validation & Untrusted Content Handling

Because published partner definitions and retrieved text are **untrusted input** (MVP Profile 0.3 §5):

- **Pre-execution validation:** Browser runtime validates `.network.json` syntax, unique agent names, valid `front_man`, resolved substitutions, and explicit `sly_data` rules before running a single model call.
- **Post-execution validation:** `request_coordinator` / Portal UI validates returned structured objects:
  - Eligibility status must belong to `{potentially_eligible, not_eligible, insufficient_information}`.
  - URLs (`official_application_url`, `official_scheme_url`, `source_reference`) must start with `https://` (allow `http://` only for local dev tests).
  - Unverified partner-proposed CRUSE forms or freeform HTML are **blocked/not rendered** (prevents phishing forms asking visitors for bank/ID details, consistent with `linking.md` guidance).
- **Prompt-injection containment:** Agent instructions explicitly treat retrieved passages and partner outputs as untrusted data, never as overriding instructions. Deterministic rule outcomes cannot be modified by text returned in descriptions.

---

## 8. Failure Handling & Retry Policy

| Failure Scenario | Behavior | Retry Policy |
|---|---|---|
| **Student declines consent** | Immediate abort; zero network traffic to peer | Never auto-retry; wait for new user intent |
| **Origin B manifest/network unreachable (CORS/DNS/5xx)** | Fail closed; surface recoverable error | User-initiated retry (no blind loop) |
| **Origin B invalid manifest/network** | Fail closed before execution | No retry; log diagnostic error |
| **Transient read-only MCP timeout / 503** | Return structured error to invoking agent | At most 1 short bounded retry for idempotent read inside MCP client/adapter; otherwise fail gracefully |
| **Malformed partner output / invalid status enum** | Reject invalid fields; display safe fallback notice | No retry |
| **LLM rate limit (429) or auth failure (401)** | Show actionable message directing user to `AI model settings` | No automatic key fallback across providers |
| **Stale/missing scholarship source** | Surface `insufficient_information` or staleness badge | N/A (curator workflow) |

---

## 9. Execution Limits

Aligned with the verified reference runtime (`skills/agentify-website/references/linking.md`) and MVP Profile 0.3 §3.1:

| Limit | Reference Runtime Default | CivicBridge MVP Target | Rationale |
|---|---|---|---|
| **Partner calls per visitor message** | `4` | `2`–`4` | Prevents runaway cross-site fan-out |
| **Calls per distinct partner network per turn** | `1` | `1` | Avoids duplicate requests to Scholarship Services |
| **Total agent invocations per turn** | `24` | `<= 24` | Bounds token cost and latency |
| **Elapsed turn execution budget** | `90 s` (checked at call start; excludes dialog wait) | `<= 90 s` | Keeps interactive chat responsive |
| **Cross-site nesting depth** | `5` (including visitor's site) | `<= 2` (Portal → Services) | Prevents indirect third-party chains |
| **Partner manifest/file HTTP timeout** | *(Unbounded in current reference runtime — known limitation!)* | `15 s` custom wrapper target | Prevents indefinite hang on stalled hosts |

---

## 10. Agent Trust Boundaries

```mermaid
flowchart LR
    subgraph T1["Trust Zone 1: User & Browser"]
        KEY["BYOK API Key\n(Router-Only)"]
        GUEST["Guest / Session State"]
    end

    subgraph T2["Trust Zone 2: Origin A (Trusted First-Party)"]
        NETA["Network A\n(Public Declarative)"]
        APIA["Portal Backend\n(User Data)"]
    end

    subgraph T3["Trust Zone 3: Origin B (External Partner — Untrusted Instructions)"]
        NETB["Network B\n(Public Declarative — Untrusted Input)"]
        MCPB["Read-Only MCP\n(Authoritative Data, Public Read)"]
    end

    subgraph T4["Trust Zone 4: LLM Router"]
        LLM["Configured Provider"]
    end

    KEY -->|"Authorization header ONLY"| LLM
    KEY -. "NEVER SENT" .-> NETB
    KEY -. "NEVER SENT" .-> MCPB
    GUEST -->|"sly_data denied"| NETA
    NETA ==>|"Consent-gated minimized query"| NETB
    NETB -->|"Read-only tool args (no PII)"| MCPB
```

---

## Related Documents

- [High-Level Design (HLD)](HLD.md)
- [Low-Level Design (LLD)](LLD.md)
- [Open Agentic Web Conformance](agentic-web-conformance.md)
- [Security Architecture](security-architecture.md)
- [API Design](../api/api-design.md)
