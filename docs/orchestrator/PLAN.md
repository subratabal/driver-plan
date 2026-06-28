# HQ Orchestrator ("driver") — Deep Research, Architecture & Phased Plan

> **Status:** DRAFT FOR APPROVAL — research + architecture + phased plan only. **No build yet.**
> **Owner:** @subratabal · **Home of this doc:** `hq/driver/docs/orchestrator/PLAN.md`
> **Date:** 2026-06-24 · **Lineage:** otto "Founder Ops" venture · idea `014-tmux-opencode-agent-orchestration` · idea `029-hubos-portfolio-governance`
> **Source material:** `hq/driver/docs/chat/*` (5 transcripts), `agnt/docs/agnt_control.md`, `hq/operating-framework/HQ_STEERING_MODEL.md`, live session-store telemetry.

---

## 0. How to read this document

This is a **plan to build a cost-efficient, governed, multi-project, multi-machine AI coding
orchestrator** — internally code-named **`driver`** (the thing that *drives* the fleet).

- Sections 1–3 = the why, the evidence, and the operating principles.
- Sections 4–5 = how it fits the existing hub and what substrate already exists (so we build **on** it, not around it).
- Sections 6–9 = the architecture and the build-vs-buy reasoning.
- Section 10 = the **phased roadmap** — the concrete steps to bring this to reality.
- Sections 11–13 = open decisions, risks, appendices.

Nothing here is built yet. The next action after approval is **Phase 0**.

---

## 1. Executive summary

Today, a single frontier model (Claude Opus 4.8) does almost everything — including work a
shell script or a cheap model should do — across a portfolio of ~100 projects run as manually
managed parallel sessions. This is expensive, hard to steer, and unprioritised.

The fix is **not "pick a cheaper model."** It is a **control plane** that routes each unit of
work along **two orthogonal dimensions** and enforces **per-project budgets and priorities**:

1. **Cost / capability routing** — *which engine does the work*: no-LLM script → cheap model →
   workhorse model → frontier model, chosen by task complexity × project tier × remaining budget.
2. **Risk / governance routing** — *how the result is allowed to land*: which files an agent may
   touch (ownership zones A/B/C) and which review path applies (auto-merge → engineer → architect),
   chosen by a quantitative risk score.

Crucially, **both dimensions already have a home in the hub**: the cost dimension is the theme of
the `driver/docs/chat` research; the risk dimension is fully specified in `agnt/docs/agnt_control.md`
("Agentic Coding Control Framework"). Neither alone is sufficient. **`driver` unifies them** and
plugs into the existing monitoring tools, registries, and operating framework.

The headline recommendation: **automation-first, tiered models as the default, frontier models as
the exception, governed by per-project budgets — assembled as a thin custom "HQ brain" on top of
the tools that already exist, not a new framework.**

---

## 2. The problem, quantified

### 2.1 The spend is concentrated in one frontier model

Live `~/.copilot/session-store.db` telemetry, **last 30 days** (cloud-synced sessions):

| Model | Calls | Input tokens | Output tokens | Indicative cost* |
|---|---:|---:|---:|---:|
| **claude-opus-4.8** | **4,152** | **981.6M** | 7.0M | **~$5,080** |
| gpt-5.5 | 1,596 | 166.5M | 0.9M | ~$860 |
| gpt-5.4-mini | 1,192 | 119.6M | 1.3M | ~$96 |
| gpt-5.4 | 938 | 115.7M | 0.7M | ~$300 |
| claude-sonnet-4.6 | 1,028 | 53.5M | 0.9M | ~$173 |
| gemini-3.1-pro | 476 | 39.1M | 0.1M | — |
| gemini-3.5-flash | 138 | 16.5M | 0.02M | — |
| claude-fable-5 | 146 | 15.9M | 0.5M | — |
| gpt-5.3-codex | 99 | 12.2M | 0.05M | — |

\* Indicative, using the per-1M pricing captured in `driver/docs/chat/deep-research-report.md`.
Input tokens are inflated by context/caching, so absolute £ is lower with prompt caching — but the
**distribution** is the point.

**Opus 4.8 alone = ~64% of all input tokens and ~75% of estimated spend, across 4,152 calls.**
That is precisely the stated pain: "most of the time I'm running Opus 4.8 on everything." A large
share of those 4,152 calls are routine (git sync, status, summaries, small edits) that a script or
a cheap model could do.

### 2.2 The work is concentrated in a few repos, but spread thin elsewhere

Same window: only **8 distinct repositories / 158 sessions** saw AI activity
(`sb-kdk`=34, `lms_plan`=10, `hq`=8, `koodooka_misc`=5, `kio-plan`=4, …) — even though the hub
holds **104 git repos** and ~100 catalogued projects. Agent split: **Copilot CLI = 121 sessions,
Copilot Code Review = 37**. Conclusion: **most of the portfolio is dormant; spend should follow
priority, not sprawl.** Tiering is the highest-leverage lever.

### 2.3 The operational pain

- Manual management of many parallel sessions (no central dispatch, monitor, or steer).
- No per-project or per-tier budget enforcement → "Codex hit weekly/monthly caps."
- Routine chores consume frontier-model context instead of being scripted.
- No isolation discipline → risk of agents colliding on the same repo/files.
- No standard "verify before it lands" gate across the fleet.

---

## 3. Operating principles (decisions already locked)

1. **Script-first.** If a deterministic script or `gh`/`git` command can do it, **no LLM is used**
   (git pull/push/fetch/status, branch sync, installs, lint, tests, CI summaries, inventory scans).
2. **Tier everything.** Each project gets an attention tier (1/2/3); each task gets a complexity
   tier. Spend follows tier, not noise.
3. **Cheapest engine that can succeed**, escalate only on genuine need or after one failed cheaper
   attempt. Repeated cheap retries can cost more than one strong run — escalation is allowed.
4. **One task → one worktree** for any concurrent change; never two live agents on the same files.
5. **Durable context over re-prompting** — `AGENTS.md` / path instructions / project cards reduce
   token bloat and keep behaviour stable across repos.
6. **Parallelism only when the work is actually parallel** — subagents/fleets cost more, justified
   only for separable units.
7. **Governance-first** (from `agnt_control.md`) — ownership zones + risk scoring decide what lands
   automatically vs needs review. Speed without governance creates debt.
