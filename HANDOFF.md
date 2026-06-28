# HANDOFF.md — live steering state

> The Controller (cheap steering model) reads this **first** every session and **updates it last**.
> Keep it short: current reality only. Static rules live in `AGENTS.md`; deep context in
> `docs/orchestrator/PLAN.md`.

## Status as of 2026-06-25 (PM — interactivity fix)
- Driver built through Phase 7 + the **process upgrade** + a **live-interactivity layer**. **198 tests green.**
- **Why the last live run felt broken:** a steering session ran `worker --parallel 5 --watch` in the
  **foreground**. `--watch` never returns, so after the 9 jobs finished the session was blocked with
  zero output. The work succeeded; the *interaction* failed. Fixed now.
- **Interactivity layer shipped (all tested):**
  - **`worker --detach`** — starts the work loop as a background double-fork daemon, returns in <0.1s.
    The steering model must ALWAYS use this; never foreground `--watch`.
  - **`driver status`** — instant live snapshot: running jobs + **which model** + elapsed + **latest
    output line** + finished + AIU spend. This is the controller's every-turn heartbeat.
  - Jobs publish live progress (model/stage/log) to their row via a `dispatch(progress=…)` callback.
  - **`driver plan <project> [file]`** — list/read a project's roadmap/checklist docs.
  - `AGENTS.md` rewritten: "stay conversational; never block; narrate `status` every turn."

## In flight — branches awaiting your review (from the earlier parallel run; nothing merged)
- `prj/pl/kio/plan` (71 AIU) · `prj/qs/aa/plan` (60) · `prj/pl/codoole/plan` (73) — next-step plans.
- `dev/og/packs/koodooka_misc` (233, "Tink" AIS+PIS consistency pass).
- **`prj/bp/bpa/lms/code/core` (338 AIU)** — PR-D pagination; **contains a DB migration (Zone A) →
  human review required**, and it ran on **gpt-5.4-mini originally** so re-review carefully.
- All sit as `drv/*` branches. Peer-review (equal-or-higher model) before any `converge` + merge.

## Next actions (suggested)
1. Start one steering session in `hq/driver/`; run `driver status` to see the fleet.
2. Review the branches above (`driver logs <task> --tail 40`, `git diff`), peer-review, then
   `driver converge <project>` and hand over the `git merge --ff-only`.
3. For new work: enqueue → `driver worker --detach --watch --parallel 6` → narrate `driver status`.

## Open questions for the human
- Re-tier any *other* mislabelled active projects? (Add lines to `config/TIER_OVERRIDES.tsv`.) Only
  LMS `code/core` is pinned so far.
- Raising T2 fully to opus increases spend — confirm that's the intended cost/quality trade.

---
### Launch a steering session (for the operator)
```bash
cd /home/subrata/hub/hq/driver
copilot --model gpt-5.4-mini        # or: codex --model gpt-5.4-mini  (AGENTS.md auto-loads either way)
```
