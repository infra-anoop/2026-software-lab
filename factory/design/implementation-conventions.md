# Software Factory: Implementation Conventions v1.0

## Purpose

The other four design documents serve Software Factory: Vision (vision.md) and say what the factory is and why: Guiding Principles v1.0, Requirements v1.0, Architecture v1.0 and Build Plan v1.0. This one says where things go and what they look like, so that the agent building the factory starts from agreed shapes instead of rediscovering them. Anoop (the owner) is the only person who approves, merges and promotes.

- **What it holds:** the folder layout, the import rules, names and identifiers, and interface skeletons that follow from decisions already made (port protocols, packets, settings, role profiles, `LINEAGE.md`).
- **What it does not hold:** code templates for a workflow module, an activity wrapper and a worker. They are added in step 6, from the first workflow modules.
- **How to read the skeletons:** they fix names, responsibilities and required fields. They are a starting point, not a complete specification: an operation or field is added when the first implementation needs it (decision 40), and every change to a durable contract bumps its schema version.
- **Precedence:** where this document and the other four disagree, the other four win, and the disagreement is fixed here by pull request.

## Folder layout and import rules

The full tree is in Build Plan v1.0, "Folder structure". The Python package follows uv's default `src` layout (`factory/pyproject.toml`, `factory/src/factory/`). Inside it, each folder has one job, and the folders fall on two sides of decision 40's boundary.

| Folder | Side | Holds | May import |
| --- | --- | --- | --- |
| `domain/` | Engine-neutral | Models, packets, engine wire schemas, versioned contracts | Standard library, Pydantic |
| `ports/` | Engine-neutral | The nine port protocols | `domain/` |
| `steps/` | Engine-neutral | Shared step logic as plain functions that take ports as arguments | `domain/`, `ports/`, `guards/` |
| `guards/` | Engine-neutral | Budget maths, slots logic, progress policy | `domain/`, `ports/` |
| `mapper/` | Engine-neutral | Mapper and estimator | `domain/`, `ports/` |
| `adapters/` | Vendor | One module (or subfolder) per vendor, each implementing one or more ports | `domain/`, `ports/`, its vendor's SDK |
| `runtime/` | Temporal | `workflows/` (one module per workflow, plus `LINEAGE.md`), `activities.py` (thin wrappers around `steps/`), `workers.py` | Everything above, `temporalio` |
| `surface/` | Engine-neutral | Status issue renderer, retrospective export | `domain/`, `ports/` |

**Rules, enforced in CI by import-linter contracts in `pyproject.toml`:**

- `domain/`, `ports/`, `steps/`, `guards/`, `mapper/` and `surface/` never import `temporalio`, `runtime/` or `adapters/`.
- `adapters/` never import `runtime/` or `steps/`.
- Only `runtime/workers.py` (and the composition code it calls) chooses which adapter fills which port.
- Workflow modules import `domain/` and `runtime/activities.py` through Temporal's sandbox passthrough, as Temporal advises for models and activities kept in separate files; any other third-party import in a workflow module needs a written reason.
- Data (`definition/`, `roles/`) holds no code; code holds no settings that belong in `definition/`.

## Infrastructure layers

This guides where infrastructure goes; GP18 makes layers 1, 2 and 5 requirements on the schedule below.

- **0. Manual on purpose:** account signups, billing, the root of trust and manually minted credentials (decision 61). Create and inventory the hand-set seeds in this order; decision 50 specifies their setup and import into the base stack:

  1. Anoop's GitHub account and `lab-estate` with its devcontainer.
  2. The Infisical organisation, project `estate` and the Universal Auth identity `estate-operator`.
  3. The state passphrase and its recovery copy.
  4. The exe.dev account and registered estate SSH key.
  5. The admin tokens OpenTofu uses.

