# Planner — granular build plan

> Status: **P1+P2 BUILT & shipped** (2026-06-26) — backend + Plan tab live; verified with a real UKC
> draft (3 shaped tasks). Remaining: P3 polish + P4 deeper write-back, and **prompt tuning** (§7) on
> more projects. Owner: HQ driver/tower.
> Goal of this doc: a precise, reviewable spec so the Planner can be built (by us or a delegated
> model) without ambiguity. Read top-to-bottom; the **Open questions** at the end need your call.

## Decisions (from review, 2026-06-26)
- **Q1 Write-back: YES** — approved plans are written back into the project's `plan/` docs (the repo is
  the source of truth). Milestones become sub-project plan files; tasks are recorded under them.
- **Q2 Default model: YES** — `gpt-5.4` default, `claude-opus-4.8` selectable for the hardest projects.
- **Q3 No fixed task cap → HIERARCHICAL:** decompose by **layers** — Project → Milestones/sub-projects →
  Tasks (→ deeper if needed). Big projects get milestones first; small ones go straight to tasks.
  Manageability comes from reviewing **one layer at a time**, not from a number (see §3.5).
- **Q4 Plan UI: YES** — a dedicated **🧭 Plan tab**.
- **Q5 Answered-questions handling: A** — your answer is merged into the blocked task's `intent`
  (lightweight append) before enqueue, so the worker gets one self-contained spec.

---

## 1. Why (the bottleneck it removes)

Headless workers run `copilot --no-ask-user` — **they cannot ask questions mid-run**. A vague task
makes the worker guess → mediocre output → wasted AIU + rework. Good output needs **well-shaped
tasks**, but hand-shaping ~8 tasks × ~6 projects is slow manual work — and it's *your* time, the real
bottleneck.

**The Planner turns a project + a goal into a reviewed set of well-shaped, verifiable, mostly-parallel
task specs**, so you spend a couple of minutes approving instead of an hour authoring. It multiplies
both throughput (more well-formed parallel work launched/hour) and cost-efficiency (higher first-pass
success ⇒ less wasted AIU).

Non-goals (v1): auto-running tasks, auto-merging (D7 stays), replacing human review, planning Zone-A
work for headless execution.

---

## 2. End-to-end flow

```
[Plan tab] project + goal
      │  Draft plan  (strong model reads the project's own docs)
      ▼
{ tasks[], questions[] }   ← structured draft (streamed, then parsed)
      │  you edit / tick to approve / answer questions
      ▼
Enqueue approved  →  driver enqueue × N (ordered, priority, --verify)  →  queue
      │
      ▼  (existing) Run ▶  →  workers (parallel) →  drv/* branches →  review →  merge
```

Nothing runs until you approve **and** click Enqueue. Nothing auto-merges.

---

## 3. The draft contract (single source of truth)

The model must return **strict JSON** matching this shape. Everything downstream parses/validates it.

```json
{
  "summary": "one-line plan summary",
  "tasks": [
    {
      "title": "short label (≤60 chars)",
      "intent": "full enterprise-grade task spec the worker will receive (imperative, specific, no ambiguity, names files, states the standard + that tests are required)",
      "files": ["uk/operating-process/intake-and-engagement-shaping-process.md"],
      "verify": "markdownlint uk/operating-process/intake-and-engagement-shaping-process.md",
      "engine": "copilot",
      "independent": true,
      "depends_on": [],
      "zone": "C",
      "rationale": "why this is one good slice"
    }
  ],
  "questions": [
    { "q": "Intake SLA — 24h or 48h?", "blocks": ["T3"] }
  ]
}
```

The draft has a **`kind`** discriminator so the same endpoint serves both layers:

- `kind: "tasks"` → returns `tasks[]` (the leaf work, shown above).
- `kind: "milestones"` → returns `milestones[]` (sub-projects) instead of tasks:

