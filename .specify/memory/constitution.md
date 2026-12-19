# 2026 Software Lab Constitution

## Core Principles

### I. Spec before code
Work larger than a Change must start from a Spec Kit spec, plan, and tasks before coding.
A Change is small enough for one task. It requires a brief and Anoop's approval of its
estimate before implementation.

Bugfix work follows its workflow in Architecture's workflow catalog and needs no spec.

Why: Agreeing on scope and cost first limits throwaway work.

### II. Tests first for code
For every code task, write and run a test that fails before writing the implementation.
Commit the failing test before the implementation. Documentation-only and configuration-only
tasks are exempt. Configuration-only means declarations that other checks verify: OpenTofu,
GitHub Actions workflow YAML and manifests. SQL migrations and scripts are code.
The failing-test commit touches only test paths, and the test fails on its assertions,
not on import or collection errors.
Why: A failing test shows the behavior was missing before the implementation.

### III. Buy before build
Prefer widely adopted, maintained open source that meets the requirements. The plan must
record why no suitable option meets the requirements before we build our own.
Why: Reuse avoids the cost of building and maintaining bespoke code.

### IV. No secrets in the repo
Declare each secret's name where its code reads it: apps in `deploy/secrets/schema.yaml`,
the factory in its typed settings. Secret values come from Infisical at run time and must
never appear in code, logs, docs, or commits.
Why: Keeping values out of shared artifacts prevents accidental disclosure.

### V. Independent review, and only Anoop merges
Every change reaches `main` through a pull request. A reviewer other than the author
must review it for compliance with this constitution. The reviewer may be Anoop or a
reviewer agent. The final whole-branch review uses another model family (Build Plan
decision 24).
Only Anoop may approve and merge it.
Why: A second set of eyes catches mistakes, and Anoop owns the decision to ship.

### VI. Lab code invariants
- Use the repo's Nix flake, with its committed `flake.lock`, for non-Python tools and `uv` for Python tools.
- Run `uv sync --locked` per Python app and commit each app's `uv.lock`.
- List all apps in `apps/registry.yaml`.
- Change deployments through manifests in Git, not provider dashboards.
- Include type hints on all Python function signatures.

Why: Shared tooling, tracked manifests, and typed interfaces make changes reproducible and reviewable.

## Governance

Amend this constitution only through a pull request that Anoop merges. Each amendment must
bump the semantic version: major for incompatible changes, minor for new or expanded
principles, and patch for clarifications that do not change requirements.
Record the initial merge day as the ratification date and each amendment's merge day as
its last-amended date, using `YYYY-MM-DD`.

**Version**: 1.1.0 | **Ratified**: 2026-12-19 | **Last Amended**: 2026-12-19
