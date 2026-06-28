# Findings Report: OpenAI Codex Current Capabilities (for a cost-efficient multi-project orchestrator)

**Source freshness:** All `developers.openai.com/codex/*` and `help.openai.com` pages below were fetched live on **2026-06-24**, so they reflect current state. The repo `openai/codex` `docs/` files are now thin pointers to the website (the website is authoritative). Model lineup referenced is GPT-5.5 / 5.4 / 5.4-mini / 5.3-Codex-Spark.

## Summary

Codex CLI is configured via `~/.codex/config.toml` (user) + `.codex/config.toml` (repo, trusted projects only), with **named profiles now stored as separate files** `~/.codex/<name>.config.toml` selected with `--profile` (the old `[profiles.x]` table syntax was **removed in 0.134.0**). The cheap-default + heavy-profile pattern is fully supported. Current ChatGPT-sign-in models are **GPT-5.5** (frontier/default), **GPT-5.4** (flagship), **GPT-5.4 mini** (cheap/fast) — all on Plus — plus **GPT-5.3-Codex-Spark** (fast, research-preview, **Pro-only**); `gpt-5.2` and `gpt-5.3-codex` are deprecated. **Critically, current docs express Plus limits as per-5-hour rolling windows + purchasable credits, NOT weekly/monthly caps** — I could not find any weekly/monthly cap in current official docs (flagged below). Headless execution is `codex exec`; Codex can run **as an MCP server** (`codex mcp-server`) and has an official **SDK** (TS `@openai/codex-sdk`, Python `openai-codex`). Fast mode carries a **2.5× (GPT-5.5) / 2× (GPT-5.4) credit surcharge**.

---

## Q1 — CLI configuration (`config.toml`, profiles, models, approvals/sandbox, tools)

**Config file locations & precedence** (confidence: **verified**)
- User config: `~/.codex/config.toml`; repo override: `.codex/config.toml` (loaded **only for trusted projects**). Source: `developers.openai.com/codex/config-basic`
- Precedence (highest→lowest): **1)** CLI flags / `--config` **2)** project `.codex/config.toml` (root→cwd, closest wins) **3)** profile file `~/.codex/<name>.config.toml` **4)** user `~/.codex/config.toml` **5)** system `/etc/codex/config.toml` **6)** built-in defaults. Source: `developers.openai.com/codex/config-basic`
- Project `.codex/config.toml` **cannot** override: `model_provider(s)`, `profile`/`profiles`, `notify`, `openai_base_url`, `chatgpt_base_url`, `otel`, etc. (put those in user config). Source: `developers.openai.com/codex/config-reference`, `developers.openai.com/codex/config-advanced`

**Key config keys** (confidence: **verified**, from `config-basic` / `config-reference` / `config-advanced`)
- **Default model:** `model = "gpt-5.5"` (omit → recommended default). `developers.openai.com/codex/models`
- **Reasoning:** `model_reasoning_effort = "low|medium|high|xhigh"` ("xhigh" = "Extra High"). `developers.openai.com/codex/config-basic`, `/codex/config-advanced`
- **Approval policy:** `approval_policy = "untrusted|on-request|never"`. `developers.openai.com/codex/config-basic`
- **Sandbox mode:** `sandbox_mode = "read-only|workspace-write|danger-full-access"`. `developers.openai.com/codex/config-basic`
- **Network in workspace-write:** `[sandbox_workspace_write] network_access = true` (default **off**). `developers.openai.com/codex/agent-approvals-security`
- **Permission profiles (beta):** `[permissions.<name>]` + `default_permissions`; built-ins `:read-only`, `:workspace`, `:danger-full-access`. `developers.openai.com/codex/config-basic`
- **Tool access:** `[mcp_servers.<name>]` (with `enabled`, `enabled_tools`, `disabled_tools`, `default_tools_approval_mode = auto|prompt|approve`); `web_search = "cached|live|disabled"`; `[features]` flags. `developers.openai.com/codex/mcp`, `/codex/config-basic`, `/codex/cli/features`
- Other: `review_model`, `personality = "friendly|pragmatic|none"`, `tui.theme`, `tui.keymap`, `model_catalog_json`, `model_instructions_file` (renamed from deprecated `experimental_instructions_file`). Sources as above + `/codex/config-reference`

