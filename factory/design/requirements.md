# Software Factory: Requirements v1.0

The factory must run 2 to 4 personal projects at once within about $200 a month, estimate work before executing it, put guards in place before agents run, and finish delegated work reliably over a typed handoff bus. Anoop (the owner) is the only person who approves, merges and promotes. Every requirement traces to a principle in Software Factory: Guiding Principles v1.0 (GP numbers). Requirement IDs are stable; a missing ID (such as E4) was retired.

## Context and goals

- **Purpose:** learn state-of-the-art AI-assisted development by doing; the product is the idea printer in Software Factory: Vision (vision.md), with smart-writer-v2 as the first real project.
- **Scale:** 2 to 4 projects in flight at once.
- **Pace:** no deadline; reasoning and learning matter more than speed of code.
- **Iteration:** each iteration is reviewed critically before the next begins.

**Priority.** **Must** = required; **Should** = strongly preferred; **Could** = nice to have.

## Lessons that drive these requirements

Every failure from earlier iterations maps to at least one requirement below.

| What happened | Where | Requirements |
| --- | --- | --- |
| About $750 spent with under 25% of the job done | Aborted iteration | E1, E2, C2, C3, C6, C7 |
| AI used for everything, including work the harness should do | Aborted iteration | N2, N3, N4 |
| Aborted subagent work; work was lost | Aborted iteration | R1 to R5, R8, B1 |
| Ad-hoc inter-agent bus and packet formats | October experiments | B1 to B5 |
| Reviews took many long iterations | October experiments | D3, D4 |
| Bill higher than expected | October experiments | C3, C4, L3 |
| Agents announced work and then stopped, or didn't take over after CI | Interactive sessions | N3, R8 |
| Codespaces idle stops and disconnects lost work | Codespaces | R1, R7 |
| A Codespace left running cost about $5 a day | Codespaces | C2, C5 |

## Requirements: cost, estimation, enablers

These three groups prevent the runaway spend of the aborted iteration. All are Must except where noted.

### Cost (GP2)

| ID | Requirement | Priority |
| --- | --- | --- |
| C1 | Total monthly spend is about $200: a fixed baseline of about $74 (hosting, GitHub, subscriptions), $0–20 of metered Codespaces, and about $100 variable for tokens, leaving some headroom; estimates govern the variable part. Upper limit about $300 a month, reached only when output and learning justify it. Itemised in Architecture v1.0 | Must |
| C2 | Hard spending limits at every AI and compute provider that offers one, and a stop enforced by the factory itself for any provider that offers none (Temporal Cloud; Build Plan decision 43), split so that together with fixed costs they total no more than the upper limit in C1 (about $300), unless an explicit, recorded decision with an end date allows more; no automatic top-ups, and factory credentials can neither raise a limit nor resize compute | Must |
| C3 | Each task has a ceiling of 5× its estimated usage (in the units its budget is set in) and a time stop at the earlier of 5× its estimated time and its deadline: a silent backstop, not a checkpoint. Usage and elapsed time accumulate across all attempts of the task, not per step. A model switch the estimate permits gets its own budget, in that model's units, at estimate time. Unit stops are sampled (a call already in flight can finish); the time stop is hard | Must |
| C4 | Usage recorded per task, run, project and month in measured units; monthly dollars come from bills and the price table | Must |
| C5 | Interactive compute (such as a Codespace) stops automatically when idle. Hosts that run delegated work stay up as needed while the factory is awake (Build Plan decisions 59 and 60), and their standing costs are budgeted as fixed cost | Must |
| C6 | When a task's usage or time reaches its estimate (whichever comes first), code measures its progress; below 20%, the task stops and is revisited with Anoop. No other human checks during a task | Must |
| C7 | A job is one parent run: one approved piece of work (a Feature, Bugfix, Change or Spike run). Its usage is all model and compute usage attributed to that run, including its design phase and every retry. The accepted run plan carries a job budget per unit (the tasks' budgets plus the design phase's usage so far); each unit is compared with its own budget, with no conversion to one currency; missing or stale data counts as unavailable, and the job falls back to time. Monthly limits stay in dollars. When any unit's usage passes the job soft-check multiple (default 2) times that unit's job budget, the parent pauses before its next step (a running step is not interrupted) and opens one decision issue; Anoop answers continue or stop. A job gets this issue once; after continue, only the hard stops apply. This is a soft check: the hard stops are the provider limits (C2) and 5× per task (C3), and there is no per-run hard cap. C3, C6 and task deadlines are unchanged. The multiple is a factory-definition setting (Build Plan decision 51). | Must |

