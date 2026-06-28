# Findings Report: GitHub Copilot Capabilities for a Multi-Project AI Coding Orchestrator (mid-2026)

## Summary

GitHub Copilot in mid-2026 is far more "orchestrator-friendly" than commonly assumed. The **Copilot CLI** has a first-class non-interactive mode (`copilot -p`), a full permission/tool flag system, `--model` selection, session resume (`--continue`/`--resume`), an **ACP server** mode, and a **headless server** mode. There is now an **official Copilot SDK in 6 languages** (TypeScript, Python, Go, Rust, Java, .NET) that embeds the CLI's agent loop over JSON-RPC, with custom tools, MCP, **fleet mode** (parallel sub-agents), **BYOK**, and **OpenTelemetry**. Billing moved to **AI credits** ($0.01 each; pooled), with **user/cost-center/org/enterprise budgets** — and critically, **no automatic fallback to a cheaper model when a budget is exhausted** (a hard block, except completions which stay free). The **cloud agent** is GitHub-Actions-powered with hard limits: **59-minute max session, single repo, single branch, exactly one PR**, plus scheduled/event automations. **Auto model selection** carries a **10% discount on model costs**.

**Source currency:** All docs were read from the live `github/docs` repo (ref `203209e17…`) and rendered `docs.github.com`. Model names (GPT-5.5, Claude Opus 4.8) and the billing promo window (June 1–Sep 1 2026) confirm these are **current mid-2026 sources**, not stale. I could not run `github/get_me` (not available in this environment) or `gh`, so I have **no verified identity/org context** for the user — treated as a generic Copilot Enterprise customer.

---

## 1. Copilot CLI headless / programmatic execution

**Verified: Yes, non-interactive mode exists.** Use `copilot -p "<prompt>"` or `copilot --prompt`; the CLI runs the task and exits. You can also pipe: `echo "..." | copilot` (piped input is ignored if `-p` is also given).
Cite: `github/docs:content/copilot/how-tos/copilot-cli/automate-copilot-cli/run-cli-programmatically.md`; `github/docs:content/copilot/concepts/agents/copilot-cli/about-copilot-cli.md`.

**⚠️ Skeptical note on your premise:** The flag is **`-p` / `--prompt`**, not `--print`. There is **no `--print` flag** in Copilot CLI (that's a Claude Code-ism). Clean output uses **`-s` / `--silent`**, not `--print`.

**Verified flag table** (from the official programmatic reference, `github/docs:content/copilot/reference/copilot-cli-reference/cli-programmatic-reference.md`, and the config how-to `…/set-up-copilot-cli/configure-copilot-cli.md`):

| Capability | Exact flag (verified) | Notes |
|---|---|---|
| Non-interactive prompt | `-p PROMPT` / `--prompt` | Runs and exits |
| Clean/structured-ish output | `-s` / `--silent` | Suppresses stats/decoration; "ideal for piping" |
| Select model | `--model=MODEL` | e.g. `--model gpt-5.3-codex`, `claude-haiku-4.5` |
| Allow a tool | `--allow-tool=TOOL` | e.g. `--allow-tool='shell(git:*)'`, `'write'` |
| Deny a tool | `--deny-tool=TOOL` | Takes precedence over allows; e.g. `'shell(git push)'` |
| Allow everything | `--allow-all-tools` | Auto-approve all tools |
| Restrict tool set | `--available-tools` | Whitelist; tools not listed are unavailable |
| (ACP) exclude tools | `--excluded-tools` | ACP-mode tool filter |
| Auto-approve all (tools+paths+urls) | `--allow-all` / `--yolo` | = `--allow-all-tools --allow-all-paths --allow-all-urls` |
| Prevent clarifying questions | `--no-ask-user` | Key for headless runs |
| Add working/allowed dir | `--add-dir=DIRECTORY` | Repeatable; for paths outside cwd |
| All paths / temp dir | `--allow-all-paths`, `--disallow-temp-dir` | |
| URL allow/deny | `--allow-url=`, `--deny-url=`, `--allow-all-urls` | |
| Redact secrets in output | `--secret-env-vars=VAR` | `GITHUB_TOKEN`/`COPILOT_GITHUB_TOKEN` redacted by default |
| Export transcript | `--share=PATH`, `--share-gist` | Markdown transcript / secret gist |
| Use a custom agent | `--agent=AGENT` | Agent file name w/o `.agent.md` |
| Cloud sandbox | `--cloud` | Runs session in cloud-hosted sandbox |
| Experimental features | `--experimental` | Enables `/every`, `/after`, `/mcp search`, etc. |

**Resuming/continuing sessions — Verified:** `--continue` (reopens most recent / opens session picker) and `--resume` are documented command-line options; `/resume` is the interactive slash command. Session state persists at `~/.copilot/session-state/<sessionId>/events.jsonl`.
Cite: `github/docs:content/copilot/how-tos/copilot-cli/automate-copilot-cli/schedule-prompts.md` ("using the `--continue` or `--resume` command line options"); command reference "Session picker… opened via `/resume` or `--continue`"; `…/copilot-sdk/features/agent-loop.md`.

**Setting the working directory — Likely/partial:** No standalone `--cwd`/`-C` flag was found; the CLI's working dir is the launch directory, and `--add-dir` extends allowed paths. (The SDK's `createSession({cwd})` and ACP `newSession({cwd})` set cwd programmatically.) Mark a dedicated `--cwd` CLI flag as **unverified**.