**Named profiles — IMPORTANT recent change** (confidence: **verified**)
- Profiles are **separate TOML files**: `~/.codex/<profile-name>.config.toml`, selected with `--profile <name>`. Use **top-level keys**, do NOT nest under `[profiles.x]`.
- "In Codex **0.134.0 and later**, `--profile` no longer reads `[profiles.profile-name]` from `config.toml`, and the top-level `profile = "..."` selector is no longer supported." Source: `developers.openai.com/codex/config-advanced` (Profiles section)
- Official example:
  ```toml
  # ~/.codex/deep-review.config.toml
  model = "gpt-5.5"
  model_reasoning_effort = "xhigh"
  approval_policy = "on-request"
  ```
  Run via `codex --profile deep-review` or `codex exec --profile deep-review "..."`. Source: `developers.openai.com/codex/config-advanced`

**Cheap default + "heavy" profile pattern** (confidence: **verified** mechanism; the exact files are my synthesis of documented keys)
- Base `~/.codex/config.toml`: `model = "gpt-5.4-mini"` (cheap default).
- `~/.codex/heavy.config.toml`: `model = "gpt-5.5"` + `model_reasoning_effort = "xhigh"`.
- Invoke heavy work with `codex --profile heavy` / `codex exec --profile heavy "..."`.

**Switching model per session** (confidence: **verified**, `developers.openai.com/codex/models`, `/codex/cli/features`, `/codex/config-advanced`)
- In-session: **`/model`** (TUI command; also adjusts reasoning level).
- Launch flag: **`--model` / `-m`** (e.g., `codex -m gpt-5.4`, `codex exec -m gpt-5.4-mini "..."`).
- Generic override: `-c model='"gpt-5.4"'` (value parsed as TOML). Dot-notation works, e.g. `-c mcp_servers.context7.enabled=false`.

---

## Q2 — Models for ChatGPT sign-in + Plus usage limits (the user's pain point)

**Current models** (confidence: **verified**, `developers.openai.com/codex/models`)
| Model | Positioning | Plan availability |
|---|---|---|
| **GPT-5.5** | "OpenAI's newest **frontier** model," recommended default | Plus ✓ (and API key) |
| **GPT-5.4** | "**Flagship** frontier model for professional work" | Plus ✓ |
| **GPT-5.4 mini** | "Fast, efficient **mini** model… and subagents" (cheap) | Plus ✓ |
| **GPT-5.3-Codex-Spark** | Text-only, "**near-instant** real-time iteration," research preview | **Pro only** (not in API at launch); `codex -m gpt-5.3-codex-spark` |

- **Deprecated for ChatGPT sign-in:** `gpt-5.2` and `gpt-5.3-codex`. Chat Completions API support is also deprecated/being removed. Source: `developers.openai.com/codex/models`
- "Spark" = the fast model; it has its **own separate usage limit** and runs on "specialized low-latency hardware." Source: `developers.openai.com/codex/speed`, `/codex/pricing`

**Plus usage limits — VERIFIED numbers** (confidence: **verified** for the per-5h figures; `developers.openai.com/codex/pricing`)

Limits are expressed as **Local Messages per 5-hour rolling window**, as a range (low end = heavy/complex tasks, high end = light tasks):

| Model | **Plus** /5h | Pro 5× /5h | Pro 20× /5h |
|---|---|---|---|
| GPT-5.5 | **15–80** | 75–400 | 300–1600 |
| GPT-5.4 | **20–100** | 100–500 | 400–2000 |
| GPT-5.4 mini | **60–350** | 300–1750 | 1200–7000 |

- **Pro = exactly 5× or 20× Plus** (Pro plan lets you "Choose 5x or 20x higher rate limits than Plus"). Verified by arithmetic (15→75→300). Source: `developers.openai.com/codex/pricing`
- **Business = same as Plus** (15–80 / 20–100 / 60–350). Enterprise/Edu without flexible pricing = same per-seat as Plus. Source: `developers.openai.com/codex/pricing`
- **Practical implication for the orchestrator:** on Plus, **GPT-5.4 mini gives ~4× more messages** than GPT-5.5 (60–350 vs 15–80 per 5h) — strongly favors mini as the default worker model.