- **1. Factory estate:** Required from Gate A (GP18). Decision 59 covers the three stacks, state, operation and the manage-or-audit rule; decision 60 covers the control VM; decision 61 covers the estate's secrets.
- **2. Machine contents:** one mechanism for project VMs and the control VM, assuming only Ubuntu and systemd so it is not tied to one provider (decision 48). System daemons come from the distribution's packages, which carry their security fixes.
- **3. Toolchain shared with the devcontainer:** the repo's `flake.nix` and `flake.lock`; Python tools through uv. The devcontainer's Nix feature pins the same version as `factory/vm/nix.version`, enforced in CI by `scripts/validate_vm_layout.py`. VM provisioning checks the installer against `factory/vm/nix-install.sha256` and refuses a different installed Nix. A VM takes a new Nix pin by being rebuilt from the recipe (GP18).
- **4. Database schema:** migrations.
- **5. Per-machine identity:** `factory/vm/bootstrap` runs after provision. Control VM enrollment follows decision 60. On a project VM, bootstrap takes the project slug on first enrollment and the two non-secret identifiers from `factory/vm/enrollment.env` by default. The root-owned `/etc/factory/project.env` holds the settings, including the versioned task queue and the path to the secret, not the secret itself. The client secret stays in `factory-worker`'s private secrets directory; bootstrap only replaces it after the new secret can log in and read `lab-dev`. Project VM enrollment is scripted by step 8 (decisions 44 and 49).

Each gate includes a project VM rebuild drill: create a fresh exe.dev VM whose first-boot setup script clones the repo and runs `factory/vm/provision`, then run `factory/vm/bootstrap` and `factory/vm/acceptance` (decisions 45, 49).

Project VMs are runtime resources the engine creates and deletes (part 21); their recipe is infrastructure code, not the individual VM instances.

### Layer 2 shape

`factory/vm/root/` mirrors the target paths, in systemd's and Linux's own formats (units and drop-ins, `sysusers.d`, `tmpfiles.d`, `nftables.d`, polkit rules, `nix.conf`, `sysctl.d`), plus factory configuration under `etc/factory/`. `factory/vm/packages.txt` lists the distribution packages. The fixed `provision.d/` sequence installs Nix, puts the source commit in the root-owned, read-only `/opt/factory` checkout, applies the OS layer, prepares the dev shell, then installs Spec Kit in the root-owned `/opt/factory-tools` from `spec-kit.version`. The checkout comes before the OS layer because units execute scripts from it.

The OS layer installs the listed packages, syncs the tree, runs `systemd-sysusers` and `systemd-tmpfiles`, and enables non-template units with an `[Install]` section. It reloads systemd on unit changes and restarts running services when their configuration changes, including `factory-dns` when its rendered configuration differs. Running template instances are not restarted to apply edits to their template. `/var/lib/factory/os-layer.manifest` tracks installed files so a later run removes files dropped from the tree; it is updated only after the changes succeed. CI checks the allow-listed paths, fixed steps and package list in `scripts/validate_vm_layout.py`; add a new kind of file or step there in the same pull request (decision 48).

Provision holds the dev shell in a Nix profile that is a garbage-collection root and renders its environment to `/var/lib/factory/devshell.env`. The Nix daemon's `allowed-users` are `root` and `factory-worker`; `factory-agent` uses the prebuilt environment and cannot delegate fetches to the daemon outside the egress fence. VM-installed tools are on both users' `PATH` and writable by neither.

## Design lenses

These are checks applied in every design and code review, not requirements.

- (a) Owner and vendor names (repo, approver, accounts, agent CLIs, providers) appear only in adapters, engine workflow modules and configuration; engine-neutral code (decision 40) holds none.
- (b) Shared packets and ledger fields carry no software-only fields; anything specific to software lives in that output type's evidence rules.
- (c) Nothing is set up only by hand except layer 0 (manual on purpose, Implementation Conventions, Infrastructure layers); the inventory lists each layer-0 step and each credential's renewal (decision 50).
- (d) Every new threshold is a factory-definition setting, never a constant.

## Names and identifiers

These come from Architecture v1.0 (reliability chain, releases, workflow runtime rules); the formats below are the agreed spelling.