**Structured/JSON output — Likely NOT via a simple flag.** I found **no `--json` for the agent response itself**; `-s` gives clean text. Structured/JSON output paths are: (a) the **SDK** (JSON-RPC + `events.jsonl` streaming events), (b) **ACP server mode** (NDJSON over stdio), and (c) `copilot mcp list/get --json` for MCP subcommands. Confidence: **likely** (absence of `--json` on the main loop inferred from the programmatic reference + partial command-reference read; I did not see the entire 75 KB command-reference options table).

**Auth for headless:** Token precedence `COPILOT_GITHUB_TOKEN` > `GH_TOKEN` > `GITHUB_TOKEN`. Requires a **fine-grained PAT (v2) with the "Copilot Requests" permission**, or Copilot/`gh` OAuth tokens. **Classic PATs (`ghp_`) are NOT supported.**
Cite: `cli-command-reference.md` (`copilot login` section).

**Headless server mode (for orchestrators) — Verified:** `copilot --headless --host 0.0.0.0 --port 4321` runs the CLI as a long-lived server the SDK connects to.
Cite: `github/docs:content/copilot/how-tos/copilot-sdk/setup/scaling.md` (K8s/ACI examples).

---

## 2. Model selection & "Auto"

**How you choose a model (Verified):** Precedence (high→low): custom-agent definition → `--model` flag → `COPILOT_MODEL` env var → `model` key in `~/.copilot/settings.json` (with optional `effortLevel`) → CLI default. The `/model` slash command sets it persistently. In Chat/IDEs you pick from the model picker.
Cite: `github/docs:content/copilot/reference/copilot-cli-reference/cli-programmatic-reference.md` ("Model precedence").

**What "Auto" is (Verified):** "Auto model selection" is an intelligent router, not just a picker. Two variants: **(a) Auto with task optimization** (task-complexity + system-health routing; GA in Chat on web + VS Code) and **(b) Auto optimized for reliability/availability** (GA in **Copilot CLI**, cloud agent, Chat web/IDEs, JetBrains/Eclipse/Xcode; public preview in Visual Studio). It routes along cache boundaries and reserves expensive reasoning models for genuinely hard tasks.
Cite: `github/docs:content/copilot/concepts/models/auto-model-selection.md`.

**Cost behavior (Verified — important):** **Paid plans get a 10% discount on model costs while using Auto** in Copilot Chat, Copilot CLI, or Copilot cloud agent.
Cite (resolved value): https://docs.github.com/en/copilot/concepts/models/auto-model-selection — *"you qualify for a 10% discount on model costs while using auto model selection in Copilot Chat, Copilot CLI, or Copilot cloud agent."*

**Auto model pool (Verified for cloud agent; partial for CLI/Chat):** The Auto pool is "supported models, subject to your policies and subscription type," and is documented per-product in a "Supported AI models in Auto model selection" table. **Cloud-agent Auto-selectable models:** Auto, Claude Sonnet 4.5, Claude Opus 4.7, Claude Haiku 4.5, Gemini 3.1 Pro, Gemini 3.5 Flash, GPT-5.4 mini, MAI-Code-1-Flash.
Cite: `github/docs:content/copilot/how-tos/use-copilot-agents/cloud-agent/changing-the-ai-model.md`; pool table in `…/reference/ai-models/supported-models.md` (the per-product Auto table renders as icons and I could not fully extract the CLI/Chat columns — **gap**). Auto **excludes**: models not in your plan, admin-policy-excluded models, non-data-resident/non-FedRAMP models (if restricted), and evaluation models (if disabled).