```json
{
  "kind": "milestones",
  "summary": "decomposition of the project into reviewable sub-projects",
  "milestones": [
    {
      "title": "Intake & engagement process",
      "goal": "stand up the 3-step triage + tracker to enterprise grade",
      "plan_file": "uk/operating-process/intake-and-engagement-shaping-process.md",
      "rationale": "self-contained slice of the offer; unblocks delivery ops",
      "depends_on": []
    }
  ],
  "questions": []
}
```

Field rules (validated server-side; bad drafts are rejected with a clear message):
- `kind` — `"tasks"` or `"milestones"`.
- `tasks[].intent` — non-empty, ≤6000 chars, must read as a single executable slice.
- `tasks[].verify` — a one-line shell check (may be `""` for pure-doc tasks where no linter applies).
- `tasks[].engine` — one of the allowed engines (`dryrun`, `copilot`).
- `tasks[].independent` — `true` ⇒ safe to run in parallel; `false` ⇒ needs predecessors merged first.
- `tasks[].depends_on` — list of task titles/indices it builds on (only meaningful when not independent).
- `tasks[].zone` — `A` (human-only: auth/payments/keys/infra/DB-schema), `B`, or `C`. **Zone A is never auto-enqueued.**
- `milestones[].plan_file` — suggested sub-project doc to write back (Q1); `goal` seeds its later task draft.
- `questions[]` — open design decisions the planner refused to guess; each may `blocks` some task ids.

## 3.5 Hierarchy / layers (Q3)

A project is planned **one layer at a time**, never as a giant flat list:

```
Project (goal) ─► Milestones / sub-projects ─► Tasks (1–3 files) ─► (deeper if needed)
                    (kind:"milestones")          (kind:"tasks")
```

- **Depth selector** in the Plan tab: *Tasks* (direct — for focused goals) or *Milestones* (sub-projects
  — for big projects). The model may also recommend which fits and the UI follows.
- **Milestones → write-back (Q1):** approving a milestone draft writes each as a **sub-project plan file**
  under the project's `plan/` dir (e.g. `plan/<slug>/00-goal.md`), so the repo holds the structure.
- **Drill-in:** each milestone card has **“Plan this →”** which re-runs the planner with that milestone's
  `goal` + its (now written) plan file as context → its `tasks[]`. Recursion as deep as the project needs.
