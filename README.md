# CivicBridge
### Connecting Students with Scholarships Through an Open Network of Intelligent AI Agents

> **Project status:** Technical documentation phase complete (architecture planned; **no application code implemented yet**)
> **Conformance baseline:** [Worldwide Agentic Web MVP Profile 0.3](docs/architecture/agentic-web-conformance.md) (`cognizant-ai-labs/agentic-web`, commit `b33d11b22326668f030ab7496083980b0b6fc5db`; implementation and live conformance testing not yet started).

---

## Documentation Navigation

All ten planned technical architecture, requirements, API, and conformance documents live under `docs/`. Everything described in these documents represents **planned architecture**, not implemented runtime code.

| Area | Document | Description |
|---|---|---|
| **Architecture** | [High-Level Design (HLD)](docs/architecture/HLD.md) | System context, two-network architecture, data flows, AI/retrieval overview, trade-offs |
| **Architecture** | [Low-Level Design (LLD)](docs/architecture/LLD.md) | Package/component layouts, deterministic rule engine, hybrid retrieval, validation & logging |
| **Architecture** | [Agent Architecture](docs/architecture/agent-architecture.md) | Complete 6-agent inventory, contracts, discovery/consent sequences, failure handling, trust boundaries |
| **Architecture** | [Database Design](docs/architecture/database-design.md) | Isolated PostgreSQL & pgvector schemas, ER diagrams, rule representation, provenance & indexing |
| **Architecture** | [Security Architecture](docs/architecture/security-architecture.md) | Threat model, auth, consent, BYOK key isolation, CORS/CSP, prompt-injection defenses |
| **Architecture** | [Open Agentic Web Conformance](docs/architecture/agentic-web-conformance.md) | Verified MVP Profile 0.3 spec, public artefacts, Stage 1 checklist, validation commands, open questions |
| **Architecture** | [Deployment Architecture](docs/architecture/deployment-architecture.md) | Local dev (distinct hostnames), Docker topology, production HTTPS/CORS, backups & environments |
| **Requirements** | [Functional Requirements](docs/requirements/functional-requirements.md) | Product scope, actors, `FR-01`â€“`FR-18` with workflows/acceptance criteria, traceability matrix |
| **Requirements** | [Non-Functional Requirements](docs/requirements/non-functional-requirements.md) | `NFR-01`â€“`NFR-13` covering performance, availability, security, privacy, i18n, accessibility, explainability |
| **API** | [API Design](docs/api/api-design.md) | Internal FastAPI REST contracts (`/api/v1/*`), separated from Open Agentic Web protocol interfaces |

### Documentation Phase Status

| Deliverable | Status |
|---|---|
| Technical documentation (10 documents under `docs/`) | Complete â€” planned architecture & requirements |
| Official Open Agentic Web spec verification (`MVP Profile 0.3`) | Verified against commit `b33d11b22326668f030ab7496083980b0b6fc5db` |
| Frontend & backend application code | Not implemented yet |
| Agent manifests, `.network.json` & browser runtime integration | Not implemented yet (planned next milestone) |
| Live cross-network interoperability & `check_site.mjs` tests | Not executed yet |

CivicBridge is a scholarship discovery and guidance platform for undergraduate (UG) and postgraduate (PG) students studying in Gujarat, India. It aims to connect students with relevant Gujarat state and selected central government scholarship schemes through independently published, interoperable agent networks.

The project is designed to demonstrate cross-website agent discovery and collaborationâ€”not merely a conventional chatbot or internal API calls between services.

---

## 1. Vision and problem statement

Scholarship information is distributed across government portals and scheme-specific guidelines. Students may find it difficult to identify relevant schemes, understand eligibility rules, gather documents, and locate the correct official application portal.

CivicBridge aims to make this process easier by:

- Discovering scholarships based on a student's education and circumstances.
- Explaining published eligibility criteria in accessible language.
- Identifying missing information needed for an assessment.
- Providing scheme-specific document checklists.
- Directing students to official application sources.
- Demonstrating how independently hosted agent networks can collaborate through the Open Agentic Web.

CivicBridge provides guidance, not an official eligibility certificate or scholarship approval.

## 2. MVP audience and coverage

### Target audience

