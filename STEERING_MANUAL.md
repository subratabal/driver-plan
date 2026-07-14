# HQ Steering & Execution Manual

This manual defines the optimal **Two-Lane Workflow** for managing the project portfolio without getting stuck in "black boxes" or freezing your chat.

---

## The Core Principle: Split Thinking from Execution

* **Thinking & Brainstorming** must be **interactive** and done with a **Strong Model (Opus)**. Headless background workers cannot ask you questions; do not use them to figure out *what* to do.
* **Execution & Building** must be **non-blocking** and done in parallel by the **Driver Worker**.
* **Peer Review** must be done by a **Strong Model** on the resulting git branch before any code is merged.

---

## 1. The Two-Lane Workflow in Action

Here is an end-to-end example using **UKC (`prj/qs/cc/ukc/plan`)**:

### Lane A: Brainstorm & Plan (Thinking - Interactive Chat)
1. Open an interactive session with a strong model (e.g., Opus).
2. Discover and read the project plans:
   ```bash
   driver plan prj/qs/cc/ukc/plan
   ```
3. Discuss the goal and outline a precise, executable task specification.
   * *Example:* "Let's update `uk/operating-process/intake-and-engagement-shaping-process.md` to add a new 3-step intake triage gate following enterprise-grade standards."

### Lane B: Queue & Run (Execution - Headless Worker)
1. Enqueue the task immediately to the background queue (this command is instant):
   ```bash
   driver enqueue prj/qs/cc/ukc/plan "Update uk/operating-process/intake-and-engagement-shaping-process.md to add a 3-step intake triage gate" --engine copilot
   ```
2. Start the background work loop (detached daemon; returns instantly to your chat):
   ```bash
   driver worker --detach --watch --parallel 5
   ```

### Lane C: Monitor (Live Control Tower — recommended)
For a smooth, always-on browser view of every parallel worker, start the **Control Tower** (Rust binary):
```bash
/home/subrata/hub/prj/pl/drv/code/driver/target/release/control_tower
```
Then open **http://127.0.0.1:7777** in your browser. It gives you:
* a top bar with live counts (pending / running / done / failed) and total AIU spend;
* a left column of every job as a clickable tab, with running jobs pulsing green;
* a main panel that **auto-tails the selected worker's transcript live** (every 2s) — so you see exactly what each background worker is reading, running, and writing, in real time.