**Full supported-model catalog (mid-2026, Verified):** GPT-5 mini, GPT-5.3-Codex, GPT-5.4 / 5.4 mini / 5.4 nano, GPT-5.5; Claude Haiku 4.5, Sonnet 4.5/4.6, Opus 4.5/4.6/4.6-fast/4.7/4.8, Fable 5; Gemini 2.5 Pro, 3 Flash, 3.1 Pro, 3.5 Flash; MAI-Code-1-Flash; Raptor mini.
Cite: https://docs.github.com/en/copilot/reference/ai-models/supported-models.

---

## 3. Custom agents, parallel sub-agents, `/fleet`

**Custom agent file format & location (Verified):** Each custom agent = a **Markdown file with a `.agent.md` extension**. Locations:
- **Project:** `.github/agents/` (committed to repo)
- **User:** `~/.copilot/agents/` (home dir; **takes precedence** over repo on name clash)

Created via `/agent` → *Create new agent*, or hand-authored. Optional `tools:` front-matter restricts tool access; a `model` in the agent definition has top precedence. Invoke via `/agent`, natural language, inference, or `--agent NAME` programmatically.
Cite: `github/docs:content/copilot/how-tos/copilot-cli/customize-copilot/create-custom-agents-for-cli.md`; `…/concepts/agents/copilot-cli/about-custom-agents.md`.

**⚠️ Clarification on `AGENTS.md`:** `AGENTS.md` / `.github/copilot-instructions.md` are **custom instructions** (guidance), a *different* mechanism from `.agent.md` custom-agent definitions. Don't conflate them.

**Built-in agents (Verified):** `explore` (read-only, parallel-safe), `task` (runs commands), `general-purpose`, `code-review`, `research` (only via `/research`), `rubber-duck` (runs on a different model for a second opinion).
Cite: `…/concepts/agents/copilot-cli/about-custom-agents.md`.

**`/fleet` parallel sub-agents (Verified):** `/fleet` decomposes a plan into independent subtasks run **in parallel by sub-agents**, with the main agent as orchestrator managing dependencies. Each sub-agent has **its own context window**. **By default sub-agents use a low-cost model**, but you can pin models per subtask in-prompt (e.g., *"…Use GPT-5.3-Codex to create… Use Claude Opus 4.5 to analyze…"*) or via `@custom-agent-name`. GitHub recommends `/fleet` for **large/parallelizable** work (test suites, multi-file refactors, multi-repo research) and warns it **consumes more AI credits** (more independent LLM interactions). Often paired with **autopilot mode** ("Accept plan and build on autopilot + /fleet").
Cite: `github/docs:content/copilot/concepts/agents/copilot-cli/fleet.md`.

**Fleet in the SDK (Verified, experimental):** `session.fleet.start` / `session.rpc.fleet.start({prompt})`; plan-mode exit action `autopilot_fleet`; sub-agent lifecycle via events `subagent.started/completed/failed/selected/deselected`. Native bindings in Node, Python, Go, .NET, Rust (**Java binding not yet available**). Coordination uses a SQL `todos` + `todo_deps` dependency model.
Cite: `github/docs:content/copilot/how-tos/copilot-sdk/features/fleet-mode.md`.

---

## 4. MCP support in Copilot CLI

**Verified.** The **GitHub MCP server is built in** (no config needed). Add others via `/mcp add` (interactive), `copilot mcp add` (terminal), editing config, or `/mcp search` (experimental, registry).

**Config file & location (Verified):** `~/.copilot/mcp-config.json` (user scope), JSON schema:
```json
{
  "mcpServers": {
    "playwright": { "type": "local", "command": "npx", "args": ["@playwright/mcp@latest"], "env": {}, "tools": ["*"] },
    "context7":   { "type": "http",  "url": "https://mcp.context7.com/mcp", "headers": { "CONTEXT7_API_KEY": "..." }, "tools": ["*"] }
  }
}
```
Server types: `local`/`stdio`, `http` (Streamable HTTP), `sse` (legacy). Terminal management: `copilot mcp list|get|remove` (with `--json`). Tool-scoping via `--allow-tool='SERVER(tool)'` / `--deny-tool`. **Enterprise registry URL + allowlist policy** applies to the CLI if configured. STDIO config is cross-compatible with VS Code and the cloud agent.
Cite: `github/docs:content/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers.md`.