- Undergraduate students studying in Gujarat.
- Postgraduate students studying in Gujarat.

Examples of courses include B.Tech, B.E., B.Com, B.Sc., B.A., BCA, M.Tech, M.Sc., MBA and MCA, subject to each scheme's actual rules.

### Scholarship coverage

The MVP focuses on:

1. Gujarat state government scholarships.
2. Selected central government scholarships available to eligible students in Gujarat.

### Scholarship categories

- Merit-based schemes.
- Means-based / income-based schemes.
- Category-specific schemes, where applicable.
- Special schemes, including disability-related and gender-specific schemes, where applicable.

The supported scheme catalogue must be curated from official sources. Coverage must not be described as exhaustive unless it has been verified to be exhaustive.

## 3. Product experience

### 3.1 Student profile

CivicBridge uses a **progressive profile**. It collects basic information first and asks for additional information only when a relevant scheme requires it.

Potential profile fields include:

- State and place of study.
- Education level and course.
- Institution type.
- Academic performance.
- Annual family income or an appropriate income range.
- Category, only when relevant to a scheme.
- Other scheme-specific information, only when necessary.

The application should explain why a sensitive or additional field is being requested and should avoid collecting information that is not needed for the student's request.

### 3.2 Scholarship discovery

Students can ask questions in natural language, for example:

> â€œI'm pursuing B.Tech in Gujarat. Find scholarships for which I might qualify.â€

A scholarship result should show, when known and verified:

- Scholarship name and provider.
- Financial benefits.
- Key eligibility criteria.
- Eligibility assessment status.
- Explanation of satisfied and unmet conditions.
- Missing information, if any.
- Required documents.
- Application deadline or period, if officially published.
- Official scheme and application URLs.
- Source references and last-verified date.

Unknown or unpublished information must be labelled as unknownâ€”not guessed.

### 3.3 Eligibility assessment

Eligibility is evaluated by a deterministic rule engine using structured, sourced scheme criteria.

Allowed result statuses:

- **Potentially eligible** â€” the known profile appears to satisfy the recorded criteria, subject to official verification.
- **Not eligible based on known criteria** â€” at least one recorded mandatory condition is not met.
- **Insufficient information** â€” required profile information or reliable scheme criteria are missing.

Each result should show the conditions checked, the student's matching values where appropriate, missing information, and the source supporting the rule.

An LLM may explain the result in plain language, but it must not invent criteria or override the deterministic assessment. CivicBridge does not guarantee selection or approval.

### 3.4 Document guidance

Provide a checklist specific to the selected scheme. Explain the purpose of each listed document when reliable information is available, and link to official instructions.

### 3.5 Application assistance

Guide students to the official application portal and explain published instructions. The MVP does **not** automatically submit applications, upload documents, make payments, or claim to complete an application on the student's behalf.

### 3.6 Languages

Planned student-facing languages:

- English.
- Gujarati.
- Hindi.

Translations and generated explanations must preserve the meaning of official criteria. Where a reliable translation is unavailable, show the original official wording alongside a clear notice.

### 3.7 Interface

The planned interface includes:

- AI Scholarship Assistant.
- Student dashboard.
- Progressive student profile.
- Scholarship results and details.
- Eligibility explanations.
- Saved scholarships.
- Document checklists.

---

## 4. System architecture

CivicBridge is planned as two independently deployable websites, each publishing its own agent-network entry point and network definition in the format required by the selected Open Agentic Web profile.

### Network A â€” CivicBridge Citizen Portal

The primary student-facing website.

| Agent | Responsibility |
|---|---|
| Citizen Assistant | Understands student requests, manages the conversation and presents consolidated guidance. |
| Service Discovery Agent | Locates and inspects published external agent networks and identifies relevant services. |
| Request Coordinator | Coordinates the workflow, manages the consent boundary and consolidates structured responses. |

### Network B â€” CivicBridge Scholarship Services

A separately deployed partner website providing scholarship capabilities.

| Agent | Responsibility |
|---|---|
| Scholarship Discovery Agent | Finds relevant schemes in the curated scholarship catalogue and retrieves supporting information. |
| Eligibility Assessment Agent | Applies deterministic eligibility rules and returns explainable structured outcomes. |
| Document Guidance Agent | Returns scheme-specific document checklists and official instructions. |

