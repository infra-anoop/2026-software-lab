# Software Factory: Guiding Principles v1.0

Dec 3, 2026 · Anoop Agarwal · design baseline

These principles serve Software Factory: Vision (vision.md). These principles decide every factory choice: reasoning before tokens, cost proportional to output, buy before build, guards before AI, and reliable, cleanly handed-off work. The factory serves Anoop first (the owner, the only person who approves, merges and promotes) and should not preclude others; it runs 2 to 4 projects at once within his attention and budget. Software Factory: Requirements v1.0 applies these principles.

## How to use this document

- Every requirement and every tool choice traces back to at least one principle here.
- A choice that breaks a principle needs a written reason.
- Principles change only by Anoop's explicit decision, through a reviewed pull request.

## Principles

Eighteen principles, grouped by what they govern. The first five carry the lessons of the aborted first iteration.

| ID | Principle | Why |
| --- | --- | --- |
| GP1 | **Reasoning before tokens.** Brainstorm, analyse and decide before any agent executes; speed of code is not a goal. | Throwaway work done without due reasoning is the most expensive kind |
| GP2 | **Cost proportional to output.** About $200 a month is the baseline; increases only when output quality and learning justify them (upper limit about $300). | Personal hobby budget |
| GP3 | **Estimate before executing.** Estimate the project and its tasks before execution, and rework the plan until the estimate is in line; the check is common sense, not a fixed threshold. | The aborted iteration spent about $750 and finished under 25% |
| GP4 | **Enablers before AI.** Guards, hooks, workflows and gates are in place, and tested, before any delegated (unattended) agent run; interactive design work may use agents freely. | Runaway AI execution was a major cost driver |
| GP5 | **Reliability and uninterrupted completion are first-class.** Delegated work survives disconnects and crashes; lost work is a defect, not an annoyance. | Aborted subagent work lost work and time |
| GP6 | **One clean handoff bus.** Every handoff between agents and between layers is a typed packet validated in code (Pydantic); no ad-hoc messaging. | Ad-hoc buses and packets were neither optimal nor reviewed |
| GP7 | **Code owns control flow.** In delegated runs, sequencing, tests, gates, waiting and validation are done by code; tokens are spent only where they add value. AI may write that code. | Skill-based loops are non-deterministic and token-hungry |
| GP8 | **Completion is verified by code against observable evidence** (commits, test results, valid output files); quality is judged by reviewer agents and Anoop. | Agents announce work, then stop |
| GP9 | **Buy over build.** Prefer open source that is widely reviewed and adopted by state-of-the-art practice, judged by who uses it and how (documented use by known teams, field reports, maintained by an organisation), not by stars; build only when nothing meets the requirements, and record why. | Avoid bespoke infrastructure that is later discarded |
| GP10 | **Newness counts.** Weight 2025–26 thinking over older, more popular projects. | The field changed fast; older projects predate current patterns |
| GP11 | **Three layers kept separate:** design compiler, mapper, physical factory. | Each changes for different reasons |
| GP12 | **Interactive work ends with Anoop.** A chat session lasts only as long as he is in it, so it never owns work that must outlive him. | A session stops when he stops |
| GP13 | **Delegated work runs to completion and ends in something durable,** never supervised by a chat session. | Chat-supervised subagents die or stall with the session |
| GP14 | **Bounded chunks of about two hours.** | Bounds lost work and agent drift; creates checkpoints |
| GP15 | **GitHub is the hub:** workspaces hand work to each other only by pushing a branch, and only one workspace writes to a branch at a time. | Workspaces stay replaceable; two workspaces writing one branch lose commits. Checkout rules live in the architecture document |
| GP16 | **Iterate with deep retrospectives.** Each iteration ends with a critical, numbers-based review that produces proposals to improve the factory against measured quality factors, before the next one starts. | Learning is the main goal |
| GP17 | **Escalate to the human with decisions readable without reading code.** | Anoop works at spec and review level, not in files |
| GP18 | **Recreatable by recipe.** Anoop's laptop holds only his SSH key and secret-zero; it needs a browser and ssh, nothing installed. Every machine the factory runs on (project VMs, the control VM, the Codespace) can be destroyed at any time and is recreated by an automated recipe from the repo and managed services, with no rediscovery. Durable state lives only in managed services; a loss costs at most the work since the last checkpoint commit. | Machines hand-tended over time accrete state nobody can rebuild; destruction is rare, so a bounded loss is acceptable, but recreation must not mean a day of rediscovery. |

## When principles conflict

Some principles are gates and the rest are preferences. An option that fails a gate is not hidden: it stays visible with its assessment, and choosing it needs a written reason.

- **Gates:** GP2 cost, GP4 enablers before AI, GP5 reliability, GP6 handoff bus, GP7 code owns control flow.
- **Preferences:** GP9 buy over build, GP10 newness, and the rest.
- **Example:** a widely adopted tool whose control loop lives in agent skills fails GP7; it can be shown and assessed, but buy over build alone does not justify choosing it.