8. **No local models** (decision). The cheap lane uses hosted cheap models + pure scripts.
9. **Build on the hub, don't reinvent.** Extend existing tools/registries; respect the role split.
10. **Plan before build.** This document is approved before any code is written.

---

## 4. Where `driver` fits in the hub

### 4.1 Portfolio lineage — this is an existing venture, not a new one

`driver` is the execution arm of work the portfolio already recognises:

- **`otto` — "Founder Ops"** venture in `PORTFOLIO_SPINE.tsv` (capsule `prj/pl/rudr;prj/pl/kio;prj/pl/codoole`, lens *agent-led+friend*, agent_cases `39`).
- **idea `014` — tmux-opencode agent orchestration** (prior art at `dev/pl/tools/tmux-opencode`).
- **idea `029` — HubOS portfolio governance** (the control-plane idea).

`driver/` is the **fresh, clean home** for the spec/plan; it supersedes the scattered prior attempts.

### 4.2 Respect the role split (from `HQ_STEERING_MODEL.md §3, §15.2)

| Layer | Responsibility | What `driver` puts here |
|---|---|---|
| `hq/` | decide, define, align, navigate | This plan, the policy/config, the project index, dashboards-as-decisions |
| `ops/` | plan, track, review, schedule | Per-project run logs, weekly steering outputs, budgets ledger |
| `dev/` | build, run, ship **code** | **The orchestrator executable code** (HQ should *not* be a code workspace) |
| `data/` | large artifacts | Spend DB, telemetry exports |
| `agnt/` | reusable agent guardrails/templates | Agent definitions, routing prompts, ownership-zone policy |

**Architectural recommendation:** the *spec/governance/config* lives in `hq/driver/`, but the
**runnable orchestrator code should live in `dev/pl/tools/driver/`** (sibling to `tmux-opencode`),
with shared agent assets in `agnt/`. This keeps `hq/` a decision surface, per its own rules.
*(Open decision D1 — confirm code home.)*

### 4.3 Relationship to existing tools (extend, don't duplicate)

| Need | Existing tool to extend | Gap `driver` adds |
|---|---|---|
| Session monitoring (multi-machine, multi-tool) | `hq/tools/project-status.py`, `session-inventory.py` | live "fleet view" + steer actions |
| Token/effort analytics (Copilot + Codex) | `hq/tools/copilot-analytics.py` | **budget *enforcement*** (pre-flight), not just reporting |
| Project list & priority | `ops/projects/MASTER_PROJECT_LIST.md`, `PORTFOLIO_PRIORITY.md`, `studio/registry/PORTFOLIO_SPINE.tsv` | a **single machine-readable index** unifying them |
| Governance | `agnt/docs/agnt_control.md` | an **executable** policy engine + risk scorer |
| Steering cadence | `HQ_STEERING_MODEL.md` weekly loop | automated inputs to the loop |

---

## 5. Existing substrate inventory (what we build ON)

- **Registries / priority:** `studio/registry/PORTFOLIO_SPINE.tsv` (10 friend ventures, rich cols),
  `VENTURE_ROSTER.md`, `NAME_MAP.md`; `ops/projects/MASTER_PROJECT_LIST.md` (~100 projects, 5 tracks,
  11-state status key, paths+types), `PORTFOLIO_PRIORITY.md` (P0/P1/P2 + 5-factor scoring rubric),
  `PROJECT_PRIORITY_CATALOG.md` (77-project catalog), `studio/ideas/*` (34 capsules) +
  `exploration/{CANDIDATE_PROJECTS.tsv(60), PRIORITY_REVIEW_BOARD.tsv(17)}`.
- **Monitoring:** `tools/copilot-analytics.py` (Copilot+Codex token/effort), `tools/project-status.py`
  (multi-machine session browser), `tools/session-inventory.py` (data layer), `hq/*sessions*.csv`
  (978 rows), live `~/.copilot/session-store.db` + `~/.codex/*.sqlite`.
- **Governance:** `agnt/docs/agnt_control.md` (modes, 10 control layers, zones A/B/C, risk scoring
  engine, control-plane architecture, maturity model).
- **Agent assets:** `agnt/` — `guard/` (enforcement, languages, `PROMPT_TEMPLATE.md`), `tmpl/`,
  `PRD-TEMPLATE.md`, `docs/agentic-process-types-and-best-approaches.md` (7 process types),
  `docs/opencode-agentic-brainstorm.md`.
- **Prior orchestration art:** `dev/pl/tools/tmux-opencode` (`control-center.py`, `git_operations.py`,
  `src/tmux_opencode/{agents,communication,metrics,persistence}`, `scaling_policies.yaml`). Treat as
  **demo/POC to harvest** (tmux session mgmt, git automation patterns), **not** a base to adopt whole.
- **Operating framework:** `HQ_STEERING_MODEL.md` (role split, lifecycle/health/attention status,
  weekly steering loop, proportional Tier 1/2/3 dossiers), `HUB_OPERATING_FRAMEWORK.md`.
- **Mount & machines:** `/home/subrata/hub` is a **shared mount across all PCs** (SSD-hosted on the
  i5 box). Machines: Windows HQ, Legion Slim 7 (heavy), Lenovo i5, Slidebook (utility); external HDD
  on the Lifebook for backup. Portable Python on every machine.
- **Superseded spike (reference):** `hq/driver/ref/gemini-prototype/` (the throwaway `devhq.py` +
  yaml + db from the prior Gemini session — kept for reference, not the basis of the design).

---

## 6. Conceptual architecture

### 6.1 The two routing dimensions (the core synthesis)

Every incoming task is classified on **two independent axes** before anything runs:

```
                COST / CAPABILITY axis  ───────────────▶  (which engine?)
                L0 script · L1 cheap · L2 workhorse · L3 frontier
RISK / GOVERNANCE
axis (how it lands?)
Zone C auto · Zone B engineer · Zone A architect / human line-by-line
```

- **Cost axis** answers *"what is the cheapest engine that can do this well?"* — inputs: task
  complexity, project tier, remaining budget, prior-attempt failures.
- **Risk axis** answers *"how dangerous is the change, so how must it be reviewed and where may the
  agent write?"* — inputs: ownership zone of touched files, risk score (files, lines, migrations,
  deps, infra, cross-module).

