# HQ Research Findings Report

## Summary

LiteLLM (OSS, self-hosted) genuinely delivers per-key/per-user/per-team budgets, virtual keys, spend tracking, error- and budget-aware fallbacks, multiple router strategies, tag routing, and OpenTelemetry/callback observability — **but its cost-governance model is fundamentally built for pay-per-token API keys, not subscription seats.** The user's central question resolves with an important nuance: GitHub Copilot CLI and Codex-via-ChatGPT **cannot meaningfully be routed through LiteLLM for cost governance.** Copilot CLI has no custom-endpoint config, and Codex only honors a custom `openai_base_url` when using an API key (not ChatGPT sign-in). LiteLLM *can* consume a Copilot subscription as a backend (`github_copilot/` provider via OAuth device flow), but that's a ToS gray area and saves nothing on a flat-fee seat. On fleet orchestration, **clawrium is a poor fit** (very young, 42★, single-dev, manages a different class of "general assistant" agents, explicitly *not* Copilot/Cursor, and explicitly no-subscription) while **ai-maestro is more relevant but marketing-heavy and immature** (717★, 8 months). The most-proven local multi-agent wrapper is **claude-squad** (7,902★, tmux+worktrees). Git worktrees are the officially-endorsed isolation pattern, GitHub's native merge queue handles convergence, and for no-local-LLM routing, **semantic-router** (healthy) and heuristic rules beat the **abandonment-risk RouteLLM** (stale ~2 years).

---

## Part 1 — LiteLLM as cost-governance gateway

**Repository/docs:** `BerriAI/litellm` — https://docs.litellm.ai · https://github.com/BerriAI/litellm
**Maturity:** Very mature, ~30k+★, daily commits, the de-facto OSS LLM gateway in mid-2026 (verified via active docs with 2026 dates, e.g., support-model note dated "May 18, 2026" on the enterprise page).

### (a) Budgets & spend tracking — VERIFIED, mostly OSS
- **Budget scopes:** global proxy, per-virtual-key, per-user, per-team, per-team-member (`max_budget_in_team`), and per-agent (tpm/rpm + session caps). `budget_duration` supports `30s/30m/30h/30d`. Citation: https://docs.litellm.ai/docs/proxy/users (confidence: **verified**).
- **Spend tracking:** automatic per key/user/team via `LiteLLM_SpendLogs`, priced from `model_prices_and_context_window.json`; returns `x-litellm-response-cost` header. Citation: https://docs.litellm.ai/docs/proxy/cost_tracking (**verified**).
- **OSS vs Enterprise:** The official table lists "virtual keys, spend tracking, budgets, fallbacks, request/response logging" as **OSS**. Citation: https://docs.litellm.ai/docs/enterprise (**verified**).
- **⚠️ Caveats on "per-project":** The first-class **"Projects"** abstraction (per-project budget + isolated spend dashboard) is listed under **Enterprise**, not OSS — https://docs.litellm.ai/docs/enterprise. In OSS you emulate "projects" with **teams** or **per-project virtual keys** (both support `max_budget`). Also, **tag-based *spend tracking*** is flagged **ENTERPRISE** inline (`"tags": [...] # ENTERPRISE: pass tags to track spend by tags`) at https://docs.litellm.ai/docs/proxy/cost_tracking (confidence: **likely** — based on inline doc comment).

### (b) Virtual API keys — VERIFIED, OSS
- `/key/generate` issues `sk-...` keys scoped to models/user/team/metadata; requires a **Postgres DB** + a `master_key`. Citation: https://docs.litellm.ai/docs/proxy/virtual_keys (**verified**).