---

## 5. Copilot SDK / programmatic API (the big one for an orchestrator)

**Verified: An official GitHub Copilot SDK exists** to embed the agent loop in your own orchestrator.

**Architecture (Verified):** The SDK is a **transport layer that talks to the Copilot CLI over JSON-RPC**; the **CLI is the orchestrator** running the agentic tool-use loop (the SDK passes events through and does *not* control the loop). You can run the CLI as a bundled child process or as a shared headless server.
Cite: `github/docs:content/copilot/how-tos/copilot-sdk/features/agent-loop.md`.

**Languages & packages (Verified):**
| Language | Package |
|---|---|
| TypeScript/Node 20+ | `@github/copilot-sdk` (npm) |
| Python 3.11+ | `github-copilot-sdk` (pip; import `copilot`) |
| Go 1.24+ | `github.com/github/copilot-sdk/go` |
| Rust 1.94+ | `github-copilot-sdk` (cargo) |
| Java 17+ | `com.github:copilot-sdk-java` (Maven/Gradle) |
| .NET 8.0+ | `GitHub.Copilot.SDK` (NuGet) |

Node/Python/.NET **bundle the CLI automatically**; Go/Java/Rust need the CLI present.
Cite: https://docs.github.com/en/copilot/how-tos/copilot-sdk/getting-started; `…/copilot-sdk/index.md`.

**Core API (Verified):** `CopilotClient` → `createSession({ model, mcpServers, sessionId, infiniteSessions, provider })` → `session.send` / `sendAndWait` / `session.on(event)` / `resumeSession` / `deleteSession`. Completion signals: `session.idle` (always; reliable "done") vs `session.task_complete` (best-effort, persisted, has `summary`). **Autopilot** nudges the model toward `task_complete`.

**What it exposes (Verified):**
- **Custom tools** — `session.registerTool(tool, handler)` ("giving Copilot the ability to call your code").
- **MCP** — full `mcpServers` config (local/stdio + http/sse) per session. Cite: `…/copilot-sdk/features/mcp.md`.
- **BYOK** — per-session `provider` config: `type` (`openai`/`azure`/`anthropic`), `baseUrl`, `apiKey`/`bearerToken`, `wireApi` (`completions`/`responses`); supports OpenAI, Azure OpenAI/AI Foundry, Anthropic, **Ollama**, **Microsoft Foundry Local**, vLLM/LiteLLM. `onListModels` for custom model discovery. **BYOK caveats:** static creds only, **provider's** rate limits/usage tracking (not Copilot's), and **does not consume Copilot premium/credit quotas**. Cite: `…/copilot-sdk/auth/byok.md`.
- **OpenTelemetry/telemetry** — `TelemetryConfig` (`otlpEndpoint` or `filePath`, `exporterType` `otlp-http|file`, `captureContent`); exports **traces + metrics** for agent interactions, LLM calls, tool executions, token usage; follows **OTel GenAI Semantic Conventions**; **W3C Trace Context** propagation between SDK↔CLI; `assistant.usage` events expose `apiEndpoint` for cost attribution. Cite: `…/copilot-sdk/observability/opentelemetry.md`; `…/reference/copilot-cli-reference/cli-command-reference.md` ("OpenTelemetry monitoring").
- **Fleet mode, hooks, skills, custom agents, plugin directories, cloud/remote sessions, session persistence, steering/queueing, image input, streaming events** — each has a dedicated feature doc under `content/copilot/how-tos/copilot-sdk/features/`.

**Alternative embedding path — ACP server (Verified, public preview):** `copilot --acp --stdio` or `copilot --acp --port 3000` exposes the **Agent Client Protocol** (NDJSON), consumable via `@agentclientprotocol/sdk`. Use cases explicitly include **CI/CD orchestration, custom frontends, and multi-agent systems**.
Cite: `github/docs:content/copilot/reference/copilot-cli-reference/acp-server.md`.

---

## 6. Enterprise billing & budgets (critical for cost-efficiency)