A cheap task can still be high-risk (a one-line auth change) and a complex task can be low-risk (a
large new test file). **Decoupling them is what prevents both overspend and unsafe merges.**

### 6.2 The capability/cost execution ladder

| Lane | Engine | Use for | Default models (subject to availability) |
|---|---|---|---|
| **L0 — No LLM** | shell / `gh` / `git` / Python | pull, fetch, push, status, branch sync, install, lint, test, CI summary, inventory scan, file moves | — |
| **L1 — Cheap** | hosted mini/flash + research | classify/route, summaries, triage, tiny edits, log reading, **web-grounded research** | gpt-5-mini, **gemini-3-flash (API)**, gpt-5.4-mini · **Perplexity Sonar** (research) |
| **L2 — Workhorse** | balanced agentic | codebase exploration, medium multi-file edits, test scaffolding | **gpt-5.4-mini (default)**, Copilot **Auto**, Codex gpt-5.4-mini, **Gemini 3.x Pro (CLI/API)** |
| **L3 — Frontier** | deep reasoning | architecture, gnarly debug, deep refactor, critical review on A-tier | gpt-5.5, claude-opus-4.8/4.7 — **exception only** |

Rule: **start at the lowest lane the task plausibly needs; escalate on stall or after one failed
cheaper attempt; stay in the frontier lane only until the hard part is done.** Copilot **Auto** is
itself a bounded governor (it never routes to Opus/5.5) and earns a 10% discount — it is the
sensible default for L2 on the Copilot side.

### 6.3 The risk/governance lane (from `agnt_control.md`)

- **Ownership zones** (file location decides zone; when in doubt, classify one zone higher):
  - **Zone A (human-only):** auth, payments/financial calc, security/crypto/keys, infra/deploy,
    DB schema. *AI may read, not modify* (exception process only).
  - **Zone B (restricted):** API/business logic, data pipelines, integrations → **engineer review**.
  - **Zone C (AI-friendly):** UI, tests, docs, helpers, generated code → **auto-merge if checks pass**.
- **Risk score** (additive): +1/file, +3 if >3 files, +4 Zone B, +4 correctness-critical path,
  **+10 DB migration**, +3 new dependency, +5 infra, +2/+5 for >100/>300 lines, +3 cross-module;
  minus mitigations (well-tested paths, purely-additive Zone C, reliable agent, pre-approved pattern).
- **Routing:** Zone C 0–4 → auto; Zone C 5–10 → engineer; any Zone B → engineer (zone floor);
  score 11+ → architect; Zone A exception → architect + line-by-line.
- **Hard limits (never overridden):** max 5 files/task, max 300 added lines/task, max function
  complexity 10, Zone A always blocked (use exception). These **also feed Layer-1 task decomposition**
  — tasks that would exceed limits are rejected back for splitting *before* any agent runs.

### 6.4 The unified task envelope

A task moving through `driver` carries one structured record (the "task envelope"):

```yaml
task_id: drv-2026-06-24-0007
project: aql-web                 # key into PROJECT_INDEX
sponsor: subratabal              # accountable human
intent: "add workshop signup validation"
acceptance: ["form rejects invalid email", "unit test added"]
target_files: [src/app/signup/*]
# --- derived by driver ---
project_tier: 1                  # attention tier from registry
complexity: B                    # L1/L2/L3 classification
cost_lane: L2
model: gpt-5.4-mini
machine: legion-slim7
zones_touched: [C, B]
risk_score: 7
review_route: engineer
budget_ok: true                  # pre-flight governor verdict
worktree: /tmp/drv-wt/aql-web/drv-...-0007
status: queued|running|verifying|review|merged|failed|rejected
```

### 6.5 The control plane (extends `agnt_control.md §9`)

`driver` = the existing agentic control plane **plus a cost governor and a model router**:

```
Feature/Task (human sponsor)
        │
   Intake & validation        ← Layer-1 decomposition; reject oversized/architecture-language tasks
        │
   PROJECT_INDEX lookup        ← tier, class, process-type, canonical home, machine, budget, zones
        │
   Cost governor (pre-flight)  ← remaining daily/weekly budget for project+tier; allowed lanes
        │
   Complexity classifier (L1)  ← heuristics first, cheap model only if ambiguous → cost lane + model
        │
   Risk scorer                 ← zones touched + diff-shape estimate → review route
        │
   Dispatcher                  ← pick machine (mount-aware) + create git worktree (isolation)
        │
   Executor                    ← run scripted action (L0) OR Copilot/Codex CLI session (L1–L3)
        │
   Verify gate                 ← project verify_command (lint/test/build) inside the worktree
        │
   Review route                ← auto-merge (Zone C pass) | engineer | architect | human line-by-line
        │
   Convergence                 ← sequential rebase queue → merge → cleanup worktree
        │
   Ledger + analytics          ← spend, outcome, rejection feed copilot-analytics + budget tuning
```

### 6.6 Worktree isolation model

- One task → `git worktree add <path> -b drv/<project>/<task_id>`; agent runs **only** in that dir.
- Per-agent state isolation: set `XDG_CONFIG_HOME`/`XDG_CACHE_HOME`, `CODEX_HOME`, and the Copilot
  session dir per worktree so two Copilot/Codex sessions never share auth/history/caches.
