# CivicBridge — Open Agentic Web Conformance

> **Status:** Specification verified; implementation & live conformance testing **NOT YET STARTED**  
> **Official repository:** `https://github.com/cognizant-ai-labs/agentic-web`  
> **Pinned commit inspected:** `b33d11b22326668f030ab7496083980b0b6fc5db` (`2026-12-19T02:33:30Z`, PR #283; no published GitHub Release objects at time of inspection)  
> **Challenge specification:** *Minimum Viable Specification for a Worldwide Agentic Web* — **MVP Profile 0.3** (`18 November 2026`, Cognizant AI Lab)  
> **Spec note:** The repository FAQ confirms the Open Agentic Web Challenge accepts **MVP Profile 0.2 or 0.3** (equivalent apart from fixed links and typos).

This document separates three categories strictly:
- **[SPEC]** — Required or defined by the official specification / reference conformance checker.
- **[DESIGN]** — CivicBridge architectural decision built on top of the spec.
- **[PROPOSED]** — Planned implementation detail to be executed and verified in later phases.

---

## 1. Verified Official Specification References

| Source Document (Pinned to Commit `b33d11b22326668f030ab7496083980b0b6fc5db`) | Purpose |
|---|---|
| [`README.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/README.md) | Challenge overview, quickstart, FAQ, validation scripts |
| [`docs/worldwide_agentic_web_mvp_spec.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/docs/worldwide_agentic_web_mvp_spec.md) | Normative MVP Profile 0.3 specification (§1–§8) |
| [`conformance/README.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/conformance/README.md) | Stage 1 conformance checker (`check_site.mjs`), checks `S1`–`P6`, env vars |
| [`conformance/manifest_rules.mjs`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/conformance/manifest_rules.mjs) | Verified manifest validation rules (`llm_router`, `allowed_peers`, `peer_policy`, `KEYED_PROVIDERS`) |
| [`conformance/judging.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/conformance/judging.md) | Batch judging procedure (`--batch`) and SSRF/HTTPS rules |
| [`docs/providers/providers.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/docs/providers/providers.md) | Verified OpenAI-compatible browser LLM providers |
| [`skills/agentify-website/references/linking.md`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/skills/agentify-website/references/linking.md) | Cross-site execution, consent card, execution limits, `bridge/` protocol |
| [`examples/marrow_point_pizza_agentified/agent-manifest.json`](https://github.com/cognizant-ai-labs/agentic-web/blob/b33d11b22326668f030ab7496083980b0b6fc5db/examples/marrow_point_pizza_agentified/agent-manifest.json) | Verified reference manifest structure |
| External normative data model: [Neuro SAN HOCON Reference](https://github.com/cognizant-ai-lab/neuro-san/blob/main/docs/agent_hocon_reference.md) | Canonical agent network schema |
| Reference browser runtime: [`nsdeploy/runtime`](https://github.com/cognizant-ai-lab/nsdeploy/tree/main/nsdeploy/runtime) & `skills/agentify-website/runtime/` | JavaScript browser runtime implementation |

---

## 2. Required Public Artefacts

**[SPEC]** (§3.3 & `conformance/README.md`) — Every conforming agent site MUST publish the following over HTTPS (loopback HTTP allowed only for local single-site testing) with `Access-Control-Allow-Origin: *` (or matching caller origin):

| Artefact | Role | Spec Requirement | CivicBridge Planned Deployment |
|---|---|---|---|
| `agent-manifest.json` | Machine-readable site index | Required (`M1`, `M2`, `M3`, `M4`, `M5`). Must contain `networks` array (1–20 entries), each with non-empty `name`, `front_man`, `hocon` (unique `name`). | **[DESIGN]** Published at the site base of **both** Origin A and Origin B |
| `<network>.network.json` | Resolved data-only Neuro SAN network definition | Required (`N1`–`N12`). JSON serialization of HOCON with all includes/substitutions resolved; no local paths or secrets; unique agent names; `front_man` must be an agent with `instructions`. | **[PROPOSED]** `civicbridge_citizen_portal.network.json` (Origin A) and `civicbridge_scholarship_services.network.json` (Origin B) |
| `links.json` | Default bindings for named peer links | Optional (`L1`), `{ "version": 1, "networks": { "<local_net>": { "<alias>": "<https://peer/net>" } } }`. Public GET with CORS (missing CORS is WARN). | **[DESIGN]** Origin A publishes binding for `civicbridge_scholarship_services` |
| `bridge/action-bridge.html` & `bridge/agent-manifest.json` (+ optional `bridge/bridge-actions.js`) | Cross-origin site-action bridge | Used by reference runtime when `actions` is declared in manifest (`linking.md`). | **[PROPOSED]** Generated by `build_network.mjs` when actions are registered |
| `.well-known/nsdeploy-agent.json` & `.well-known/nsdeploy.json` | Optional discovery metadata | **[SPEC]** §3.3: Optional metadata only — **not** an alternate execution path. | **[PROPOSED]** Optional build output; not relied on for core execution |
| `/.well-known/agent-card.json` (A2A) | Optional A2A Agent Card | **[SPEC]** §3.3: Optional; nsDeploy loader does not consume it. | Out of MVP scope |

> **No fake artefacts created:** Per documentation-phase rules, none of these files have been created inside `apps/*/agent-network/` yet.

---

## 3. Verified Manifest & Network-Definition Responsibilities

### 3.1 `agent-manifest.json` Fields Verified in Official Spec & Reference Runtime
- **[SPEC §3.3 / M3]** `networks[]`: required fields `name`, `front_man`, `hocon` (ASCII letters, digits, `-`, `_`, `.` recommended per `R1` so URL encoding cannot mismatch).
- **[SPEC §3.3, §4 / M4]** `llm_router`: read by reference runtime (`base_url`, `mock`, `publisher_funded`, `byok_router`).
  - With neither `publisher_funded: true` nor `mock: true`, reference runtime asks visitor for BYOK key.
  - With `publisher_funded: true`, runtime sends **no** visitor key; `base_url` must point to a publisher-operated endpoint that attaches the publisher key server-side (pointing directly to a keyed cloud provider with `publisher_funded: true` triggers a `M4` WARN!).
- **[SPEC §3.3 / M5]** `allowed_peers` (top-level array of exact origins, **no wildcards**) and `peer_policy` (`mode: "closed"` or `"open"`, `deny_origins`, `note`).
  - **[SPEC / M5 note]** Reference runtime reads partner origins only from top-level `allowed_peers` (and ignores `peer_policy` unless `mode` is `"open"`).
- **[Reference runtime]** Optional `actions` (`version`, `module`, `bridge`, `agentTools`), `linking`, `deployment`, `agent_mcp`, `brand`, `theme`, `coded_tools`.

### 3.2 `.network.json` Fields Verified in Official Spec & Reference Runtime
- **[SPEC §2.1]** Top-level `tools[]` array containing agents (`name`, `function.description`, `function.parameters`, `instructions`, `tools[]`).
- **[SPEC §2.1, N8]** An agent's `tools[]` may reference:
  1. Local agent name (string)
  2. Coded tool name (with `class`) or toolbox tool name (with `toolbox`)
  3. MCP server URL string or descriptor object (`{ "url": "https://.../mcp", "tools": ["..."] }`)
  4. Partner network URL string (`https://<origin>/<network_name>`, NO trailing slash, NO `.json`/`.hocon` suffix — `N9`)
  5. Symbolic link alias bound in `links.json` or `links`
  6. Site action name (in reference runtime, `website_<name>` for strings listed in `actions.agentTools`)
- **[SPEC §2.1, §5 / N11]** `allow.to_downstream.sly_data` / `allow.to_upstream.sly_data`: deny-by-default; MUST name explicit fields or be `false`. Values `true` or `"*"` FAIL `N11`.
- **[Reference runtime]** Optional `metadata`, `commondefs`, `llm_config`, `max_steps`, `cruse`, `link_labels` (human-readable partner names shown on consent card).

---

## 4. Browser Runtime Integration

- **[SPEC §3]** The browser runtime MUST run from a normal web page in JavaScript, validate the network before any model call, support streaming/tool calls/agent delegation/bounded history, enforce execution limits, and report outcomes accurately.
- **[SPEC / P1 `page.runs`]** **Critical verified rule:**
  - A chat handled solely on a backend server (with **no model request carrying the published agent's instructions leaving the browser**) **FAILs `P1`**.
  - A page behind a sign-in wall where the checker cannot find a message box or send button **FAILs `P1`**.
  - Custom chat UIs should add `data-agent-check` attributes (e.g., `data-agent-check="input"`) as documented in `conformance/how_it_works.md` so the automated checker can drive them reliably.
- **[DESIGN]** Both CivicBridge sites MUST mount the browser runtime on an accessible, guest-usable page (no mandatory login wall) so **both** Origin A and Origin B independently pass Stage 1 checks.
- **[PROPOSED]** Copy the runtime unchanged from `skills/agentify-website/runtime/` (pinned to the verified commit) into each frontend's runtime integration directory during implementation.

---

## 5. Discovery, Cross-Origin Execution & Grounded Capabilities

### 5.1 Peer Discovery & Resolution **[SPEC §3.2]**
1. Peer network URL format: `<site_base>/<network_name>` (e.g., `https://<origin-b>/civicbridge_scholarship_services`).
2. Caller retrieves `<site_base>/agent-manifest.json` via public CORS-enabled `GET` (no credentials).
3. Caller MUST select the entry whose `name` **exactly matches** `<network_name>`; if missing, fail rather than choosing another network.
4. Caller resolves `hocon` relative to `<site_base>`, fetches `<network>.network.json`, validates it, and instantiates the peer network **locally in the caller's browser** using the **caller's active LLM router and visitor key**.

### 5.2 Grounded Backend Capability Binding **[DESIGN]**
Because Scholarship Services' authoritative PostgreSQL + pgvector catalogue and deterministic rule engine execute server-side:
- **Primary option (`[SPEC §3.1]` normative baseline):** Expose read-only **MCP endpoint** (`/mcp`) on Origin B with CORS enabled, declaring exact tool names (`search_scholarships`, `get_scheme_details`, `evaluate_eligibility`, `get_document_checklist`) in Network B's MCP descriptor objects.
- **Alternative / fallback option (reference runtime):** Expose read-only actions via `bridge/bridge-actions.js` (`effect: "read"`, `availability: "bridge"`, explicit `callerOrigins` list + `actions.agentTools`) running inside Origin B's hidden `action-bridge.html` iframe and calling Origin B's same-origin FastAPI endpoints.
- **Decision gate:** Verify cross-origin MCP compatibility inside the pinned browser runtime during early implementation; fall back to `bridge/bridge-actions.js` only if direct cross-origin MCP hits runtime or CORS limitations. Either path satisfies `N10`/`P3` grounded capabilities without exposing backend secrets or running the LLM on the server.

### 5.3 Cross-Origin & CORS Requirements **[SPEC §3.3, §3.4 / M2, N2, L1]**
- All public agent files (`agent-manifest.json`, `.network.json`, `links.json`, and any redirects to them) MUST respond with `Access-Control-Allow-Origin: *` (or the caller's exact origin).
- Requests for public agent artefacts MUST NOT send caller credentials.
- Production MUST use HTTPS (`S2`); loopback HTTP is allowed only for single-site local checks with `--local-site`.
- During local two-site linking tests, serve Website A on `127.0.0.1` and Website B on `localhost` so loopback key cookies never cross sites (`linking.md`).

---

## 6. Consent Behaviour **[SPEC §3.2, §5 / P5 & `linking.md`]**

- **[SPEC]** Before contacting a third-party origin (manifest fetch, MCP discovery, or MCP call), the runtime MUST identify the external origin and purpose and obtain user approval.
- **[Reference runtime]** Consent card displays partner label (`link_labels`), host, and the **first 140 characters** of the request text. "Always allow" skips the card for that host until page reload. Same-origin calls show no card.
- **[DESIGN]** CivicBridge adds an explicit pre-contact field-review notice showing the exact minimized student attribute names included in the request (so students never unknowingly approve a truncated preview beyond 140 chars). Declining sends zero requests to Origin B and produces a recoverable message.

---

## 7. Model Credential Isolation & Gemini Router Strategy **[SPEC §4 / F1, P6]**

- **[SPEC]** Visitor's BYOK key stays in the browser, is attached **only** to requests to the selected LLM router, and is **never** sent to peer sites, URLs, prompts, action args, `sly_data`, traces, or logs. Peer manifest `llm_router` metadata is informational only during composition and MUST NOT override the caller's router.
- **[VERIFIED DISCOVERY — Gemini Compatibility]:**
  - `docs/providers/providers.md` lists OpenAI, OpenRouter, Anthropic, LiteLLM, Ollama, and Otari as verified OpenAI-compatible browser providers—**Gemini is NOT listed in that table**.
  - However, `conformance/manifest_rules.mjs` (`KEYED_PROVIDERS`) and `conformance/README.md` (`CONFORMANCE_GEMINI_API_KEY`) **explicitly recognize `generativelanguage.googleapis.com`**.
- **[DESIGN] Dual-compatible inference strategy (pending live verification):**
  1. **Option 1 (BYOK direct — preferred if CORS & tool calls pass):** Configure BYOK router to Gemini's OpenAI-compatible endpoint (exact URL & CORS headers must be tested live!) or allow visitors to select verified OpenAI-compatible routers (Otari, OpenRouter, OpenAI) in `AI model settings`.
  2. **Option 2 (Optional publisher-funded default router):** Point `llm_router.base_url` to a same-origin thin forwarding endpoint on Origin A with `publisher_funded: true` that adds the host's Gemini key server-side (rate-limited, completely separate from BYOK).
  - Note: In BYOK mode, a same-origin forwarding proxy MUST forward only the visitor's own `Authorization` header and MUST NOT substitute a publisher key (`SPEC §4`).

---

## 8. Compliance Checklist (Official Stage 1 Checks)

| Code | Check ID | Status Target | CivicBridge Planned Design Alignment |
|---|---|---|---|
| `S1` | `site.url` | PASS | Serve `agent-manifest.json` at root base of Origin A and Origin B |
| `S2` | `site.https` | PASS | HTTPS on both production deployments |
| `M1` | `manifest.read` | PASS | Valid JSON object served with `200 OK` |
| `M2` | `manifest.cors` | PASS | `Access-Control-Allow-Origin: *` on manifest and any redirects |
| `M3` | `manifest.networks` | PASS | Exactly 1 ASCII-named network per site (`name`, `front_man`, `hocon`) |
| `M4` | `manifest.router` | PASS | Valid HTTPS `llm_router` (`byok_router` and/or `publisher_funded` proxy) |
| `M5` | `manifest.peer_policy` | PASS | `peer_policy.mode: "closed"` + exact Origin B in top-level `allowed_peers` |
| `L1` | `links.read` | PASS | Valid `links.json` with CORS header on Origin A |
| `N1` | `network.read` | PASS | HTTPS `.network.json` returning `200 OK` |
| `N2` | `network.cors` | PASS | `Access-Control-Allow-Origin: *` on `.network.json` |
| `N3` | `network.parse` | PASS | Valid resolved JSON matching Neuro SAN schema |
| `N4` | `network.data_only` | PASS | Zero `${...}` substitutions or local file paths |
| `N5` | `network.agents` | PASS | 3 agents on Network A (`citizen_assistant`, `service_discovery_agent`, `request_coordinator`); 3 agents on Network B (`scholarship_discovery_agent`, `eligibility_assessment_agent`, `document_guidance_agent`) — exceeds 2-agent §6 check |
| `N6` | `network.front_agent` | PASS | `citizen_assistant` (A) and `scholarship_discovery_agent` (B) |
| `N7` | `network.model` | PASS | All agents carry explicit `instructions` |
| `N8` | `network.references` | PASS | Valid internal agent names, peer URL, MCP descriptors, `website_*` tools |
| `N9` | `network.peers` | PASS | Exact HTTPS URL ending in `/civicbridge_scholarship_services` (no `.json`, no `/`) |
| `N10` | `network.grounded` | PASS | Local site actions (A) + read-only MCP / bridge actions (B) |
| `N11` | `network.private_context` | PASS | `sly_data` explicitly `false` (no `true` or `"*"`) |
| `N12` | `network.coded_tools` | N/A (PASS) | Declarative data profile only; no `coded_tools` bundle required |
| `F1` | `files.secrets` | PASS | Zero API keys in any manifest, `links.json`, or `.network.json` |
| `R1` | `runtime.reference` | PASS | ASCII network names, reachable agents, aligned `actions.agentTools` |
| `P1` | `page.runs` | PASS | Guest-usable chat runs network in browser (`data-agent-check` attributes added) |
| `P2` | `page.model` | PASS | Verified with real key via `CONFORMANCE_<PROVIDER>_API_KEY` |
| `P3` | `page.grounded` | PASS | Agents invoke grounded site actions / MCP tools |
| `P4` | `page.asks` | PASS | Any write/confirm action asks visitor before executing |
| `P5` | `page.partner` | PASS | Consent card shown before contacting Origin B; zero contact on decline |
| `P6` | `page.key` | PASS | Fake check key sent solely to LLM router; zero embedded keys in scripts/HTML |

---

## 9. Official Validation & Testing Commands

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
CONFORMANCE_GEMINI_API_KEY=<low-limit-test-key> \
  node conformance/check_site.mjs https://<origin-a>/

CONFORMANCE_GEMINI_API_KEY=<low-limit-test-key> \
  node conformance/check_site.mjs https://<origin-b>/

# Fast file-only check (NOTE: exits FAIL for Stage 1 overall because page check is skipped)
node conformance/check_site.mjs https://<origin-b>/ --files-only
```

*(Never commit or pass daily-use production keys; use dedicated low-limit test keys via `CONFORMANCE_*` env vars. Windows is flagged as "untested" in `conformance/README.md`, so run final judging-parity verification in Linux/CI if issues arise.)*

---

## 10. Known Limitations & Unresolved Questions

| ID | Item | Type | Impact & Next Step |
|---|---|---|---|
| **OAW-01** | **Gemini OpenAI-compatible endpoint direct browser CORS & tool-calling** | Unresolved verification | `providers.md` omits Gemini while `manifest_rules.mjs` lists `generativelanguage.googleapis.com`. Test live in browser before locking default router vs. Otari/OpenRouter/publisher proxy. |
| **OAW-02** | **MCP vs. `bridge/bridge-actions.js` for Origin B backend reads** | Implementation spike | Verify whether cross-origin MCP works cleanly with the pinned browser runtime and consent UX, or whether `bridge-actions.js` (same-origin iframe → FastAPI) is cleaner. |
| **OAW-03** | **Reference runtime partner fetch has no HTTP timeout** | Spec/runtime limitation | Documented in `linking.md` (`fetchManifest`/`fetchText`). Add timeout guard / error recovery in CivicBridge wrapper if permitted without breaking runtime parity. |
| **OAW-04** | **Reference runtime consent card truncates request preview at 140 chars** | Runtime limitation | Supplement with CivicBridge's field-level consent review before invoking runtime card so users see all approved fields clearly. |
| **OAW-05** | **Windows execution of `conformance/check_site.mjs`** | Tooling limitation | Official README states Windows is untested; run final verification in Linux container or GitHub Actions runner. |
| **OAW-06** | **Unpinned evolving spec repo** | Governance risk | Re-check `cognizant-ai-labs/agentic-web` before final submission (challenge deadline Jan 11, 2027) and update pinned SHA here if spec or checker changes. |
| **OAW-07** | **Submission requirements outside repo** | Unverified external detail | Confirm exact Devpost submission fields, demo video requirements, and live URL persistence requirements directly on `cognizant-agenticweb.devpost.com` before submission. |

---

## Related Documents

- [High-Level Design (HLD)](HLD.md)
- [Agent Architecture](agent-architecture.md)
- [Security Architecture](security-architecture.md)
- [Deployment Architecture](deployment-architecture.md)
- [API Design](../api/api-design.md)