**Billing model (Verified):** Usage is metered in **GitHub AI Credits**, where **1 AI credit = $0.01 USD**. Cost = tokens (input/output/cached) × per-model price → converted to credits.
- **Included credits/user/month:** Copilot **Business = 1,900**; **Enterprise = 3,900**. (Promo June 1–Sep 1 2026: Business 3,000 / Enterprise 7,000.)
- Credits are **pooled at the billing-entity level** (e.g., 100 Business seats = 190,000 shared credits).
- **Billed in credits:** Copilot Chat, **Copilot CLI**, **cloud agent**, Copilot Spaces, Spark, third-party coding agents.
- **NOT billed (unlimited on all paid plans):** **code completions and next edit suggestions**.
Cite: https://docs.github.com/en/copilot/concepts/billing/usage-based-billing-for-organizations-and-enterprises.

**Budgets you can set (Verified):** **user-level** (universal default + per-individual), **cost-center**, **organization**, **enterprise**. (No separate per-repo budget — repo-level cost control is via cost centers/tools, not a "repo budget.")
Cite: `github/docs:content/copilot/concepts/billing/budgets-for-usage-based-billing.md`.

**What happens at budget exhaustion (Verified — directly answers your HARD-BLOCK vs fallback question):**
- **There is NO automatic fallback to a cheaper model.** A blocked user is blocked for credit-consuming features until the next cycle or an admin raises the budget. **Completions/next-edit-suggestions keep working** (free).
- **User-level budgets are ALWAYS a hard stop** (active in both pool and metered phases; `$0` blocks immediately; no override).
- **Cost-center / org / enterprise budgets** only act in the **metered phase** (after the shared pool is empty) and are a hard stop **only if "Stop usage when budget limit is reached" is enabled — which is OFF by default** (otherwise charges accrue uncapped).
- Enforcement uses **"lowest remaining headroom wins"** — an enterprise limit can block a user before their personal budget is spent.
Cite: same two billing docs above.

**Alert thresholds:** Budgets support usage **alert notifications** (the billing docs reference alerts and warn that outdated IDE/CLI versions may not show them), but I did **not** find an enumerated list of threshold percentages (e.g., 50/75/90%). Mark specific thresholds **unverified — gap**; the tutorials `…/tutorials/budgets/*` likely list them.

**Practical implication for your HQ:** Set a **universal user-level budget** as the real guardrail (only always-hard-stop control), and remember the cheap-model fallback you might want **must be implemented in your orchestrator** (e.g., route to Auto for the 10% discount, or to Haiku/mini), because Copilot won't downgrade automatically.

---

## 7. Cloud agent (background, GitHub-Actions-powered)

**Verified facts:**
- Runs in an **ephemeral GitHub Actions-powered environment**; consumes **Actions minutes + AI credits**.
- **Model selection:** available when assigning an issue, `@copilot` in a PR comment, or starting from Agents tab/panel, GitHub Mobile, or Raycast — otherwise **Auto**. Selectable: Auto, Claude Sonnet 4.5, Claude Opus 4.7, Claude Haiku 4.5, Gemini 3.1 Pro, Gemini 3.5 Flash, GPT-5.4 mini, MAI-Code-1-Flash.
- **Hard limits (verified):**
  - **Max session execution time = 59 minutes** — "a hard limit that cannot be extended or bypassed." Configurable *shorter* via `timeout-minutes` in `copilot-setup-steps.yml`.
  - **Single repository** — cannot change files across multiple repos in one run.
  - **One branch at a time**, and **exactly one pull request per task**.
  - Repo rulesets/branch protections can block it unless Copilot is a **bypass actor**.
Cite: https://docs.github.com/en/copilot/concepts/agents/cloud-agent/about-cloud-agent (Limitations section); `…/changing-the-ai-model.md`.

**Scheduled / event-based automations (Verified):** **Copilot automations** run the cloud agent **on a schedule (hourly/daily/weekly)** or on events: **issue created, PR opened, PR synchronized** (with optional search-query/file filters). You define name + prompt + triggers + model + tools. **Scoped to a single repository.** Private to creator; sessions visible to repo members; events from non-write-access users ignored by default (prompt-injection mitigation).
Cite: `github/docs:content/copilot/concepts/agents/cloud-agent/about-automations.md`.

**Also relevant:** the **CLI** itself has in-session scheduling — `/every` and `/after` slash commands (experimental; min interval 10s, max 24h; only fire while the session is open) — and the docs explicitly recommend **external schedulers (cron / Task Scheduler) calling `copilot -p`** for headless scheduled runs.
Cite: `…/automate-copilot-cli/schedule-prompts.md`.