- Each worktree gets its **own** `node_modules`/`.venv` (don't symlink — lockfile/ABI drift);
  `.worktreeinclude` seeds untracked files like `.env`; allocate per-worktree ports + disposable DB
  schemas to avoid collisions.
- Cleanup: `git worktree remove` + `git branch -D` + `git worktree prune` after merge/abandon.

### 6.7 Multi-machine dispatch over the shared mount

Because `/home/subrata/hub` is mounted on every machine, **the registry, queue, ledger, and worktrees
are all visible everywhere** — this dramatically simplifies dispatch:

- **MVP (recommended start):** a **shared file/SQLite job queue on the mount**; a lightweight worker
  (`driver worker`) runs on each machine, claims jobs tagged for it (atomic claim via SQLite/`flock`),
  executes locally, writes results back to the mount. No SSH orchestration framework needed.
- **Machine roles:** Windows = HQ/monitor/decide; Legion = heavy build/test/L3; Lenovo i5 = medium/L2;
  Slidebook = utility/L0–L1. Encode in the registry's `preferred_machine`.
- **Later option:** SSH/`tmux` fan-out (harvest from `tmux-opencode`) or evaluate OSS fleet tools
  (clawrium / ai-maestro) — *only if the shared-queue MVP proves insufficient* (see §9).
- **Caution:** mount latency/locking. Use atomic claims; keep worktrees on **local** disk (`/tmp`),
  not the mount, to avoid cross-machine FS contention; the mount holds only queue/ledger/registry.

### 6.8 Budget governance

Two enforcement layers, because there is **no automatic model-downgrade when a Copilot budget is
exhausted — requests are simply blocked** (verified for Enterprise):

1. **Platform budgets (hard stop):** Copilot **Enterprise** budgets at **user/cost-center/org/
   enterprise** (no per-repo); **only the user-level budget is an always-hard-stop**. The backstop wall.
2. **`driver` pre-flight governor (soft, graceful):** before dispatch, check the project's
   daily/weekly spend (from the analytics DB) vs its tier budget; if near the wall, **downgrade the
   cost lane or defer** *before* hitting the hard block. This is the "degrade before the wall" rule.

Per-project budgets + allowed-lanes live in `PROJECT_INDEX`; spend is read from the existing
`copilot-analytics.py` data sources (Copilot + Codex), so governance reuses real telemetry.

---

## 7. The unified project registry (`PROJECT_INDEX`)

The user requirement: **cover the whole hub** (spine/roster are incomplete), then prioritise.

### 7.1 Sources to merge (one-way, generated — never hand-maintained twice)

`PORTFOLIO_SPINE.tsv` (10 ventures) ∪ `MASTER_PROJECT_LIST.md` (~100) ∪ `PROJECT_PRIORITY_CATALOG.md`
(77) ∪ `PORTFOLIO_PRIORITY.md` (P0/P1/P2) ∪ `studio/ideas/*` (34) ∪ filesystem scan of `prj/`, `dev/`,
`ops/` and the **104 git repos** ∪ live session activity (which repos actually see work).

### 7.2 Schema (adopt the hub's *existing* vocabularies — coherence over invention)

| Field | Source vocabulary |
|---|---|
| `id`, `name`, `domain` | spine / master list |
| `canonical_home` | `HQ_STEERING_MODEL §15.2` homes table (`dev/ops/hq/data/agnt`) |
| `class` | steering §15.1: product/library/pack/pipeline/planning/data/archive |
| `process_type` | `agnt/docs/agentic-process-types` (1 Rapid…7 Data pipeline) → picks workflow + quality gates |
| `lifecycle` | steering §7.1: idea…active…production…archived (reuse master-list status key) |
| `health` | steering §7.2: green/yellow/red |
| `attention_tier` | steering §7.3: Tier 1/2/3 (maps to P0/P1/P2) |
| `default_lane` / `escalation_lane` / `allowed_lanes` | driver (cost axis) |
| `default_zone_map` | agnt_control zones A/B/C per path |
| `preferred_machine` | driver (Legion/i5/Slidebook) |
| `daily_budget` / `weekly_budget` | driver (by tier) |
| `verify_command` | driver (lint/test/build for the verify gate) |

### 7.3 Tiering rubric (reuse the existing one)

Use `PORTFOLIO_PRIORITY.md`'s **5-factor 1–5 score** — Revenue (near-term), Speed-to-ship (7 days),
Leverage (reusable), Confidence (we know how), Fit (narrative) — to assign attention tier:

- **Tier 1 (A):** P0/P1 — frontier allowed, 1 heavy + 1 mini helper concurrency, full dossier.
  *(e.g., AQL GTM/website, Money Mate, smartllm, aspra-api/gui, academy-ml-workflows.)*
- **Tier 2 (B):** P2 / important-not-urgent — L1/L2 + Auto first, 1 session, short card.
- **Tier 3 (C):** rest / dormant / reference — scripts + cheap only, no continuous agents, inventory only.
- **Archive:** no AI unless revived.

---

## 8. Platform capabilities & constraints (verified 2026-06-24)

> Verified by a 3-agent research pass against official GitHub/OpenAI/OSS docs; full reports with
> citations in `driver/docs/orchestrator/research/{copilot,codex,oss}-findings.md`.

### 8.1 GitHub Copilot — the user is on **Enterprise** (primary engine)

**Programmable CLI (how `driver` drives it):** `copilot -p "<prompt>"` runs headless and exits.
Verified flags: `--model`, `--allow-tool`/`--deny-tool`/`--allow-all-tools`/`--available-tools`,
`--allow-all`/`--yolo`, `--no-ask-user` (essential unattended), `--add-dir`, `--agent NAME`,
`--continue`/`--resume`, `--silent` (pipe-friendly; **no `--json` for the agent reply** — use the
SDK/ACP for structured output), `--cloud`, `--share`/`--share-gist`. Server modes:
`copilot --headless --host … --port …`, `copilot --acp --stdio|--port`. Auth needs a **fine-grained
PAT v2 with the "Copilot Requests" permission** (classic `ghp_` unsupported).

**Official Copilot SDK (preferred integration):** 6 languages incl. **Python `github-copilot-sdk`**;
speaks JSON-RPC to the CLI (CLI = the agent loop). Exposes custom tools, MCP, **fleet mode** (parallel
subagents; default low-cost model, pin per subtask), **BYOK** (OpenAI/Anthropic/Azure/**Ollama/vLLM/
LiteLLM**; BYOK uses the *provider's* billing, **not** Copilot credits), and **OpenTelemetry** (traces +
metrics incl. **token usage** → cost attribution). `session.idle` = reliable "done". → `driver` embeds
via the SDK and captures spend via **OTel**, not just DB scraping.

**Billing & budgets (decisive):** metered in **AI credits ($0.01 each, pooled)**; Enterprise includes
**3,900 credits/user/mo** (promo 7,000 Jun–Sep 2026). Billed: Chat, **CLI**, cloud agent, Spaces, Spark.
**Free (not billed): completions + next-edit.** Budget levels: **user / cost-center / org / enterprise**
(**no per-repo budget**). **Only the user-level budget is an always-hard-stop;** the rest bite only in the
metered phase and only if "stop usage" is enabled (OFF by default). Enforcement = "lowest remaining
headroom wins." **No automatic downgrade on exhaustion — it hard-blocks.** → core justification for the
`driver` pre-flight governor (degrade *before* the wall).

**Auto:** intelligent router (GA in CLI + cloud agent), **10% model-cost discount**, reserves expensive
reasoning for hard tasks → ideal **L2 default**. **Cloud agent:** Actions-powered, **hard limits ≤59
min/session, single repo, single branch, one PR**; **automations** on cron/issue/PR events (single repo)
→ great backstop for **B/C chores**. **Concurrency:** no published numbers; SDK scales horizontally (more
headless CLI servers + your own locking + shared storage; 30-min idle timeout) — the shared hub mount
fits shared session storage. **Custom agents:** `.agent.md` in `.github/agents/` or `~/.copilot/agents/`
(≠ `AGENTS.md` instructions); MCP config `~/.copilot/mcp-config.json`.

### 8.2 OpenAI Codex — the user has **ChatGPT Plus** (secondary, capped lane)

**Config:** `~/.codex/config.toml` (user) + `.codex/config.toml` (trusted repos; cannot override
provider/base-url). **Profiles are now separate files** `~/.codex/<name>.config.toml` selected with
`--profile` (the `[profiles.x]` syntax was **removed in 0.134.0**). Keys: `model`,
`model_reasoning_effort=low|medium|high|xhigh`, `approval_policy`, `sandbox_mode`, `[mcp_servers.*]`.
→ cheap default (`model="gpt-5.4-mini"`) + a `heavy.config.toml` (`gpt-5.5`, `xhigh`).

**Headless:** `codex exec "<prompt>"` (read-only sandbox by default; widen with
`--sandbox workspace-write`), `--json` (JSONL incl. a `usage` token breakdown), `--output-schema`,
`-o/--output-last-message`, `-m/--model`, `--profile`, resume via `codex exec resume`. Codex runs **as
an MCP server** (`codex mcp-server`, stdio) and has an **official SDK** (Python `openai-codex`, TS
`@openai/codex-sdk`) over a local app-server — a clean way to embed Codex in `driver`.

**Plus limits (corrects the "weekly caps" assumption):** current docs express limits as **messages per
5-hour rolling window**, *not* weekly/monthly — GPT-5.5 ≈ **15–80/5h**, GPT-5.4 ≈ 20–100, **GPT-5.4-mini
≈ 60–350/5h (~4× more headroom)**. Pro = 5×/20× Plus; **Spark is Pro-only** (unavailable here). Check
`/status` for remaining; buy credits for overflow. *(The "weekly cap" pain may be banner-only or a model
change — verify on the live `chatgpt.com/codex/settings/usage` dashboard.)* → mini is the obvious Codex
default; reserve 5.5 for hard tasks; **"fast mode" carries a 2–2.5× surcharge** — avoid for background.

**Worktrees/subagents:** "one task, one worktree" (a branch checks out in only one place); CLI users
manage their own `git worktree`; subagents `[agents] max_threads=6, max_depth=1`, cost more. **Note:** the
OpenAI **Agents SDK** (handoffs/traces) is *separate* from the Codex SDK; integration is via
`codex mcp-server` as an MCP tool, not an official documented path.

### 8.3 Additional lanes — Gemini Pro + Perplexity (the user also holds these)

The user also has **Google Gemini Pro** and **Perplexity (Pro)**. Unlike the Copilot/Codex *subscription
seats*, **both expose raw API keys** (Google **Gemini API**; Perplexity **Sonar API**, with Pro credits) —
so this is the **API-key lane that LiteLLM *can* budget, route, and fallback-govern** (§9.1), giving the
cheap lane real substance **without any local models**.

- **Gemini** — `gemini-3-flash` (very cheap/fast) for L1 (classify/triage/summaries) and `gemini-3.x Pro`
  for L2; usable via the open-source **Gemini CLI** (generous free tier) or the API. Adds a **3rd
  coding-capable vendor → redundancy when Copilot/Codex hit limits.**
- **Perplexity** — a **web-grounded research/search** specialist (Sonar). Best for the *research* lane:
  market/terrain research, cited "what-changed" lookups, doc triage — distinct from the coding agents,
  and exactly the "orchestrator research" step the chat docs envisioned.

### 8.4 Net implication for `driver`

Primary coding = **Copilot Enterprise** (Auto for L2; manual L3 only on Tier-1) via the **Copilot Python
SDK** with **OTel** spend capture. Cheap/research **L1 = Gemini Flash + Perplexity Sonar APIs**
(LiteLLM-governed). Secondary coding = **Codex Plus** (`gpt-5.4-mini` default) + **Gemini** (CLI/API) for
vendor redundancy. Backstop = **Copilot cloud-agent automations** for B/C chores. Governance is `driver`'s
job because the *subscription* engines don't auto-downgrade; the *API* lanes are metered by LiteLLM.
Engines sit behind a thin **pluggable adapter (D5)** — **Copilot-only day one**, others drop in later.

---

## 9. Build-vs-buy analysis

The user's bias: no preset; script-first; consider all options; recommend.

### 9.1 The decisive constraint: subscription seats can't be metered by a proxy

**Verified:** the heavy engines are **subscription seats** driven via their CLIs/SDKs, and an LLM
gateway (LiteLLM/Portkey) **cannot govern their cost**: Copilot CLI exposes **no custom endpoint**;
Codex honours a custom `openai_base_url` **only with an API key**, not under ChatGPT sign-in (the
subscription path uses a separate `chatgpt_base_url` OAuth surface). LiteLLM *can* consume a Copilot
seat as a backend (`github_copilot/` provider via OAuth) but that **impersonates the VS Code client
(ToS gray area)** and, being a flat fee, has **nothing per-request to budget**. **Every local fleet
wrapper (claude-squad, ai-maestro, clawrium) runs the CLIs as subprocesses and never sees tokens.**
→ `driver` governs the *seats* via **session telemetry + OTel + a user-level platform budget**.
**But the user's Gemini and Perplexity lanes are raw-API-key based** (Gemini API, Perplexity Sonar), so
that cheap/research traffic **can** be budgeted, routed, and fallback-governed by **LiteLLM** — the API
lane is real, not hypothetical.

### 9.2 Options considered (with verified maturity)

| Option | Verdict |
|---|---|
| **LiteLLM/Portkey** | ❌ can't govern Copilot/Codex *seats* (§9.1). ✅ **use for the Gemini/Perplexity API lane** (real now: OSS budgets/fallbacks/tag-routing/OTel, ~30k★) + future BYOK overflow |
| **clawrium** (SSH/Ansible fleet) | ❌ too immature (42★, ~3 mo, solo, no Windows), manages non-coding agents, **no subscription** support. Borrow the SSH+Ansible *pattern* only |
| **ai-maestro** (multi-machine dashboard) | ⚠️ closest vision match (717★, ~8 mo, tmux/Docker/EC2, A2A messaging, wraps Codex/Claude CLIs) but **experimental + marketing-heavy**; no cost governance. Watch, don't depend |
| **claude-squad** (worktree+tmux multi-agent) | ♻️ most-proven local pattern (7,902★, Go, supports Codex) — harvest the worktree-per-agent UX; **AGPL-3.0** caution if linking |
| **pueue** (per-machine job queue daemon) | ✅ **use it** (6,242★, Rust, mature) as the per-machine queue/parallelism limiter; pair with shared-mount coordination + SSH |
| **GitHub Merge Queue** (convergence) | ✅ **use it** for serial test-before-merge; ⚠️ **private repos need Team/Enterprise — verify plan**. Add `git rerere` for conflict replay |
| **semantic-router** (routing) | ◽ optional (3,634★, MIT) with **hosted** encoders (no local LLM); start with pure heuristics, add only if needed |
| **tmux-opencode** (own prior art) | ♻️ harvest `git_operations.py` + tmux/control-center patterns; demo-grade, don't adopt wholesale |
| **Thin custom "HQ brain" (Python) on the above** | ✅ **recommended core** — least new surface; reuses analytics/registry/governance; portable on the mount; embeds Copilot/Codex **SDKs** |

### 9.3 Recommendation

**A thin, portable Python orchestrator** that: (a) generates `PROJECT_INDEX`; (b) classifies tasks by
**heuristics first** (diff size/files, verb keywords, task-type front-matter), a cheap hosted model only
when ambiguous; (c) enforces budgets from **session telemetry + OTel** and sets a **user-level Copilot
budget** as the hard backstop; (d) dispatches via a **shared-mount job table + per-machine `pueue`
workers** (boring SSH/`~/.ssh/config` fan-out — not clawrium/ai-maestro); (e) executes via the
**Copilot/Codex Python SDKs** inside **git worktrees** (CLI fallback); (f) runs the verify gate +
risk-scored review route; (g) converges through **GitHub Merge Queue + `rerere`**; (h) logs to the
existing `copilot-analytics.py` sources. Adopt OSS only where it clearly wins (pueue, merge queue,
maybe semantic-router/claude-squad patterns). **Start single-machine; add workers/queue later.**

---

## 10. Phased roadmap (the steps to make it real)

Each phase is independently useful and ends in a working deliverable. Effort is relative.

### Phase 0 — Foundations & decisions (no code)
- **Do:** approve this plan; resolve open decisions (§11); reconcile §8/§9 with the verification pass;
  confirm code home (`dev/pl/tools/driver/`) and config home (`hq/driver/`).
- **Deliverable:** signed-off plan + `driver/docs/orchestrator/DECISIONS.md`.
- **Done when:** decisions D1–D8 answered.

### Phase 1 — `PROJECT_INDEX` (the registry) + read-only fleet view  ✅ BUILT 2026-06-24
- **Do:** write a generator that merges the registries + filesystem/git scan + session activity into
  one `PROJECT_INDEX.tsv/json`; assign tier via the 5-factor rubric; reuse `project-status.py` /
  `copilot-analytics.py` for the live view.
- **Deliverable:** `driver index build` → `PROJECT_INDEX`; `driver fleet` read-only dashboard.
- **Done when:** every hub project appears once with home, class, lifecycle, tier; top-tier rows have
  budgets + verify_command.
- **Built:** `dev/pl/tools/driver/driver.py` (Python + `rich`); **214 projects** indexed
  (T1=34/T2=23/T3=157, 24 active). Per-project budgets + `verify_command` deferred to Phase 3/4.

### Phase 2 — Script-first automation (L0, biggest cheap win)  ◑ STARTED 2026-06-24
- **Do:** wrap the deterministic chores (`pull/fetch/status/sync/install/lint/test/CI-summary/
  inventory`) as scripts/`gh` flows; schedule routine ones; **route these away from any LLM.**
- **Deliverable:** `driver run <chore> [--all|--tier N|--project X]`.
- **Done when:** the routine git/test/lint workload no longer consumes any model tokens.
- **Built:** `driver run status` — read-only portfolio git-health sweep (branch/dirty/ahead/behind),
  thread-pooled, with `--tier/--domain/--project/--dirty-only` filters; **65 tests** incl. real git
  fixtures (clean/dirty/detached/ahead/behind/diverged/unicode). Pending: opt-in mutating `fetch`/`pull`,
  and lint/test runners.

### Phase 3 — Single-machine router + worktree executor (L1–L3)  ◑ STARTED 2026-06-24
- **Do:** heuristic complexity classifier (+ cheap-model fallback); per-worktree execution behind a
  **pluggable engine adapter — Copilot first** (Codex/Gemini/Perplexity later, D5/D9), via the official
  SDK/CLI with state isolation; verify gate; **manual/PR review only (D7)**.
- **Deliverable:** `driver dispatch <project> "<intent>"` → isolated worktree run + verify report.
- **Done when:** a real Tier-1 task runs end-to-end in a worktree, verified, on one machine.
- **Built:** `driver dispatch` — heuristic `classify_intent` (L1/L2/L3, no LLM); per-task **git worktree
  on the mount** (`.driver/worktrees/<machine>/`, D4) with branch `drv/<slug>/<id>`; **pluggable `Engine`**
  (default **`DryRunEngine` = zero tokens**, opt-in **`CopilotEngine`** = `copilot -p` headless); commits
  to the task branch and **leaves it for review — no auto-merge (D7)**; **verify-gate** (`--verify "<cmd>"`
  runs a test/lint command in the worktree → `pass`/`fail` recorded on the branch). **105 tests** incl. real
  worktree create/remove + boundary-mocked Copilot (never spends tokens). Pending: real Copilot run,
  Codex/Gemini/Perplexity adapters.
- **Live on sbi5 (2026-06-24):** the **real `CopilotEngine` is validated end-to-end** — a dispatched task
  ran `copilot -p` headless in the worktree (model `claude-haiku-4.5`), created the file, and the full
  pipeline committed it on `drv/…`, **risk-scored** it (Phase 6), passed the **verify gate**, **audited**
  it, and `converge` integrated it with the D7 fast-forward hint. Both paths proven: **direct** `dispatch
  --engine copilot` and **queued** `enqueue --engine copilot` → `worker`. Engine hardening from this run:
  non-interactive needs `--allow-all-tools` (scoped by cwd + `--add-dir` to the worktree, **always denying
  `git push`**), and the engine now **counts changed files** (`git status --porcelain`) so dispatch commits
  the agent's work. Lane→model ladder corrected to verified IDs: **L1 `claude-haiku-4.5` · L2 `gpt-5.4-mini`
  · L3 `gpt-5.5`** (old `gpt-5-mini` was invalid). **150 tests.**
- **Lane ladder redefined to operator spec (2026-06-25, 5 lanes L0–L4) + per-lane effort/context.** Each
  lane is now a `ModelSpec(model, effort, context)` threaded through dispatch → engine → `copilot --model
  --effort --context`: **L0** script (zero tokens — *maximise scripting*), **L1** `gpt-5.4-mini` xhigh
  (trivial), **L2** `gemini-3.5-flash` high · **1M** (`long_context`; Flash caps at `high`, not xhigh),
  **L3** `gpt-5.4` xhigh (basic coding), **L4** `claude-opus-4.8` xhigh · **1M** = **default** (most coding
  + all planning). Classifier: LIGHT→L1, big-context→L2, planning→L4, basic→L3, else→**L4**. Tier caps
  rescaled **T1→L4 · T2→L3 · T3→L1**. Validated **live on sbi5**: L1 (mini xhigh), **L2 (gemini + 1M
  long_context — the previously-unproven combo)**, and the L4 route all run; audit records effort/context.
  **157 tests.**

### Phase 4 — Budget governance (pre-flight governor)  ◑ STARTED 2026-06-24
- **Do:** read per-project spend from analytics; enforce tier budgets + allowed lanes; degrade-before-
  the-wall; set Copilot **Enterprise** budgets + alerts as the backstop.
- **Deliverable:** governor that downgrades/defers near limits; `driver budget` report.
- **Done when:** a low-tier project provably cannot trigger L3; near-limit tasks auto-downgrade.
- **Built:** `cap_lane` per-tier ceilings (**T1→L3, T2→L2, T3→L1**) wired into `dispatch` — a Tier-3 task
  is provably capped (e.g. `refactor` L3→L1, shown as "tier 3 cap"); `driver budget` reports the policy +
  portfolio distribution + activity. **93 tests.** Pending (Phase 4.x): real per-project £/credit spend
  needs a telemetry source (local store has no token columns); "degrade before the £ wall"; Enterprise budgets/alerts.
- **Built (4.x):** `driver spend` — **real** per-project AIU/token spend parsed from local
  `session.shutdown` event logs (`modelMetrics`/`totalNanoAiu`; no fabricated pricing). On real data it
  exposed **Opus 4.8 ≈ 73% of AIU** and a single **Tier-3** project (`ops/pl/plans/agentic`) ≈ **49% of
  all spend** — the precise overspend the governor exists to catch. **101 tests.**

### Phase 5 — Multi-machine dispatch (shared-mount queue + workers)  ◑ STARTED 2026-06-24
- **Do:** shared-mount job table with atomic claims (SQLite + `flock`); per-machine **`pueue`** worker
  honoring `preferred_machine`; boring **SSH/`~/.ssh/config`** fan-out; worktrees on the mount under `driver/worktrees/<machine>/…` (D4).
- **Deliverable:** a task dispatched from HQ executes on Legion/i5/Slidebook and reports back.
- **Done when:** ≥2 machines process tasks concurrently without collision.
- **Built:** `driver enqueue`/`worker`/`queue` — a **shared-mount SQLite queue** (`.driver/queue.db`) with
  **atomic claims** (`BEGIN IMMEDIATE` write-lock → no double-claim across machines), **machine pinning**
  (`--machine`, else any worker), and a worker that drains its jobs by running `dispatch` (engine + verify-gate).
  Hostname auto-detects the machine id (D8). **115 tests** incl. atomicity + machine-pinning + a worker
  running a real dispatch. Pending: a self-hostable `pueue`/SSH path for true concurrency at scale, and a
  `--watch` daemon mode.

### Phase 6 — Governance/risk plane (operationalise `agnt_control.md`)  ◑ STARTED 2026-06-24
- **Do:** ownership-zone policy file (`.agentpolicy.yaml` + CODEOWNERS) per repo; risk scorer on the
  diff; routing (auto/engineer/architect); audit log. Start **PR/CI-gated** (detective), evolve toward
  preventive control-plane.
- **Deliverable:** risk-scored review routing on every `driver` change.
- **Done when:** Zone-A edits are blocked; risk routing *advises* auto/engineer/architect but every change still lands via **PR/manual review (no auto-merge yet, D7)**; all actions audited.
- **Built:** governance functions in `driver.py` — `classify_zone` (path → **Zone A** critical / **B**
  restricted / **C** open, with the **location rule**: anything under `tests/`,`docs/`,`*.md`,`*.test.*`
  is Zone C even if it touches auth); `score_changes` (per-staged-diff risk score from file count, zone,
  db-migration, infra/new-dep, cross-module spread, lines added); `review_route` (**Zone A → architect+human**,
  score ≥ 11 → architect, Zone B → engineer, small Zone-C → auto-eligible *but still manual, D7*).
  `dispatch` now scores the worktree's staged diff and prints `risk score N · zones XYZ · review <route>`;
  every action is appended to a JSONL **audit trail** (`hub/.driver/audit.log`) viewable with **`driver audit`**.
  **132 tests** incl. zone classification, the location rule, score factors, routing, real-repo staged-diff
  parsing, dispatch risk integration, and audit read/write. Pending (preventive plane): per-repo
  `.agentpolicy.yaml`/CODEOWNERS enforcement + CI gate that actually **blocks** Zone-A merges.

### Phase 7 — Convergence (parallel-branch merge) + steering loop integration  ◑ STARTED 2026-06-24
- **Do:** **GitHub Merge Queue** (verify Team/Enterprise for private repos) as the serial
  test-before-merge gate + `git rerere` for known-conflict replay; escalate true conflicts; feed
  outcomes into the `HQ_STEERING_MODEL` weekly loop and `copilot-analytics`.
- **Deliverable:** many parallel AI branches converge to `main` safely; weekly steering brief auto-fed.
- **Done when:** a multi-task parallel run merges cleanly with zero manual babysitting.
- **Built:** `driver converge <project>` — a **local serial-integration engine** (the on-mount,
  no-push equivalent of a merge queue, honouring D7). It integrates `drv/*` task branches **one at a
  time** onto a fresh `drv/integrate/<ts>` branch built in a **throwaway worktree** (the user's checkout
  is never touched): `git rerere` is enabled and **replays** recorded conflict resolutions
  (`merged-rerere`); `--verify "<cmd>"` runs after each merge and **rolls it back** (`git reset --hard`)
  on failure; true conflicts are **aborted + escalated** (`conflict — needs human`), never force-resolved.
  Helpers: `git_default_base` (origin/HEAD→main→master→current), `list_task_branches` (strictly-ahead,
  excludes integrate branches), `enable_rerere`, `_merge_one`. **No auto-merge:** converge prints the exact
  `git merge --ff-only` command for the human to land it; every branch outcome is appended to the audit log.
  **146 tests** incl. clean merges, conflict escalation, **real rerere replay**, verify rollback (base sha
  unchanged), base untouched (D7), and CLI rendering. Pending: hosted **GitHub Merge Queue** for repos that
  do push (needs Team/Enterprise verification, §10), and auto-feeding outcomes into the weekly steering brief.

---

## 11. Decisions — LOCKED 2026-06-24 (see `DECISIONS.md`)

All D1–D9 are resolved in **`driver/docs/orchestrator/DECISIONS.md`**. Summary: D1 code → `dev/pl/tools/driver/`;
D2 minimal Python + `rich` CLI; D3 SQLite-on-mount; **D4 worktrees on the mount (per-machine subdir)**;
**D5 Copilot-first behind a pluggable engine adapter**; D6 credits + £; **D7 no auto-merge — PR/manual only**;
D8 hostname + `machines.yml`; D9 Gemini + Perplexity in Phase 3. Guiding principle: **minimal & flexible —
smallest effective slice first, provider-pluggable, don't over-build.**

## 12. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Shared-mount FS locking/latency across machines | Worktrees under a per-machine subdir on the mount (D4); atomic SQLite claims; revisit to local `/tmp` if contention appears |
| Classifier mis-routes (cheap model botches hard task) | Heuristics first; escalate on stall/failed attempt; Tier-1 may force L3 |
| Subscription spend invisible to proxies | Govern via session telemetry + platform budgets, not LiteLLM (§9.1) |
| Over-automation / unsafe merges | Governance-first (zones + risk score); **no auto-merge initially — PR/manual only (D7)** |
| Cloud-agent limits (59 min, single repo) | Use only for scoped B/C chores, not orchestration |
| Codex Plus caps hit | Conservative Codex budgets; Copilot Enterprise carries primary load |
| Reinventing existing tooling | Phase 1 explicitly extends `project-status.py` / `copilot-analytics.py` |
| Plan rot vs platform churn | Architecture is engine-agnostic; model lists are config, not code |

## 13. Appendices

### 13.A Indicative monthly cost model (today vs target)
- **Today:** ~$5.1k/mo concentrated in Opus 4.8 (≈75%). 
- **Target shape:** push routine to L0 (scripted, $0) and bulk to L1/L2 (mini/Auto); reserve L3 for
  Tier-1 hard tasks. Even a conservative re-mix (move 50% of Opus calls to L0/L1/L2) implies a large
  reduction while preserving Tier-1 quality. *(Quantify precisely once Phase 1 attributes spend per project/tier.)*

### 13.B Proposed layout
```
hq/driver/                         # decision/spec/config surface (this)
  docs/orchestrator/PLAN.md        # this plan
  docs/orchestrator/DECISIONS.md   # D1–D8 outcomes (Phase 0)
  config/PROJECT_INDEX.tsv         # generated registry (Phase 1)
  config/machines.yml              # machine roles/hostnames
  ref/gemini-prototype/            # superseded spike (reference only)
dev/pl/tools/driver/               # the runnable orchestrator (Phase 1+)
agnt/driver/                       # agent defs, routing prompts, .agentpolicy zone maps
```

### 13.C References
- Hub: `agnt/docs/agnt_control.md`, `HQ_STEERING_MODEL.md`, `ops/projects/{MASTER_PROJECT_LIST,PORTFOLIO_PRIORITY,PROJECT_PRIORITY_CATALOG}.md`, `studio/registry/PORTFOLIO_SPINE.tsv`, `tools/{copilot-analytics,project-status,session-inventory}.py`, `dev/pl/tools/tmux-opencode/`.
- Captured research: `hq/driver/docs/chat/{deep-research-report,gpt,gemini,Isolated AI Copilot Worktrees}.md`.
- Verified research (full reports + citations): `driver/docs/orchestrator/research/{copilot,codex,oss}-findings.md` — GitHub Copilot CLI/SDK/Enterprise budgets/cloud agent; OpenAI Codex config/Plus 5h-limits/`exec`/SDK; LiteLLM, pueue, claude-squad, git worktree, GitHub Merge Queue, semantic-router.

---

## 14. Glossary
- **L0–L3:** cost/capability lanes (script → cheap → workhorse → frontier).
- **Zone A/B/C:** code ownership zones (human-only / restricted / AI-friendly) — `agnt_control.md`.
- **Attention Tier 1/2/3:** how much HQ attention/spend a project gets — `HQ_STEERING_MODEL.md`.
- **Task envelope:** the structured record a task carries through the control plane.
- **`driver`:** this orchestrator (the thing that drives the fleet).

> **Next action:** review §11 decisions and approve Phase 0. Platform specifics (§8/§9) are **verified**
> — see `driver/docs/orchestrator/research/`.
