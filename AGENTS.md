# 2026-software-lab

Anoop's software lab. It holds his personal projects, the infrastructure they share, and the software factory that will build them. Anoop is the only person who approves, merges and promotes.

## Working here

- Read `factory/design/vision.md` first; every choice serves it. Design pull requests state their vision fit in one line.
- Change `main` only through a pull request; Anoop merges.
- Never put secrets in the repo; they come from Infisical at run time.
- `notes/` and `bus/` are history from earlier iterations. Read them for context; they are not rules.

## Map

| Path | What it holds |
| --- | --- |
| `.cursor/` | Cursor rules (`rules/`) and the Spec Kit `speckit-*` skills (`skills/`) |
| `.devcontainer/` | Codespaces dev container definition |
| `.github/` | GitHub Actions workflows: CI (`Verify Source`), ship, deploy, smoke, ops runtime, database bootstrap tests |
| `.specify/` | GitHub Spec Kit 1.5.0 as installed (pinned in `factory/vm/spec-kit.version`): templates, scripts, workflow, constitution template |
| `apps/` | The applications (`research-auditor`, `smart-writer`, `smart-writer-v2`) and their registry (`registry.yaml`, `registry.json`) |
| `bus/` | Work orders, decisions and corrections from earlier iterations |
| `db/` | Supabase SQL and the lab's Supabase conventions (`db/supabase/README.md`) |
| `deploy/` | Railway service manifests, the secrets schema, per-app database declarations |
| `docs/` | Developer cheat sheet, workflow review, archived reviews |
| `factory/` | The software factory: README, vision (`factory/design/vision.md`) and design documents |
| `modules/` | Shared Python library `lab_shared` |
| `notes/` | Sprint notes, packets, retrospectives and backlog from earlier iterations |
| `scripts/` | Ops and validation scripts (secrets sync, provisioning, tags, database bootstrap) with their tests |
| `specs/` | Feature specs: `smart-writer-v2`, `002-swv2-durable-evals` |

## The factory

Everything about the factory is in `factory/`. Start with [factory/README.md](factory/README.md). The vision is [factory/design/vision.md](factory/design/vision.md); the canonical design is in `factory/design/`.