---

## 8. Concurrency / rate-limit / regional (UK) constraints

**Rate limits (Verified, but non-numeric):** GitHub enforces Copilot rate limits for capacity/fairness/abuse but **does not publish specific concurrency numbers**. Guidance: rapid/automated bursts may hit limits; wait and retry; **Auto reduces rate-limiting**. So running 50–100 parallel sessions risks throttling, and exact ceilings aren't documented.
Cite: `github/docs:content/copilot/concepts/usage-limits.md`.

**SDK-level concurrency/scaling (Verified — most actionable for your HQ):**
- A single headless CLI server "can handle many concurrent sessions"; scale **horizontally** by adding CLI server instances behind a load balancer (CLI is **single-process** — "scale by adding more CLI server instances, not threads").
- **30-minute idle session timeout** — idle sessions are auto-cleaned by the CLI.
- **No built-in session locking or load balancing** — you must implement locking (e.g., Redis) and an LB; session state is **file-based** (`~/.copilot/session-state/`) and needs **shared storage** for multi-server resume.
- Patterns: isolated-CLI-per-user (strong isolation), shared-CLI-with-session-isolation, shared-sessions; example `SessionManager` caps concurrency (illustrative `maxConcurrent = 50`, not a platform limit).
Cite: `github/docs:content/copilot/how-tos/copilot-sdk/setup/scaling.md`; `…/setup/multi-tenancy.md` (not deep-read).

**Regional / UK / data residency (Partial — flag as uncertain):**
- The CLI/SDK support **GitHub Enterprise Cloud with data residency**: `copilot login --host https://example.ghe.com` (e.g., `*.ghe.com`). Cite: `cli-command-reference.md`.
- Policies can **restrict Copilot to data-resident or FedRAMP-compliant models**, and **Auto excludes** non-data-resident models when that policy is set. Cite: `…/concepts/models/auto-model-selection.md`.
- **Model hosting is US/global Azure/AWS/GCP** (no UK-specific region named). Cite: `…/reference/ai-models/model-hosting.md`.
- I found **no UK-specific region, residency tier, or concurrency constraint** in Copilot docs. **Unverified gap** — the user should confirm current GHE data-residency regions (historically EU exists; UK-specific residency was not documented in what I read) and whether their Enterprise is on `ghe.com` data residency. Gists are unavailable on `*.ghe.com` data-residency tenants (`--share-gist`).

---

## Gaps, contradictions & follow-ups

- **No identity context:** `github/get_me` is not available here and I have no shell to run `gh`; the user's specific org/enterprise, policies, and enabled models are **unverified**. All "Enterprise" statements are from general docs.
- **JSON output (Q1):** No `--json` for the main agent response was found; structured output is via SDK/ACP/`mcp --json`. I did not read the entire 75 KB `cli-command-reference.md` options table — **mark "no agent `--json`" as likely, not certain.** Follow-up: read `cli-command-reference.md` command-line-options + slash-commands sections fully.
- **Auto model pool for CLI/Chat (Q2):** The per-product Auto table renders as icon cells I couldn't extract; only the **cloud-agent** Auto list is fully verified. Follow-up: parse `data/reusables`/table data in `github/docs` for `tables.copilot.auto-model-selection`.
- **Budget alert thresholds (Q6):** Alerts exist but specific % thresholds weren't enumerated in the concept docs — check `content/copilot/tutorials/budgets/*` and `content/copilot/how-tos/...manage-and-track-spending`.
- **Per-repo budget (Q6):** Not offered as a budget level — only user/cost-center/org/enterprise. (Cost centers with direct user assignment are the closest lever.)
- **Working-directory CLI flag (Q1):** Only `--add-dir` verified; a dedicated `--cwd`/`-C` flag is unverified (SDK/ACP set `cwd` programmatically).
- **UK regional (Q8):** Genuine gap — no UK-specific data residency/concurrency documentation found.

**Highest-confidence, decision-relevant facts:** `copilot -p` headless mode + full flag set (verified); official multi-language SDK with custom tools/MCP/fleet/BYOK/OTel (verified); Auto = 10% model-cost discount (verified); credits = $0.01, Business 1,900 / Enterprise 3,900 per user/mo (verified); **no auto-fallback to cheaper model on budget exhaustion** (verified); cloud agent **59-min / single-repo / single-branch / one-PR** hard limits (verified).