The two networks may live in one source repository during development, but they must have separate deployment boundaries and independently accessible public network entry points.

### System architecture diagram

```mermaid
flowchart TB
    STUDENT["Student"]

    subgraph CITIZEN["Website A â€” CivicBridge Citizen Portal"]
        UI["Next.js Student Interface"]
        RUNTIME["Open Agentic Web Browser Runtime"]
        ASSISTANT["Citizen Assistant"]
        DISCOVERY["Service Discovery Agent"]
        COORDINATOR["Request Coordinator"]
        UI --> RUNTIME
        RUNTIME --> ASSISTANT
        ASSISTANT --> DISCOVERY
        ASSISTANT --> COORDINATOR
    end

    subgraph SCHOLARSHIP["Website B â€” CivicBridge Scholarship Services"]
        MANIFEST["Public Agent Manifest"]
        NETWORK["Published Scholarship Network Definition"]
        SCHOLARSHIP_AGENT["Scholarship Discovery Agent"]
        ELIGIBILITY_AGENT["Eligibility Assessment Agent"]
        DOCUMENT_AGENT["Document Guidance Agent"]
        MANIFEST --> NETWORK
        NETWORK --> SCHOLARSHIP_AGENT
        NETWORK --> ELIGIBILITY_AGENT
        NETWORK --> DOCUMENT_AGENT
    end

    subgraph KNOWLEDGE["Scholarship Knowledge Infrastructure"]
        SOURCES["Official Government Sources"]
        PIPELINE["Collection, Normalisation and Verification"]
        POSTGRES[("PostgreSQL â€” Structured Schemes and Rules")]
        VECTOR[("pgvector â€” Embeddings")]
        RETRIEVAL["Hybrid Retrieval â€” BM25 + Vector + RRF"]
        RULE_ENGINE["Deterministic Eligibility Rule Engine"]
        SOURCES --> PIPELINE
        PIPELINE --> POSTGRES
        PIPELINE --> VECTOR
        POSTGRES --> RETRIEVAL
        VECTOR --> RETRIEVAL
        POSTGRES --> RULE_ENGINE
    end

    STUDENT --> UI
    DISCOVERY -. "Discover and resolve published network" .-> MANIFEST
    COORDINATOR == "Consent-controlled network invocation via runtime" ==> NETWORK
    SCHOLARSHIP_AGENT --> RETRIEVAL
    ELIGIBILITY_AGENT --> RULE_ENGINE
    DOCUMENT_AGENT --> POSTGRES
    NETWORK -. "Structured results" .-> COORDINATOR
    COORDINATOR --> ASSISTANT
```

**Diagram note:** This is the intended logical architecture, not a claim that the runtime or cross-network integration has already been implemented. The exact manifest fields, network-definition schema, runtime APIs, discovery rules and consent mechanism must follow the official challenge specification and reference implementation.

### Cross-network request flow

1. A student submits a scholarship request to the Citizen Portal.
2. The Citizen Assistant interprets the request and identifies the required service.
3. The Service Discovery Agent discovers the separately hosted Scholarship Services network using its published entry point.
4. The application inspects and validates the partner network according to the selected specification.
5. Before external information is shared, the student is shown what information will be sent, to which network, and for what purpose.
6. Only the minimum necessary, student-approved information is shared.
7. Scholarship agents retrieve scheme information, assess eligibility and prepare document guidance.
8. Structured results and supporting source references are returned.
9. The Citizen Assistant explains the results and links to official sources.

A normal backend-to-backend REST call alone does not demonstrate Open Agentic Web interoperability. Backend APIs may support business logic, but the required published network and browser runtime must perform the protocol-defined agent-network interaction.

---

## 5. AI, retrieval and decision architecture

CivicBridge uses AI for language understanding and explanations, and deterministic logic for eligibility decisions.

### Planned AI components

- Gemini as the language model, subject to provider configuration and challenge constraints.
- LangChain where it provides useful orchestration or retrieval abstractions.
- Retrieval-Augmented Generation (RAG) for grounded scholarship guidance.
- Multilingual query understanding and response generation.

### Hybrid retrieval

