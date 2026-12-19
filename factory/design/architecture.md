# Software Factory: Architecture v1.0

Three layers, three venues, one hub, one engine: Spec Kit compiles designs; a mapper compiles each task into a reviewable run plan; one durable engine walks every delegated run at two levels; and work runs in Codespaces (interactive), on exe.dev (batch) or on GitHub Actions (events), with GitHub as the hub and the bus. Every bought part sits behind a named port, so it can be replaced without touching the rest, except the engine, whose replacement rewrites the workflow modules (decision 40). Anoop (the owner) is the only person who approves, merges and promotes.

## Bottom line

- **Layers kept (GP11).** Design compiler (Spec Kit), mapper, physical factory.
- **Venues (Anoop's choice).** Codespaces for interactive work, exe.dev for batch, GitHub Actions for event-triggered work; Cursor cloud VMs are not used.
- **One engine at two levels (decision 20).** A parent workflow per approved piece of work and a child workflow per task, with every step that does work run on that project's VM. One record of progress for both levels. Temporal Cloud is the engine, confirmed by its documentation (decision 55); DBOS is the contingency.
- **The workflows are ours (decision 22).** Five lifecycle workflows, one per-task execution protocol and a set of shared steps, written as Temporal Python workflows with YAML settings, versioned, drilled and traced to their sources (Spec Kit, Superpowers).
- **Ports keep the bought parts replaceable.** Agent CLI, compute, usage, decisions, git, forge, ledger and coordination each sit behind a thin port with contract tests; the policy is engine-neutral and the orchestration is Temporal's (decision 40).
- **Guards run on measured units (decision 52).** Each task's budget is set in the units its agent tool reports (Copilot AI units, Claude Code tokens by type), and the 5× ceiling and the 20% check compare measured usage with it (C3, C6). A tool without per-run usage is guarded by time only (Cursor today).

## At a glance

| Layer | What it does | Where it runs | Bought or ours |
| --- | --- | --- | --- |
| Design compiler | Specify, clarify, plan, tasks; the prompt library agents run | Anoop's interactive workspace | Spec Kit, used as shipped |
| Mapper | Run plan and estimate from `tasks.md` | A project VM, in a Feature run's design phase | Ours: data tables, thin code |
| Physical factory: engine | Walks every delegated run; keeps its record of progress | Temporal Cloud (state); workers on the control VM and project VMs | Temporal, behind the WorkflowEngine port |
| Physical factory: workflows | What a run does, step by step | Temporal Python workflow modules | Ours: the workflow catalog |
| Physical factory: venues | Where work executes | Codespaces, exe.dev, GitHub Actions | Bought |
| Hub and bus | Branches, pull requests, CI, decision and status issues | GitHub | Bought |

Anoop works interactively in Codespaces; anything delegated runs from a reviewed run plan, walked by the engine, with its steps executed on the project's exe.dev VM or by GitHub Actions; every venue exchanges work only through GitHub (GP15).

## Physical factory

Each venue has one job, chosen by how the work starts and how long it must last.

| Venue | Job | Lifetime | Rule |
| --- | --- | --- | --- |
| Codespaces | Interactive work: brainstorming, specify and clarify, estimate review, decisions, and estate operations (Build Plan decision 59) | While Anoop is present; stops when idle | Nothing delegated runs here; work in it must fit its limits |
| exe.dev | Batch work: the engine's workers, review loops, implementation and fix loops | Control VM lifetime follows Build Plan decision 60. Project VMs run while their project has batch work and are paused otherwise; exe.dev never pauses a VM on its own | Every delegated step executes here |
| GitHub Actions | CI on push and PR, independent PR review, and estate jobs (Build Plan decisions 59 and 61) | One job per event; up to 6 h per job, well above the 2-hour chunks; free on GitHub-hosted runners for the public lab repo | Jobs are short and stateless; results go back to GitHub |
| Cursor cloud VMs | Not used |  |  |

**Interactive venue: two options.** Batch and events are settled; interactive work could live in either place.

|  | A: Codespaces (current) | B: exe.dev over SSH, Codespaces as browser fallback |
| --- | --- | --- |
| Compute | Elastic per session: 2, 4, 8 or 16 cores, paid by the hour; a heavy day can run on 8 cores without changing any plan | Shares the fixed 2 vCPU pool with batch work; more power means a bigger pool for the month (4 vCPU about $35 by Anoop's figure) |
| Environment | Built from the repo's devcontainer; disposable, no drift | The project VM built by the repo's provisioning recipe |
| GitHub integration | Repo-scoped credentials, browser editor, Copilot built in | Credentials set up per VM; secrets come from Infisical, as in option A |
| Cost risk | Hourly; the $5-a-day leak if left running (C5 limits it) | Flat; no per-hour risk |
| Reliability | Idle stop; fine because nothing delegated runs here | Always on |

Configurable: the factory definition names the interactive venue per project, and Anoop can switch it at any time; both options use the same pinned Nix toolchain (P2) and exchange work only through GitHub (GP15). Default A; B for light sessions.

**Properties the factory also needs.** These are not venues; they are services the venues must offer.

| Property | Why | How, in this design |
| --- | --- | --- |
| Process supervision | A crashed or rebooted worker must come back on its own (R1, R5) | systemd services for the workers on the control VM and on each project VM |
| Durable progress | A crash or a hard kill must not lose or repeat finished steps (R4, R7) | The engine records every finished step; a restarted worker continues from there (decision 20) |
| Isolation per project | Agents run with auto-approved tools; projects must not touch each other's runs (S1, X1) | One exe.dev VM per active project; agents run there as `factory-agent` with permission prompts off, behind an outbound allow list, with only narrowly scoped, spending-capped credentials, short-lived where the provider allows (decision 9). The separate `factory-worker` user holds the VM's Infisical client secret and, when the step worker is installed, the Temporal worker key; neither is readable by `factory-agent`. Project VMs share one Temporal worker key, whose service account has account-level Read-Only and namespace Write, the narrowest permission that can run a worker; a stolen worker key could disrupt runs across the namespace (decisions 19, 30). They also share one Infisical identity with read access to all of `lab-dev` (see Secrets). Each run has its own `factory-agent@<run-id>.service` and fresh home; `agent-launch` allows one run at a time per VM. Polkit lets `factory-worker` start, stop and reset the failed state of only these units. Stopping a unit ends its whole cgroup (decisions 9, 29). The repo is one trust domain; the allow list reduces damage and is not a confidentiality boundary (decisions 19, 46) |
| Secret injection | Protect secrets under S2; estate state follows Build Plan decisions 59 and 61 | Infisical (free tier), under the rules in Secrets below (decision 44); each venue reads secrets by name at run time. The GitHub App's one-hour token reaches a project VM the same way: the control VM writes it to the project's folder in `lab-dev/dev` (for example `/smart-writer-v2/`) about every 45 minutes during an active run, and only the step worker reads it; the agent user holds no repository credential (decision 2), and its only GitHub credential is the Copilot-only token (decision 9). The folders organise secrets; they are not an access boundary. The engine holds no secret (decision 21) |
| Event bridge | Anoop's replies and GitHub results must reach a waiting workflow without opening ports | The DecisionChannel adapter on the control VM polls the private control repo for Anoop's commands (/go, /stop, /retry, /answer) and the lab repo for the factory:design label and design pull request merges (decision 42), outbound only, acts only on his account's comments, labels and merges, and passes each answer to the waiting workflow as a signal. No self-hosted runner: GitHub advises against them on public repos |
| Capacity statistics | The pool is shared across all VMs; overload stalls every project | Per-VM CPU, memory and pressure from systemd's accounting and `ssh exe.dev stat`, recorded in the ledger from step 8 (Build Plan part 39, decision 54) |
| Timers | Deadlines, reminders and retries need a clock that survives crashes; housekeeping needs a schedule | Run-level timers (deadlines, the 12-hour reminder, retries) are the engine's durable timers; housekeeping (status rendering, daily usage reconciliation) runs on systemd timers on the control VM; repo-level jobs run on Actions schedules. Base availability does not depend on the control VM (Build Plan decision 59) |

## exe.dev layout and capacity

One small control VM plus one VM per active project, all drawing on one pool, 2 vCPU to start. The pool size is a setting (decision 54).

**What exe.dev gives.** On the Personal plan one pool of 2 to 32 vCPU ($15 to $315 a month) is shared by all the account's VMs. VMs are real KVM machines with root, systemd and a persistent disk; exe.dev never pauses one on its own. Stopping a VM means pausing it (its memory is saved to disk and its CPU and memory are freed); resume restores it; a power-off from inside the VM does not stop it. A fresh VM runs its first-boot setup script under `exe-setup`. Every command after `ssh exe.dev` is also an API, with `--json` for scripts, and there is a Python SDK.

| VM | Holds | Runs |
| --- | --- | --- |
| Control VM | The workflow worker (both levels of workflow; deterministic code, no agents); a control-side step worker (GitHub App token minting, decision and status issues, ledger writes, VM start and stop); the status renderer and daily reconciliation on systemd timers; its own Infisical client secret, through which it reads the GitHub App's key from `factory-control` | While the factory is awake (Build Plan decisions 59 and 60) |
| One VM per active project | The pinned Nix toolchain, the read-only recipe checkout at `/opt/factory`, the project's separate worktrees, the agent CLIs, tests, the project's step worker and Copilot's per-run OpenTelemetry files | While the project has batch work; paused otherwise to free the pool |

**Rules for this layout.**

- **No agent ever runs on the control VM.** It can read the credentials that can spend money or reach every project, including the GitHub App's key. Agent steps are routed to the project VM's own task queue, and the control VM's step worker does not register them, so they cannot land on the control VM.
- **Project VMs keep no state that matters.** Their checkouts are recoverable from git and their step results live in the engine; a lost project VM is replaced by provisioning a new one.
- **Project VMs are provisioned by script (decision 45).** exe.dev's first-boot setup clones the repo and runs `factory/vm/provision`, which installs the OS layer and tools without secrets, then checks managed state with `self-check --provision-only`. `factory/vm/bootstrap` then installs the VM's own Infisical client secret and writes its project settings and task-queue name; it neither fetches the Temporal key nor starts a step worker. `factory/vm/acceptance` checks the resulting VM, including its first-boot provision, and is the project VM rebuild drill at each gate (decision 49).
- **Agent runs start clean (decisions 9, 29).** systemd gives each unit `HOME`, `XDG_CONFIG_HOME` and `XDG_CACHE_HOME` under `/run/factory-agent/<run-id>` and removes that home at stop. The host's `/home` is hidden, `/dev/shm` is private, and the systemd-resolved and system D-Bus sockets are inaccessible. The unit uses the prebuilt dev shell; `factory-agent` cannot use the Nix daemon to fetch on its behalf. The unit requires the nftables fence and is bound to `factory-dns`: it stops if DNS stops (decision 46).
- **Idle project VMs are stopped** to return CPU and memory to the pool.
- **Concurrency (decision 32).** 2 to 4 projects are in flight; how many execute batch work at the same moment is a setting, default 2, revisited from the capacity data (decisions 18, 54). A slot table in the coordination store enforces it. Slots count projects, not runs: before a run starts its project VM, a control-side step claims its project's slot in one transaction, or shares it if the project already holds one; with none free the claim answers "full", the run joins a waiting list in the coordination store and waits on a durable timer (a couple of minutes, backing off to about 15) before asking again, and it shows as queued on the status issue. A free slot goes to the longest-waiting run. Claim and release are keyed by the run ID, so repeating either changes nothing, and each project's slot counts its active runs. The slot is released when the project's last active run ends. A run that is killed never reaches its release step, so the control VM's systemd timer frees any slot whose holding runs the engine reports as closed. Tasks at once per project VM (decision 15, default 1) is the step worker's own concurrency limit.

**Capacity (decision 54).** Capacity is settings plus instrumentation. Agent CLIs mostly wait on model APIs and use little CPU; builds and test runs are what saturate a pool. The engine's state is hosted, so it adds two small worker processes on the control VM and one step worker per running project VM.

- **Settings:** concurrency defaults to 2 project VMs plus the control VM. The pool size (vCPU) is declared in the factory definition and verified by the inventory; resizing it is Anoop's control-plane decision, and factory credentials cannot resize it.
- **Statistics:** from step 8, per-VM CPU, memory and pressure are recorded in the ledger (Build Plan part 39); they inform the concurrency setting and the revisit trigger.
- **Revisit trigger:** if queued work regularly waits, or the statistics show the pool pinned during tests, move to a 4 vCPU pool.
- **Alternative layout:** one project VM holding every project as a separate worktree. Simpler, but weaker isolation between projects (S1); kept as a fallback.

## Secrets

**Infisical is where service secrets go (decision 44).** Build Plan decision 61 governs which secrets the estate creates and which a human enters. Copies elsewhere, such as Railway service variables, are written by the sync job, never by hand. The root of trust is in Anoop's 1Password, and each VM's own Infisical client secret is entered at bootstrap.

**Separate by blast radius.**

- Data-access credentials (database logins) are per app and per stage. research-auditor and smart-writer v1 share the Supabase secret key until they have per-stage logins (Build Plan backlog); research-auditor's staging stage is declared but not provisioned, and stays unprovisioned until then.
- Provider API keys may be shared between apps, under a budget cap (Build Plan part 5).
- Runtime identities can read only the platform tokens in the projects they can access. The Supabase management token used to bootstrap the factory login and other estate admin credentials are not available to runtime identities (Build Plan decisions 44, 59 and 61).
- The project VMs' Temporal worker key is a `lab-dev` secret, inside the project VMs' shared trust domain: within `lab-dev`, project VMs and GitHub Actions share access.
- Copilot CLI's token, `COPILOT_GITHUB_TOKEN` in `lab-dev/dev`, is a fine-grained token with only the Copilot Requests permission; `factory/vm/agent-launch` reads it as `factory-worker` at each run and hands it to the agent unit as a systemd credential (decision 9). Claude Code's subscription token and the Cursor CLI's key, also in `lab-dev/dev`, are handled the same way, never on the command line (decisions 9, 57).

**Four projects, one per set of readers.**

| Project | Environments | Readers | Holds |
| --- | --- | --- | --- |
| `factory-control` | prod | Anoop; control-vm (Viewer) | The GitHub App's ID, slug and private key; the factory database password; the control VM's Temporal keys |
| `lab-deploy` | prod | Anoop; GitHub Actions (Viewer) | Production app secrets; the platform tokens the workflows use |
| `lab-dev` | dev, staging | Anoop; GitHub Actions and project-vms (Viewer); control-vm (Member, with the write access in Build Plan decision 44) | dev: the project VMs' Temporal worker key, the agent tools' credentials (`COPILOT_GITHUB_TOKEN`, Claude Code's token, Cursor's key) and the GitHub App tokens, one folder per project; staging: staging database logins |
| `estate` | prod | Anoop is the only project member; `estate-operator` has access through its organisation admin role (Build Plan decision 59) | Operator credentials (Build Plan decisions 50 and 59) |

**Four machine identities.** Access tokens last one hour.

| Identity | Login | Notes |
| --- | --- | --- |
| GitHub Actions | OIDC | Subject limited to `main` and the `v*`, `ship/`, `sync/`, `bootstrap/` and `db/` tags; no organisation role |
| control-vm | Universal Auth | The control VM |
| project-vms | Universal Auth | One identity for all project VMs, with one client secret per VM, each revocable on its own; `factory/vm/bootstrap` installs the VM's own secret from a hidden prompt (or standard input for automation) |
| `estate-operator` | Universal Auth | Organisation admin; no standing secret: `./estate` creates a 1-hour client secret per run under Anoop's login and revokes it on exit (Build Plan decision 59) |

**Project VMs share access.** Project VMs are one trust domain (decision 19): the project-vms identity can read all of `lab-dev`, so folders are not an access boundary. GitHub installation tokens last an hour, so long-lived exposure in `lab-dev` is limited to the project VMs' Temporal worker key, the staging database password and the agent tools' credentials: the Copilot-only token (90 days), Claude Code's subscription token (one year) and Cursor's key (decisions 9, 57). Each VM's Infisical client secret can keep obtaining fresh one-hour access tokens until it is revoked. Revisit with real users, or with a project whose data must be kept separate.

**Names.** Projects are named by slug. Where the CLI needs IDs, `factory/db/bootstrap/logins/factory.env` holds the `factory-control` project ID, `logins/keepalive.env` the `lab-deploy` project ID, and `factory/vm/enrollment.env` holds the `lab-dev` project ID and the `project-vms` client ID. These are identifiers, not secrets.

**Workflows.** GitHub OIDC is the only Infisical login for workflows, and no GitHub Actions secrets exist. Workflows read `RAILWAY_TOKEN` (a Railway workspace token) from `lab-deploy/prod` after the OIDC login. Every third-party action in every workflow is pinned to a full commit SHA, enforced by a test. A sync writes Railway variables but does not restart services, so a redeploy is needed after a sync. Every app image is a public GHCR package at `ghcr.io/<owner>/<image_name>`, so Railway pulls it without a registry credential. GHCR package visibility is set separately from the repo's, so a new app's package is made public when it first ships. A private app's registry credential would come from Infisical through the deploy workflow.

## One engine at two levels

An engine walks a workflow at run time: it decides the next step, runs it, records that it finished, waits when it must, retries or times out, and after a crash knows where to pick up. The factory uses one engine for everything delegated, with one record of progress (decision 20).

**Two levels, one record.**

| Level | What it does | Runs on |
| --- | --- | --- |
| Parent: one lifecycle workflow per approved piece of work (Feature, Bugfix, Change or Spike) | Claims a slot, starts the project VM, walks the lifecycle's steps, starts a Task child per chunk of implementation, enforces the run's deadline and the job soft check (C7; per-task stops stay with the guards, part 30), waits for Anoop's decisions, opens the pull request, writes the ledger, stops the VM | Workflow worker on the control VM |
| Child: one Task workflow per task in the run plan | Walks the per-task execution protocol: brief, implementer, evidence, review, fix loop, checkpoint | Workflow worker on the control VM |
| Steps (the engine's "activities") | The work itself: agent CLI calls, tests, git, CI waits | The project VM's step worker, through that project's task queue; control-side steps (issues, ledger, VMs, tokens) on the control VM's step worker |

Spike runs its steps at the parent level and has no Task child, because it merges no code; its shape is confirmed when it is built (step 11).

**Why one engine.** Two records of progress for one run (for example Spec Kit's run state on a VM plus a control plane's own state) can disagree after a crash, and reconciling them needs leases, receipts and recovery jobs. One record removes that whole class of mechanism. The deciding facts against using Spec Kit's runner at run time: Spec Kit resumes only paused or failed runs, and what a hard kill leaves is undocumented; its `/speckit.implement` has the agent loop over every task, against GP7 (decision 25); and both durable candidates fit the budget (Temporal is hosted with no base fee; DBOS is a library).

**Baseline: Temporal Cloud. Contingency: DBOS.**

|  | Temporal Cloud (baseline) | DBOS (contingency) |
| --- | --- | --- |
| What it is | Hosted durable-execution service; our workers connect outbound | MIT-licensed Python library; state in Postgres (here the lab's Supabase) |
| Where state lives | Temporal's service, on neither VM | Supabase, the shared system database |
| Routing a step to one VM | Documented task-queue routing, one queue per project VM | Queues listened to per process (`listen_queues`); partitioned queues |
| Waiting for Anoop | Signals plus durable waits | `recv` and events |
| What a project VM can reach | It reports step outcomes and cannot rewrite a run's history. Task queues route work but do not restrict the shared worker key, which can act on any run in the namespace (decision 30) | The system database: any process that executes workflows connects to it, so project VMs would hold credentials to orchestration state, against decision 19 |
| Dashboard | Included | Conductor, paid ($99 a month and up) |
| Cost at our scale | Pay as you go, no base fee, $50 per million actions; $150 of credits for 90 days | $0 (in Supabase) |
| Release pace | Mature | 1.0 in May 2025, 2.0 Sep 2025, 3.0 Sep 2026; 3.7.0 on Nov 24, 2026 |
| Main risks | A hosted dependency (an outage pauses runs; they resume after); learning curve; workflow code must replay deterministically | Credentials on agent VMs; fast release pace; Supabase pooler limits (connect through the session pooler; DBOS's default pool of 20 is reduced) |

Temporal is the baseline because it is the most mature option, its task-queue routing matches one VM per project, it has a dashboard, it costs cents at our scale, and it keeps the record of progress away from the VMs where agents run. DBOS stays the contingency: switching keeps the step functions, packets, settings and acceptance scenarios, and rewrites the orchestration layer (decision 40). The baseline is confirmed by Temporal's documentation (decision 55); a must-have that Temporal lacks would reopen DBOS.

**The hosted boundary (decision 21).** Temporal holds orchestration metadata and references only: IDs, commit SHAs, paths, names, timings, statuses, budget figures, Anoop's decision answers and short error summaries. Content lives in git, secrets in Infisical, the ledger in Supabase. The one exception is deliberate: a run loads its run-plan entry and settings into its history at the start, so a replay reads exactly what the run started with; both are files from the public repo and hold no secrets. No secret ever appears in any payload, workflow ID, name or error text; error text is short and written by our code, never a raw exception or agent output. There is no payload encryption at the start; Temporal's payload codec is the upgrade path if content ever needs to pass through the engine, or if the repo becomes private.

**The minimal surface (decision 26).** Used on purpose: task-queue routing (one queue per project VM), step timeouts and heartbeats, child workflows, signals plus durable waits, the web dashboard with search attributes (project, task, role; the ledger records the same fields), and Worker Versioning for the control VM's workflow workers, which pins each run to the code it started with (decision 33; DBOS equivalent: application version). Not used: updates and queries, Temporal schedules and Nexus. Adding any of them needs a written reason and a note of the DBOS equivalent, so the contingency stays real.

**Limits we design within (Temporal documentation).** 2 MB per payload, 4 MB per transaction; a workflow's history is limited to 51,200 events or 50 MB, with a warning at 10 MB. Because payloads carry references only, a step's payload is small, and each task's steps live in its own child's history, so a Feature run stays far below the limits. The engine reports each run's history size, and continue-as-new is added only if measured histories approach the warning (decision 38).

**Releases (decisions 11 and 33).** The control VM and the project VMs' provisioning run a named factory tag; a project VM moves to a new tag by re-running provision at that tag and refreshing bootstrap settings if the queue version changes. A different Nix pin requires a rebuild (decision 45, Implementation Conventions, Infrastructure layers). On the control VM, Worker Versioning pins each run to the workflow code it started with: a new factory version is deployed as a new worker deployment version, new runs start on it, and the old version's workers keep running until Temporal reports that version drained; the systemd timer then stops them. No run changes version mid-flight. Each project VM runs one step worker, on a queue named by project and factory version (for example `step.smart-writer-v2.v1.3.0`), so a step can only reach a worker of its own version. That worker is upgraded only when the project has no open run on an older version; until then new runs for that project wait as queued, so old runs always meet old steps and no compatibility between versions is needed. Every project step has a Schedule-To-Start timeout: a step that no worker picks up in time fails as "no worker"; the workflow reschedules or reports it, and it shows on the status issue. A run waiting on Anoop can hold up its project's upgrade; he can cancel it and rerun it fresh instead. Worker Versioning does not pin steps sent to other task queues (Temporal calls them Independent Activities) and is not meant for worker-specific queues, which is why project VMs keep their own rule (decision 33). The factory pins Temporal's Python SDK 1.38.0 or later (needed for a Local Activity case); under Worker Versioning a new version is deployed side by side with the old one, not as a rolling upgrade, and Temporal's per-version task-queue limits are checked against the number of project queues. FT10 at step 8 tests both halves.

## Workflow catalog

**The workflows are the factory's own intellectual property (decision 22).** They encode how work is done: the order of steps, the review loops, the caps, the waits. They are written down formally, versioned, tested and traced to their sources, and they change only through the Change workflow.

**Three layers.**

| Layer | What it holds | Source |
| --- | --- | --- |
| L1: lifecycle | Feature, Task (the child), Bugfix, Change, Spike; the design review loop as a shared step | Shapes from Spec Kit's workflows (`speckit`, `bugfix`, `assess`), rewritten as ours |
| L2: per-task execution protocol | Brief, fresh implementer, status contract, report file, review package, one task reviewer with two verdicts, fix loop with caps, rulings | Superpowers' subagent-driven development, v7.0.2 |
| L3: shared steps | `agent_step`, `review_loop`, `fix_loop`, `evidence_check`, `checkpoint`, `wait_ci`, `decision`, `open_pr`, `ledger_write` | Ours |

**Format (decisions 22, 39).** Each workflow is an ordinary Temporal Python workflow, one module per workflow in `factory/src/factory/runtime/workflows/`, built from the shared step functions (L3). What Anoop tunes lives in YAML settings beside them: roles, models, reviewers, rounds and caps (decision 7a). A workflow never takes its control flow from data. There is no interpreter: Temporal's Python SDK runs the workflows directly, and its sandbox enforces determinism. Development starts from Temporal's official Python samples (child workflows, signals, worker-specific task queues, replay tests).

**Rules.**

- A run is pinned to the workflow code it started with by Worker Versioning (decision 33), and its settings are loaded once at the start and recorded in its history.
- Every loop has a cap, taken from the settings; a loop without one fails review and its drill.
- Control flow branches only on validated packet fields (B3).
- Each definition has drills with stub agents and one trial run before use.
- The mapper chooses one workflow and fills in its settings; it never generates control flow. Rigor (reviewers, rounds, test review, models) is a setting (decision 7a).

**Workflow runtime rules (decisions 35, 39).** Temporal replays a run's history through the workflow code after any restart, so every workflow module follows these rules. Step 6 writes the detailed protocol and replay tests with the first workflow modules.

1. **Determinism.** Workflow code reads time, random numbers and new IDs only from Temporal's workflow APIs; all I/O (files, git, network, the ledger, reading settings) happens inside steps; Temporal's Python sandbox enforces this.
2. **Stable step IDs.** A step's ID comes from its workflow, its step name and its loop iteration, so a replay produces the same IDs; idempotency keys are built on them.
3. **Policy per step type.** Timeouts, retries and cancellation are set per kind of step: agent steps retry a limited number of times from the last checkpoint; control steps retry with backoff; a cancelled agent step completes only once the agent is confirmed stopped.
4. **Error classes.** Retryable errors are infrastructure failures; "no worker" (a Schedule-To-Start timeout) is not retried by a retry policy, so the workflow reschedules or reports it (decision 33); non-retryable ones include a second validation failure, a budget stop, a progress stop and a guard stop. Each maps to an outcome the workflow branches on.
5. **Signals.** Processed in arrival order and recorded; duplicates are ignored by request ID; a decision signal only wakes the run (decision 30).
6. **Children.** When a parent closes, its Task children are cancelled; child IDs are composite; a child's failure is classified like a step's.
7. **Replay tests.** Every workflow has recorded histories replayed against the current code in CI, using Temporal's test environment, time skipping and activity mocking (decision 40). A DBOS rewrite would keep the step functions and the failure-test scenarios; the replay tests are Temporal's and would be rewritten.

**The catalog.**

| Workflow | Level | Shape | Lineage |
| --- | --- | --- | --- |
| Feature | Parent | Started by the factory:design label on a design pull request (decision 42). Design phase: design review loop on spec and plan, mapper and estimator, results pushed to the design pull request, then a durable wait for Anoop's merge as approval. Execution phase: a Task child per task in the run plan, CI wait, pull request, independent review, one fix wave | Spec Kit `speckit` (specify, gate, plan, gate, tasks, implement); `implement` replaced by Task children (decision 25) |
| Task | Child | The L2 protocol for one task, in chunks of up to two hours | Superpowers subagent-driven development |
| Bugfix | Parent | Assess, Anoop's approval of the estimate, a Task child for the fix with a failing test first, pull request | Spec Kit `bugfix` (assess, gate, fix, test) |
| Change | Parent | Small change: brief, Anoop's approval of the estimate, a Task child, pull request | Ours |
| Spike | Parent | Intake, research, define, shape, decide, Anoop's gate; no code merged | Spec Kit `assess` |

**When each is built (decision 41).** Feature and Task are built for Gate B and the first project. Bugfix, Change and Spike are built right after the first project's retrospective (Build Plan step 11). Until then that kind of work is done by hand with the same design steps, and changes to the catalog itself are made by hand.

**The fix loop and the adjudicator (decision 23).** At most five rounds. Rounds 1 to 3 resume the implementer where its AgentRunner adapter is resumable and policy allows it, and otherwise start a fresh one with the report file (Claude Code always starts fresh, since factory runs never resume a session); rounds 4 and 5 start a fresh implementer one model tier stronger. Every round gets a scoped re-review of what changed. Minor findings are recorded in the ledger and never enter the loop. At the cap, an **adjudicator** role (the strongest model, from a different family than the implementer) rules on what remains: park the task with a ruling, or rule on the smallest change that unblocks it. Every ruling is a typed Ruling packet, recorded in the ledger and listed in the pull request; in the design review loop, rulings are shown to Anoop with the spec and plan he approves. Anoop is interrupted during a run only for four stop reasons: an irreversible or destructive operation, a security-sensitive action, an outside side effect the norms say to ask about (such as merging or publishing), or a plan so broken that every path is a guess. Guard and progress stops (C3, C6, C7) also open a decision issue.

**Final review (decision 24).** The independent gh-aw review on the pull request is the final whole-branch review. One fix wave follows (one fixer with the full list of findings), then one scoped re-review. There is no separate internal whole-branch review. The review is started by a label or a recorded head commit, not on every push, so the fixer's push does not trigger another review; the reviewer's model family is pinned in the workflow, different from the author's.

**Lineage table.** Kept in `factory/src/factory/runtime/workflows/LINEAGE.md` and updated by every Change to the catalog.

| Element | Source | Version | Licence | What we changed |
| --- | --- | --- | --- | --- |
| Lifecycle shapes (Feature, Bugfix, Spike) | Spec Kit workflows | Pinned with the CLI (Build Plan part 9) | MIT | Rewritten as Temporal Python workflows; `implement` replaced by Task children; gates become decision waits |
| Step vocabulary | Spec Kit workflow format | As above | MIT | Used only as the vocabulary of our settings; control flow is Python (decision 39) |
| Execution protocol, status contract, packet shapes, role prompts | Superpowers | v7.0.2 | MIT | Packets typed in Pydantic; caps and adjudicator as settings; no subagents spawned from workers |
| Planner, generator and evaluator separation; a contract before code; a skeptical separate evaluator | Anthropic, harness design (Mar 2026) | — | Article | Reflected in the brief, the task reviewer and the adjudicator; components to be removed as models improve |
| Shared steps, workflow modules | Ours | Factory tag | Lab repo | — |

Vendored copies keep their licence and attribution.

## Ports and adapters

**The policy is ours and engine-neutral; the orchestration is Temporal's (decision 40).** Engine-neutral, in plain Python with no Temporal imports: RunPlan, packets, workflow settings, role profiles, evidence rules, budget maths, the step functions and the failure-test scenarios. Temporal-specific: the workflow modules, timers, signal handlers, child and step invocation, cancellation and versioning. Vendor names appear only inside adapters, the Temporal workflow modules and configuration, and core models (RunPlan, packets, ledger rows) hold no engine run IDs, VM names or Spec Kit paths. Every durable contract (packets, run plans, role profiles, step inputs and results, ledger rows, settings) carries a schema version, and a run keeps the versions it started with. Ports are thin Python protocols; an operation is added when the first implementation needs it. In the package, the engine-neutral folders (`domain/`, `mapper/`, `steps/`, `guards/`, `ports/`) never import `temporalio`; an import linter in CI enforces this, and `runtime/` wraps the step functions as Temporal activities. Workflow modules import the domain and activity modules through Temporal's sandbox passthrough, as Temporal advises for models and activities in separate files.

| Port | Operations (initial) | First adapter | Notes |
| --- | --- | --- | --- |
| WorkflowEngine (thin) | start, signal, cancel, list runs and status by search attribute, details link | Temporal | Used by the decision channel, the status renderer and tooling; the workflows call Temporal directly |
| AgentRunner | lifecycle states, start, progress events, usage snapshots, cancel with acknowledgement, typed result, cleanup guarantee; capability flags: resumable, live usage, headless | Copilot CLI, Claude Code, Cursor CLI (Grok Build's `grok` binary, decision 9) and a stub agent (decision 56) | Policy code reads the capability flags, never the vendor |
| ComputeProvider | create and provision, start, stop, status | exe.dev Python SDK (start and stop are exe.dev's resume and pause) |  |
| UsageMeter | usage snapshot for a running step, total for a run, daily totals | Copilot, from its OpenTelemetry file at `/var/lib/factory-telemetry/<run-id>.jsonl`, readable by `factory-worker` (decision 28); Claude Code, from its JSON result and stream-json output (decision 53) | Cursor reports no per-run usage and runs time-guarded (decision 56) |
| DecisionChannel | open, remind, read answer, close | GitHub issues in the private control repo |  |
| WorkspaceGit | checkout, diff, commit, checkpoint, changed paths | git on the project VM | Testable without GitHub |
| Forge | push, pull request, comments, CI status | GitHub |  |
| LearningLedger | append outcomes, costs, estimates, review metrics, rulings | Supabase | Exported to CSV with each retrospective |
| CoordinationStore | slots and the waiting list, DecisionLocks, idempotency keys, unique work items | Supabase | Atomic transactions |

**Contract tests.** Each adapter passes the cases that apply to its port: a step dies mid-way, a duplicate start, cancellation, a timeout, usage unavailable, provider unreachable. Workflows are tested with Temporal's own test environment (time skipping, replay tests, activity mocking), not a simulator of our own. Only adapters in use are built (decision 38).

**What this modularity promises (decision 40).** Replacing an adapter is bounded to that adapter. Replacing the engine keeps the domain models, step functions, packets, settings and acceptance scenarios, and rewrites the orchestration: the workflow modules and their tests. Replacing GitHub touches the Forge and DecisionChannel adapters. The ports bound each change; they do not make it free.

## Mapper and estimator

At design time the mapper compiles Spec Kit's `tasks.md` into a run plan: each task's workflow and settings, role, agent and model, budget, likely duration and deadline, and dependencies. Anoop reviews the run plan together with the estimate (E2), because the estimate depends on those choices. The mapper and the estimator run on the project VM as steps of the Feature run's design phase (decision 42), never on the control VM (the estimator uses an agent). Their output is pushed to the design pull request for his review.

**Mapper v1: data tables with a thin code wrapper.** The precise decisions live in data tables; code only loads, validates and applies them.

| Table | Holds |
| --- | --- |
| Venues | exe.dev, GitHub Actions, Codespaces: what each may run, limits, concurrency settings |
| Agents and billing channels | Copilot CLI, Claude Code, Cursor CLI, API: how each is called, which models it offers, the units it reports per run (decision 56) |
| Role defaults | Agent role profiles (decision 14) supply each role's default model and channel; per-task overrides only when needed. Workflow settings (reviewers, rounds, test review) per workflow (decision 7a) |
| Prices | Per model and channel: token prices, effective price per request or credit, remaining allowance; used at design time and offline for calibration only (cost model) |
| Policy rules | Ordered rules that pick venue and channel; ceiling = likely estimate × 5 (C3) |
| Project settings | Project folder, interactive venue, secrets source (Infisical), budget share |

The wrapper validates every table against a schema, reads Spec Kit's task dependencies, parallel marks and file paths, and writes the run plan the workflows read; the check that tasks run at once touch separate files waits for parallel tasks (decision 41). Planned paths are only a prediction, so the `checkpoint` step rechecks the paths a task actually changed: outside its planned paths or its project folder, or overlapping another running task's branch, the task is stopped and serialised or rejected. LiteLLM's published model price table may seed the prices (not yet checked).

**Cost model (decision 52).** Work is priced in dollars at design time and guarded in measured units at run time, so the mapper can estimate in one currency and the guards compare like with like on whichever agent tool a task uses.

- **Design time, in dollars:** the mapper and the estimator price each task from the price parameters (E1), Anoop accepts the estimate in dollars (E2), and the accepted budget is converted into per-unit budgets for the task's tool: for example Copilot AI units, Claude Code tokens by type. The mapper picks a channel with plan allowance first while it lasts (X3), API after.
- **Price parameters in the factory definition:** per model and channel, dollars per input and output token for API use; an effective dollar price per request or credit for plan channels (Copilot Pro includes 1,500 AI credits a month at $0.01 each); and each plan's remaining allowance. Prices are used at design time and offline for calibration only.
- **Run time, in measured units:** the guards compare measured units with the task's unit budgets for the 5× ceiling and the 20% check (C3, C6); any unit crossing its line fires. No price lookup happens at run time. A tool that reports no per-run usage is guarded by time only (decision 31's fallback). Usage and elapsed time accumulate across all attempts of a task, not per step; a model switch the estimate permits has its own budget in that model's units, set at estimate time. Unit guards are sampled readings (a call already in flight can finish) and advisory against tampering. The hard limits are the time stop, at the earlier of 5× the estimated time and the task deadline, and each tool's own dollar cap; neither depends on the agent's figures.
- **Monthly limits stay in dollars:** C1 and C2 are read from bills and the price table, and hard dollar limits are set on each tool's own billing page.
- **Usage is stored raw (decision 53),** in the units each tool reports, per task, run, project and month (C4); missing usage is recorded as unavailable, never as zero:
  - **Copilot CLI (decision 28):** its native exporter writes OpenTelemetry output as a JSON-lines file on its project VM, which the UsageMeter reads: AI units (`github.copilot.nano_aiu`), tokens by type, model and requests. Each run's root `invoke_agent` span is the recorded figure, read from the root only, as GitHub advises, and matched to the run ID through a resource attribute. The root arrives when the run ends, so during a step the 5× guard keeps a running sum of the AI units on the per-request `chat` spans as they arrive, replaced by the root's figure at the end, with the elapsed-time ceiling as backup (decision 31). Prompt and response content capture stays off.
  - **Claude Code:** tokens by type and model. The final per-model figures in its JSON result are the recorded figure; the running per-turn total in its stream-json output is the guard's sampled reading during a step. Factory runs never resume a session (a fresh session per run), so no resume baseline is needed. Its dollar figure is a client-side estimate: stored, not used by guards.
  - **Cursor CLI:** reports no per-run usage; it runs time-guarded and is not used for work whose purpose is gathering usage statistics (decision 56).
- **When a Collector is added (decision 28):** Copilot CLI exports to one destination (a file or OTLP/HTTP, not both). An OpenTelemetry Collector is added only when a second destination exists, such as Langfuse, or if step 8's acceptance shows the native file fills only at the end of a run; the UsageMeter reads the same JSON either way. Langfuse is deferred.
- **Calibration:** offline, each retrospective prices the stored units with the price table, compares them with the estimates and with vendor billing, and adjusts the parameters (E3, L3).

**Estimator.** A parametric model whose parameters come from an agent, priced and corrected by code, and calibrated by actuals. It runs at design time, right after the mapper, because cost depends on the model and channel the run plan chose.

1. **Agent estimates parameters, not dollars.** For each task in `tasks.md`, a cheap-model agent gives its type (code, test, docs or review), expected turns, context per turn and review rounds, each with a one-line reason.
2. **Code prices them** with the price parameters for the task's model and channel, then applies the per-type correction, updated from the ledger after each completed task, from the first project on; until a type has a completed task, it uses the seed (decision 41).
3. **Rework reserve:** 30% on top of each task's likely figure, adjusted by retrospectives.
4. **Two figures per task and project:** likely and pessimistic. While history is thin, pessimistic is about 3× likely, narrowing as the ledger fills.
5. **Guards use the likely figure:** the 5× ceiling (C3) and the 20% check (C6). The pessimistic figure is for judging the project estimate (E2).
6. **Anoop reviews** the project roll-up, broken down by cost driver (design reviews, implementation, test and fix, code review, rework), plus the five most expensive tasks; out of line means rework the design and re-estimate.
7. **Seed and calibration:** start from the agent's parameters, anchored where possible by real spend in Anoop's Cursor and Copilot usage history. Per-type corrections are updated from the ledger after each completed task, from the first project on; until a type has a completed task, it uses the seed (E3). Per-parameter corrections start at the first retrospective (Build Plan step 10). Retrospectives report estimate accuracy (L3).
8. **Each task also gets milestones** that code can check on the project VM, proposed by the agent and reviewed by Anoop in the design pull request, for C6 and E5, a likely duration and a deadline; work estimated above two hours is split or rejected (R6).

**Venue policy.**

| Work | Venue | Agent | Started by |
| --- | --- | --- | --- |
| Brainstorm, specify, clarify, review the estimate, decide | Codespaces by default (configurable per project) | Cursor or Copilot, interactive | Anoop |
| Spec and plan review loops | exe.dev project VM | Copilot CLI, Claude Code or Cursor CLI, unattended (decision 56) | The engine, in a Feature run |
| Implementation and fix loops, in chunks of up to 2 hours | exe.dev project VM | Copilot CLI, Claude Code or Cursor CLI (decision 56) | The engine, after Anoop accepts the estimate and run plan (E2, D5) |
| CI on push and PR | GitHub Actions, hosted | None | GitHub event |
| Independent PR review (D6) | GitHub Actions, hosted (gh-aw) | A different model family from the author | PR opened |
| Anoop's command on a decision issue | Control VM, DecisionChannel adapter | None | /go, /stop, /retry or /answer from his account |

## Handoff bus, guards and reliability

Work moves only as git branches plus typed result files, every guard is code, and each one is tested with a misbehaving stub agent before the first delegated run (N4).

**Handoff bus (B1 to B5).**

- **Out:** a `TaskPacket` (task ID, base commit, branch, brief, role, agent, model, timeout, budget), committed with the brief.
- **Back:** the pushed branch plus a validated result: `StatusPacket` with Superpowers' status contract (`DONE`, `DONE_WITH_CONCERNS`, `NEEDS_CONTEXT`, `BLOCKED`) for implementation steps; `ReviewVerdict` (spec verdict, quality verdict, items it could not verify) and `RevisionReport` in review loops; `Ruling` from the adjudicator; `RunResult` for each run; `DecisionRequest` and `DecisionLock` for decisions; `AmendmentRequest` for changes to an approved spec or plan (decision 7b).
- **Engine payloads are not packets.** Packets are files committed to git. What passes through the engine is a separate, smaller set of wire schemas: paths, commit SHAs, IDs, digests, budget figures and short statuses, never a brief, a report or agent output (decision 21).
- **Branching:** the workflows branch only on validated fields, never on free text (B3).
- **Record:** the learning ledger, append-only tables in the lab's Supabase project (factory schema), holds every run's role and profile version, estimate, actual, rounds, rulings, decisions and outcome (L1). The coordination store (slots and the waiting list, DecisionLocks, idempotency keys) is kept in separate tables (decision 40); live run state stays in the engine and is not copied (decision 27). Each retrospective exports the ledger to CSV and commits it with the retro (decision 4).

**Guards.**

| Guard | Requirement | Where it runs | Stub-agent drill |
| --- | --- | --- | --- |
| Provider spending limits | C2 | Each agent tool's own billing page (Copilot, Claude, Cursor), exe.dev and any API account settings; Temporal, which offers no cap, through the factory's own stop in the control VM's daily reconciliation (decision 43) | Provider limits: audited under Build Plan decisions 50 and 59. Temporal stop: drilled by lowering its threshold |
| 5× ceiling per task | C3 | The agent step's wrapper on the project VM, reading the meter during the step (decision 31), stops the agent; the parent workflow re-checks usage before every step. Usage accumulates across all attempts of the task. The unit stop is a sampled reading (a call already in flight can finish); the time stop, at the earlier of 5× the estimated time and the task deadline, is hard | Agent that never finishes |
| 20% progress check at the estimate | C6, E5 | Decision 36. The agent step's wrapper on the project VM: when the task's usage or time reaches its estimate, it measures progress against the task's milestones and, below 20%, stops the agent and returns a progress stop. The Task child keeps a durable timer for the time estimate as a backstop and re-verifies milestone evidence on the control side before closing the task | Agent that works but makes no progress |
| Step timeout | R2, R5 | The engine: every step has a timeout, enforced by the service even when the control VM is down | Agent that hangs |
| Task deadline | C3, R6 | The engine: the Task child's timeout, from the run plan's deadline; each step's timeout is capped at the task's remaining time | Agent that keeps working past its deadline |
| Liveness and progress | R5 | Liveness: the step's heartbeat timeout in the engine. Progress: a policy on the heartbeat details (phase, current call, pushes, log growth), with its own timeout, so a long model call is not mistaken for a hang | Agent alive but making no progress; a long model call |
| Lost contact | C3, R5 | Decision 29. Temporal's Python SDK cancels a timed-out step locally, and the parent can cancel it, but the service can schedule a retry while the old attempt is still running. A retry must wait for the previous unit to be confirmed stopped. The step worker serialises attempts, and `agent-launch` separately refuses a second launch while the first holds the VM lock. On cancellation the launcher stops the unit and checks that its cgroup is empty before reporting. As an extra layer for network cuts, the wrapper calls the engine about every minute and stops the agent after about four minutes without an answer, shorter than the heartbeat timeout (about five minutes), so the old agent is gone before a retry; a retried agent step starts from the last checkpoint commit. Heartbeats are throttled by the SDK, so the guard is timed against the service's heartbeat deadline, not the worker's send interval. FT5 at step 8 checks local stop latency and the no-overlap invariant separately and records whether the SDK's own local timeout fired; the extra layer and the fence stay whatever it shows | Network cut mid-step |
| Round cap and adjudication | D3 | Mandatory loop caps from the settings; the adjudicator at the cap | Reviewer that never approves |
| Output validation | B1, B3 | The shared validation inside every agent step: one repair attempt, then the step fails | Agent that writes malformed output |
| Completion evidence | R8 | `evidence_check`: the commit exists, tests pass | Agent that claims done without doing it |
| Test-first evidence | Requirement X4 | `evidence_check`, code tasks only, from git history (decision 37): the implementer's first commit (the red commit) touches only the project's test paths and its new tests fail on their assertions (not on import or collection errors) when checked out alone; the final commit passes them; later changes to those tests are flagged to the task reviewer | Implementer whose red commit contains production code, or whose red tests already pass |

**Reliability chain.** Each link covers a different failure.

1. **systemd** restarts the workers on the control VM and the project VMs after a crash or reboot (R1, R5).
2. **The engine keeps progress.** Every finished step is recorded; a restarted worker continues from the next step, so no finished step is redone (R4, R7).
3. **Timeouts and heartbeats.** Every step has a timeout and a heartbeat timeout, enforced by the service; a step on a dead or unreachable VM times out and is retried by policy or reported (R5).
4. **Fail closed on the project VM.** An agent step stops its agent when it loses contact with the engine (Lost contact guard, decision 29), so a cut-off VM does not keep spending, and a retry starts from the last checkpoint commit. Stopping an agent stops its whole systemd unit, and the wrapper confirms no agent process is left.
5. **Checkpoint pushes** after each step mean a crash loses at most the step in flight (R3).
6. **Workflow IDs are composite** (project/work item for a parent; project/work item/task for a Task child) and every start sets an explicit conflict and reuse policy that refuses a second run while one is open and refuses reusing a closed ID. Each accepted work item is also recorded once in the coordination store under a unique key. Resubmitting is therefore safe (R4).
7. **Outside effects are idempotent.** Temporal runs a step at least once, so a step can be retried after its effect has already landed. Every step with an effect outside the engine (a pull request, an issue, a push, a ledger row) carries an idempotency key built from the run ID and the step's ID, and the destination or the coordination store enforces it: a unique key in the coordination store, a marker in the pull request or issue that is looked up before creating, a push only from the expected commit on the run's own branch.
8. **Releases drain.** Worker Versioning keeps each run on the workflow code it started with, and each project VM's step worker serves one factory version (see "Releases" under One engine at two levels).

## Factory decision and status issues

**Factory decision and status issues are in `factory-control` (decision 27).** Estate alerts follow Build Plan decision 61. Habits and notifications are tied to GitHub, not to the engine.

- **Decision issues.** One issue per DecisionRequest, assigned to Anoop, so GitHub notifies him. He answers with /go, /stop, /retry or /answer from his account only; the first valid answer wins; the issue is labelled, a DecisionLock is recorded, and the issue is closed. One reminder after 12 hours, from the waiting workflow's durable timer; silence keeps the run waiting with no agent or model spend. A signal only wakes the waiting run: it continues only when the coordination store holds a matching DecisionLock that the control VM wrote from his comment, so a forged signal is ignored (decision 30). Each DecisionLock records an unpredictable request ID, the run ID and the state the run expects, and can be used once. A run trusts only records the control VM wrote, never a message that merely arrived.
- **Pinned status issue.** Rendered by a systemd timer on the control VM straight from the sources, without copying state: running, waiting and queued runs from the engine through the WorkflowEngine port (by search attribute), current usage from the running step's heartbeat details, finished outcomes and costs from the learning ledger (decision 27). Sections: **waiting on Anoop**; **running now** (task, current step, elapsed against deadline, usage against budget); **queued and recent**. Each running item has a "details" link supplied by the WorkflowEngine adapter (Temporal's dashboard today). The body never @mentions anyone, so a rewrite does not notify. The issue shows credential expiries from the inventory (Build Plan part 38 and decision 61).
- **The engine's dashboard is for debugging only.** Nothing Anoop must act on appears only there.
- **Service health.** Anoop subscribes to Temporal's status page; keep Temporal's admin emails on (they warn about API key expiry).
- **Not used:** GitHub Projects. Possible later: a daily digest comment on the status issue.

## Cost

The design adds no new fixed costs beyond the agreed budget; growth comes only from a larger exe.dev pool, more tokens or engine use, each decided from measured runs.

| Item | Monthly | Source and notes |
| --- | --- | --- |
| exe.dev, 2 vCPU pool | $15 | exe.dev billing docs (Nov 28): Personal plan $15 to $315 for 2 to 32 vCPU. The 4 vCPU price was not shown; Anoop's figure is about $35 |
| Railway, Hobby | $5 | Railway docs (Nov 28): $5 a month, includes $5 of usage |
| GitHub Actions | $0 | Free on GitHub-hosted runners for the public lab repo |
| GitHub Codespaces | $0–20 | Pay per core-hour beyond the free quota (180 core-hours with GitHub Pro) |
| GitHub Pro | $4 | Anoop's plan; raises the Codespaces quota from 120 to 180 core-hours |
| Supabase, Free plan | $0 | One shared lab project; moves to Pro on the trigger in Build Plan part 31 |
| Cursor | $20 | Anoop's current Cursor plan, with its spend limit set on Cursor's side |
| Claude Pro | $20 | Claude's pricing page: $20 billed monthly. Used by Claude Code (decision 57); the plan's limit is its cap, with paid usage credits off |
| Copilot Pro | $10 | Includes 1,500 AI credits a month at $0.01 each; Pro+ is $39 |
| Temporal Cloud | Under $10, by arithmetic from Temporal's price page; no provider cap, so the factory stops starting runs past its own threshold (decision 43) | Temporal pricing (Dec 2): pay as you go, no base fee, $50 per million actions, plus 10% for Developer support and storage charged separately; $150 of credits for the first 90 days |
| Langfuse | $0 | Deferred (decision 28); Hobby tier is free if added |
| AI tokens | About $100 | Anoop's figure; governed by accepted estimates (E2) |
| **Total** | **About $170–200; ceiling $300 (C1)** | Fixed baseline $74, plus $0–20 of metered Codespaces and Temporal's usage, which must stay under $10 |

## Open questions

Under the working rule in Build Plan v1.0, questions are answered from documentation and confirmed by acceptance tests. Cost metering (decisions 52, 53), the engine baseline (decision 55) and pool capacity (decision 54) are closed.

- [ ] **Agent tools unattended.** Copilot CLI runs headless: EXP2's smoke run at install, then the AgentRunner contract tests in steps 6 and 8 (decision 47). Claude Code and Cursor CLI adapters pass the same contract tests at step 8 (decision 56); acceptance test EXP3 covers the Cursor adapter.

**Known gaps.**

- Cursor reports no per-run usage, so it runs time-guarded (decision 56).
- Whether Copilot's per-request `chat` spans arrive during a run is checked by step 8's acceptance (decision 31).

## Experiments

**Step 5 answers its questions from documentation and holds no experiments.** EXP1, EXP6 and EXP7 are retired: their questions are answered from vendor documentation and confirmed by step 8's acceptance and failure tests (decisions 53 to 55), decided by design review, not by results; their numbers are not reused. EXP2, EXP3, EXP5, EXP9 and EXP11 are acceptance tests run at install and during the build (Build Plan v1.0). Experiment IDs EXP1, EXP4, EXP6, EXP7, EXP8 and EXP10 are retired, and X1 to X4 without the EXP prefix always mean requirements.

## Ruled out, and why

These mechanisms were considered and rejected; do not reintroduce them without a decision.

| Ruled out | Why | What covers the need |
| --- | --- | --- |
| Spec Kit's workflow runner at run time | It resumes only paused or failed runs, a hard kill's outcome is undocumented, and `/speckit.implement` has the agent loop over every task (against GP7) | The engine and our workflow modules (decisions 20, 25, 39) |
| A second record of progress: run leases, StepReceipts, stuck-run recovery, a hang watchdog, a SIGINT pause | Two records can disagree after a crash | The engine's record of finished steps, its timeouts and heartbeats, the Lost contact guard (decisions 20, 29) |
| A scheduler loop or Supabase Queues (pgmq) | The engine already starts and routes runs | The engine plus the slot table and the step worker's concurrency limit (decision 32) |
| An engine-neutral YAML workflow format with our own interpreter | A large body of our own code, with its own replay bugs, for an engine switch that is unlikely | Temporal Python workflows with YAML settings (decision 39) |
| A run-events table or a copied status view | Duplicates live state the engine already holds | The status renderer reads the engine and the learning ledger (decision 27) |
| An OpenTelemetry Collector before it is needed | Copilot CLI already writes its own file | Added only when a second telemetry destination exists, or step 8 shows the file fills only at a run's end (decision 28) |
| Langfuse and OpenMeter now | More than the factory needs at this scale | The UsageMeter on Copilot's file; Langfuse may be added later (decision 28) |
| Bought factories (Warp Factories, Cursor cloud agents) and Cursor cloud VMs | Control flow and cost would sit outside the factory's guards | The factory's own workflows on exe.dev |
| A self-hosted GitHub runner | GitHub advises against them on public repos | The DecisionChannel polling outbound from the control VM |
| Adopting a self-hosted Temporal software factory whole | A different stack and scope, young, adoption unproven | Our own workflows on Temporal (decisions 22, 55) |
| A throwaway behaviour spike before building | Duplicates step 8's failure tests; the features needed are documented | The documentation check plus FT4 to FT10 (decision 55) |
| Converting usage to dollars at run time | Guards are ratios; complexity for no gain | Budgets in measured units (decision 52) |

## Sources

- This design applies Software Factory: Guiding Principles v1.0 and Software Factory: Requirements v1.0, and records the decisions of Software Factory: Build Plan v1.0; requirement and principle IDs refer to them.
- exe.dev: [documentation](https://exe.dev/docs/all), [billing overview](https://exe.dev/docs/billing/overview), [Flavio Copes' deep dive](https://flaviocopes.com/exe-dev/) (pool sizes and prices).
- Temporal: [pricing](https://temporal.io/pricing); [task routing](https://docs.temporal.io/task-routing); [Cloud limits](https://docs.temporal.io/cloud/limits); [continue-as-new](https://docs.temporal.io/workflow-execution/continue-as-new); [message passing in Python](https://docs.temporal.io/develop/python/message-passing) (signals and waits); [long-running activities](https://docs.temporal.io/design-patterns/long-running-activity) (heartbeats); [data encryption](https://docs.temporal.io/production-deployment/data-encryption) (payload codec); [Cloud security](https://docs.temporal.io/cloud/security.md); [notifications](https://docs.temporal.io/cloud/notifications); [export](https://docs.temporal.io/cloud/export); the [Python samples](https://github.com/temporalio/samples-python) (child workflows, signals, worker-specific task queues, replay tests); [Worker Versioning](https://docs.temporal.io/worker-versioning.md). Read Dec 1 to 2, 2026.
- DBOS: [architecture](https://docs.dbos.dev/architecture), [queues](https://docs.dbos.dev/python/tutorials/queue-tutorial), [upgrading workflows](https://docs.dbos.dev/python/tutorials/upgrading-workflows), [pricing](https://www.dbos.dev/pricing), [releases](https://github.com/dbos-inc/dbos-transact-py/releases) (3.7.0, Nov 24, 2026); [Supabase's DBOS integration](https://supabase.com/partners/integrations/dbos). Read Nov 29 to Dec 2, 2026.
- Spec Kit: [repository](https://github.com/github/spec-kit) at commit 451edb8 (1.4.8.dev0) and its [workflow reference](https://github.github.io/spec-kit/reference/workflows.html); shipped workflows `speckit`, `bugfix` and `assess`, and `/speckit.implement`. Read Dec 1, 2026.
- Superpowers: [repository](https://github.com/obra/superpowers) and [releases](https://github.com/obra/superpowers/releases), v7.0.2; the subagent-driven development skill. Read Dec 1, 2026.
- Anthropic engineering: [harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps) (Mar 2026).
- Copilot CLI OpenTelemetry: [GitHub's OpenTelemetry reference](https://docs.github.com/en/copilot/reference/enterprise-administrators/opentelemetry-reference) (exporters, `chat` and `invoke_agent` spans, `github.copilot.nano_aiu`; read Dec 3, 2026). Langfuse: [Langfuse's GitHub Copilot integration](https://langfuse.com/integrations/developer-tools/github-copilot.md), [Langfuse pricing](https://langfuse.com/pricing). Read Dec 2, 2026.
- GitHub Actions limits: [GitHub Docs](https://docs.github.com/en/actions/reference/actions-limits).
