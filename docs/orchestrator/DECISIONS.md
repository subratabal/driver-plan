# HQ Orchestrator ("driver") — Locked Decisions (Phase 0)

> **Status:** DECISIONS LOCKED 2026-06-24 (from the §11 decision form). **Plan-first — no build until approved.**
> Read alongside `PLAN.md`. Source: PLAN.md §11 (D1–D9) + user direction.

## Guiding principle (breaks all ties): minimal & flexible

Do the **smallest, most-effective thing today**; **don't over-build**; keep the framework
**provider-pluggable** so engines/providers can be swapped or added later with low effort (the user may
move off Copilot within ~a month). **Day-one = GitHub Copilot only.** Everything else is deferred until
the minimal core proves useful.

## Locked decisions

| # | Decision | Choice | Notes / rationale |
|---|---|---|---|
| **D1** | Code home | **`dev/pl/tools/driver/`** | spec/config stays in `hq/driver/`; respects hq=decide / dev=code |
| **D2** | Stack | **Python stdlib + `rich`, CLI-only** | lowest effort, matches existing tools. Dashboard/TUI deferred — high effort, low benefit for a single operator until proven |
| **D3** | Job queue | **SQLite on the mount + atomic claims** | one file, visible to all machines, no daemon to run |
| **D4** | Worktrees | **On the shared mount** *(user override)* | under a per-machine path `driver/worktrees/<machine>/…` so machines don't collide. ⚠️ Watch FS latency/lock contention at multi-machine (Phase 5) — revisit to local `/tmp` if it bites |
| **D5** | Providers | **Copilot-first, behind a pluggable engine adapter** | day-one Copilot only; Codex/Gemini/Perplexity/others are drop-in adapters added later. No lock-in — the user may switch providers soon |
| **D6** | Budget units | **Credits + £ estimate** | credits = native Copilot unit; £ for human sense-check |
| **D7** | Auto-merge | **None initially — everything PR/manual** *(user override)* | most conservative; risk-scoring may *advise* a route but never auto-merges yet |
| **D8** | Machine id | **hostname auto-detect + `machines.yml` role map** | zero per-machine config drift |
| **D9** | Gemini + Perplexity | **Add both in Phase 3** | not day-one; arrive as adapters (D5) + the LiteLLM-governed API L1 lane |

## What this changes in the plan

- **Engine abstraction first.** A thin `Engine` interface (`run(task, worktree) → result + usage`); only
  the **Copilot adapter** is implemented now. Codex/Gemini/Perplexity are future adapters (D5/D9).
- **Worktrees live on the mount** (D4), per-machine subdir — PLAN §6.6/§6.7 updated to match.
- **No auto-merge** (D7) — the governance plane (Phase 6/7) starts as **PR/manual review only**.
- **Scope discipline.** Multi-machine (Phase 5), governance plane (Phase 6), convergence (Phase 7), and
  extra providers (Phase 3) are deferred until the minimal core is useful.

## The minimal, most-effective first build (Phase 1 spec — for your approval)

Goal: **see and prioritise the whole portfolio + start killing the cheapest token waste — no LLM, low effort.**

1. **`driver index build`** → generate `hq/driver/config/PROJECT_INDEX.tsv` by merging
   `PORTFOLIO_SPINE.tsv` + `ops/projects/MASTER_PROJECT_LIST.md` + `PROJECT_PRIORITY_CATALOG.md` + a
   `prj/`/`dev/` git scan + live session activity (reuse `session-inventory.py`). Columns = PLAN §7.2
   (id, home, class, lifecycle, health, attention-tier).
2. **`driver fleet`** → a read-only status view (wrap `project-status.py` / `copilot-analytics.py`):
   per-project last-activity, tier, and 30-day spend.
3. **Stop there.** No dispatch, no worktrees, no engines yet. (Phase 2 = script-first chores is the next
   cheap win; Phase 3 adds the Copilot engine + the Gemini/Perplexity lanes.)

**Effort:** a few hundred lines of read-only Python, reusing existing tools. **Benefit:** portfolio
visibility + the tiering that must exist *before* any spend routing.

## Deferred / revisit later

- Web dashboard or TUI (D2) — only if the CLI proves insufficient.
- Worktrees → local disk (D4) — only if mount contention appears at multi-machine.
- Codex / Gemini / Perplexity adapters (D5/D9) — Phase 3.
- Auto-merge of Zone-C changes (D7) — once trust is established.

> **Next:** on your approval of this Phase-0 / Phase-1 spec, I build **Phase 1 only** (index + fleet view).