### (c) Automatic fallbacks (errors AND budget) — VERIFIED, OSS
- **Error fallbacks:** `fallbacks`, `default_fallbacks`, `content_policy_fallbacks`, `context_window_fallbacks`; plus `num_retries`, cooldowns, exponential backoff; client-side override via `extra_body.fallbacks`. Citation: https://docs.litellm.ai/docs/proxy/reliability (**verified**).
- **Budget-aware routing:** `provider_budget_config` (and model/tag budgets) make the router **skip deployments that exceeded their budget and route to ones under budget**; only if *all* exceed does it error (HTTP 429 "crossed budget for provider"). **Requires Redis.** Citation: https://docs.litellm.ai/docs/proxy/provider_budget_routing (**verified**). Note: a per-*key* budget overflow returns an error to the caller (not a silent fallback).

### (d) Routing / aliases / strategies — VERIFIED, OSS
- Model aliases (e.g., `mistral-7b → gpt-3.5-turbo`), load-balancing across deployments sharing a `model_name`, and strategies: **simple-shuffle (default/recommended)**, rate-limit-aware v2, latency-based, least-busy, lowest-cost, custom. Redis recommended for production cooldown/usage tracking. Citation: https://docs.litellm.ai/docs/routing (**verified**).

### (e) Tagging requests — VERIFIED (routing OSS; spend-by-tag Enterprise)
- **Tag routing** via request `tags:[...]`, `x-litellm-tags` header, `enable_tag_filtering`, and `tag_regex`. Useful for free/paid tiers and per-team model access. Citation: https://docs.litellm.ai/docs/proxy/tag_routing (**verified**, OSS).

### (f) Observability — VERIFIED, OSS (with Enterprise routing extras)
- Callbacks/loggers: **OpenTelemetry**, Langfuse, Langsmith, DataDog, GCS/S3/Azure blob, AWS SQS, Lunary, MLflow, Deepeval, DynamoDB, **custom callbacks**; per-request `x-litellm-call-id`; Prometheus metrics. Message redaction (`turn_off_message_logging`). Citation: https://docs.litellm.ai/docs/proxy/logging (**verified**). *Per-key/per-team routing of logs to Langfuse/Langsmith/Arize is Enterprise* (https://docs.litellm.ai/docs/enterprise).

### ★ The key open question: can subscription tools be routed through LiteLLM?

**Short answer: Not in a way that gives you cost governance. LiteLLM governs pay-per-token API-key usage; subscription seats are flat-fee with nothing per-request to budget.** Two directions analyzed:

**Direction A — point the CLI *at* LiteLLM (CLI → LiteLLM → models):**
- **Codex CLI:** *Can* be pointed at a proxy via `openai_base_url` in `~/.codex/config.toml` ("point the built-in OpenAI provider at an LLM proxy") — but this path uses an **API key** (`model_providers.<id>` with `env_key`). When you **"Sign in with ChatGPT"** (the subscription path), Codex authenticates via OAuth to ChatGPT's backend (`chatgpt_base_url`), which is **not** an OpenAI-compatible `/chat/completions` surface that LiteLLM serves. Citations: https://developers.openai.com/codex/config-advanced (`openai_base_url`; project configs are *forbidden* from overriding `openai_base_url`/`chatgpt_base_url`/`model_provider` for security) and https://github.com/openai/codex (README: "Sign in with ChatGPT … You can also use Codex with an API key, but this requires additional setup"). Conclusion: **routing Codex through LiteLLM means abandoning the ChatGPT subscription and paying per-token** (confidence: **likely**, strong inference — no single doc says "subscription can't traverse a proxy," but the auth-path separation makes it so).
- **GitHub Copilot CLI:** The official docs expose **no custom model/endpoint configuration** — interactive/programmatic modes, tool-approval flags, and local/cloud sandboxes only. It is locked to GitHub's Copilot backend and governed by GitHub's premium-request quotas. Citation: https://docs.github.com/en/copilot/concepts/agents/copilot-cli/about-copilot-cli (confidence: **likely** — verified by absence of any endpoint setting).

