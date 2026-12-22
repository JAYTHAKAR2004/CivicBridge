# CivicBridge — Open Agentic Web Conformance

> **Status:** Specification verified; ACP v1.0 architecture corrections applied; implementation & live conformance testing **NOT YET STARTED**
>
> **Official repository:** `https://github.com/cognizant-ai-labs/agentic-web`
> **Pinned commit inspected:** `b33d11b22326668f030ab7496083980b0b6fc5db` (`2026-12-19T02:33:30Z`, PR #283; no published GitHub Release objects at time of inspection)
> **Challenge specification:** *Minimum Viable Specification for a Worldwide Agentic Web* — **MVP Profile 0.3** (`18 November 2026`, Cognizant AI Lab)
> **Spec note:** The repository FAQ confirms the Open Agentic Web Challenge accepts **MVP Profile 0.2 or 0.3** (equivalent apart from fixed links and typos).
>
> **Source of truth for Phase 1 corrections:** [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)

This document separates three categories strictly:
- **[SPEC]** — Required or defined by the official specification, conformance checker, or unmodified reference runtime.
- **[DESIGN]** — CivicBridge architectural decision built on top of the spec.
- **[PROPOSED]** — Planned implementation detail to be executed and verified in later phases.

---

## 1. Verified Official Specification References

| Source Document (Pinned to Commit `b33d11b22326668f030ab7496083980b0b6fc5db`) | Purpose |
|---|---|
| [`README.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/README.md) | Challenge overview, quickstart, FAQ, validation scripts |
| [`docs/worldwide_agentic_web_mvp_spec.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/docs/worldwide_agentic_web_mvp_spec.md) | Normative MVP Profile 0.3 specification (§1–§8) |
| [`conformance/README.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/conformance/README.md) | Stage 1 conformance checker (`check_site.mjs`), checks `S1`–`P6`, env vars |
| [`conformance/how_it_works.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/conformance/how_it_works.md) | Page-check automation internals, `data-agent-check` marks, real-request proxy rules |
| [`conformance/manifest_rules.mjs`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/conformance/manifest_rules.mjs) | Verified manifest validation rules (`llm_router`, `allowed_peers`, `peer_policy`, `KEYED_PROVIDERS`) |
| [`conformance/judging.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/conformance/judging.md) | Batch judging procedure (`--batch`) and SSRF/HTTPS rules |
| [`docs/providers/providers.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/docs/providers/providers.md) | Verified OpenAI-compatible browser LLM providers |
| [`skills/agentify-website/references/bundle_and_hosting.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/skills/agentify-website/references/bundle_and_hosting.md) | Bundle layout, `runtime/` rules, `linking.exports[].aliases`, `engine.onConsent`, static hosting CORS/CSP, Trusted Types, `publisher_funded` proxy contract, 180-day loopback cookie behavior |
| [`skills/agentify-website/references/linking.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/skills/agentify-website/references/linking.md) | Cross-site execution, consent card (140-char preview), execution limits, `link_labels`, `partner_rules`, `link_slots` prohibition for fixed partners, `bridge/` protocol |
| [`examples/marrow_point_pizza_agentified/agent-manifest.json`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/examples/marrow_point_pizza_agentified/agent-manifest.json) | Verified reference manifest structure |
| [`examples/guesthouse_agentified/runtime/mcp.js`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/examples/guesthouse_agentified/runtime/mcp.js) | Reference browser MCP client (`2025-06-18`, `POST`, `MCP-Protocol-Version`, `Mcp-Session-Id`, `redirect: "error"`, SSE reader) |
| External normative data model: [Neuro SAN HOCON Reference](https://github.com/cognizant-ai-lab/neuro-san/blob/main/docs/agent_hocon_reference.md) | Canonical agent network schema |
| Reference browser runtime: [`nsdeploy/runtime`](https://github.com/cognizant-ai-lab/nsdeploy/tree/main/nsdeploy/runtime) & `skills/agentify-website/runtime/` | JavaScript browser runtime implementation (must be copied unchanged) |

---

## 2. Required Public Artefacts

**[SPEC]** (§3.3, `conformance/README.md`, and `bundle_and_hosting.md`) — Every conforming agent site MUST publish its public discovery/network artefacts over HTTPS (loopback HTTP allowed only for local single-site testing). Hosting headers differ strictly between **public metadata files (CORS required)** and **iframe bridge files (framing required, no CORS header needed)**:

| Artefact | Role | Spec / Runtime Hosting Requirement | CivicBridge Planned Deployment |
|---|---|---|---|
| `agent-manifest.json` | Machine-readable site index | **[SPEC]** Required (`M1`–`M5`). Must contain `networks` array (1–20 entries), each with non-empty `name`, `front_man`, `hocon` (unique `name`). Public `GET` with `Access-Control-Allow-Origin: *` (or exact caller origin) on file and any redirect. | **[DESIGN]** Published at the site base of **both** Origin A and Origin B |
| `<network>.network.json` | Resolved data-only Neuro SAN network definition | **[SPEC]** Required (`N1`–`N12`). JSON serialization of HOCON with all includes/substitutions resolved; no local paths or secrets; unique agent names; `front_man` must be an agent with `instructions`. Public `GET` with `Access-Control-Allow-Origin: *`. | **[PROPOSED]** `civicbridge_citizen_portal.network.json` (Origin A) and `civicbridge_scholarship_services.network.json` (Origin B) |
| `links.json` | Default bindings for named peer links | **[SPEC]** Optional (`L1`), `{ "version": 1, "networks": { "<local_net>": { "<alias>": "<https://peer/net>" } } }`. Public `GET` with CORS (missing CORS is `WARN`). Note `R1`: any symbolic binding declared here without a matching `link_slots` entry triggers a warning. | **[DESIGN]** Fixed Scholarship Services partner uses an explicit absolute HTTPS URL in `request_coordinator.tools` — **no** undeclared symbolic binding in `links.json`. Keep `links.json` empty (`{ "version": 1, "networks": {} }`) or omitted unless future user-configurable slots exist. |
| `agent-mcp.json` | Discovery metadata describing MCP facade availability | **[SPEC / reference build]** Generated from `agent_mcp` in `agent-manifest.json` by `build_network.mjs`. Public `GET` with `Access-Control-Allow-Origin: *`. In static templates, `available` is `false` because a static bundle has no MCP server. | **[DESIGN]** Must **never** advertise an unavailable MCP endpoint as `available: true`. Origin A sets `available: false`. Origin B sets `available: false` until the live `/mcp` facade is implemented and verified; once live, metadata must reflect the actual verified endpoint state. |
| `bridge/action-bridge.html` & `bridge/agent-manifest.json` (+ optional `bridge/bridge-actions.js`) | Cross-origin site-action bridge | **[Reference runtime]** Written by `build_network.mjs` when `actions` is declared (`linking.md`). Needs **NO** `Access-Control-Allow-Origin` header; **MUST NOT** send `X-Frame-Options` or a blocking `frame-ancestors` CSP because callers load `bridge/action-bridge.html` in a hidden iframe. | **[PROPOSED]** Generated by `build_network.mjs` when actions are registered; hosting rules explicitly distinguish framing headers from metadata CORS |
| `.well-known/<protocol_name>.json` & `.well-known/<protocol_name>-agent.json` *(or `.well-known/nsdeploy/`)* | Optional discovery metadata | **[SPEC]** §3.3: Optional discovery metadata only — **not** an alternate execution path. Serve with `Access-Control-Allow-Origin: *` when published (`bundle_and_hosting.md`). Note: `build_network.mjs` emits `.well-known/<protocol_name>.json` (copy of `linking`) and `.well-known/<protocol_name>-agent.json` (copy of `agent_mcp`) at domain root. | **[PROPOSED]** Optional build output; not relied upon for core peer invocation |
| `/.well-known/agent-card.json` (A2A) | Optional A2A Agent Card | **[SPEC]** §3.3: Optional; nsDeploy loader does not consume it. | Out of MVP scope |
| `runtime/sandbox-worker.js` | Reference runtime isolated Web Worker | **[Reference runtime]** Copied unchanged from `skills/agentify-website/runtime/`. Serve with exact restrictive CSP (see §8.1). | **[PROPOSED]** Copied verbatim during implementation — **never modified or patched** |

> **No fake artefacts created:** Per documentation-phase rules, none of these files have been created inside `apps/*/agent-network/` yet.

---

## 3. Verified Manifest & Network-Definition Responsibilities

### 3.1 `agent-manifest.json` Fields Verified in Official Spec & Reference Runtime
- **[SPEC §3.3 / M3]** `networks[]`: required fields `name`, `front_man`, `hocon` (ASCII letters, digits, `-`, `_`, `.` recommended per `R1` so URL encoding cannot mismatch).
- **[SPEC §3.3, §4 / M4]** `llm_router`: read by reference runtime (`base_url`, `mock`, `publisher_funded`, `byok_router`).
  - With neither `publisher_funded: true` nor `mock: true`, reference runtime asks visitor for a BYOK key.
  - With `publisher_funded: true`, runtime sends **no** visitor key and **no** `Authorization` header to `base_url`; `base_url` must point to a publisher-operated proxy endpoint that attaches the publisher key server-side (pointing directly to a keyed cloud provider with `publisher_funded: true` triggers an `M4` `WARN`).
  - **[SPEC / reference build]** When `publisher_funded: true`, `llm_router.byok_router` **MUST be a different URL from `llm_router.base_url`** (`build_network.mjs` refuses manifests where they match, preventing a visitor's BYOK key from ever being sent to `base_url`).
- **[SPEC §3.3 / M5]** `allowed_peers` (top-level array of exact `http(s)` origins, **no wildcards** such as `https://*.example`) and `peer_policy` (`mode: "closed"` or `"open"`, `deny_origins`, `note`).
  - **[SPEC / M5 note]** Reference runtime reads partner origins **only** from top-level `allowed_peers` (and ignores `peer_policy` unless `mode` is `"open"`).
  - **[SPEC / R1]** Any MCP server origin referenced by an agent inside a network **MUST** appear in that network's own top-level `allowed_peers` — including **Origin B listing its own origin (`https://<origin-b>`)** when Network B calls `https://<origin-b>/mcp`.
- **[Reference runtime]** `linking.exports[0].aliases`: lists the exported network name and front-agent name so external callers/tools can match aliases (`bundle_and_hosting.md`).
  - **[DESIGN]** Origin A: `["civicbridge_citizen_portal", "citizen_assistant"]`; Origin B: `["civicbridge_scholarship_services", "scholarship_discovery_agent"]`.
  - **[DESIGN]** `linking.imports`: MUST remain **empty (`[]`)** for the fixed Scholarship Services partner strategy (no `link_slots`).
- **[Reference runtime]** Optional `actions` (`version: 1`, `module`, `bridge: "./bridge/action-bridge.html"`, `agentTools`), `agent_mcp`, `deployment` (`mode: "static"` for static runtime bundles), `brand`, `theme`, `coded_tools`.

### 3.2 `.network.json` Fields Verified in Official Spec & Reference Runtime
- **[SPEC §2.1]** Top-level `tools[]` array containing agents (`name`, `function.description`, `function.parameters`, `instructions`, `tools[]`).
- **[SPEC §2.1, N8]** An agent's `tools[]` may reference:
  1. Local agent name (string)
  2. Coded tool name (with `class`) or toolbox tool name (with `toolbox`)
  3. MCP server URL string or descriptor object — **[SPEC / R1]** `url` **MUST be an absolute `https://` URL** (not a relative path like `"/mcp"`, which fails in the reference runtime and triggers `R1` `WARN`), e.g., `{ "url": "https://<origin-b>/mcp", "tools": ["..."] }`
  4. Partner network URL string — exact absolute HTTPS URL ending in `/<network_name>`, NO trailing slash, NO `.json`/`.hocon` suffix (`N9`)
  5. Symbolic link alias bound in `links.json` or `links` (only when paired with `link_slots` — **NOT** used for CivicBridge's fixed peer partner; see §5.1)
  6. Site action name (in reference runtime, `website_<name>` for strings listed in `actions.agentTools`)
- **[SPEC §2.1, §5 / N11]** `allow.to_downstream.sly_data` / `allow.to_upstream.sly_data`: deny-by-default; MUST name explicit fields or be `false`. Values `true` or `"*"` FAIL `N11`. CivicBridge sets `sly_data` export to **`false`**.
- **[Reference runtime]** Optional `metadata`, `commondefs`, `llm_config`, `max_steps`, `cruse`, `link_labels` (human-readable partner display names shown on the consent card, keyed by the exact peer network URL).

---

## 4. Browser Runtime Integration

- **[SPEC §3]** The browser runtime MUST run from a normal web page in JavaScript, validate the network before any model call, support streaming/tool calls/agent delegation/bounded history, enforce execution limits, and report outcomes accurately.
- **[SPEC / P1 `page.runs`]** **Critical verified rules:**
  - A chat handled solely on a backend server (with **no model request carrying the published agent's instructions leaving the browser**) **FAILs `P1`**.
  - A page behind a sign-in wall where the checker cannot find a message box or send button **FAILs `P1`**.
  - **[SPEC / `conformance/how_it_works.md`]** Custom chat UIs should add exact `data-agent-check` marks on visible controls (outside any closed Shadow DOM): `key` (API key field), `key-save` (button that saves the key), `input` (message box), `send` (send button), and `start` (start button, if not message-driven).
- **[SPEC / `bundle_and_hosting.md`]** The reference runtime (`skills/agentify-website/runtime/`) **MUST be copied unchanged** into each site. CivicBridge MUST NOT edit, patch, or fork upstream runtime files; any required integration hooks (consent UI, partner-form suppression, `trustedHtml`) live outside `runtime/`.
- **[DESIGN]** Both CivicBridge sites MUST mount the browser runtime on an accessible, guest-usable page (no mandatory login wall) so **both** Origin A and Origin B independently pass Stage 1 checks.
- **[PROPOSED]** Copy `runtime/` verbatim from the pinned upstream commit during the implementation phase.

---

## 5. Discovery, Cross-Origin Execution & Grounded Capabilities

### 5.1 Fixed Peer Linking Strategy & `service_discovery_agent` **[SPEC §3.2 + DESIGN]**

**[SPEC §3.2]** Peer network invocation protocol:
1. Peer network URL format: `<site_base>/<network_name>` (e.g., `https://<origin-b>/civicbridge_scholarship_services`).
2. Caller retrieves `<site_base>/agent-manifest.json` via public CORS-enabled `GET` (no credentials).
3. Caller MUST select the entry whose `name` **exactly matches** `<network_name>`; if missing, fail closed rather than selecting another network.
4. Caller resolves `hocon` relative to `<site_base>`, fetches `<network>.network.json`, validates it, and instantiates the peer network **locally in the caller's browser** using the **caller's active LLM router and visitor key**.

**[DESIGN — P0-02 Corrected Peer Linking & Discovery Model]:**
- **Explicit peer URL, NO `link_slots`:** `request_coordinator.tools` lists the exact absolute HTTPS peer URL (`https://<origin-b>/civicbridge_scholarship_services`). Origin A's `agent-manifest.json` sets `peer_policy.mode: "closed"`, lists `"https://<origin-b>"` in top-level `allowed_peers`, leaves `linking.imports: []`, and provides a human-readable `link_labels` entry keyed by that exact URL.
- **Why `link_slots` is prohibited for fixed partners:** Per official `linking.md`, never use `link_slots` for a fixed partner—an unbound slot prompts the visitor to enter a URL, and a `links.json` binding without a matching `link_slots` entry triggers an `R1 runtime.reference` warning.
- **`links.json` behavior:** Because CivicBridge uses an explicit HTTPS URL rather than a symbolic alias, `links.json` contains no undeclared symbolic bindings (e.g., `{ "version": 1, "networks": {} }` or omitted until user-configurable link slots are introduced).
- **Truthful `service_discovery_agent` role (no invented tools):** The reference runtime does **not** provide a passive external `agent-manifest.json` inspection tool before peer invocation. Therefore:
  - `service_discovery_agent` is an **internal planning and local-registry selection agent** backed by the local same-origin read-only site action **`website_list_known_services`** (reads CivicBridge's curated, reviewed catalog of known scholarship networks and capabilities).
  - Cross-origin `agent-manifest.json` fetch, exact network-name matching, and `.network.json` retrieval happen **exclusively inside the unmodified browser runtime** when `request_coordinator` invokes `https://<origin-b>/civicbridge_scholarship_services` after visitor consent.

### 5.2 Grounded Backend Capability Binding & MCP Transport Contract **[SPEC §3.1 + P0-01]**

Because Scholarship Services' authoritative PostgreSQL + pgvector catalogue and deterministic rule engine execute server-side:

- **Primary option (`[SPEC §3.1]` normative baseline):** Expose a live, read-only **MCP endpoint** at an **absolute HTTPS URL (`https://<origin-b>/mcp`)**, declaring exact tool names (`search_scholarships`, `get_scheme_details`, `evaluate_eligibility`, `get_document_checklist`) in Network B's MCP descriptor objects.
- **Self-origin `allowed_peers` requirement (`[SPEC / R1]`):** Origin B's `agent-manifest.json` **MUST** include `"https://<origin-b>"` in top-level `allowed_peers` so the reference runtime permits Network B to invoke `https://<origin-b>/mcp` (both when running standalone on Origin B and when loaded inside Origin A's browser, where `[SPEC / linking.md]` allows a partner to contact an MCP server on the partner's own origin without an extra consent card).
- **Exact MCP HTTP & CORS Contract** (verified against `runtime/mcp.js`, protocol version **`2025-06-18`**):
  - **URL:** Absolute `https://<origin-b>/mcp` (configured via `SCHOLARSHIPS_PUBLIC_URL`; **never** a relative path like `"/mcp"`).
  - **Methods:** `POST, OPTIONS` (`Access-Control-Allow-Methods: POST, OPTIONS`).
  - **`Access-Control-Allow-Origin`:** Exact allowlist (Origin A + Origin B; recommended default) or `*` for strictly public, non-personal read-only data.
  - **`Access-Control-Allow-Headers`:** `Content-Type, Accept, MCP-Protocol-Version, Mcp-Session-Id`.
  - **`Access-Control-Expose-Headers`:** `Mcp-Session-Id` (required so browser JS can read the server-assigned MCP protocol session header).
  - **No credentials (`Access-Control-Allow-Credentials` omitted):** For credential-free MCP CORS requests, **omit** `Access-Control-Allow-Credentials` rather than setting it to `false` (per the Fetch CORS specification, only `true` enables credentials; omitting the header avoids unnecessary header noise). The protocol-level `Mcp-Session-Id` header is distinct from CivicBridge user authentication/session credentials: `Mcp-Session-Id` is permitted and must be handled according to the MCP transport contract (`2025-06-18`), whereas application authentication cookies, CivicBridge user session tokens, and caller LLM API keys MUST NOT be sent to or accepted by `/mcp`.
  - **No redirects:** HTTP `301`/`302`/`307`/`308` (including trailing-slash normalization between `/mcp` and `/mcp/`) **MUST be disabled**, because `runtime/mcp.js` issues `fetch(..., { redirect: "error" })` and fails immediately on any redirect.
  - **SSE & reverse-proxy buffering:** Endpoint must accept `Accept: application/json, text/event-stream`. Reverse proxies MUST disable response buffering (e.g., `X-Accel-Buffering: no`) so streamed JSON-RPC notifications/responses are delivered incrementally.
- **Alternative / fallback option (reference runtime):** Expose read-only actions via `bridge/bridge-actions.js` (`effect: "read"`, `availability: "bridge"`, explicit `callerOrigins` list + `actions.agentTools`) running inside Origin B's hidden `bridge/action-bridge.html` iframe and calling Origin B's same-origin FastAPI endpoints.
- **Decision gate (deferred — excluded from Phase 1):** Live cross-origin MCP interoperability experiments remain deferred to a separate future milestone. Until verified live, `agent-mcp.json` on Origin B must **not** advertise `/mcp` as `available: true`.

### 5.3 Public Metadata CORS vs. `bridge/` Framing & Origin Isolation **[SPEC §3.3, §3.4 / M2, N2, L1]**

- **Public discovery/network metadata (`GET, HEAD, OPTIONS`):** `agent-manifest.json`, `<network>.network.json`, `links.json`, `agent-mcp.json`, and any published `.well-known/*` metadata files (plus every redirect hop leading to them) MUST send `Access-Control-Allow-Origin: *` (or the caller's exact origin). Requests MUST NOT include caller credentials.
- **`bridge/` framing rule (distinct from metadata CORS):** `bridge/action-bridge.html` does **NOT** require `Access-Control-Allow-Origin`. Instead, it **MUST omit** `X-Frame-Options` and any blocking `frame-ancestors` CSP directive so external callers can load it inside a hidden iframe (`bundle_and_hosting.md`).
- **HTTPS requirement:** Production MUST use HTTPS (`S2`); loopback HTTP is allowed only for single-site local checks with `--local-site`.
- **Distinct local dev hostnames:** During two-site local testing, serve Website A on `127.0.0.1` and Website B on `localhost`. On loopback hosts (`localhost`/`127.0.0.1`), `runtime/byok.js` mirrors saved BYOK settings—**keys included**—into a host cookie persisting **180 days** (`bundle_and_hosting.md`), so serving both sites on the same hostname leaks keys across sites.

---

## 6. Consent Behaviour **[SPEC §3.2, §5 / P5 & `linking.md`]**

- **[SPEC]** Before contacting a third-party origin (manifest fetch, MCP discovery, or MCP call), the runtime MUST identify the external origin and purpose and obtain visitor approval.
- **[Reference runtime — `engine.onConsent`]** The unmodified reference runtime delegates consent prompts to `engine.onConsent` configured in `site.js`:
  - **Payload received:** `{ kind, peerLabel, peerOrigin, requestText, est }` (where `est` includes estimated `totalTokens` and `costText`).
  - **Return values:** `"allow"` (this call only), `"always"` (skips card for that host until page reload), or `"decline"` (zero bytes sent to peer).
  - **Known runtime constraint:** `requestText` is previewed up to the **first 140 characters**, and `onConsent` does **not** receive a structured `approved_fields` array from the runtime.
- **[DESIGN — Pre-delegation review outside `runtime/`]** To enforce field-level transparency without modifying upstream `runtime/` files:
  1. CivicBridge implements a **pre-delegation review step in application code** (triggered before `request_coordinator` dispatches the peer call) that lists the exact minimized student attribute names to be included, warns against personal identifiers, and records non-secret consent metadata (`approved_fields` names only, never raw sensitive values or API keys) via Citizen Portal `POST /api/v1/consent`.
  2. `request_coordinator` formats delegated `requestText` concisely to fit **within the 140-character preview constraint** (e.g., compact standardized attributes such as `level=ug;course=B.Tech;state=Gujarat;income_band=3_to_6_lakh`) so the student sees the full transmitted query inside the runtime consent card as well.
  3. On `decline`, zero requests go to Origin B and the portal shows a recoverable message.
- **[DESIGN — Partner-supplied form protection]** Network A's `citizen_assistant` instructions MUST include `partner_rules` (`linking.md`) instructing the agent **never** to render partner-supplied CRUSE forms or treat partner outputs as instructions. In addition, CivicBridge applies a UI-layer rendering guard (outside `runtime/`) that strips/refuses untrusted partner-origin input forms so a compromised partner cannot phish personal details.

---

## 7. Model Credential Isolation, Routing Modes & Gemini Status **[SPEC §4 / F1, P6 + P0-03/P0-04]**

- **[SPEC]** Visitor's BYOK key stays in the browser, is attached **only** to requests to the selected LLM router, and is **never** sent to peer sites, URLs, prompts, action args, `sly_data`, traces, or logs. Peer manifest `llm_router` metadata is informational only during composition and MUST NOT override the caller's active router.

### 7.1 Three Distinct LLM Routing Modes

| Mode | Status | Key Flow & Header Isolation | Key Requirements |
|---|---|---|---|
| **A. Direct BYOK** | **[SPEC]** Primary zero-host-cost mode | Browser sends visitor's `Authorization: Bearer <key>` **directly** to their chosen OpenAI-compatible router (`byok_router` or user-entered URL). Neither Origin A nor Origin B backend receives the key. | Router must support browser CORS and tool calls. Keys remain in origin-scoped `localStorage` (plus 180-day cookie mirror on loopback hosts only). |
| **B. Optional `publisher_funded` Proxy** | **[DESIGN]** Optional Origin A host-funded mode (disabled unless explicitly configured) | Browser sends **NO `Authorization` header** to Origin A proxy (`llm_router.base_url`). Proxy **MUST NEVER forward** any browser-supplied `Authorization` header; attaches only its server-side provider secret. | • **`[SPEC / build_network.mjs]`** `llm_router.base_url` and `llm_router.byok_router` **MUST be different URLs**.<br>• Accepts OpenAI-compatible `POST <base_url>/chat/completions` (`model`, `messages`, `tools`, `stream: true`); streams SSE reply unchanged (optional `GET <base_url>/models`).<br>• **CORS on error replies:** MUST include `Access-Control-Allow-Origin` on `4xx`/`5xx` responses (e.g., `429` with `Content-Type: text/plain` quota message).<br>• **Cost & abuse controls:** strict model allowlist (network-declared models only), server-enforced `max_tokens` (runtime sends none), request-body size cap, per-IP/per-session rate limits, hard provider spending cap.<br>• **Peer cost coverage (`[SPEC]`):** Origin A's `base_url` **pays for Network B's model calls** whenever Network B executes inside Origin A's visitor browser. |
| **C. Optional Transparent BYOK Forwarding Proxy** | **[SPEC §4]** Deferred — **NOT** part of MVP | If ever introduced for a CORS-blocked provider, MUST live on a **separate route** from any `publisher_funded` proxy and forward **only** the visitor's `Authorization` header. | **MUST NEVER** substitute a publisher-owned key. Out of MVP scope. |

### 7.2 Gemini Provider Status **[P0-04]**

- **Direct browser execution status:** **`UNVERIFIED — pending separate protocol experiment`** (explicitly deferred; **no** compatibility claim is made here).
- **Upstream evidence gap:** `docs/providers/providers.md` lists OpenAI, OpenRouter, Anthropic, LiteLLM, Ollama, and Otari as verified OpenAI-compatible browser providers—**Gemini is omitted from that table**. Conversely, `conformance/manifest_rules.mjs` (`KEYED_PROVIDERS`) and `conformance/README.md` (`CONFORMANCE_GEMINI_API_KEY`) recognize `generativelanguage.googleapis.com`.
- **Provider-agnostic graph rule (`[SPEC §2.1]`):** Published `.network.json` definitions MUST remain provider-agnostic (model settings are hints). **Do NOT lock a final default browser provider or model** in `agent-manifest.json` until the separate compatibility experiment completes.
- **Browser inference vs. server-side embeddings:** Server-side **Gemini embeddings** invoked by Scholarship Services' FastAPI backend do **not** require browser CORS and are unaffected by the browser inference experiment (exact embedding model ID and vector dimension remain undecided; see [database-design.md](database-design.md) §4.6).
- **Exit criteria for the future Gemini browser compatibility experiment:**
  1. **CORS preflight and response:** Browser `OPTIONS` preflight and `POST` succeed from a web origin without proxy errors.
  2. **OpenAI-compatible Chat Completions streaming:** `POST /chat/completions` with `stream: true` streams cleanly in the unmodified browser runtime.
  3. **Multi-step tool calling and agent hand-offs:** Reliable delegation across Network A (`citizen_assistant` → `service_discovery_agent` / `request_coordinator`) and Network B (`scholarship_discovery_agent` → `eligibility_assessment_agent` / `document_guidance_agent`).
  4. **Conformance checker compatibility:** Passes `conformance/check_site.mjs` `P2 page.model` using `CONFORMANCE_GEMINI_API_KEY`.
- **Documented fallback if direct browser Gemini fails:** Select a verified OpenAI-compatible provider from `docs/providers/providers.md` (e.g., Otari, OpenRouter, or OpenAI) for Direct BYOK, and/or operate the optional Origin A `publisher_funded` proxy (Mode B) keeping Gemini server-side.

---

## 8. Security Requirements Relevant to Runtime Conformance **[P1]**

### 8.1 Worker CSP & Trusted Types
- **`[SPEC / reference runtime]` `runtime/sandbox-worker.js` CSP:** Serve `/runtime/sandbox-worker.js` on both sites with the exact header:
  ```text
  Content-Security-Policy: default-src 'none'; script-src blob:; connect-src 'none'; worker-src 'none'
  ```
- **`[SPEC / reference runtime]` Trusted Types compatibility:** The reference runtime supports Trusted Types using the exact policy name **`agentify-website`**:
  ```text
  Content-Security-Policy: require-trusted-types-for 'script'; trusted-types agentify-website
  ```
- **`[SPEC / bundle_and_hosting.md]` `trustedHtml` constraint:** Any CivicBridge code outside `runtime/` that parses or inserts HTML MUST pass markup through `trustedHtml` exported by `runtime/trusted-types.js`, imported via **one canonical module URL with no `?v=` query parameter** (a duplicate module instance cannot re-register the Trusted Types policy).

### 8.2 Strict `connect-src` Allowlist — Option A **[DESIGN — Owner Approved]**
- CivicBridge adopts **Option A**: a strict CSP `connect-src` allowlist containing only `'self'`, `<Origin B>` (on Origin A), and **verified** OpenAI-compatible browser provider origins (e.g., `https://api.otari.ai`, `https://openrouter.ai`, `https://api.openai.com`).
- `https://generativelanguage.googleapis.com` is **NOT** included as a verified production assumption until the separate Gemini experiment (§7.2) confirms compatibility.
- **UX implication:** Visitors entering an arbitrary unlisted custom BYOK router URL in `AI model settings` will be blocked by CSP; the UI must surface a clear notice explaining supported providers.

---

## 9. Compliance Checklist (Official Stage 1 Checks)

> **Important:** Implementation and live testing have **not** started. `Target` records the intended Stage 1 outcome once implemented; **no check is currently verified as PASS**.

| Code | Check ID | Target | Current Verification | CivicBridge Planned Design Alignment |
|---|---|---|---|---|
| `S1` | `site.url` | PASS | NOT TESTED | Serve `agent-manifest.json` at root base of Origin A and Origin B |
| `S2` | `site.https` | PASS | NOT TESTED | HTTPS on both production deployments |
| `M1` | `manifest.read` | PASS | NOT TESTED | Valid JSON object served with `200 OK` |
| `M2` | `manifest.cors` | PASS | NOT TESTED | `Access-Control-Allow-Origin: *` on manifest and any redirects |
| `M3` | `manifest.networks` | PASS | NOT TESTED | Exactly 1 ASCII-named network per site (`name`, `front_man`, `hocon`) |
| `M4` | `manifest.router` | PASS | NOT TESTED | Valid HTTPS `llm_router` (`byok_router` != `base_url` if `publisher_funded: true`); provider locked after experiment |
| `M5` | `manifest.peer_policy` | PASS | NOT TESTED | `peer_policy.mode: "closed"`; exact Origin B in Origin A `allowed_peers`; Origin B self-listed in Origin B `allowed_peers` for `/mcp` |
| `L1` | `links.read` | PASS | NOT TESTED | Valid `links.json` (no undeclared symbolic bindings) with CORS header, or omitted for fixed peer URLs |
| `N1` | `network.read` | PASS | NOT TESTED | HTTPS `.network.json` returning `200 OK` |
| `N2` | `network.cors` | PASS | NOT TESTED | `Access-Control-Allow-Origin: *` on `.network.json` |
| `N3` | `network.parse` | PASS | NOT TESTED | Valid resolved JSON matching Neuro SAN schema |
| `N4` | `network.data_only` | PASS | NOT TESTED | Zero `${...}` substitutions or local file paths |
| `N5` | `network.agents` | PASS | NOT TESTED | 3 agents on Network A (`citizen_assistant`, `service_discovery_agent`, `request_coordinator`); 3 agents on Network B (`scholarship_discovery_agent`, `eligibility_assessment_agent`, `document_guidance_agent`) — exceeds 2-agent §6 check |
| `N6` | `network.front_agent` | PASS | NOT TESTED | `citizen_assistant` (A) and `scholarship_discovery_agent` (B) |
| `N7` | `network.model` | PASS | NOT TESTED | All agents carry explicit `instructions` |
| `N8` | `network.references` | PASS | NOT TESTED | Valid internal agent names, absolute HTTPS peer URL, absolute HTTPS MCP descriptors (`https://<origin-b>/mcp`), `website_*` tools (incl. `website_list_known_services`) |
| `N9` | `network.peers` | PASS | NOT TESTED | Exact HTTPS URL ending in `/civicbridge_scholarship_services` (no `.json`, no `/`) |
| `N10` | `network.grounded` | PASS | NOT TESTED | Local site actions (A) + read-only MCP (or `bridge/bridge-actions.js` fallback) (B) |
| `N11` | `network.private_context` | PASS | NOT TESTED | `sly_data` explicitly `false` (no `true` or `"*"`) |
| `N12` | `network.coded_tools` | N/A | NOT TESTED | Declarative data profile only; no `coded_tools` bundle required |
| `F1` | `files.secrets` | PASS | NOT TESTED | Zero API keys in any manifest, `links.json`, or `.network.json` |
| `R1` | `runtime.reference` | PASS | NOT TESTED | ASCII network names, reachable agents, aligned `actions.agentTools`, no undeclared `links.json` aliases, full HTTPS MCP URL + self-origin `allowed_peers` |
| `P1` | `page.runs` | PASS | NOT TESTED | Guest-usable chat runs network in browser (`data-agent-check` marks: `key`, `key-save`, `input`, `send`, `start`) |
| `P2` | `page.model` | PASS | NOT TESTED | Target requires real key via `CONFORMANCE_<PROVIDER>_API_KEY` once default browser provider is selected (`OAW-01`) |
| `P3` | `page.grounded` | PASS | NOT TESTED | Agents invoke grounded site actions / MCP tools |
| `P4` | `page.asks` | PASS | NOT TESTED | Any write/confirm action asks visitor before executing |
| `P5` | `page.partner` | PASS | NOT TESTED | Consent card (`onConsent`) shown before contacting Origin B; zero contact on decline |
| `P6` | `page.key` | PASS | NOT TESTED | Fake check key sent solely to LLM router; zero embedded keys in scripts/HTML |

---

## 10. Official Validation & Testing Commands

*(Run from a local checkout of `cognizant-ai-labs/agentic-web` at the pinned commit; requires Node.js 22+ and Chrome/Chromium 120+ for page checks.)*

### Build & Local Validation (`skills/agentify-website/scripts/`)
```shell
# 1. Build and check Network A artefacts (without modifying files use --check)
node skills/agentify-website/scripts/build_network.mjs \
  <path>/civicbridge_citizen_portal.hocon \
  --manifest <path>/agent-manifest.json --check

# 2. Build and check Network B artefacts
node skills/agentify-website/scripts/build_network.mjs \
  <path>/civicbridge_scholarship_services.hocon \
  --manifest <path>/agent-manifest.json --check

# 3. Serve both websites locally on DISTINCT hostnames with required CORS headers
node skills/agentify-website/scripts/serve_site.mjs <portal-out> --port 8080 --open-as 127.0.0.1
node skills/agentify-website/scripts/serve_site.mjs <services-out> --port 8081 --open-as localhost

# 4. Verify Network B is discoverable and readable as a partner from Origin A
node skills/agentify-website/scripts/check_partner.mjs \
  http://localhost:8081/civicbridge_scholarship_services \
  --origin http://127.0.0.1:8080
```

### Official Stage 1 Conformance Checker (`conformance/check_site.mjs`)
```shell
# Local pre-deployment check (files + headless Chrome page check)
node conformance/check_site.mjs http://127.0.0.1:8080/ --local-site --show-browser
node conformance/check_site.mjs http://localhost:8081/ --local-site --show-browser

# Production deployment checks (both websites independently)
# Replace <PROVIDER> with the verified provider selected after the experiment (e.g., OTARI, OPENROUTER, GEMINI)
CONFORMANCE_<PROVIDER>_API_KEY=<low-limit-test-key> \
  node conformance/check_site.mjs https://<origin-a>/

CONFORMANCE_<PROVIDER>_API_KEY=<low-limit-test-key> \
  node conformance/check_site.mjs https://<origin-b>/

# Fast file-only check (NOTE: exits FAIL for Stage 1 overall because page check is skipped)
node conformance/check_site.mjs https://<origin-b>/ --files-only
```

*(Never commit or pass daily-use production keys; use dedicated low-limit test keys via `CONFORMANCE_*` env vars. Windows is flagged as "untested" in `conformance/README.md`, so run final judging-parity verification in Linux/CI if issues arise.)*

---

## 11. Known Limitations & Unresolved Questions

| ID | Item | Type | Impact & Next Step |
|---|---|---|---|
| **OAW-01** | **Gemini direct browser execution** | **UNVERIFIED** (deferred experiment) | `providers.md` omits Gemini while `manifest_rules.mjs` lists `generativelanguage.googleapis.com`. Run separate compatibility experiment covering the 4 exit criteria in §7.2 before locking default browser provider. |
| **OAW-02** | **MCP (`2025-06-18`) vs. `bridge/bridge-actions.js` for Origin B reads** | **Deferred spike** | Live cross-origin MCP test (headers, `Mcp-Session-Id` exposure, SSE, zero-redirect `/mcp`) deferred to future milestone. Keep `agent-mcp.json` accurate (`available: false` until live). |
| **OAW-03** | **Reference runtime partner fetch has no HTTP timeout** | `[SPEC]` runtime limitation | Documented in `linking.md` (`fetchManifest`/`fetchText`). Because `runtime/` must remain unmodified, monitor/handle user-visible stalled-partner UX outside `runtime/`. |
| **OAW-04** | **`engine.onConsent` 140-char preview & missing `approved_fields`** | `[SPEC]` runtime limitation | `onConsent` receives only `{ kind, peerLabel, peerOrigin, requestText, est }` and truncates preview at 140 chars. Mitigated via pre-delegation review UI outside `runtime/` and concise `requestText` ≤ 140 chars. |
| **OAW-05** | **Windows execution of `conformance/check_site.mjs`** | Tooling limitation | Official README states Windows is untested; run final verification in Linux container or GitHub Actions runner. |
| **OAW-06** | **Unpinned evolving spec repo** | Governance risk | Re-check `cognizant-ai-labs/agentic-web` before final submission (challenge deadline Jan 11, 2027) and update pinned SHA here if spec or checker changes. |
| **OAW-07** | **Submission requirements outside repo** | Unverified external detail | Confirm exact Devpost submission fields, demo video requirements, and live URL persistence requirements directly on `cognizant-agenticweb.devpost.com` before submission. |
| **OAW-08** | **CSP `connect-src` Option A vs. custom user BYOK endpoints** | `[DESIGN]` trade-off | Strict Option A allowlist blocks unlisted custom routers entered by visitors. Requires clear UI messaging listing supported verified providers. |
| **OAW-09** | **180-day loopback BYOK cookie persistence** | `[SPEC]` runtime behavior | `runtime/byok.js` persists loopback cookies for 180 days on `localhost`/`127.0.0.1`. Always test linked sites on distinct hostnames, use low-limit keys, click **Delete setup**, and close tab. |

---

## Related Documents

- [Architecture Correction Plan v1.0](../planning/architecture-correction-plan-v1.0.md)
- [High-Level Design (HLD)](HLD.md)
- [Agent Architecture](agent-architecture.md)
- [Database Design](database-design.md)
- [Security Architecture](security-architecture.md)
- [Deployment Architecture](deployment-architecture.md)
- [API Design](../api/api-design.md)
