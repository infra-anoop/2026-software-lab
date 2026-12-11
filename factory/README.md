# Software Factory

The factory runs Anoop's lab projects, 2 to 4 at once, within about $200 a month. Code owns the control flow. Agents do the steps inside it. Anoop (the owner) is the only person who approves, merges and promotes.

All factory code and configuration live in this folder. The factory touches the rest of the repo only at the points named in the Build Plan, section "Folder structure".

## Design

The documents in `design/` are canonical. They change only through reviewed pull requests.

| Document | What it settles |
| --- | --- |
| [Guiding Principles](design/guiding-principles.md) | The principles every choice traces back to |
| [Requirements](design/requirements.md) | What the factory must do, with IDs |
| [Architecture](design/architecture.md) | The physical factory, the engine, workflows, ports and adapters, the estimator, reliability and cost |
| [Build Plan](design/build-plan.md) | The parts list, folder structure, control flows, order of work and decisions |
| [Implementation Conventions](design/implementation-conventions.md) | Where code goes, names, interface skeletons and packets |

Where Implementation Conventions disagrees with the other four documents, the other four win.

**Changing the design:** open a pull request against `design/`. A model from another lab reviews it before it merges.

## How it is being built

The factory is built in stage 0: interactively, by Anoop and one agent, through pull requests. The steps and gates are in the Build Plan, section "Order of work (stage 0)". Stage 0 never relies on the factory's own machinery.

## Acceptance checks

Checks Anoop runs by hand at setup, never in CI, are in [`acceptance/`](acceptance/README.md). The first is EXP9, for the factory's GitHub App.

## Repo rules

The `main` ruleset (`main-protection`) is set in GitHub and recorded here:

- changes reach `main` only by pull request;
- the required check is `Verify Source / verify`;
- a pull request needs 1 approving review; stale approvals are dismissed on push, and the last push must be approved;
- Repository admin may bypass for pull requests only;
- force pushes are blocked.

The tag ruleset `tags-admin-only` restricts creating, updating and deleting all tags; only Repository admin bypasses it.

Update this section in the same pull request whenever the ruleset changes.