**Direction B — LiteLLM consumes the subscription as a backend (your app → LiteLLM → subscription):**
- **`github_copilot/` provider exists and works off a paid Copilot subscription** via **OAuth device flow** (no raw API key); supports `/chat/completions`, `/embeddings`, and `gpt-5.1-codex` via the responses API. It works by **injecting VSCode-impersonation headers** (`editor-version`, `Copilot-Integration-Id: vscode-chat`, `user-agent: GithubCopilot/...`). Citation: https://docs.litellm.ai/docs/providers/github_copilot (**verified**).
  - **⚠️ Risk:** This effectively repurposes a Copilot seat as a general LLM API by impersonating the VSCode client — a **ToS/Acceptable-Use gray area**, and since it's a flat monthly fee, it provides **no per-token cost to "govern."** (confidence on ToS risk: **likely**.)
- **No equivalent provider exists for a ChatGPT/Codex subscription** — LiteLLM has no "chatgpt-subscription" backend (confidence: **likely**, verified by absence in provider list).

**Net:** For a mostly-subscription HQ, LiteLLM's real value is governing any **API-key/pay-per-token** traffic (e.g., overflow to Anthropic/OpenAI APIs, cheap-model routing tiers, embeddings). It will **not** put a dollar-budget on the Copilot CLI or Codex(ChatGPT) seats themselves.

---

## Part 2 — Multi-machine fleet orchestration

### `ric03uec/clawrium` — "Agent Fleet Manager" (SSH/Ansible)
**Citation:** https://github.com/ric03uec/clawrium · API: https://api.github.com/repos/ric03uec/clawrium
**Maturity (verified via API):** 42★, 4 forks, **created 2026-03-17 (~3 months old)**, pushed 2026-06-24 (active), **87 open issues**, Python, Apache-2.0, **single-user repo** (owner is a User, not Org). Assessment: **experimental / early-alpha.**
- **What it does:** `kubectl`-style CLI (`clawctl`) that deploys/upgrades/monitors AI agents across hosts **over SSH using Ansible** — no Docker/K8s. Per-host SSH keypair, dedicated `xclm` user with passwordless sudo, provider registry, token tracking/guardrails, local web dashboard (`clawctl gui`).
- **Runtime reqs:** Python 3.10+, `uv`, SSH to hosts, inference API key. Control + target OS: Ubuntu/macOS only (**no Windows**). Citation: README "Requirements" table.
- **⚠️ Suitability red flags for HQ:**
  1. It manages a **different class of agents** — "general-purpose AI assistants" **OpenClaw / Hermes / ZeroClaw / IronClaw**, explicitly *"Unlike coding-focused assistants (Copilot, Cursor)"*. These runtimes are obscure/niche.
  2. **"Claude subscription is NOT supported — API keys only"** (README support table) — directly opposite to the user's subscription-first model.
  3. Inference providers limited to Anthropic/OpenAI/OpenRouter/Ollama. No first-class Copilot CLI / Codex CLI management.
  - **Verdict:** Borrow the SSH+Ansible *pattern*, but clawrium itself is **not a fit** and too immature to depend on.