| Identifier | Format | Example | Rule |
| --- | --- | --- | --- |
| Parent workflow ID | `<project>/<work item>` | `smart-writer-v2/003-export` | Started with a reuse policy that refuses a second run while one is open and refuses reusing a closed ID; the work item is also recorded once in the coordination store under a unique key |
| Task child workflow ID | `<project>/<work item>/<task>` | `smart-writer-v2/003-export/T007` | Task ID as written in `tasks.md` |
| Step ID | `<workflow ID>/<step name>/<iteration>` | `smart-writer-v2/003-export/T007/fix_loop/2` | Built only from replay-stable values, so a replay produces the same ID |
| Idempotency key | `<run ID>:<step ID>` |  | Carried by every step with an outside effect; enforced by the destination or the coordination store |
| Project step task queue | `step.<project>.<factory version>` | `step.smart-writer-v2.v1.3.0` | One step worker per project VM; every project step sets a Schedule-To-Start timeout |
| Control-side step task queue | `control.<factory version>` | `control.v1.3.0` | Control VM's step worker; never registers agent steps |
| Factory version | `factory-vX.Y.Z` tag; `vX.Y.Z` in queue names | `factory-v1.3.0` | Set by `factory_version` in `definition/factory.yaml`; Worker Versioning's deployment version on the control VM is named after it |
| Agent run ID | `[a-z0-9][a-z0-9-]{0,62}` | `smoke-1` | Use a fresh ID for every launch on the VM. `agent-launch` refuses an ID whose run log already exists; the ID names `factory-agent@<run-id>.service`, its log and telemetry file |
| Search attributes | `project`, `task`, `role` |  | Set on every run; the learning ledger records the same fields |
| Role profile version | Integer in the profile's front matter | `version: 4` | Recorded in every ledger row |
| Schema version | Integer field `schema_version` on every durable contract | `schema_version: 1` | A run keeps the versions it started with |

A Feature's work item is its spec folder name under `specs/` (for example `003-export`), taken from the design pull request that carries the `factory:design` label (decision 42). Work-item IDs and task IDs never contain secrets, personal data or free text from agents (decision 21).

## Port protocol skeletons

The nine ports from Architecture v1.0, "Ports and adapters", as `typing.Protocol` classes in `ports/`. Names and responsibilities are fixed; argument and result types are models in `domain/`. Methods are added only when the first implementation needs them. Async is used where the caller is an activity or a worker.

```python
class WorkflowEngine(Protocol):          # thin; used by DecisionChannel, surface/ and tooling, never by workflows
    async def start(self, request: RunStart) -> RunRef: ...
    async def signal(self, run: RunRef, signal: DecisionSignal) -> None: ...
    async def cancel(self, run: RunRef, reason: str) -> None: ...
    async def list_runs(self, query: RunQuery) -> list[RunStatus]: ...   # by search attribute
    def details_link(self, run: RunRef) -> str: ...

class AgentRunner(Protocol):
    capabilities: AgentCapabilities      # resumable, live_usage, headless
    async def start(self, job: AgentJob) -> AgentHandle: ...
    async def progress(self, handle: AgentHandle) -> AgentProgress: ...   # lifecycle state, last activity
    async def usage(self, handle: AgentHandle) -> UsageSnapshot: ...
    async def cancel(self, handle: AgentHandle) -> CancelAck: ...         # returns only when the agent is confirmed stopped
    async def result(self, handle: AgentHandle) -> AgentResult: ...       # typed result, exit semantics
    async def cleanup(self, handle: AgentHandle) -> None: ...             # guaranteed to leave no agent process

class ComputeProvider(Protocol):
    async def create(self, project: ProjectId) -> VmRef: ...              # creates and provisions; returns when provisioning succeeded
    async def start(self, vm: VmRef) -> None: ...
    async def stop(self, vm: VmRef) -> None: ...
    async def status(self, vm: VmRef) -> VmStatus: ...

class UsageMeter(Protocol):
    async def snapshot(self, step: StepRef) -> UsageSnapshot: ...          # during a running step
    async def run_total(self, run: RunRef) -> UsageTotal: ...
    async def daily_totals(self, day: date) -> list[UsageTotal]: ...

class DecisionChannel(Protocol):
    async def open(self, request: DecisionRequest) -> DecisionRef: ...
    async def remind(self, ref: DecisionRef) -> None: ...
    async def read_answer(self, ref: DecisionRef) -> DecisionAnswer | None: ...
    async def close(self, ref: DecisionRef, lock: DecisionLock) -> None: ...

class WorkspaceGit(Protocol):            # testable without GitHub
    async def checkout(self, branch: BranchRef, base: CommitSha) -> Workspace: ...
    async def diff(self, ws: Workspace, base: CommitSha) -> Diff: ...
    async def commit(self, ws: Workspace, message: str, paths: list[str]) -> CommitSha: ...
    async def checkpoint(self, ws: Workspace) -> CommitSha: ...
    async def changed_paths(self, ws: Workspace, base: CommitSha) -> list[str]: ...

class Forge(Protocol):
    async def push(self, ws: Workspace, expected: CommitSha, key: IdempotencyKey) -> None: ...
    async def open_pull_request(self, spec: PullRequestSpec, key: IdempotencyKey) -> PullRequestRef: ...
    async def comment(self, target: PullRequestRef, body: str, key: IdempotencyKey) -> None: ...
    async def ci_status(self, ref: CommitSha) -> CiStatus: ...

class LearningLedger(Protocol):          # append-only
    async def append(self, row: LedgerRow, key: IdempotencyKey) -> None: ...
    async def export_csv(self, since: date) -> Path: ...

class CoordinationStore(Protocol):       # every operation atomic
    async def claim_slot(self, project: ProjectId, run: RunRef) -> SlotClaim: ...   # granted, shared or waiting
    async def release_slot(self, project: ProjectId, run: RunRef) -> None: ...
    async def record_lock(self, lock: DecisionLock) -> None: ...
    async def use_lock(self, request_id: str, run: RunRef, expected_state: str) -> bool: ...  # single use
    async def claim_key(self, key: IdempotencyKey) -> bool: ...
    async def register_work_item(self, item: WorkItemId) -> bool: ...
```

