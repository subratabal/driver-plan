# Driver — Planning and Steering Authority

This repository is the canonical planning, steering, requirements, and operating-authority home for Driver.

## Canonical topology

- **`subratabal/driver-plan`** — canonical plan, steering model, requirements, decisions, operating guidance, and implementation tracking.
- **`subratabal/driver`** — canonical active Driver implementation. This is the Rust orchestrator and Control Tower runtime and is the implementation that new work should target. It is intended to move to `AIQuantLabs/driver`; until that transfer occurs, the current repository remains `subratabal/driver`.
- **`subratabal/driverP`** — frozen Python reference/oracle. It is an implementation predecessor, not a planning repository. Preserve it for parity checks, historical behaviour, and donor/reference use unless a deliberate reactivation decision is recorded.

If implementation behaviour conflicts with this planning authority, resolve the discrepancy explicitly rather than silently treating the legacy Python implementation as canonical.

## Implementation lifecycle

```text
driver-plan
    planning / steering / requirements / decisions
                |
                v
driver
    canonical active Rust implementation
                ^
                |
driverP
    frozen Python reference / oracle
```

The Rust implementation was built as a drop-in replacement for the Python Driver, including the CLI, queue/worker pipeline, convergence, planning surfaces, peer-review flow, and Control Tower. New runtime features and fixes belong in `driver`; `driverP` should not receive parallel feature development unless a specific compatibility or donor task requires it.

## Repository policy

Plan/authority work in this repository should avoid unnecessary GitHub-hosted compute. Runtime validation belongs with the implementation repository. Documentation here may describe commands and operational flows, but executable-runtime references must point to the canonical `driver` implementation rather than implicitly making `driverP` authoritative.

## Known cleanup

`AGENTS.md` was originally imported from the Python-era HQ Driver and still contains direct `driver.py` invocation examples. Those examples are historical/stale relative to the canonical Rust implementation and should be migrated through a dedicated reviewed change so the steering contract remains behaviourally accurate.