The tower is also **two-way** — you can drive the whole workflow from the browser:
* **Enqueue** from the composer: pick a project (autocomplete from the index), write the intent, choose the engine (defaults to free `dryrun`; `copilot` asks you to confirm the spend), and hit **Enqueue**.
* **▶ Run queue**: starts a detached worker (pidfile-guarded, so clicking twice won't stack duplicates).
* **Session targeting**: clicking a project loads a **Session** dropdown of that folder's real Copilot sessions (id · last-active · summary) plus *Continue default* / *New session*. Picking one sets the project's default (`.driver/sessions/<slug>`), so the worker resumes that exact session. "Send a message to a session" = enqueue an intent for its project.
* **Drag-to-prioritise**: drag pending jobs to reorder them; the top runs next (see §3).
* **💬 Chat**: a Chat tab to hold a **live, streaming conversation with a project's session** — each message resumes that project's Copilot session (context preserved) and streams the reply turn by turn. This is the **only** part of the tower that runs a model (**spends AIU**); refused while a worker is busy on that project.

It is zero-dependency (Python stdlib only) and reads the queue and logs **read-only** (only enqueue/run/reorder/cancel/hold mutate, via the driver CLI; the **Chat** tab additionally runs a model and **spends AIU**). Defaults to localhost; add `--host 0.0.0.0` for LAN access and set `HQ_TOWER_TOKEN=…` to gate writes. Leave it running in its own terminal.

**Terminal-only alternative** (no browser):
```bash
watch -n 5 '/home/subrata/hub/prj/pl/drv/code/driver/target/release/driver status'
```
You will see real-time updates as tasks execute:
```
╭──────────────────── driver status ─────────────────────╮
│ pending 0  ·  running 1  ·  done 10   ·  spend 851 AIU │
╰────────────────────────────────────────────────────────╯
running: prj/qs/cc/ukc/plan (Task #11) · L4-Opus · elapsed 45s
  → Log: .driver/logs/20260625-212800-abc1.log
  → Latest line: "● Read intake-and-engagement-shaping-process.md"
```

### Lane D: Review & Integrate (Skeptical Validation)
1. When status shows **done**, view the worker's log output:
   ```bash
   driver logs 20260625-212800-abc1 --tail 40
   ```
2. Inspect the actual diff:
   ```bash
   git diff main..drv/prj-qs-cc-ukc-plan/20260625-212800-abc1
   ```
3. Run a skeptical peer-review with a strong model to verify correctness, enterprise standards, and error-handling.
4. Fast-forward merge the branch:
   ```bash
   git merge --ff-only drv/prj-qs-cc-ukc-plan/20260625-212800-abc1
   ```

---

## 2. Command Cheat-Sheet

| Phase | Command | Purpose |
|---|---|---|
| **Survey** | `driver fleet` | View all active projects and attention tiers |
| **Status** | `driver run status` | Offline git-health check of all repos |
| **Plan** | `driver plan <project>` | List roadmap/checklist files for a project |
| **Run** | `driver plan <project> <file>` | View a specific planning file |
| **Enqueue** | `driver enqueue <project> "<intent>" --engine copilot` | Add a task to the queue |
| **Worker** | `driver worker --detach --watch --parallel 6` | Run the background worker daemon (returns instantly) |
| **Reorder** | `driver reorder --order 14,12,13` | Set pending-job claim priority (or drag / ▲▼ in the tower) |
| **Remove** | `driver cancel <id>` | Remove a job from the queue (or ✕ in the tower; running jobs are protected) |
| **Hold** | `driver hold <id> [--release]` | Skip a queued job without removing it (or untick its checkbox in the tower) |
| **Live** | `driver status` | Instant live progress snapshot of all jobs |
| **Dashboard** | `control_tower` (Rust binary) → http://127.0.0.1:7777 | Browser control tower: live tabs + auto-tailing transcripts |
| **Logs** | `driver logs <task_id> --tail 40` | View the exact step-by-step transcript of a job |
| **Merge** | `driver converge <project>` | Integrate parallel `drv/*` branches safely |

---

## 3. Scaling to Multiple Streams (Parallel Projects)

You can organically scale your workspace to handle multiple streams of work in parallel. The process looks like this:
1. **Plan & Queue Project 1:** Brainstorm on Project 1, outline its tasks, and enqueue them.
2. **Plan & Queue Project 2:** While Project 1 tasks are in the queue, immediately shift focus to brainstorming Project 2, outline its tasks, and enqueue them too.
3. **Plan & Queue Project 3:** Repeat the same for Project 3.

### How the Driver Manages Parallelism
* **Concurrency:** The background worker (`driver worker --parallel N`) runs up to `N` jobs concurrently across different projects.
* **Safety Lock:** The driver automatically enforces **project-level serialization**. It will never run two tasks from the *same* project concurrently. This prevents parallel tasks from colliding or causing git conflicts on the same codebase.
* **Queue Priority:** The worker claims pending jobs by **priority, then FIFO** (`ORDER BY priority DESC, id ASC`). Two ways to prioritise:
  * **Enqueue order** — with equal priority, earlier-queued jobs run first.
  * **Reprioritise anytime** — **drag pending jobs** in the control tower (top runs next), or run `driver reorder --order <ids>` (first id = highest priority). Only *pending* jobs can be reordered; running/done are fixed.
  * View the current order anytime with `driver queue` or the tower's left column.

> **Active implementation:** the Rust driver at `prj/pl/drv/code/driver`
> (binary: `target/release/driver`, `target/release/control_tower`).
> The Python reference at `dev/pl/tools/driverP` is a **frozen compatibility
> oracle**, not a second active implementation. Do not implement governed mode
> in the Python reference.
>
> **Governed in-flight cancellation** (stopping a running agent mid-task) is a
> **new capability** planned in the Kaj roadmap (`RUDR_KAJ_IMPLEMENTATION_ROADMAP.md`
> R2/KJ-G2). The existing two-lane queue protects running jobs from deletion,
> but that is **not** a governed kill switch. Do not describe current
> `driver cancel` as governed cancellation.

---

## 4. Task Sizing & Slicing (The Goldilocks Zone)

To make background execution successful, you must size your tasks correctly before adding them to the queue:

### ❌ Too Small (Micro-Tasks)
* *Examples:* "Fix a typo in section 2", "Change button background to primary blue".
* *Why it fails:* Starting a driver job has fixed overhead (spinning up a fresh git worktree, initializing the model, running tests). Running many micro-tasks wastes tokens, AIU, and time.
* *Solution:* Combine related small edits into a single "Polish and Formatting Clean-up" task.

### ❌ Too Big (Mega-Tasks)
* *Examples:* "Implement the entire GTM launch playbook", "Rewrite all 10 security policy files".
* *Why it fails:* Large tasks cause models to exceed output limits, write lazy placeholders (like `// TODO: implement later`), hallucinate, or lose focus.
* *Solution:* Slice the work by file, module, or logical step. If you can't write a single 1-line command to verify the task, it is too big.

###  The Goldilocks Zone (Just Right)
* Targets **1 to 3 related files** or a single logical feature.
* **No design ambiguity:** Because the worker runs headless with `--no-ask-user`, **it cannot ask you questions**. If there is any open design decision (e.g., "Should we use Stripe or PayPal?"), you must resolve it first in your brainstorming session and write the decision into your task description or plan file.
* Has a clear, executable verification command you can pass to the `--verify` flag (e.g., `--verify "npm run test"`, `--verify "pytest tests/test_auth.py"`, or `--verify "markdownlint doc.md"`).

---

## 5. Core Rules for Steering

1. **Never block the foreground:** Never run `worker --watch` or `logs --follow` inside a live steering chat. Always use `--detach` or `--tail` to keep your conversation active.
2. **Cheap Steering, Strong Building:** Use a cheaper model (Gemini Flash or GPT-5.4-mini) for the top-level driver manager to save tokens. The driver will automatically route actual coding tasks to Opus (L4) or GPT-5.4 (L3).
3. **Verify Before Merge:** No branch is recommended for merge without a skeptic review by a second, independent model of equal-or-higher capability.