### Estimation (GP3)

| ID | Requirement | Priority |
| --- | --- | --- |
| E1 | Every project and every task is estimated; task estimates roll up to the project estimate, broken down by cost driver | Must |
| E2 | Anoop reviews and accepts the whole project estimate before execution; if it is out of line, the plan is reworked and re-estimated until it is in line. Rework may range from micro-optimisation to a different architecture, including asking a reviewer for alternatives. An optional job budget target may be set at intake, and the design loop iterates the estimate toward it; the target is a setting, not a hard stop. Anoop may accept an estimate above the target, and a target set for a job overrides the default in factory.yaml (Build Plan decision 51). | Must |
| E3 | Actual versus estimate is recorded for every task and feeds future estimates | Should |
| E5 | A task's progress is measurable by code wherever the factory needs to check it | Must |

### Enablers before AI (GP4, GP7)

| ID | Requirement | Priority |
| --- | --- | --- |
| N1 | Scope: interactive design work, of the factory or of software, may use agents freely under Anoop's steering; N2 to N5 govern delegated (unattended) runs | Must |
| N2 | AI may design and write enablers (workflows, gates, hooks, validators, guards); enablers execute as code without AI | Must |
| N3 | A delegated run's control flow (step order, loops, gates, waits) is defined in code (workflow code, with settings in configuration) before agent steps are plugged into it; agents do steps, never decide the sequence | Must |
| N4 | No delegated agent run starts until its guards are in place and have been tested with a stub agent that misbehaves on purpose: spend ceiling, progress check, step timeouts, round caps, output validation | Must |
| N5 | Ratchet: an agent step found to be mechanical and repeatable is converted to code in a later iteration, recorded in the retrospective | Should |

## Requirements: reliability and the handoff bus

Anoop's top priority after cost: delegated work must finish without interruption and hand off cleanly. All are Must except B2.

### Reliability and uninterrupted completion (GP5, GP13, GP14)

| ID | Requirement | Priority |
| --- | --- | --- |
| R1 | Delegated work survives Anoop's client disconnecting, the laptop closing and the interactive workspace stopping | Must |
| R2 | Subagents are encouraged for short, context-isolating side tasks within a step. Long-running or work-producing delegated tasks run as separate processes supervised by code, with a timeout and checkpoints | Must |
| R3 | Progress is checkpointed (pushed to a branch) so a crash loses at most the current chunk | Must |
| R4 | After a crash, work resumes without redoing completed steps; resubmitting a task never runs it twice | Must |
| R5 | Hung workers are detected and stopped | Must |
| R6 | Delegated work runs in chunks of about two hours or less | Must |
| R7 | A hard-killed run can be recovered without being left stuck as running; recovery is the durable engine's job (Build Plan decision 20) | Must |
| R8 | Completion of every delegated agent step is verified by code against observable evidence | Must |

### Handoff bus (GP6)

| ID | Requirement | Priority |
| --- | --- | --- |
| B1 | Every handoff between agents and between layers is a typed packet validated in code (Pydantic) | Must |
| B2 | Packet designs follow a vetted set: task brief, report, status line, review package, ledger (Superpowers) | Should |
| B3 | Control flow branches only on validated packet fields, never on free text | Must |
| B4 | The transport is durable and machine-independent: work goes out as a commit plus a brief and comes back as a pushed branch plus a result file | Must |
| B5 | No ad-hoc inter-agent messaging | Must |

### Security and isolation

| ID | Requirement | Priority |
| --- | --- | --- |
| S1 | Delegated agent runs execute inside an isolated container or VM, with only the credentials the task needs; auto-approved agent tools never reach Anoop's own machine. That VM is the boundary: agents run inside it with permission prompts off, as a non-root user, behind an outbound network allow list, with short-lived, narrowly scoped credentials (Build Plan decision 9). The repo is one trust domain, so no confidentiality between projects is required (Build Plan decision 19); the outbound allow list reduces damage and is not a confidentiality boundary | Must |
| S2 | Secrets are injected at run time from a secrets store and never written to a repo, packets or logs. The only repository exception is encrypted estate state under Build Plan decisions 59 and 61 | Must |