**⚠️ Weekly/monthly caps — CONTRADICTION with the user's experience** (confidence: **the absence is likely; treat as a gap**)
- Current official docs frame Codex limits as **per-5-hour rolling windows + purchasable credits**, NOT weekly or monthly caps. I searched `developers.openai.com/codex/pricing` (full page) and `help.openai.com/articles/11369540` and found **no weekly/monthly cap figure**. The only "shared" language is that Codex limits are **shared with other agentic features** (ChatGPT for Excel, Workspace Agents) — i.e., shared pool, not a weekly cap. Sources: `developers.openai.com/codex/pricing`, `help.openai.com/en/articles/11369540-codex-in-chatgpt`
- This **contradicts the user's report of hitting weekly/monthly caps.** Likely explanations (unverified): (a) the limit model changed from the older 2025 "weekly limit" system to 5h-window+credits; (b) a weekly cap still exists but is surfaced only in the live banner/dashboard, not the pricing page; (c) the user is hitting recurring 5h windows. **Recommend verifying against the live dashboard** rather than relying on a fixed weekly number.

**What happens at the limit / how to extend** (confidence: **verified**, `developers.openai.com/codex/pricing`, `help.openai.com/articles/12642688`)
- Active turn can finish ("subject to fair use limits").
- **Plus & Pro can buy credits** (Codex Settings → Usage → Credits), or enable **Auto top-up**. Credits are token-metered, valid **12 months**, no rollover, shared across Codex + ChatGPT for Excel.
- "Switch to a smaller model to make your usage limits last longer." Can also run overflow via **API key** at standard API rates.
- See remaining limits in-session with **`/status`**; dashboard at `chatgpt.com/codex/settings/usage`.
- Token-saving levers: smaller prompts, smaller `AGENTS.md` (nest files), fewer MCP servers, smaller model. Source: `developers.openai.com/codex/pricing` ("make my usage limits last longer").

**Note on a likely rendering artifact:** the pricing table's "Cloud Tasks /5h" and "Code Reviews /5h" columns extracted as "Not available" for every plan — this is almost certainly a markdown-table extraction glitch (the Plus plan explicitly includes cloud + automatic code review per the plan blurb), not a factual claim. Treat those two columns as **unverified**.

---

## Q3 — Headless / non-interactive execution (`codex exec`)