The proposed retrieval pipeline is:

1. Collect and verify official scheme information.
2. Convert scheme information into structured records and source-linked documents.
3. Store structured records and eligibility criteria in PostgreSQL.
4. Generate embeddings for suitable text passages and store them in pgvector.
5. Retrieve candidates using keyword/BM25 and vector similarity.
6. Combine rankings using Reciprocal Rank Fusion (RRF).
7. Pass retrieved evidence to the language model for a grounded explanation.

The retrieval implementation and indexing strategy will be confirmed during detailed design.

### Deterministic eligibility engine

Eligibility rules should be represented as structured, testable conditions. Each rule should retain:

- Scheme identifier.
- Criterion and operator.
- Required value or accepted range.
- Applicability and exception notes.
- Official source URL.
- Source publication or effective date, when available.
- Last verification date.

The engine should distinguish between a failed condition and a condition that cannot be evaluated due to missing data.

---

## 6. Scholarship data and official sources

Initial source locations to investigate and verify:

- [National Scholarship Portal](https://scholarships.gov.in/)
- [Digital Gujarat](https://www.digitalgujarat.gov.in/)
- Relevant official Gujarat government department websites.
- Official central government ministry and scheme guideline pages.
- Official notifications and updates.

A portal homepage is not sufficient evidence for every scheme. Each scheme record must link to the specific official page, guideline or notification that supports its details whenever available.

### Proposed scholarship record

| Field | Description |
|---|---|
| `scheme_id` | Stable internal identifier |
| `name` | Official scheme name |
| `provider` | Government department or authority |
| `coverage` | Gujarat state or central |
| `education_levels` | Applicable education levels |
| `eligibility_rules` | Structured criteria |
| `benefits` | Published financial benefits |
| `required_documents` | Verified document list |
| `application_start` | Published opening date, if available |
| `application_deadline` | Published deadline, if available |
| `official_scheme_url` | Official scheme information |
| `official_application_url` | Official application destination |
| `source_verified_at` | Date the source was last checked |
| `source_version` | Guideline or notification reference, if available |

Do not infer a deadline from an earlier application cycle. Expired, unverified or conflicting information must be clearly flagged.

---

## 7. Technology stack

The following is the proposed stack. Final package versions and runtime dependencies will be pinned during implementation.

| Layer | Planned technology | Purpose |
|---|---|---|
| Frontend | Next.js, React, TypeScript | Student portal and dashboard |
| Backend | Python, FastAPI | Application APIs and business services |
| Relational database | PostgreSQL | Profiles, schemes, rules and application data |
| Vector search | pgvector | Semantic retrieval |
| Retrieval | BM25 + vector search + RRF | Hybrid scholarship retrieval |
| LLM | Gemini | Natural-language understanding and explanations |
| LLM framework | LangChain, where useful | Retrieval and model integration |
| Containers | Docker, Docker Compose | Local development and service packaging |
| Source control | Git and GitHub | Version control and collaboration |
| Agent interoperability | Official Open Agentic Web specification and compatible browser runtime | Published network discovery and execution |

The browser runtime and network-definition format must be taken from the official challenge materials. Do not invent a custom format and label it compliant.

---

## 8. Privacy, security and trust

CivicBridge follows privacy-by-design principles.

1. **Explicit consent:** Ask for approval before sending student information to an external agent network.
2. **Data minimisation:** Share only the fields needed for the specific request.
3. **Purpose transparency:** Explain why information is requested and how it will be used.
4. **Credential protection:** Never place private API keys, passwords or secrets in public manifests or network definitions.
5. **No partner access to caller secrets:** Follow the runtime's credential-isolation model; do not send the visitor's model-provider key to the partner website.
6. **External response validation:** Treat partner responses and retrieved content as untrusted input; validate schemas and avoid executing arbitrary returned content.
7. **Transport security:** Use HTTPS in production and configure CORS narrowly for required origins and resources.
8. **Access control:** Protect private backend endpoints and database access.
9. **Failure handling:** Handle unavailable, invalid or slow partner networks without crashing the Citizen Portal.
10. **No automated submissions or payments:** These actions are outside the MVP.

Consent must be specific to the external interaction and the information being shared. It must not be treated as blanket permission to share the student's entire profile.

---

## 9. Functional requirements

| ID | Requirement |
|---|---|
| FR-01 | Students can create and update a progressive profile. |
| FR-02 | Students can search for scholarships using natural language and profile information. |
| FR-03 | The system returns scholarship details with official source references. |
| FR-04 | The system assesses eligibility using deterministic rules. |
| FR-05 | The system explains satisfied, failed and unevaluated conditions. |
| FR-06 | The system provides scheme-specific document checklists. |
| FR-07 | The system guides students to official application portals. |
| FR-08 | The interface supports English, Gujarati and Hindi. |
| FR-09 | The Citizen Portal discovers a separately hosted Scholarship Services network. |
| FR-10 | External information sharing requires informed user consent. |
| FR-11 | The system validates and handles external network responses and failures. |
| FR-12 | Each website publishes the network artefacts required by the selected challenge profile. |

Extended requirements (`FR-13`â€“`FR-18`, covering browser-executed chat, dashboard, saved scholarships/checklists, guest-first optional auth, BYOK settings, and catalogue curation) plus full workflows and acceptance criteria are documented in [docs/requirements/functional-requirements.md](docs/requirements/functional-requirements.md).

## 10. Non-functional requirements

- **Accuracy:** Scholarship claims must be grounded in traceable official information.
- **Transparency:** Explain the basis and limitations of eligibility assessments.
- **Privacy:** Collect and share the minimum necessary student information.
- **Security:** Protect credentials, private profile information and service endpoints.
- **Reliability:** Degrade gracefully when a partner network or data source is unavailable.
- **Interoperability:** Follow the selected Open Agentic Web profile and demonstrate independent network interaction.
- **Usability:** Make the service understandable to students who are not technically experienced.
- **Maintainability:** Keep agent responsibilities, business rules and data access separated and testable.
- **Accessibility:** Design for keyboard use, readable contrast and responsive layouts.

---

## 11. MVP scope

### Included

- UG and PG student audience in Gujarat.
- Gujarat and selected central scholarship catalogue.
- Merit, means, category-specific and special scholarship categories.
- Progressive student profile.
- Scholarship discovery.
- Deterministic eligibility assessment.
- Document guidance.
- Official source links and verification dates.
- English, Gujarati and Hindi interface plan.
- Chat and dashboard.
- Two independently deployable agentic websites.
- Published agent-network artefacts.
- Specification-compliant cross-network discovery and interaction.
- Consent-controlled external information sharing.

### Excluded

- Automatic application submission.
- Document upload to government portals.
- Payment processing.
- Guaranteed eligibility or scholarship approval.
- Nationwide coverage of every state scheme.
- Full application status tracking.
- Unattended background execution after the browser session ends.

---

## 12. Acceptance criteria

| ID | Acceptance criterion |
|---|---|
| AC-01 | A student can submit a scholarship query through the Citizen Portal. |
| AC-02 | Scholarship results include traceable official sources. |
| AC-03 | Eligibility results explain satisfied, failed and missing conditions. |
| AC-04 | Document checklists are specific to the selected scheme and source-backed. |
| AC-05 | The Citizen Portal can discover the independently deployed Scholarship Services network using the selected specification. |
| AC-06 | The user can review and approve the information shared with the external network. |
| AC-07 | An unavailable or invalid partner network produces a recoverable error. |
| AC-08 | Both websites can be accessed and tested independently. |
| AC-09 | Published network artefacts pass the official validators applicable to the selected profile. |
| AC-10 | The visitor's private model-provider credential is not disclosed to the partner website. |
| AC-11 | No unsupported deadline, benefit or eligibility claim is presented as verified fact. |

---

## 13. Repository structure

```text
CivicBridge/
â”œâ”€â”€ apps/
â”‚   â”œâ”€â”€ citizen-portal/
â”‚   â”‚   â”œâ”€â”€ frontend/
â”‚   â”‚   â”œâ”€â”€ backend/
â”‚   â”‚   â”‚   â”œâ”€â”€ app/
â”‚   â”‚   â”‚   â”‚   â”œâ”€â”€ api/
â”‚   â”‚   â”‚   â”‚   â”œâ”€â”€ agents/
â”‚   â”‚   â”‚   â”‚   â”œâ”€â”€ services/
â”‚   â”‚   â”‚   â”‚   â”œâ”€â”€ models/
â”‚   â”‚   â”‚   â”‚   â”œâ”€â”€ schemas/
â”‚   â”‚   â”‚   â”‚   â”œâ”€â”€ core/
â”‚   â”‚   â”‚   â”‚   â””â”€â”€ db/
â”‚   â”‚   â”‚   â””â”€â”€ tests/
â”‚   â”‚   â””â”€â”€ agent-network/
â”‚   â”‚
â”‚   â””â”€â”€ scholarship-services/
â”‚       â”œâ”€â”€ frontend/
â”‚       â”œâ”€â”€ backend/
â”‚       â”‚   â”œâ”€â”€ app/
â”‚       â”‚   â”‚   â”œâ”€â”€ api/
â”‚       â”‚   â”‚   â”œâ”€â”€ agents/
â”‚       â”‚   â”‚   â”œâ”€â”€ services/
â”‚       â”‚   â”‚   â”œâ”€â”€ models/
â”‚       â”‚   â”‚   â”œâ”€â”€ schemas/
â”‚       â”‚   â”‚   â”œâ”€â”€ core/
â”‚       â”‚   â”‚   â””â”€â”€ db/
â”‚       â”‚   â””â”€â”€ tests/
â”‚       â””â”€â”€ agent-network/
â”‚
â”œâ”€â”€ shared/
â”‚   â”œâ”€â”€ schemas/
â”‚   â””â”€â”€ common/
â”œâ”€â”€ docs/
â”‚   â”œâ”€â”€ architecture/
â”‚   â”œâ”€â”€ requirements/
â”‚   â”œâ”€â”€ api/
â”‚   â”œâ”€â”€ security/
â”‚   â””â”€â”€ research/
â”œâ”€â”€ docker-compose.yml
â”œâ”€â”€ .env.example
â”œâ”€â”€ .gitignore
â””â”€â”€ README.md
```

The source repository is a monorepo for development convenience. The Citizen Portal and Scholarship Services must remain independently deployable and must not depend on sharing a single runtime process.

---

## 14. Development roadmap

| Phase | Deliverable |
|---|---|
| 1 | Repository foundation and project documentation |
| 2 | HLD, LLD, data model and architecture review |
| 3 | Verify official challenge specification and reference runtime |
| 4 | Citizen Portal frontend and backend foundation |
| 5 | Scholarship Services frontend and backend foundation |
| 6 | Official scholarship catalogue and verification workflow |
| 7 | Hybrid retrieval and deterministic eligibility engine |
| 8 | Agent manifests, network definitions and browser runtime integration |
| 9 | Cross-network discovery, consent and interoperability tests |
| 10 | Security, reliability and multilingual testing |
| 11 | Independent deployment and public demonstration |

Each phase should be reviewed before implementation proceeds to the next.

---

## 15. Development principles

- Official-source-first scholarship information.
- Explainable, deterministic eligibility decisions.
- Progressive collection of student information.
- Explicit consent for external sharing.
- Independent agent-network deployments.
- Standards-based interoperability.
- No fabricated scholarship details.
- Clear separation between LLM explanations and rule-engine decisions.
- Testable, documented and maintainable components.

---

## 16. Official references

Use the official challenge repository and its current documentation as the source of truth for protocol details, required artefacts, validators and runtime integration:

- [Cognizant AI Labs â€” Agentic Web repository](https://github.com/cognizant-ai-labs/agentic-web)
- [National Scholarship Portal](https://scholarships.gov.in/)
- [Digital Gujarat](https://www.digitalgujarat.gov.in/)

Before implementation, the verified challenge profile/version (`MVP Profile 0.3`), pinned specification commit (`b33d11b22326668f030ab7496083980b0b6fc5db`), reference runtime details, and validator commands have been recorded in [docs/architecture/agentic-web-conformance.md](docs/architecture/agentic-web-conformance.md). Re-verify against upstream before final submission.

---

## CivicBridge

**Connecting Students with Scholarships Through an Open Network of Intelligent AI Agents.**

Built to make educational opportunities easier to discover, understand and access.