## Requirements: design, execution, people, learning, platform

The rest of the factory: how work is designed, where and how much runs at once, how Anoop stays in the loop, and how each iteration teaches the next.

### Design flow (GP1, GP11)

| ID | Requirement | Priority |
| --- | --- | --- |
| D1 | Spec Kit is the design compiler | Must |
| D2 | Problem statement and probing questions are interactive with Anoop | Must |
| D3 | Spec and plan get role-seeded critical reviews that loop to convergence, with a round cap. What remains at the cap is ruled on by an adjudicator, the rulings are shown to Anoop with the spec and plan he approves (D5), and he is stopped earlier only for a stop reason (Build Plan decision 23) | Must |
| D4 | Reviewer roles are configurable per project and per stage | Should |
| D5 | Anoop approves the spec, the plan and the project estimate together before implementation starts (with E2) | Must |
| D6 | Code changes get an independent review before merge, by a reviewer other than the author and ideally a different model family | Should |

### Execution and multiple projects

| ID | Requirement | Priority |
| --- | --- | --- |
| X1 | 2 to 4 projects are in flight at once and progress concurrently, each on its own VM. Each project's runs are kept apart in routing, and its spend is tracked per project. Isolation of credentials and enforced per-project budgets come with real users or sensitive data. How many execute batch work at the same moment is a measured capacity setting, not a design limit (initially two on a 2 vCPU pool; Build Plan decision 18); projects may be folders in one repo, kept apart by a changed-paths check (Build Plan decision 1). Within a project, work may run concurrently when it is pipelined (different stages of different items) or when tasks are independent and touch disjoint files, checked by code (built after the first project, Build Plan decision 41); anything needing Anoop waits | Must |
| X2 | Execution sits behind an abstraction so backends can be swapped | Must |
| X3 | Unattended steps run on Anoop's Copilot, Claude (for Claude Code) or Cursor plan allowances wherever those channels support unattended use; separate API tokens only where they don't | Must |
| X4 | Implementation is test-driven for code tasks; not required for spec, plan or documentation tasks | Must |

### Human in the loop (GP17)

| ID | Requirement | Priority |
| --- | --- | --- |
| H1 | Anoop is notified only when the factory needs him (an escalation, an approval, a stopped task) and can reply to approve or reject; routine results such as CI and reviews go to the agents and the ledger | Must |
| H2 | Escalations are readable without reading code | Must |
| H3 | Interactive work is possible from a browser | Should |
| H4 | The state of every running task across all projects is visible at a glance, drawn from the factory's own records (the engine and the ledger) | Should |

### Learning (GP16)

| ID | Requirement | Priority |
| --- | --- | --- |
| L1 | A ledger records each run: estimate and actual cost, review rounds, rulings, escalations, outcome | Must |
| L2 | Each iteration ends with a retrospective: estimate versus actual, cost, lost work, quality. It ends in a set of proposals to improve the factory, each aimed at a factory quality factor in L3, applied in the next iteration | Must |
| L3 | Factory quality factors, measured every iteration and compared with the last: cost per merged task, estimate accuracy (actual versus estimate), review rounds per task, rulings and escalations per feature, runs and work lost | Must |

### Platform (GP9, GP15, GP18)

| ID | Requirement | Priority |
| --- | --- | --- |
| P1 | Personal use; no enterprise-only options | Must |
| P2 | Codespaces and factory VMs use the same pinned Nix toolchain. Codespaces use the devcontainer; VMs build the shared flake through the provisioning recipe (Build Plan part 6) | Should |
| P3 | Each component is bought (adopted) where an option meets these requirements; anything built has a written reason | Must |
| P4 | GitHub is the hub between workspaces | Must |
| P5 | Changes to the factory itself are built and tested apart from the version that is running, and promoted only by Anoop | Should |
| P6 | Factory-in-a-box: Anoop can shut the whole factory down and restart it from the lab and estate repos, Infisical and backed-up data, with expired secrets re-minted. Nothing is set up only by hand except layer 0 (manual on purpose, Implementation Conventions, Infrastructure layers); the inventory lists each layer-0 step and how reusable credentials are renewed. Owner values (repo, approver, accounts) are configuration, not code (Build Plan decisions 50 and 59). | Must |