**Contract tests** live in `tests/contract/`, one suite per port, run against every adapter of that port. Each covers the cases that apply: a step dies mid-way, a duplicate start, cancellation, a timeout, usage unavailable, provider unreachable.

## Packets and versioned contracts

Packets are Pydantic models in `domain/`, committed to git as files, with JSON Schemas generated from them (part 16). Shapes follow Superpowers v7.0.2 where it has one. Every packet carries `schema_version`. The fields below are the minimum the design relies on; more are added when an implementation needs them.

| Packet | Written by | Minimum fields |
| --- | --- | --- |
| TaskPacket | Parent workflow, for each task | task ID, base commit, branch, brief path, role, agent, model, timeout, budget, planned paths, milestones |
| StatusPacket | Implementer step | status (`DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, `BLOCKED`), report path, head commit, concerns |
| ReviewVerdict | Task reviewer | spec verdict, quality verdict, findings with severity, items it could not verify |
| RevisionReport | Implementer in the fix loop | findings addressed, findings disputed with reasons, head commit |
| Ruling | Adjudicator | outcome (park, or smallest unblocking change), reasoning, findings ruled on |
| RunResult | Parent workflow at the end | outcome, pull request, measured usage per unit or an `unavailable` marker, elapsed time (all required), rounds, rulings, escalations; a dollar estimate is optional and computed offline |
| RunPlan | Mapper | per task: workflow, settings, role, agent, model, budget, likely duration, deadline, dependencies, planned paths |
| Estimate | Estimator | per task: type, parameters with reasons, likely and pessimistic cost and time; roll-up by cost driver |
| DecisionRequest | Any step that needs Anoop | request ID (unpredictable), run ID, question, options, expected state |
| DecisionLock | Control VM, from Anoop's comment | request ID, run ID, expected state, answer, used flag (single use) |
| AmendmentRequest | An agent, against a locked spec or plan | class (1 to 4), affected sections, proposed change, affected tasks |

**Engine wire schemas** are separate, smaller models in `domain/`: what passes through Temporal. They carry references only (paths, commit SHAs, IDs, digests, budget figures, short statuses), never a brief, a report or agent output (decision 21).

**Versioned contracts.** Packets, run plans, role profiles, step inputs and results, ledger rows and settings each carry `schema_version`. A run reads and writes the versions it started with; a newer version adds fields with defaults rather than changing the meaning of existing ones.

## Settings, role profiles and LINEAGE.md

**Settings** live in `factory/definition/` as YAML, each file validated against a Pydantic model in `domain/` at load time, each with `schema_version`. A run loads its settings once at the start and records them in its history.

| File | Holds |
| --- | --- |
| `factory.yaml` | `factory_version`; projects executing at once (default 2); tasks per project (default 1); pool size in vCPU (decision 54); ceiling multiple (5); Temporal stop threshold in dollars a month (decision 43); job soft-check multiple (2), applied to each unit of the job's per-unit budget on its own, with no conversion to one currency; missing or stale data counts as unavailable and the job falls back to time (decision 51); default job budget target (none; a job target overrides it) |
| `venues.yaml` | Per venue: what it may run, limits, concurrency settings |
| `agents.yaml` | Per agent CLI and billing channel (Copilot CLI, Claude Code, Cursor CLI): how it is called, models offered, capability flags, the units it reports per run |
| `workflows.yaml` | Per workflow: reviewers, rounds, loop caps, test review, models per role |
| `prices.yaml` | Per model and channel: dollars per input and output token, effective price per request or credit, remaining allowance; read at design time and for calibration, never by task or job guards (decision 52) |
| `policy.yaml` | Ordered rules that pick venue and channel |
| `projects/<project>.yaml` | Project folder, interactive venue, secrets source, budget share, design-phase budget (decision 42), `test_paths` and `test_command` (used by the test-first check) |

**Role profiles** live in `factory/roles/`, one Markdown file per role, with YAML front matter and a body:

```markdown
---
role: task-reviewer
version: 4
schema_version: 1
model: <default model>
channel: <default billing channel>
reads: [TaskPacket, StatusPacket]
writes: [ReviewVerdict]
based_on: vendor/superpowers-7.0.2/<file>   # when adapted from Superpowers
---
## Purpose
## Instructions
## Rubric        (reviewers and the adjudicator only)
```

Profiles change only through the Change workflow (by hand until step 11), one or two roles per iteration; every change bumps `version`.

**`LINEAGE.md`** sits in `runtime/workflows/` and has one table, updated by every change to the catalog:

| Element | Source | Version | Licence | What we changed |
| --- | --- | --- | --- | --- |
| e.g. Feature lifecycle shape | Spec Kit `speckit` workflow | pinned with the CLI | MIT | Rewritten as a Temporal Python workflow; `implement` replaced by Task children; gates become decision waits |

## Errors, tests and what arrives in step 6

**Error classes** (Architecture v1.0, workflow runtime rule 4), defined once in `domain/` and raised by steps; `runtime/activities.py` maps them to Temporal's retryable and non-retryable failures.

| Class | Retryable | Examples |
| --- | --- | --- |
| Infrastructure | Yes, by policy; "no worker" by the workflow | Provider unreachable, VM lost; "no worker" after a Schedule-To-Start timeout, which no retry policy retries, so the workflow reschedules or reports it (decision 33) |
| Validation | Once, with the exact errors; then no | Malformed packet; a second validation failure is final |
| Budget stop | No | 5× ceiling reached, comparing measured units with the task's unit budgets (decision 52); task deadline passed |
| Progress stop | No | Under 20% progress at the estimate |
| Guard stop | No | Lost contact, evidence missing after its retry, test-first violation |

Each class maps to an outcome the workflow branches on; agent steps retry only from the last checkpoint commit.

**Tests**

| Kind | Where | Runs |
| --- | --- | --- |
| Unit tests | `tests/` beside each folder's concerns | CI on every pull request |
| Contract tests | `tests/contract/`, one suite per port | CI, against every adapter of the port |
| Replay tests | `tests/replay/`, recorded histories | CI, against the current workflow code |
| Workflow tests | Temporal's test environment, with time skipping and activity mocking | CI |
| Project VM acceptance | `factory/vm/acceptance` | On a fresh provisioned and bootstrapped project VM at each gate; not in CI (decisions 45, 49) |
| Guard drills and failure tests | `drills/`, with stub agents | Before Gate B, and before every promotion |
| Import rules | import-linter contracts in `pyproject.toml` | CI |

Code tasks are test-first: the implementer's first commit holds only tests, and they fail when checked out alone (decision 37).

**Added in step 6:**

- A workflow module template: imports through the sandbox passthrough, settings loaded once, loop caps from settings, signals and child workflows in the shapes the first modules use.
- An activity wrapper template: heartbeats with phase and current call, from a concurrent task that keeps running while the agent is busy in a model call; that task reads the usage meter about every 30 seconds and puts the latest figure in the heartbeat details, and a reading older than two intervals counts as unavailable, so elapsed time becomes the clock; cancellation handling; error-class mapping; idempotency key use.
- A worker template: Worker Versioning on the control VM; one project queue per VM with its Schedule-To-Start timeout; adapter composition.
- The detailed workflow runtime protocol and replay-test pattern (decision 35).

If the engine is ever switched to DBOS, `runtime/` and these templates are rewritten; everything above `runtime/` stays.