### `23blocks-OS/ai-maestro` — multi-machine agent orchestrator + dashboard
**Citation:** https://github.com/23blocks-OS/ai-maestro · API: https://api.github.com/repos/23blocks-OS/ai-maestro
**Maturity (verified via API):** **717★**, **created 2025-10-10 (~8 months)**, pushed 2026-06-13 (active), TypeScript, org-owned. Assessment: **early but more substantial than clawrium; heavily marketed.**
- **What it does:** One dashboard (http://localhost:23000) over **tmux / Docker / AWS EC2 / ECS-Fargate** deployment modes; **peer-mesh, no central server**; **Agent Messaging Protocol (AMP)** for agent-to-agent comms; cloud agents Terraform-managed; "move agents between machines." Explicitly **"Works with … Claude Code, Codex, Aider, Cursor"** — i.e., it wraps terminal agent CLIs.
- **Runtime reqs:** Node.js 18+, tmux; one-line `remote-install.sh`; Windows via WSL2. Citation: README.
- **⚠️ Skeptic's notes:**
  1. README is **marketing-heavy** ("building real companies," "80+ agents," founder narrative) — objectivity caution.
  2. Relies on a constellation of **self-published "open protocols"** (AMP/AID/AAP at agentmessaging.org / agentids.org / agentactions.org) of unproven adoption.
  3. **Key architectural point:** like claude-squad, it runs agent CLIs **as subprocesses in tmux** — it does **not** intercept LLM traffic. So subscription auth "just works," but you get **zero per-request cost governance** from it (reinforces the Part 1 conclusion).
  - **Verdict:** The closest off-the-shelf match to the HQ vision (multi-machine, dashboard, A2A messaging, supports Codex/Claude CLIs), but **treat as experimental**; validate the mesh/messaging claims before betting on them.

### Stronger / more-mature SSH fan-out alternatives
For a small personal fleet, **boring + proven** beats both projects for the dispatch layer:
- **Ansible** — agentless SSH orchestration; the same engine clawrium wraps. Use directly for fan-out/config (**verified** mature). 
- **`Nukesor/pueue`** — **6,242★, Rust, Apache-2.0, created 2015, pushed 2026-05-15 (active, very mature)** — daemon + CLI task queue: queue/pause/resume/parallelism-limit shell commands. Run `pueued` per machine as the local job queue. Citation: https://github.com/Nukesor/pueue (**verified**). *Caveat: single-machine scope; combine with SSH for multi-host.*
- **Plain `ssh` + `tmux`** (durable sessions), **GNU parallel** / `xargs -P` for command fan-out, and `sshpass` only where keys aren't viable (prefer SSH keys + `~/.ssh/config` host aliases). These are battle-tested and dependency-light (confidence: **verified** as established tooling).
- **`smtg-ai/claude-squad`** (see Part 3) — best if "fleet" mostly means *many agents per machine* rather than many machines.

---

## Part 3 — Git worktrees for parallel AI agents

**Official mechanics (VERIFIED):** https://git-scm.com/docs/git-worktree — `git worktree add/list/move/lock/remove/prune/repair`; `-b/-B <branch>`, `--detach`, `--lock`, `--force` (twice to override locks/unclean removal), `prune --dry-run`, `list --porcelain -z` for scripting.

**Officially-endorsed pattern (VERIFIED):** Claude Code documents worktrees as *the* parallel-session pattern: `claude --worktree feature-auth` ("Each worktree is a separate checkout on its own branch"; run a second name in another terminal for isolated parallel work; dedicated `/en/worktrees` page covers cleanup and `.worktreeinclude`). Citation: https://code.claude.com/docs/en/common-workflows (**verified**).

**Well-regarded wrapper — `smtg-ai/claude-squad`:** **7,902★, 564 forks, Go, AGPL-3.0**, created 2025-03-09, pushed 2026-06-17 (active). Manages multiple Claude Code / **Codex** / Gemini / Aider sessions, each in **its own isolated git workspace (worktree) + tmux session** ("no conflicts"); profiles to launch different agents; commit/push/checkout from a TUI; prereqs **tmux + gh**. Citation: https://github.com/smtg-ai/claude-squad (**verified**). ⚠️ **AGPL-3.0** copyleft — note license implications if you build on it.

**Best-practice isolation checklist (synthesized; mechanics verified, isolation guidance is established practice → confidence: likely):**
- **Per-worktree env/config:** set distinct `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, `HOME`-scoped tool dirs, and agent state dirs (e.g., `CODEX_HOME`, Claude config) per worktree so agents don't clobber each other's auth/history/caches. (Codex's `CODEX_HOME` is explicitly relocatable — https://developers.openai.com/codex/config-advanced.)
- **Dependencies:** each worktree needs its **own `node_modules` / `.venv`** (don't symlink a shared one — lockfile/ABI drift). `.worktreeinclude` (Claude Code) helps seed untracked files like `.env`.
- **Port collisions:** assign a per-worktree base port (e.g., derive from an index/hash) via env var; never hard-code dev-server/db ports.
- **Database/state collisions:** per-worktree DB name/schema or container, and unique temp dirs; avoid a shared dev DB.
- **Cleanup:** `git worktree remove <path>` (use `--force` if dirty), then `git worktree prune` to clear stale admin entries; `git worktree list` to audit. Tear down the matching tmux session, containers, and ports.

---

## Part 4 — Sequential rebase / merge convergence

**Primary, native option — GitHub Merge Queue (VERIFIED):** https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue
- Enable via branch protection **"Require merge queue"**; it batches/serializes merges, **tests each PR against the latest base + earlier queued PRs** so main never breaks. CI must handle the **`merge_group`** event (GitHub Actions) or build the temp branch prefix **`gh-readonly-queue/{base_branch}`** (third-party CI). Settings: **merge/rebase/squash** method, **build concurrency 1–100**, and **"Only merge non-failing pull requests"** grouping. (**verified**)
- **⚠️ Availability caveat:** merge queue is free for public repos; for **private repos it generally requires GitHub Team/Enterprise** — verify against the user's plan for 50–100 personal private repos (confidence: **unverified** — I did not fetch a definitive plan-availability statement; recommend confirming).

**Recommended convergence pattern (synthesized):**
1. Each agent → branch in its worktree → PR.
2. **CI gate before merge** (build/test/lint as required status checks) — the merge queue *re-runs* checks against the rebased combination, catching semantic conflicts that textual merges miss.
3. **Serial rebase queue** so N parallel branches land one-at-a-time onto a moving `main`, each rebased on the prior result.
4. **Automated textual-conflict handling** is limited — use `rerere` (`git config rerere.enabled true`) to replay known resolutions; escalate true conflicts to an agent/human. (Confidence: **likely**, established practice.)

**Third-party alternatives (from general knowledge → confidence: likely; verify currency):**
- **Mergify** — rules-based merge queue + automation layered on GitHub (good for solo/small without Enterprise).
- **Graphite** — stacked-PR workflow + merge queue, designed for high parallel-PR throughput.
- **bors / bors-ng** — the original "test-before-merge" serial queue (older; check maintenance status before adopting).

---

## Part 5 — Heuristic semantic routing WITHOUT a local LLM

**`aurelio-labs/semantic-router` (RECOMMENDED, healthy):** **3,634★, 340 forks, MIT**, created 2023-10, pushed 2026-05-23 (active). Citation: https://github.com/aurelio-labs/semantic-router (**verified** stats). Embedding-similarity router (match utterances to predefined "routes"). **Fits "no local LLM"** if configured with **hosted encoders (OpenAI/Cohere)** rather than the local HuggingFace/FastEmbed default — note an embedding model ≠ an LLM and hosted embeddings are cheap (confidence on hosted-encoder support: **likely**).

**`lm-sys/RouteLLM` (⚠️ ABANDONMENT RISK):** **5,069★, 398 forks, Apache-2.0**, created 2024-06-03, **last push 2024-08-10 — ~2 years stale as of mid-2026.** Citation: https://github.com/lm-sys/RouteLLM (**verified**). Strong-vs-weak-model router framework, but several routers expect a **local classifier** (against the user's constraint) and the project looks **dormant** — adopt only with caution, prefer for ideas over dependency.

**Concrete no-LLM heuristic schemes (synthesized; confidence: likely — standard engineering patterns):**
1. **Keyword/regex intent tags:** map verbs/nouns to tiers — e.g., `^(typo|rename|format|bump|comment)` → **cheap** model; `(refactor|migrate|design|architect|debug.*race|security)` → **expensive**. Trivial, transparent, deterministic.
2. **Size/complexity signals:** route by `git diff --numstat` line count, number of files touched, prompt token length, and repo "tier." E.g., diff > 200 LOC or > 5 files or prompt > 8k tokens → escalate.
3. **Task-type front matter:** require the orchestrator/issue template to declare `task_type: {chore|feature|bugfix|architecture}` and map type→model. Pairs perfectly with **LiteLLM tag routing** (`tags:["cheap"]`/`["expensive"]`) as the enforcement layer (https://docs.litellm.ai/docs/proxy/tag_routing).
4. **Escalation ladder (cost-first):** always try the cheap model first; on failure signals (tests still red after N tries, low self-reported confidence, output too short/empty), **retry on the expensive model** — implement as a LiteLLM `fallbacks` chain from cheap→expensive (https://docs.litellm.ai/docs/proxy/reliability).
5. **Small *hosted* classifier (still no local LLM):** a single cheap hosted call (e.g., `gpt-*-mini`/Haiku-class) returning `{tier: cheap|expensive}` as JSON, or a hosted **embeddings + logistic-regression/centroid** classifier trained on a few labeled tasks. Costs a fraction of a cent per routing decision.

**Note:** LiteLLM itself does **not** classify task *complexity* — its router picks among deployments by model name/tags/load/cost/latency. Complexity classification must happen **in HQ before** the LiteLLM call; LiteLLM then *enforces* the choice (and budget caps).

---

## Cross-cutting contradictions & risks
- **Contradiction (subscription support):** clawrium says *"Claude subscription is NOT supported — API keys only,"* whereas LiteLLM *does* support a **Copilot** subscription backend (`github_copilot/`). Different scopes — but it underscores that **subscription support is inconsistent and tool-specific** across the ecosystem.
- **Core risk for HQ's premise:** the whole stack of local orchestrators (clawrium, ai-maestro, claude-squad) **runs agent CLIs as subprocesses and never sees token usage** — so **dollar-level cost governance over subscription seats is essentially unavailable**; you can only manage *seat count* and lean on each vendor's quota (GitHub premium requests; ChatGPT plan limits).
- **Maturity risks:** clawrium (3 mo, 42★, solo) and ai-maestro (marketing-heavy, unproven protocols) are **experimental**; RouteLLM is **likely abandoned**. claude-squad, pueue, Ansible, git worktrees, GitHub merge queue, and LiteLLM are the **dependable** building blocks.
- **Legal/ToS risk:** using LiteLLM's `github_copilot/` provider to serve arbitrary apps **impersonates the VSCode client** — review GitHub's Copilot terms before relying on it.

## Gaps & uncertainties (suggested follow-ups)
1. **Codex+ChatGPT through a proxy:** I found no explicit doc stating subscription traffic *cannot* traverse LiteLLM; inferred from `chatgpt_base_url` vs `openai_base_url` separation. **Follow-up:** fetch https://developers.openai.com/codex/auth and the Config Reference for `chatgpt_base_url` semantics.
2. **Merge queue on personal private repos:** plan-availability not verified. **Follow-up:** GitHub Plans/merge-queue availability docs.
3. **LiteLLM tag-based *spend tracking* = Enterprise:** based on an inline `# ENTERPRISE` comment; **follow-up:** the Enterprise feature matrix / `tag_budgets` doc to confirm whether per-tag *budgets* (not just tracking) are gated.
4. **ai-maestro "move agents between machines" + AMP** claims are from the README only — not independently verified in code. **Follow-up:** read `23blocks-OS/ai-maestro` `src/` (mesh + AMP implementation) and `docs/ECOSYSTEM.md`.
5. **semantic-router hosted-encoder cost/latency** for routing at scale — not benchmarked here; **follow-up:** its `encoders/` docs for OpenAI/Cohere config.
6. I could not call `github/get_me` (not available in this environment); identity/org context was not retrieved, but it doesn't affect these public-repo findings.