- **No cap:** quality/manageability come from reviewing a single layer (~handful of milestones, or a
  milestone's tasks) at a time — not from a fixed task count.
- Tasks only ever **enqueue** at the leaf layer; milestones are organisational (+ write-back), never run.

---

## 4. Architecture & where code lives

- **Tower (`dev/pl/tools/driver/control_tower.py`)** hosts the Plan UI + the two endpoints. It already
  has filesystem access, the project index, and the `copilot` shell-out pattern (chat).
- **Driver (`dev/pl/tools/driver/driver.py`)** already provides: `find_project_plan_dir`,
  `read_index`/`resolve_project`, `enqueue`, the queue (priority + per-project serialisation), lane
  routing, Zone scoring. The Planner **reuses** these; minimal/no driver changes for v1.
- The strong model is invoked the same way as chat: `copilot -p <prompt> --model <m> --no-ask-user
  --no-color` (fresh ephemeral session — planning should start clean), output captured + parsed.

### Key reuse — dependencies need *no new queue machinery*
Driver **serialises tasks within a project** (claim guard) and runs them in **priority then id** order.
So intra-project sequencing = **enqueue order/priority**. BUT each task branches off **base**, so a task
that *builds on* another's code only sees it after that branch is **reviewed+merged or converged**.
⇒ The Planner must prefer **independent slices** (different files/areas) and only mark `independent:false`
when genuinely dependent — those are surfaced as "run after #X is merged", not auto-chained.

---

## 5. Backend — functions & endpoints

Add to `control_tower.py`:

1. `Tower.plan_docs(project, char_budget=12000) -> str`
   - Resolve plan dir via `driver find_project_plan_dir` (shell out `driver plan <project>` to list, or
     import the function). Read the most relevant roadmap/checklist files (README, `0*-*.md`,
     `*build-plan*`, `*requirement*`, operating-process docs) up to `char_budget`, newest/most-relevant
     first. Return a labelled concatenation (each file prefixed with its path).
2. `Tower.plan_prompt(project, goal, docs) -> str`
   - Compose the planner instruction (see §7) embedding the goal + docs + the JSON contract.
3. `Handler._plan_draft_stream(tower, body)` → `POST /api/plan/draft`
   - Body `{project, goal, model}`. Validates project ∈ index, goal non-empty. Streams the raw model
     output (chunked, like chat) so the user sees progress, **then** emits a final sentinel line
     `__PLAN__ <json>` containing the parsed+validated draft (or `__ERROR__ ...`).
   - Parsing: extract the first balanced `{...}` / fenced ```json block; `json.loads`; validate against
     §3 rules; coerce/normalise (trim, clamp, default engine=copilot, zone=C). Reject with a clear
     message if unparseable.
   - Spends AIU (the one planning cost). Model ∈ `CHAT_MODELS` (default per §12).
4. `Tower.enqueue_plan(project, tasks) -> dict` and `POST /api/plan/enqueue`
   - Body `{project, tasks:[{intent, verify, engine, zone}]}` (only the **approved** ones).
   - Reject any `zone == "A"` (return which were skipped). For the rest, call `driver enqueue` **in array
     order** (so id order = intended run order; per-project serialisation runs them sequentially).
     Return `{ok, queued:[ids], skipped_zoneA:[...]}`.
   - Injection-safe: argument-list subprocess (same as existing enqueue), `DRIVER_HUB` passed.

No changes to `driver.py` expected for v1 (verify by writing tests first). If `driver plan` can't be
shelled for content, add a tiny `driver plan <project> --cat` that prints concatenated docs.

---

## 6. Frontend — the Plan tab

- Add a tab **🧭 Plan** in the main section (order: Overview · Plan · Chat · Transcript).
- **Compose row:** project autocomplete (reuse `#projlist`) + a goal `<textarea>` + model `<select>` +
  **Draft plan** button. (Pre-fill project when arriving from an Overview card or the composer.)
- **Draft area:** while drafting, stream the raw model text into a collapsible "thinking" pane; on the
  `__PLAN__` sentinel, render an **editable task table**:
  - columns: ✅approve · title · intent (expandable textarea) · verify · engine · zone · indep/deps.
  - a **questions panel** above the table (answer inline; answers are appended to the relevant task
    intents or kept as notes).
  - Zone-A rows shown but **non-approvable** (badge "human-only").
- **Footer:** "Enqueue approved (N)" → `POST /api/plan/enqueue` with ticked rows → toast with queued
  ids → switch to Overview. Re-uses token/auth headers.

Reuse existing patterns: checkboxes, toasts, `authHeaders`, streaming reader (from chat), `esc()`.

---

## 7. The planner prompt (the quality engine)

The instruction the strong model receives (embedded with goal + docs + contract). Key clauses:
- Role: "You are a senior staff engineer breaking a goal into **enterprise-grade**, independently
  executable tasks for headless agents that **cannot ask questions**."
- Hard rules:
  - Each task = **one logical slice, 1–3 files**, no open design decisions. Best practices, no hacks,
    no placeholders/TODOs, **tests for new behaviour**.
  - Prefer **independent** slices (different files) for parallelism; mark genuine dependencies.
  - Provide a **one-line `verify`** per task (lint/test/build) — the done-when.
  - **Do not invent answers to real decisions** — put them in `questions[]` and mark what they block.
  - Flag **Zone A** (auth/payments/keys/infra/DB-schema) as `zone:"A"` — never as an executable task.
  - Ground every task in the **provided docs**; cite the file each touches.
  - Output **only** the JSON object in §3 — no prose outside it.
- Cap: **≤ N tasks** (see §12) — quality over quantity.

This prompt is the highest-value artifact; iterate it against 2–3 real projects (UKC, Piper, ADLC).

---

## 8. Safety & guards

- **Approve-to-run:** drafting never enqueues; enqueue only on explicit click; running still needs ▶.
- **Zone A blocked** from auto-enqueue (server-enforced, not just UI).
- **Cost:** drafting spends a bounded, single strong-model call; show "spends AIU" on the Draft button.
- **Editability:** every field is editable before enqueue — the planner proposes, you dispose.
- **No driver-safety bypass:** enqueued tasks flow through the normal queue → worktrees → risk → review
  → no auto-merge (D7).
- **Token gate:** `/api/plan/draft` and `/api/plan/enqueue` honour `HQ_TOWER_TOKEN` like other writes.

---

## 9. Testing (no tokens spent in tests)

Unit (in `tests/test_control_tower.py`):
- `plan_docs`: builds a temp project with plan files; asserts it reads them within budget, labelled.
- draft **parsing/validation**: feed sample model outputs (good JSON, fenced JSON, junk, missing fields)
  → assert correct parse / rejection / normalisation. (Pure function — no model.)
- `enqueue_plan`: mock `subprocess.run`; assert Zone-A skipped, others enqueued **in order**, args safe.
- `/api/plan/draft`: mock the `copilot` subprocess to emit a known JSON; assert the streamed
  `__PLAN__` payload parses and validates.
Driver: only if a `driver plan --cat` is added → test it like other CLI commands.
Target: keep the suite green (currently **261**); add ~8–10 tests.

---

## 10. Build phases (incremental, each shippable)

- **P1 — Backend core (no UI):** draft contract parser + `plan_docs` + `plan_prompt` +
  `/api/plan/draft` (mockable) + `enqueue_plan` + `/api/plan/enqueue` + tests. Verify via `curl` with a
  mocked model, then one **real** draft on UKC to tune the prompt.
- **P2 — Plan tab UI:** compose row → stream draft → editable table + questions → Enqueue approved.
- **P3 — Polish:** Zone-A badges, dependency hints ("run after #X merged"), draft-time spinner/cost,
  empty/error states.
- **P4 — (optional) Write-back:** on approve, append the agreed plan to the project's `plan/` docs so the
  repo stays the source of truth (gated by Open-question Q1).

---

## 11. Acceptance criteria (done-when)

1. From the tower: type a real project + goal → **Draft** → an editable table of **≥3 well-shaped tasks**,
   each with a `verify`, all **grounded in that project's actual docs**, plus any **questions**.
2. Tick a subset → **Enqueue approved** → they appear in the queue **in order**; Zone-A ones are skipped
   with a clear note.
3. ▶ Run executes them; independent ones run in parallel across projects.
4. Tests green; **zero tokens** spent in the test suite.
5. Docs updated (README + STEERING_MANUAL) describing the Plan tab.

---

## 12. Open questions

Resolved 2026-06-26 (see **Decisions** at top): **Q1 yes** (write-back), **Q2 yes** (gpt-5.4 default /
opus selectable), **Q3 hierarchical, no cap** (§3.5), **Q4 yes** (Plan tab).

- **Q5 — Answered-questions handling (PENDING your call):** when the planner surfaces a `question`
  (a design decision it refused to guess) and you answer it, where does your answer go?
  - **Option A — merge into the task:** your answer is woven into the blocked task's `intent` before
    enqueue (lightweight append, e.g. `Resolved decision: SLA = 24h`, or a small rewrite). The headless
    worker then gets **one complete, self-contained spec**. *Recommended* — workers do best with a single
    unambiguous instruction.
  - **Option B — separate note:** your answer rides **alongside** the intent as a context note the worker
    also receives; the intent text is unchanged. Simpler, but the worker reconciles two pieces.

---

## 13. Effort estimate

- P1 ≈ backend + tests (the bulk of the value; mockable, no UI risk).
- P2 ≈ one focused UI pass (reuses chat streaming + checkbox patterns).
- P3/P4 ≈ small, optional.
Prompt iteration (≈ §7) is the real quality lever — budget a little real-AIU tuning on 2–3 projects.