(confidence: **verified**, `developers.openai.com/codex/noninteractive`, `/codex/cli/reference`)
- **Command:** `codex exec "<prompt>"` (short form **`codex e`**). Runs without the TUI; streams progress to **stderr**, prints **only the final message to stdout** → pipe-friendly (`codex exec "..." | tee out.md`).
- **Default sandbox is read-only.** Widen explicitly: `--sandbox workspace-write` (allow edits) or `--sandbox danger-full-access` (controlled CI only).
- **`--full-auto` is DEPRECATED** — kept as a compatibility flag that prints a warning; prefer explicit `--sandbox workspace-write`. (There is **no** documented `--quiet`; use `-o`/`--json` instead.)
- Machine-readable output: **`--json`** (JSONL stream of `thread.started`, `turn.started/completed/failed`, `item.*`, `error`; `turn.completed` includes a `usage` token breakdown).
- Structured output: **`--output-schema schema.json`**; last message to file: **`-o` / `--output-last-message <path>`**.
- Other automation flags: `--ephemeral` (don't persist rollout files), `--ignore-user-config`, `--ignore-rules`, `--cd`, `--add-dir`, `--profile`, `--model/-m`. stdin piping supported (piped content = extra context).
- **Resume non-interactively:** `codex exec resume --last "..."` or `codex exec resume <SESSION_ID> "..."`. Source: `developers.openai.com/codex/cli/features`

---

## Q4 — Git worktrees + parallelism

(confidence: **verified**, `developers.openai.com/codex/app/worktrees`, `/codex/app/automations`, `/codex/subagents`)
- **Codex app worktrees** = real **Git worktrees** under `$CODEX_HOME/worktrees`; created in **detached HEAD** "so Codex can create several worktrees without polluting your branches." App keeps the **15 most recent** managed worktrees (configurable).
- **Best practice = isolation / "one task, one worktree":** "worktrees let Codex run **multiple independent tasks in the same project without interfering**." **Automations run on dedicated background worktrees** specifically "so they don't conflict with your ongoing work."
- **Explicit warning about parallel work on the same files / branch:** "**Git only allows a branch to be checked out in one place at a time.**" One-branch-per-worktree; attempting to check out a branch already used by a worktree fails (`fatal: '<branch>' is already used by worktree at ...`). Use **Handoff** to move a thread (and its code) between Local and a worktree rather than checking out the same branch twice. Rationale given: avoids race conditions / lost commits / inconsistent index.
- `.worktreeinclude` copies git-ignored setup files (e.g., `.env`, `config/secrets.json`) into managed worktrees. This managed behavior is **app-only**; "**not** … Git worktrees you create yourself from the command line" — i.e., **CLI users manage their own `git worktree` checkouts** and run `codex`/`codex exec` in each.
- **In-run parallelism = subagents:** Codex spawns parallel subagents only when explicitly asked. Global caps under `[agents]`: `agents.max_threads` (**default 6**), `agents.max_depth` (**default 1** — direct children only), `agents.job_max_runtime_seconds`. Built-in agents: `default`, `worker`, `explorer`; custom agents as TOML under `~/.codex/agents/` or `.codex/agents/`. Subagents **consume more tokens** than single-agent runs and inherit the parent sandbox. Source: `developers.openai.com/codex/subagents`, `/codex/cli/features`

---

## Q5 — Automations & orchestration (scheduled, MCP server, SDK / Agents SDK)

**Scheduled / background automations** (confidence: **verified**, `developers.openai.com/codex/app/automations`) — *Codex app feature, not CLI*
- Recurring background tasks; results land in an **inbox ("Triage")**, or auto-archive if nothing to report. **Custom cadence via cron syntax.**
- Each automation runs in your **local checkout or a dedicated background worktree** (worktree recommended to isolate from unfinished work).
- **Thread automations** = "heartbeat-style recurring wake-up calls attached to the current thread" (minute-based intervals, or daily/weekly), e.g., poll a long-running command / PR until done.
- Project-scoped automations require the local machine on + Codex running + project on disk.

**Codex AS an MCP server** (confidence: **verified**, `developers.openai.com/codex/cli/reference`)
- **`codex mcp-server`** — "Run Codex as an MCP server **over stdio** so that other tools can connect. This command inherits global configuration overrides and exits when the downstream client closes the connection." → This is the hook to plug Codex into any MCP-capable orchestrator.
- Related: **`codex app-server`** (JSON-RPC over stdio, or `--listen ws://…` for WebSocket; supports remote TUI and the Python SDK). `codex mcp` (note: **manages** Codex's *outbound* MCP server connections, different from `mcp-server`).

**Official Codex SDK (programmatic control)** (confidence: **verified**, `developers.openai.com/codex/sdk`)
- **TypeScript:** `npm install @openai/codex-sdk`; `const codex = new Codex(); const thread = codex.startThread(); await thread.run("...")`. Node 18+. Repo: `github.com/openai/codex/tree/main/sdk/typescript`.
- **Python:** `pip install openai-codex` (controls the **local Codex app-server over JSON-RPC**); `Codex().thread_start(model="gpt-5.4", sandbox=Sandbox.workspace_write)`, `thread.run(...)`, plus `AsyncCodex`. Python 3.10+. Sandbox presets: `read_only`, `workspace_write`, `full_access`. Repo: `github.com/openai/codex/tree/main/sdk/python`.
- Use cases listed: CI/CD control, building your own agent that engages Codex, internal tools.

**⚠️ "OpenAI Agents SDK" (handoffs/traces) vs Codex** (confidence: **gap / needs clarification**)
- The **OpenAI Agents SDK** (multi-agent handoffs + tracing) is a **separate framework** from the **Codex SDK** above. I did **not** find an official doc page describing "orchestrate Codex via the OpenAI Agents SDK." The documented programmatic paths are the **Codex SDK** and **`codex mcp-server`** (Codex would be an MCP tool inside an Agents-SDK workflow). Treat any Codex⇄Agents-SDK integration as **inferred via MCP**, not officially documented here.
- **Terminology trap:** in the Codex app, **"Handoff"** means moving a *thread between Local and a worktree* (`/codex/app/worktrees`) — it is **not** the Agents-SDK "handoff" between agents. Don't conflate them.

---

## Q6 — Pricing / credit model (relative model cost + fast-mode surcharge)

**Credit rate card — per 1M tokens** (confidence: **verified**, `developers.openai.com/codex/pricing`)
| Model | Input | Cached input | Output |
|---|---|---|---|
| GPT-5.5 | 125 | 12.50 | 750 |
| GPT-5.4 | 62.50 | 6.25 | 375 |
| GPT-5.4 mini | 18.75 | 1.875 | 113 |
| GPT-5.3-Codex-Spark | research preview | — | — |
| GPT-Image-2 (image) | 200 | 50 | 750 |

- "GPT-5.5 usage **averages 5–45 credits per message**."
- **Relative cost (per token):** GPT-5.4 = **½** of GPT-5.5; GPT-5.4 mini ≈ **1/6.7** of GPT-5.5 input (125→18.75) and **1/6.6** output (750→113); mini ≈ **1/3.3** of GPT-5.4. BUT note GPT-5.5 "uses significantly fewer tokens to achieve results comparable to GPT-5.4," so per-token cost ≠ per-task cost.
- Caveat: Codex's pitch is that GPT-5.5's token efficiency offsets its higher per-token rate — so for the orchestrator, **GPT-5.4 mini is the clear cheap workhorse for routine/subagent tasks**, GPT-5.5 for hard tasks.

**Fast mode surcharge** (confidence: **verified**, `developers.openai.com/codex/speed`)
- Fast mode = **1.5× speed**, higher credit burn. Supported: **GPT-5.5 and GPT-5.4 only.**
- **Multiplier: GPT-5.5 = 2.5× standard credit rate; GPT-5.4 = 2× standard rate.**
- Toggle: **`/fast on` | `/fast off` | `/fast status`** (CLI). Persist: `service_tier = "fast"` + `[features].fast_mode = true` in `config.toml`. ChatGPT sign-in only (API key uses standard API pricing, no fast-mode credits).
- Image generation also burns included limits **~3–5× faster**. Source: `developers.openai.com/codex/cli/features`, `/codex/pricing`

---

## Gaps, uncertainties & contradictions (be skeptical)
1. **Weekly/monthly caps (HIGH PRIORITY):** Current official docs describe **5-hour rolling windows + credits**, with **no weekly/monthly cap** stated. This contradicts the user's lived experience. Could be a model change vs. older 2025 weekly limits, or a banner-only secondary cap. **Verify against the live `chatgpt.com/codex/settings/usage` dashboard / `/status`.** (Confidence the docs omit a weekly number: high; confidence no weekly cap exists at all: low.)
2. **Pricing table "Cloud Tasks" / "Code Reviews" columns** extracted as "Not available" — almost certainly a table-rendering artifact, not factual. Unverified; re-check the live page if those surfaces matter.
3. **Codex + OpenAI Agents SDK (handoffs/traces):** no official integration doc found. Documented programmatic options are the **Codex SDK** and **`codex mcp-server`**. Suggested follow-up: check `github.com/openai/codex/tree/main/sdk` READMEs and the openai-agents docs for an MCP example.
4. **GPT-5.3-Codex-Spark credit rate** is listed only as "research preview" (no number) and has a *separate* usage limit — exact Pro consumption not quantified in docs. It's **Pro-only**, so not usable on the user's Plus plan anyway.
5. Repo `openai/codex` `docs/config.md` (commit `31e428a1`) is a 726-byte pointer to `config-basic` / `config-advanced` / `config-reference` — the website is authoritative for all config details.

**Suggested follow-ups if needed:** fetch `developers.openai.com/codex/config-sample` (a copy-pasteable full `config.toml`), `/codex/permissions` (beta permission-profile keys), and the `sdk/python` + `sdk/typescript` READMEs in `openai/codex` for exact SDK thread/turn APIs.
