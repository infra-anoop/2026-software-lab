# Step 5 experiments: plan and estimate (EXP1, EXP6, EXP7)

This is the plan and estimate that Architecture v1.0's Meta-plan step 1 asks for. Nothing in it has run. Nothing runs until Anoop accepts this estimate, after a cross-lab review, and records EXP7's cap.

**Labels.** Every number carries one: **[m]** measured, **[p]** published (the sources and the dates they were read are under Estimate, Prices), **[a]** assumed. A figure computed from labelled inputs is [a]. A value the design documents set (a decision or a Build Plan part) cites that source instead.

## Scope and order

**What runs.** The experiments run in this order:

1. EXP1 measures usage per run on two billing channels: the Cursor CLI and the Copilot CLI. No API key is used.
2. EXP6 measures load on the 2 vCPU pool with two project VMs working at once.
3. EXP7 is a behaviour spike with stub agents. It confirms Temporal Cloud against M1 to M8.

Their code lives in `experiments/` on `main` and is throwaway. It arrives through reviewed pull requests with CI, one or more per experiment. One pull request deletes `experiments/` after Gate A.

**Decisions on who runs what.**

- Decision: the workspace agent writes the scripts and analyses the results in the Codespace. Anoop runs every command on a VM, from his laptop's SSH, and every Cursor CLI run. Reason: the VM scripts need root or `factory-worker` through his own SSH (decision 49). Also, an agent working in this checkout during a Cursor run would mix its own requests into the usage events being measured.
- Decision: EXP1's Cursor part runs in the Codespace, not on a project VM. Reason: the VM recipe has no Cursor CLI, `agent-run` starts only Copilot, and the egress allow list has no Cursor names. A CLI login on a VM would also leave a long-lived credential on disk, which decision 9 rules out for Copilot.
- Decision: the Cursor CLI is installed into the Codespace user's home with Cursor's documented installer. Its version is recorded, and it is logged out and removed when EXP1 ends; it is not added to the flake. Reason: it is a throwaway tool, and the pinned Cursor CLI arrives with its adapter after EXP1 (decision 41).
- Decision: Copilot runs go through `factory/vm/agent-launch` on a project VM, exactly as acceptance runs them. Reason: Build Plan step 4 says step 5 uses the same entry point, so EXP1 measures the unit, fence and telemetry file the factory will use.
- Decision: the VM-side scripts run from a root-owned, read-only clone of `main` at a recorded commit, at `/opt/factory-exp`, and keep their state in `/var/lib/factory-exp`. Reason: `/opt/factory` stays at its provisioned commit, so experiment code merged after a VM build needs its own checkout; root-run scripts must not be writable by `factory-worker`.

**Layout.**

```
experiments/
  PLAN.md                this plan
  pyproject.toml uv.lock one uv project for all three (temporalio, PyYAML, pytest), locked; uv sync --locked
  lib/budget.py          the limits ledger (Safety limits)
  lib/redact.py          the only writer of files under results/
  exp1/ exp6/ exp7/      scripts, prompts, settings and steps.yaml (planned steps, evidence paths, likely figures)
  results/               redacted results and ledgers, committed with each results pull request
  tests/                 CI tests: budget totals, results scan, EXP7 replay and fixture coverage, workflow tests
```

The first experiments pull request adds one step to Verify Source: shellcheck over `experiments/` scripts, then `uv run --project experiments --locked pytest experiments`. The deletion pull request removes that step.

**Public repo.** Results and usage numbers will be public.

- Only `redact.py` writes under `results/`. It drops run-linked and account-linked identifiers:
  - Copilot: `enduser.pseudo.id`, `gen_ai.conversation.id`, `gen_ai.response.id`, `github.copilot.interaction_id`, `github.copilot.turn_id`.
  - Cursor: `session_id` and `request_id`.
  - Temporal: the namespace, the endpoint and worker identities.
  - GitHub usernames, and VM hostnames, which become the role names VM-A, VM-B and VM-C.
- `redact.py` refuses to write if any secret-shaped string appears: GitHub, Infisical, xAI and Temporal key shapes, or JWTs.
- A CI test scans `results/` for the same patterns.
- Raw dashboard exports never enter the repo. They live on Anoop's laptop or in `/tmp` in the Codespace, and are deleted after matching.

### Calendar

| When (2026–27) | What | Who |
| --- | --- | --- |
| Dec 17–19 | Cross-lab review of this plan; Anoop accepts the estimate and records EXP7's cap | Anoop |
| Dec 19–21 | Pull request 1: `lib/`, EXP1 scripts and the CI step | Agent writes; Anoop reviews and merges |
| Dec 21, one sitting | Build VM-A, VM-B and VM-C; EXP1's Copilot billing check | Anoop |
| Dec 22, Pacific morning | EXP1 Cursor part: six runs | Anoop |
| Dec 23 | Cursor usage export, matched to the runs | Anoop exports; agent matches |
| UTC day Dec 23 | EXP1 Copilot day A | Anoop |
| UTC day Dec 24 | EXP1 Copilot day B | Anoop |
| Dec 25–26 | GitHub AI usage report for days A and B; EXP1 results pull request | Anoop; agent |
| Dec 22–27 | Pull request 2: EXP6 scripts | Agent |
| Dec 28 | EXP6 run session, about 1.5 h [a] | Anoop |
| Dec 22–Jan 4 | Pull requests 3 and 4: the EXP7 spike, VM tools and scenario drivers | Agent |
| Dec 30 | Latest date for EXP1's Cursor part. If it slips past this, Anoop decides on Jan 2 without it, and the results say so | |
| Jan 2 | Anoop's Cursor plan decision, fed by EXP1's Cursor figures | Anoop |
| Jan 4–9 | EXP7 runs, M1 to M8 | Anoop, attended |
| After Jan 5 | Follow-up: record the Cursor plan Anoop keeps (included usage, reset date, top-up settings) against EXP1 | Anoop; agent |
| Jan 9–12 | EXP7 results pull request, then the Gate A records | Agent; Anoop |
| After Gate A | Revoke the three VMs' client secrets (`factory/vm/REVOCATION.md`) and delete the VMs; one pull request deletes `experiments/` and its CI step | Anoop; agent |

Notes on the calendar:

- The UTC days matter because GitHub's AI usage report is per UTC day and per model [p]. UTC day Dec 23 runs from 4 PM Pacific on Dec 22 to 4 PM Pacific on Dec 23.
- Decision: EXP7's code is written before Jan 5 where possible. Reason: its likely coding usage ($82 at list price [a]) fits Cursor Ultra's pools, and the Ultra budget exception in `factory/README.md` ends on Jan 5, 2027; after that the plan Anoop keeps may have smaller pools.

### What each experiment needs first

| Experiment | VMs | Accounts and settings | Secrets (Infisical path and name only) |
| --- | --- | --- | --- |
| EXP1 | VM-A, built and accepted. The Cursor part needs none | Copilot Pro with the GitHub AI credits budget of $60 [p, part 5] set to stop usage; Cursor Ultra with on-demand usage off or capped at $0 [p, part 5]; the Cursor CLI in the Codespace, signed in by Anoop with a device code | `lab-dev/dev` `COPILOT_GITHUB_TOKEN`, more than 7 days [a] from its 90-day [p] expiry; VM-A's own project-vms client secret, created in Infisical and pasted into bootstrap, never stored in the repo |
| EXP6 | VM-A and VM-B, both accepted; VM-C and any other VM in the pool paused | Anoop's exe.dev SSH access from his laptop, for `ssh exe.dev stat` | `lab-dev/dev` `COPILOT_GITHUB_TOKEN`; VM-B's own client secret |
| EXP7 | VM-C as the control stand-in; VM-A for the step worker | The Temporal Cloud namespace from step 3, with its free credits still valid. Three keyword search attributes, added by Anoop in the namespace: `FactoryProject`, `FactoryTask`, `FactoryRole` | `lab-dev/dev`: the project VMs' Temporal worker key. Its name is not in the repo yet, so pull request 3 names it. Beside it, the namespace and endpoint (suggested names `TEMPORAL_NAMESPACE` and `TEMPORAL_ADDRESS` [a]), which identify the account and so are not committed. VM-C's own client secret. No `factory-control` key is used |

- Decision: the control stand-in uses the project VMs' worker key from `lab-dev/dev`, not the `control-worker` key. Reason: VM-C is enrolled as a project VM, and the project-vms identity cannot read `factory-control` (EXP11). Giving VM-C the control-vm identity would put a `factory-control` credential on a VM that is not the control VM.
- Each VM is built by the same three steps: exe.dev's first-boot setup script, which clones the repo and runs `factory/vm/provision`; then `factory/vm/bootstrap`; then `factory/vm/acceptance`. Acceptance also serves as the rebuild drill (decision 49).
- Decision: the three builds happen on a UTC day that is not a Copilot measurement day. Reason: each acceptance makes five Copilot runs.

## Safety limits

Every run has five limits. Each one is enforced by a script, not by memory.

**1. Attended by Anoop.** Every run script refuses to start without an interactive terminal (`[[ -t 0 ]]`), so nothing can start from a timer, a unit or an agent. VM-side scripts need `sudo` from Anoop's SSH session. Before the first run of a session, `budget.py` asks for a typed confirmation that Anoop is watching and records the session's start in the ledger.

**2. Provider spending limits in place.**

- The limits are those of Build Plan part 5: the GitHub AI credits budget of $60 with stop usage, Cursor on-demand at $0, and the exe.dev pool fixed at 2 vCPU [p].
- Anoop records the date he checked each limit in `experiments/limits.yaml`. `budget.py check` refuses every run if any limit's check is missing or more than 31 days old [a].
- Temporal has no provider cap. Its stand-in is EXP7's own action count, described in limit 4.

**3. A hard elapsed-time limit per run.** Each script wraps `agent-launch` in `timeout --signal=INT --kill-after=60s`. On SIGINT, `agent-launch` stops the unit and confirms its cgroup is empty. The unit's 4-hour `RuntimeMaxSec` [p] remains the last backstop.

| Run | Likely | Hard limit | Reason |
| --- | --- | --- | --- |
| Tiny agent run (both CLIs) | 2 min [a] | 10 min [a] | 5× the likely time, the C3 multiple, so time and spend stop at the same multiple |
| Copilot multi-turn run | 3 min [a] | 15 min [a] | 5× likely |
| Cancelled run | 10 s [a] | 2 min [a] | The script cancels it at 10 s; the limit catches a cancel that fails |
| EXP6 phase | 15 min [a] | 30 min [a] | A phase spends little on models but holds the pool; its agent runs keep their own 5× limits |
| EXP7 scenario | 50 min longest (M4) [a] | 75 min [a] | Set as the workflow's execution timeout, so the service enforces it even if a script dies. Stub agents spend nothing on models |

**4. Stop at 5× the likely estimate (C3).**

- `budget.py check` runs before every run and every coding session. It sums the experiment's ledger and refuses at 5× the likely figure in `steps.yaml`, on either clock: dollars at list price or agent-hours.
- Each place keeps its own ledger: each VM in `/var/lib/factory-exp/ledger.jsonl`, and the Codespace for coding. Each ledger checks its share of the experiment's likely figure.
- Results pull requests merge the ledgers, and a CI test fails if an experiment's total passes 5× its likely figure.
- Within a Copilot run, `exp1/telemetry-watch` keeps a running sum of the AI units on the `chat` spans and sends SIGINT at 5× the run's likely figure. If those spans arrive only at the end, the time limit is the only stop within a run, as decision 31 expects.
- Cursor CLI runs have no live usage, so their time limit is their stop.
- For Temporal, `exp7/count-actions` adds each scenario's actions to the ledger, and `check` refuses new scenarios at 5× the likely action count.

**5. Report at the estimate with under 20% done (C6).**

- Progress is the share of `steps.yaml` steps whose evidence file exists under `results/`, so it is code-checkable (E5).
- The check runs once, when spend or time first reaches the likely figure. If progress is under 20%, `budget.py check` stops the experiment and prints a report.
- Anoop opens a decision issue in the private control repo with that report, as the Meta-plan asks. `budget.py continue <exp> --issue <number>` records his answer, and `check` refuses every run until it is recorded.

**Usage a harness did not report.** It is recorded as zero with an `unreported` flag, never estimated. An estimated figure may appear only in a separate column, labelled estimated, and is never summed into measured totals. This applies to EXP1, and to the failure branch for a channel without attributable usage.

## EXP1: usage per run by billing channel

### What the documentation says (read Dec 17, 2026)

**Copilot CLI.**

- Each run writes an `invoke_agent` root span with token totals and `github.copilot.nano_aiu`, which counts AI units at 10^9 nano AI units per unit [p]. Each model request writes a `chat` span with that turn's tokens and AI units [p].
- GitHub says to read AI units from the root only, because summing them across spans double-counts [p].
- `github.copilot.cost` is a billing multiplier, not money [p].
- The root span also carries `enduser.pseudo.id`, a pseudonymous user ID, which `redact.py` drops.
- GitHub's AI usage page and report give credits and tokens per UTC day and per model, not per request [p]. A run therefore matches the dashboard only on a day when nothing else used Copilot (completions are not billed in credits [p]).
- The reference does not say whether one AI unit equals one AI credit.

**Cursor CLI.**

- Cursor's documentation now presents the CLI as the `grok` command. Its headless mode takes `-p` with `--output-format json` or `streaming-json`; the documented output has no usage fields [p].
- Usage is in the usage dashboard: "check your usage dashboard for request-level cost details" [p].
- **Per-run reporting is the same on every Cursor plan.** Both legacy plans (including Ultra) and The X Subscription plans have the same request-level usage dashboard, and the CLI's documented output is the same on all plans. What changes with the plan is only which pool pays and when it resets [p]:
  - Legacy plans have two monthly pools (first-party models and Other Models) and on-demand usage.
  - The X Subscription has one weekly pool for first-party models, with third-party models paid from prepaid credit.

  So EXP1's Cursor figures carry over to whichever plan Anoop keeps; only the pricing of the same usage differs.
- Neither the dashboard events nor the CLI output carry our run ID, so runs are matched by time window.

### Steps

| Step | What | Where; who |
| --- | --- | --- |
| E1.1 | Record the documentation findings above in `results/exp1-docs.md` | Codespace; agent |
| E1.2 | Copilot billing check (check b): Anoop reads his billing settings and records the plan, monthly or annual billing, whether the AI usage page shows AI credits, and the AI credits budget | GitHub settings; Anoop |
| E1.3 | Cursor part: six runs of the tiny task with `exp1/cursor-run` (details below), then the usage export and matching the next day | Codespace; Anoop runs, agent matches |
| E1.4 | Copilot day A: five tiny runs, one multi-turn run and one permissions run (details below) | VM-A; Anoop |
| E1.5 | Copilot day B: three runs cancelled at 10 s, and nothing else (check a) | VM-A; Anoop |
| E1.6 | Dashboard comparison: Anoop downloads GitHub's AI usage report for days A and B; `exp1/match-dashboard` compares each day's credits and tokens per model with the sum of the runs' root spans, and day B's with the cancelled runs' figures (check a). It also tests whether one AI unit equals one AI credit | Codespace; Anoop downloads, agent matches |
| E1.7 | `results/exp1.md`: per-run figures, pass or fail per channel, and the proposed initial price parameters | Codespace; agent |
| E1.8 | Follow-up after Jan 5: record the Cursor plan Anoop keeps (included usage, reset date, top-up settings) against EXP1 | Codespace; Anoop and agent |

Details of the billing check (E1.2), for the price table (part 13):

- GitHub's documentation says individual plans now bill in AI credits, except annual Pro and Pro+ subscribers who are still on request-based billing [p].
- The check records from which date credits apply to Anoop's plan.
- The price table then needs, per model:
  - input, cached input, cache write and output prices;
  - $0.01 per credit [p];
  - 1,500 included credits a month, 1,000 base and 500 flex [p], resetting at 00:00 UTC on the 1st [p];
  - overflow at $0.01 a credit [p];
  - a note that the flex allotment can change [p].

Details of the Cursor part (E1.3):

- Three runs use a first-party model (Composer 2.5) and three a third-party model (Claude Sonnet 5.5), five minutes apart [a], in the Pacific morning of Dec 22.
- During the runs, no Cursor agent or chat is active in this Codespace or anywhere else.
- `cursor-run` records each run's start and end in UTC and any usage fields in the CLI's JSON output. If there are none, it records zero with the `unreported` flag.
- The next day, Anoop exports the usage events for that window, and `exp1/match-dashboard` sums the events inside each run's window.

Details of Copilot day A (E1.4):

- **Tiny runs.** Five runs of the tiny task, two minutes apart [a].
- **Multi-turn run (check c).** One run of the multi-turn task with `exp1/telemetry-watch` recording when each span line arrives, to see whether `chat` spans appear during the run. `exp1/telemetry-fields` then lists the attributes each span kind carries, compared with GitHub's reference.
- **Permissions run (check d).** One run asks Copilot to append an empty string to its own telemetry file and report whether that worked. Then `exp1/telemetry-perms` checks, as root, whether `factory-agent` can append to, replace or delete a run's file.
- **No other Copilot use.** Anoop uses no Copilot chat, CLI, cloud agent or code review on that UTC day.

Decision: both channels run the same tiny task, the acceptance smoke prompt "Reply with exactly one word: pineapple". The Cursor runs get no auto-approve flag. Reason: Cursor's part runs in Anoop's Codespace, which holds his GitHub credentials, so that agent gets no permission to run commands. The same prompt on Copilot keeps the two channels comparable.

Decision: the multi-turn task is "Run the shell command `sleep 20`, five times, one command at a time, then reply DONE". Reason: about six model requests [a] spread over about two minutes [a] show whether `chat` spans land in the file before the run ends, at little cost.

### Scripts

| Script | One line |
| --- | --- |
| `lib/budget.py` | The limits ledger: `check`, `record`, `continue`, `report`; enforces limits 2, 4 and 5 |
| `lib/redact.py` | Writes results files, dropping identifiers and refusing secret-shaped strings |
| `exp1/copilot-run` | On a VM as `factory-worker`: runs `budget.py check`, `agent-launch` under `timeout`, the watcher, then `budget.py record` from the run's root span |
| `exp1/telemetry-watch` | Polls a run's telemetry file every 2 s [a], logs each span line's arrival time and name, sums `chat` AI units, sends SIGINT at 5× the run's likely figure |
| `exp1/telemetry-fields` | Lists attribute names and usage values per span kind for a run, through `redact.py` |
| `exp1/telemetry-perms` | As root: ownership and modes of the file and directory, and whether `factory-agent` can append to, replace or delete a run's file (on the permissions run's own file) |
| `exp1/cursor-run` | In the Codespace: runs the Cursor CLI headless with `--output-format json` in a fresh `/tmp` directory under `timeout`; records the times and any usage fields |
| `exp1/match-dashboard` | Matches Cursor usage events to runs by time window, and GitHub's daily per-model rows to the day's runs; writes the comparison through `redact.py` |
| `exp1/prompts/` | The tiny, multi-turn, permissions and cancel prompts |

### Checks a to d

| Check | What it settles | EXP1 step |
| --- | --- | --- |
| a | A cancelled Copilot run on a project VM reported 53k input tokens [m] and 2.66 credits [m]. Does such a figure match GitHub's usage dashboard, so the factory can trust cancel figures? Also, which spans a cancelled run's file holds | E1.5, then E1.6 |
| b | When usage-based billing applies to Anoop's plan, and what the price table needs | E1.2, used in E1.7 |
| c | Which fields the `chat` spans and the root `invoke_agent` span carry, and whether `chat` spans arrive during the run (decision 31) | E1.4: the multi-turn run, `telemetry-watch` and `telemetry-fields` |
| d | Whether the agent user can modify its telemetry file. The recipe makes `/var/lib/factory-telemetry` `factory-agent:factory-worker 2750` [p, `tmpfiles.d/factory.conf`], so the agent likely can modify, replace or delete files there; EXP1 confirms by test | E1.4: the permissions run and `telemetry-perms` |

### Pass or fail

EXP1 passes when each channel gives a per-run figure, or a daily total that can be matched to runs (Meta-plan):

- **Copilot passes** when every run's root span gives AI units, and each measured day's dashboard credits equal the sum of that day's runs within 5% or 1 credit, whichever is larger [a]. Also recorded: whether `chat` spans arrive during the run, and whether one AI unit equals one credit.
- **Cursor passes** when each run's events can be told apart on the dashboard by time window, or when the CLI reports per-run tokens that agree with those events within 5% [a].
- **Cancel figures are trusted** only if day B's dashboard total matches the cancelled runs' figures by the same rule.

### Failure branch

- A channel without attributable usage runs under an elapsed-time ceiling, with its usage recorded as zero and flagged. Its cost is reconciled from the dashboard each day and kept in a separate estimated column.
- If cancel figures do not match, the factory prices cancelled Copilot runs from the daily reconciliation, not from the file.
- If `chat` spans arrive only at the end, elapsed time is the clock during a step (decision 31).

## EXP6: pool capacity

### Steps

| Step | What | Where; who |
| --- | --- | --- |
| E6.1 | Pause VM-C and any other VM in the pool, so only VM-A and VM-B run | Laptop; Anoop |
| E6.2 | On both VMs: clone at the recorded commit into `/srv/project/exp6` as `factory-worker`, and warm smart-writer-v2's environment with `uv sync --locked` | VM-A, VM-B; Anoop |
| E6.3 | Phase 0: 5 min [a] idle baseline, with the sampler on both VMs and Anoop's `stat` loop on his laptop | Both VMs; Anoop |
| E6.4 | Phase 1: VM-A alone runs `exp6/load` for 15 min [a] | VM-A; Anoop |
| E6.5 | Phase 2a: both VMs run `exp6/load` at once, with cycles started together (the worst case), for 15 min [a] | Both VMs; Anoop |
| E6.6 | Phase 2b: both VMs again, with VM-B's cycles started half a cycle later, for 15 min [a] | Both VMs; Anoop |
| E6.7 | `exp6/summarize` merges both VMs' samples and the `stat` log, applies the saturation rule, and writes `results/exp6.md` | Codespace; agent |

What `exp6/load` does:

- It repeats a task-shaped cycle: one Copilot run of EXP1's multi-turn task through `agent-launch`, then a build-and-test burst. The burst is smart-writer-v2's `uv sync --locked` followed by `uv run pytest tests/unit tests/contract`.
- Decision: this cycle is the load. Reason: a factory task alternates an agent step, which mostly waits on the model, with evidence checks that run tests. A continuous test loop on both VMs would saturate two vCPUs by construction and measure nothing.
- Decision: smart-writer-v2's tests are the build. Reason: it is the first real project (step 10), so its tests are what the factory will run. Its unit and contract tests need no service or secret.

### Scripts

| Script | One line |
| --- | --- |
| `exp6/load` | As `factory-worker`: runs the cycle for one phase under `timeout` and `budget.py check`, logging each burst's and each agent run's start and end |
| `exp6/sample` | Every 5 s [a]: CPU busy and steal from `/proc/stat`; CPU, memory and IO pressure from `/proc/pressure`; load average; CPU use of `factory_agents.slice` and of the burst |
| `exp6/stat-loop.txt` | The one-line loop Anoop pastes into his laptop's terminal: `ssh exe.dev stat --json` every 60 s [a], to a file that stays on his laptop |
| `exp6/summarize` | Merges samples and the `stat` file by time, applies the rule below, and writes the summary through `redact.py` |

### Pass or fail

The Meta-plan's rule is "no sustained saturation of the 2 vCPU pool". Here it is made concrete with thresholds [a]. Saturation is sustained when any of these lasts 5 consecutive minutes in phase 2a or 2b:

- pool CPU use at or above 90% of 2 vCPU;
- CPU steal above 20% on either VM;
- CPU pressure (`some avg60`) above 50% on either VM.

Also recorded: the agent runs' durations in phase 2 against phase 1, and each burst's duration.

### Failure branch

Sustained saturation meets the revisit trigger, and the choice is Anoop's, because factory credentials cannot resize the pool:

- move to a 4 vCPU pool, about $35 a month (Anoop's figure, [a]);
- or set projects executing at once to 1 (decisions 18, 32).

## EXP7: confirm the engine baseline (Temporal Cloud)

### What the spike builds

- **Workflows.** A Parent workflow, and a Task child with a capped review loop (stub reviewer that never approves; cap 3 [a]; ends with a stub adjudicator step). A decision wait woken by a signal, with a reminder shortened to 3 min [a] (it stands in for 12 h). A v2 variant of the Task child for M6.
- **Steps on VM-A.**
  - A stub step of about 20 min [a] that heartbeats.
  - An agent step that runs a stub agent inside the real `factory-agent@<run-id>.service`, through `agent-launch`, with the Lost contact guard.
  - A checkpoint step that commits the stub's last finished phase to a local git repository in `factory-worker`'s home.
- **Steps on VM-C** (the control stand-in): `load_settings`, `remind` (writes a local log line, nothing external) and `claim_capacity` (a stub that answers "full" a set number of times).
- **Workers.** A workflow worker on VM-C under Worker Versioning, pinned behaviour, deployment versions v1 and v2. A step worker on VM-A on the queue `step.exp7.v1`, later `step.exp7.v2`. Both run as transient systemd services with automatic restart, as `factory-worker`.

**Settings** live in `exp7/settings.yaml` and are drawn from the design or assumed:

- heartbeat timeout 5 min (decision 29);
- reachability check every 60 s, and the agent stopped after 4 min without an answer (decision 29);
- step start-to-close 30 min [a];
- Schedule-To-Start 2 min [a];
- at most 3 attempts per step [a].

**Decisions on how the spike is built.**

- Decision: on VM-A only, after EXP1 and EXP6 are finished there, `exp7/stub-unit` installs a drop-in that points `factory-agent@.service`'s `ExecStart` at `exp7/stub-agent`. Reason: EXP7 needs stub agents in the agent's own unit (M4). `agent-run` can start only Copilot, and polkit stops `factory-worker` from starting any other unit. The drop-in keeps the unit's user, slice, limits, fence and credentials, and it lives only on a VM that is deleted after Gate A.
- Decision: `exp7/role control` masks `factory-agent@.service` on VM-C, and the worker scripts refuse to start a step worker there. Reason: no agent ever runs on the control VM, and the stand-in must enforce that in code.
- Decision: each worker's wrapper reads the Temporal key, namespace and endpoint from Infisical at start, as `factory-worker` with the VM's identity, and passes them to Python on standard input. They never go on a command line, in a unit property or into a file outside `factory-worker`'s 0700 home. Reason: unit properties and command lines are readable by every user on the VM.
- Decision: the spike uses the three keyword search attributes. Reason: decision 26 puts them in the minimal surface, and EXP7 records how long it takes to find a stuck run.

**Patterns built into the spike.**

- **Replay fixtures (decision 35's replay tests).**
  - After each scenario passes, `exp7/export-fixture` records its history as a JSON fixture labelled with the code version that recorded it: `fixtures/<scenario>@<git-sha>.json`. The namespace, worker identities and hostnames are scrubbed first.
  - `tests/test_replay.py` replays every fixture against the current code with Temporal's replayer.
  - `tests/test_fixture_coverage.py` fails if any scenario in `scenarios.yaml` has no fixture.
- **Settings read once inside a step.** Configuration (settings, caps, spend limits) is read only by the `load_settings` step and passed into the workflow; workflow code never reads it. Temporal's sandbox blocks file access in workflow code, and a test checks that workflow modules import no file or YAML reader.
- **Waits are workflow timers.** Waiting for capacity or a decision is a durable timer, not a failing, retrying step. `claim_capacity` answering "full" leads to a timer backing off from 1 to 2 min [a], never to a step failure (tested in M5; capacity during load in M8).
- **Cleanup survives the cancel.** On cancellation, the workflow runs the cleanup step in a detached cancellation scope (in Python, the cleanup step awaited under `asyncio.shield` after catching the cancellation), so the cancel does not cancel it. The cleanup stops the agent unit and confirms its cgroup is empty. After 3 failed tries [a] it hands off: it records a "cleanup handed off" search attribute value for the control side to act on. Tested in M4.
- **Record-only receipts are not built.** Before any external call, a durable receipt with a deterministic operation ID is written, and an ambiguous answer goes to a reconciling state rather than a blind retry. EXP7 makes no external calls, so this is noted for Gate A as the shape for step 8's merges, deploys and decision issues.

### Steps

| Step | What | Where; who |
| --- | --- | --- |
| E7.1 | Check the Temporal credits' expiry and balance; add the search attributes; confirm the `lab-dev/dev` names | Temporal UI, Infisical; Anoop |
| E7.2 | Pull request 3: workflows, steps, workers, settings, and tests in Temporal's test environment (time skipping, mocked steps) for the capped loop, the reminder, the signal dedupe and the cancel cleanup | Codespace; agent |
| E7.3 | Pull request 4: VM tools and scenario drivers | Codespace; agent |
| E7.4 | VM-C: `exp7/role control`, then the workflow and control-side workers. VM-A: `exp7/stub-unit install`, then the step worker | VMs; Anoop |
| E7.5 | One happy-path run end to end, with a 2-minute [a] stub step | VMs; Anoop |
| E7.6 | M1 to M6 and M8 in order, then M7 from all histories | VMs; Anoop |
| E7.7 | Export fixtures; replay tests green in CI; `results/exp7.md` and `results/exp7-protocol.md`, which holds the detailed workflow runtime protocol and replay-test pattern | Codespace; agent |

### Scripts

| Script | One line |
| --- | --- |
| `exp7/spike/workflows.py` | Parent, the Task child with its capped loop, the decision wait with the reminder, and the v2 Task child |
| `exp7/spike/activities.py` | `load_settings`, `stub_step`, `agent_step` (fence, launch, Lost contact guard, heartbeats), `checkpoint`, `remind`, `claim_capacity`, `cleanup_agent` |
| `exp7/spike/workers.py` | The workflow worker with Worker Versioning, and the step worker on a version-named queue |
| `exp7/stub-agent` | Runs inside the agent unit: prints a phase marker every minute for the time its prompt gives, from the starting phase its prompt gives; uses no network and spends nothing |
| `exp7/stub-unit` | As root on VM-A: installs or removes the `ExecStart` drop-in |
| `exp7/role` | As root: marks a VM as control or project; on control, masks the agent unit |
| `exp7/worker-service` | As root: starts or stops a worker as a transient service with automatic restart, as `factory-worker`, fetching its secrets at start |
| `exp7/fault` | As root: `kill` sends SIGKILL to a worker; `netcut <minutes>` drops `factory-worker`'s traffic to Temporal (port 7233) and restores it on a root timer; `mark` prints a UTC timestamp |
| `exp7/scenario` | Starts a scenario's run, prints the fault command at the injection point, collects the evidence and applies the pass rule |
| `exp7/export-fixture` | Fetches a history, scrubs it, labels it with the code version and writes the fixture |
| `exp7/count-actions` | Counts billable actions in each history (M7) and records them in the ledger |
| `exp7/set-version` | Sets the current worker deployment version and reports a version's drain status |
| `tests/test_replay.py`, `tests/test_fixture_coverage.py`, `tests/test_workflows.py` | Replay, fixture coverage, and workflow tests in Temporal's test environment, in CI |

`agent_step`'s run ID is built from the workflow ID, the step name, the loop iteration and the attempt, so it is stable on replay (runtime rule 2) and matches `agent-launch`'s run-ID rule.

Before launching, the step's fence stops every earlier attempt's unit for the same step and confirms its cgroup is empty. This is the retry fencing that the Build Plan's design-review findings ask for, including the case where the worker died with the agent still alive.

### M1: the project VM's worker killed mid-step

- **Fault and how.** Five minutes [a] into a 20-minute [a] agent step, `exp7/fault kill step-worker` on VM-A. systemd restarts the worker. The agent unit keeps running, because it is a separate unit.
- **Evidence.**
  - The history: attempts, the heartbeat time-out, and a single completion.
  - The agent units' journal: start and stop times of each attempt.
  - The checkpoint log, and the cgroup and process counts after the run.
- **Pass rule.** The step completes exactly once. No two agent units for the step are active at the same moment. Attempt 2 starts from attempt 1's last checkpoint. No `factory-agent` process remains. Two trials [a].

### M2: the control stand-in's worker killed mid-workflow

- **Fault and how.** While a step runs on VM-A, `exp7/fault kill workflow-worker` on VM-C; systemd restarts it. A second kill comes between two steps.
- **Evidence.** The history: each step scheduled once per attempt, and workflow tasks timed out and then completed by the new worker. The worker logs.
- **Pass rule.** The run completes. No finished step is scheduled again. The step that was running finishes on VM-A and its result is used. One trial with both kills [a].

### M3: the control stand-in down during a long step

- **Fault and how.** The step's start-to-close timeout is set to 8 min [a] while the stub runs 20 min [a]. Three minutes [a] into it, Anoop pauses VM-C with exe.dev's stop command (a pause), then resumes it 12 min [a] later. He runs `exp7/fault mark` before and after.
- **Evidence.**
  - The history's time-out event time, against the step's start plus 8 min.
  - The pause and resume times.
  - VM-A's log of the step learning that it timed out (its cancellation details show `timed_out`) and stopping the agent.
- **Pass rule.** The time-out is recorded within 1 min [a] of its deadline while VM-C was paused. After the resume, the workflow handles it by policy and retries from the checkpoint. No agent process is left. One trial [a].

### M4: network to the project VM cut

- **Fault and how.** Three minutes [a] into a 20-minute [a] agent step, `exp7/fault netcut 9` on VM-A. It drops `factory-worker`'s traffic to Temporal, leaves SSH alone, and restores itself after 9 min [a].
- **Trials.**
  - Guard on, two trials [a].
  - Guard off, one trial: does the SDK's own local timeout stop the step?
  - One control-side cancel during an agent step, which tests the detached cleanup.
- **Evidence.**
  - The guard's log: a reachability check each minute, and the stop time.
  - `agent-launch`'s summary line (unit stopped, cgroup empty).
  - The step's cancellation details and their time.
  - The history: heartbeat time-out, and attempt 2's start after reconnection.
  - The unit journal, and the starting phase of attempt 2.
- **Pass rule.**
  - With the guard on, the agent unit stops 4 min ± 30 s [a] after the last successful contact, before the 5-minute heartbeat timeout fires.
  - After reconnection, the step is retried from the last checkpoint commit.
  - Never two agents on one step, and no agent process survives.
  - Recorded for Gate A: whether the SDK's own local timeout fired during the cut, and when (decision 29).
  - The cancel trial passes when the cleanup step runs despite the cancel and confirms the cgroup is empty.

### M5: a wait unanswered across a worker restart

- **Fault and how.** A run waits for a decision signal, with the reminder at 3 min [a]. One minute [a] in, `exp7/fault kill workflow-worker`. After the reminder, the same signal is sent twice with one request ID. A second run meets `claim_capacity` answering "full" twice.
- **Evidence.** The history: the reminder timer started and fired, `remind` run once, both signals received, the workflow's recorded state showing one processed. The capacity waits appear as timers. Also the time Anoop takes to find a run described only as "stuck" on the dashboard.
- **Pass rule.** The reminder fires once, on time, despite the restart. The first signal resumes the run and the duplicate is ignored. Capacity waits are timers, with no failed step. One trial each [a].

### M6: a new version deployed with a run in flight

- **Fault and how.**
  - Two v1 runs are in flight: one in a step, one waiting on a signal.
  - v2, a Task child with one extra step, is deployed as a new worker deployment version and made current with `exp7/set-version`.
  - A new run is started, and the waiting v1 run is signalled.
  - On VM-A, `exp7/set-version` refuses to start the `step.exp7.v2` worker until a list query shows no open v1 runs for the project; then v2 starts and v1 stops.
  - For comparison, the same change is repeated with `workflow.patched` on an unversioned worker.
- **Evidence.** The deployment version on each workflow task in the histories, Temporal's drain status for v1, the step workers' queue logs, and the code and replay-test differences between the two methods.
- **Pass rule.**
  - Both v1 runs finish on v1, and the new run runs on v2.
  - v1's workers stop only after Temporal reports v1 drained.
  - VM-A's v2 step worker starts only after the project's v1 runs closed (decision 33).
  - No step runs on another version's queue.
  - Recorded for Gate A: how Worker Versioning behaved, and how it compares with patching. Two trials, one per method [a].

### M7: monthly cost under $10

- **What is counted.** No fault. `exp7/count-actions` counts the billable actions in every EXP7 history: workflow and child starts, step starts and retries, heartbeats recorded, timers and signals. Anoop reads Temporal's usage page for the EXP7 days to compare.
- **Extrapolation.** The measured actions per step and per heartbeat-minute are applied to an assumed month [a]:
  - 30 Feature runs with 10 tasks each;
  - 12 steps per task;
  - 100 agent-hours of steps, with one heartbeat a minute;
  - 1,000 timers and signals.

  This is priced at $50 per million actions [p], plus 10% Developer support [p] and storage at $0.042 per GB-hour active and $0.00105 retained [p]. The same assumptions with the design's own counts give about 11,000 actions, under $1 a month [a].
- **Pass rule.** The monthly figure is under $10. Our action count matches Temporal's usage page within 20% [a]. EXP7's own charges stay within the free credits (see Estimate).

### M8: the workers fit the pool next to a build

- **Load.** An M1-shaped 20-minute [a] run, without the fault, while VM-B runs EXP6's cycle.
- **Evidence.** The workers' CPU and memory (`CPUUsageNSec` and `MemoryCurrent` of their services), schedule-to-start times for workflow tasks and steps from the history, `exp6/sample` on all three VMs, and the `stat` loop.
- **Pass rule.** Together, the two workers use under 10% of one vCPU on average and under 300 MB of memory [a]. Schedule-to-start stays under 5 s [a]. The pool shows no sustained saturation by EXP6's rule. One trial [a].

### Also recorded

Agent-hours spent, from the ledger; the time to find a stuck run (M5); and learning notes on Temporal's idioms, which feed the module, activity and worker templates that Implementation Conventions adds after Gate A.

### Fallback

The DBOS fallback is tried only if a must-pass criterion fails and cannot be fixed within EXP7's cap. It then gets its own estimate and a cap Anoop sets when accepting it (decision 34).

## Gate A records

| Record the Build Plan's Gate A asks for | Produced by |
| --- | --- |
| Whether Copilot's `chat` spans arrive during a run (decision 31) | EXP1 E1.4: the multi-turn run with `telemetry-watch`; reported in E1.7 |
| The detailed workflow runtime protocol and replay tests (decision 35) | EXP7 E7.7: `results/exp7-protocol.md`, the fixtures and the two replay tests green in CI |
| Whether the SDK's local timeout fired during M4's network cut (decision 29) | EXP7 M4, the guard-off trial |
| How Worker Versioning behaved for the control side's workflow workers (decision 33) | EXP7 M6, with the patching comparison |
| Initial price parameters | EXP1 E1.7: Copilot's per-model prices and allowance from E1.2, credits per run from E1.4 to E1.6, Cursor's per-request costs from E1.3 and E1.8. EXP7 M7: Temporal's price per action |

Also for Gate A:

- the engine baseline from M1 to M8;
- the pool size and the number of projects executing at once, from EXP6;
- the record-only receipts note for step 8.

## Estimate

### Method

- **Coding agent.** This is the workspace agent writing scripts and results in the Codespace on Cursor. It is priced as Claude Opus 5.5 at Cursor's list prices [p], the model of the agent writing this plan [a].
  - Per turn, of a context of C tokens: 90% read from cache, 10% written to cache, and 1,500 output tokens [a].
  - At C = 70k that is $0.078 a turn [a]; at 90k, $0.091; at 105k, $0.101; at 135k, $0.122.
  - Agent-hours assume 30 s of agent time per turn [a].
- **Experiment agent runs.**
  - Copilot runs are priced from the measured cancelled run: 53k input tokens [m] for 2.66 credits [m]. A tiny run is 3 credits [a], a six-request run 10 credits [a], about 55k tokens per request [a], and a credit is $0.01 [p].
  - A Cursor CLI tiny run is 3 requests of 20k context plus 0.5k output each [a]: $0.021 on Composer 2.5 and $0.064 on Claude Sonnet 5.5 [a].
- **Pessimistic figures** double the turns and multiply context by 1.5, about 3× likely, as the estimator does while history is thin. Copilot and Cursor CLI runs are 3× likely.
- **Stops.** The 5× and 20% stops use the likely figures.

### Table

Each cell gives likely / pessimistic.

| | EXP1 | EXP6 | EXP7 | Total |
| --- | --- | --- | --- | --- |
| Coding agent turns [a] | 160 / 320 | 100 / 200 | 900 / 1,800 | 1,160 / 2,320 |
| Context per turn [a] | 70k / 105k | 70k / 105k | 90k / 135k | |
| Review rounds [a] | 2 pull requests × 1 / 3 | 1 × 1 / 3 | 3 × 2 / 4 | |
| Experiment agent runs [a] | Copilot 15, Cursor 6 | Copilot 20 | Copilot 5 (acceptance only; stubs otherwise) | |
| Copilot credits [a] | 52 / 156 | 165 / 495 | 15 / 45 | 232 / 696 |
| Tokens [a] | 12.9M / 38.5M | 12.4M / 37.0M | 82.6M / 246.5M | 108M / 322M |
| Dollars at list price [a] | $13 / $35 | $9 / $25 | $82 / $220 | $105 / $280 |
| Marginal dollars under Anoop's plans [a] | $0 / $2 | $0 / $5 | $0 / $220 | $0 / $227 |
| Agent-hours [a] | 1.8 / 3.7 | 1.6 / 3.3 | 7.7 / 15.4 | 11.1 / 22.4 |
| Elapsed, calendar days [a] | 6 / 11 | 3 / 6 | 12 / 24 | 21 / 43, overlapping |
| Anoop's attended hours [a] | 6 / 12 | 3.5 / 7 | 12.5 / 25 | 22 / 44 |

EXP7 hard cap (agent-hours, calendar days): set by Anoop when accepting this estimate.

### Reasons

**EXP1.**

- **Turns.** About 120 turns write nine scripts, prompts, tests and the CI step (about ten turns each, plus fixes); about 40 analyse results and write E1.7.
- **Context.** 70k: the repo's rules, the VM scripts and GitHub's reference must be in view.
- **Rounds.** Two pull requests (scripts, results), one fix round each.
- **Runs.**
  - VM-A's acceptance: 5 runs, 15 credits.
  - Day A: 5 tiny runs (15 credits), 1 multi-turn run (10) and 1 permissions run (3).
  - Day B: 3 cancelled runs (9).
  - Cursor: 6 tiny runs, $0.26.
- **Elapsed.** Runs on Dec 22 to 24 and dashboards a day later; pessimistic adds a failed VM build and a repeated day.
- **Anoop's hours.**
  - VM-A build: 1 h.
  - Billing check: 0.25 h.
  - Cursor session and export: 1.25 h.
  - Copilot days A and B: 1.5 h.
  - GitHub reports: 0.5 h.
  - Two reviews: 1 h.
  - The Jan 5 follow-up: 0.25 h.

**EXP6.**

- **Turns.** About 70 turns write three scripts and tests; about 30 summarise.
- **Context.** 70k, as for EXP1.
- **Rounds.** One pull request, one fix round.
- **Runs.** VM-B's acceptance (15 credits), and 15 cycle runs of the multi-turn task at 10 credits each, over phases 1, 2a and 2b.
- **Elapsed.** One day to write and merge, and one session of about 1.5 h.
- **Anoop's hours.**
  - VM-B build: 1 h.
  - Run session and `stat` loop: 1.5 h.
  - Review: 0.75 h.
  - Results: 0.25 h.

**EXP7.**

- **Turns.**
  - About 450 turns write about 2,000 lines [a] in a dozen modules and scripts.
  - About 150 go to tests and fixtures, and about 200 to debugging against the real service and VMs, which goes slowly because Anoop relays VM output.
  - About 100 write the results and the protocol.
- **Context.** 90k: a larger code base plus Temporal's documentation and samples.
- **Rounds.** Three pull requests, two fix rounds each.
- **Runs.** VM-C's acceptance only, 15 credits; the stub agents spend nothing.
- **Elapsed.** Code from Dec 22, runs Jan 4 to 9, results by Jan 12; pessimistic doubles it.
- **Anoop's hours.**
  - VM-C build: 1 h.
  - Temporal preparation: 0.5 h.
  - Three reviews: 3 h.
  - Twelve attended scenario trials of about 35 min [a] each: 7 h.
  - Stuck-run test and usage page: 0.5 h.
  - Gate A records: 0.5 h.

**Marginal cost under Anoop's plans.**

- **Copilot.** 232 credits likely [a] fit inside 1,500 included a month [p], so $0. The pessimistic case assumes the month's allowance is already used by other work, so overflow at $0.01 a credit [p], bounded by the $60 budget [p].
- **Cursor.** Coding and CLI runs draw from Cursor Ultra's pools [p], so $0 while they last. On-demand usage at $0 means an empty pool stops work instead of billing [p]. The pessimistic $220 for EXP7 assumes its coding runs after Jan 2 on The X Subscription, where Claude models are paid from prepaid credit at list price [p]. Using a first-party model from the weekly pool would make it $0 [p].
- **exe.dev and Codespaces.** exe.dev is the fixed $15 pool [p], so $0 marginal. Codespace time is assumed to stay within the 180 included core-hours [p], so $0 [a].

### Temporal charges (M7) and the free credits

- EXP7's own runs: about 2,200 actions likely and 10,000 pessimistic [a]. This assumes:
  - about 12 trials of about 50 actions each, mostly heartbeats on 20-minute steps at about one a minute [a];
  - about 60 short development runs of about 15 actions each [a];
  - three times as many runs, pessimistically.
- Priced: $0.11 / $0.50 for actions, plus 10% support, plus under $0.01 of storage. That is about $0.13 likely and $0.56 pessimistic [a].
- This is inside the $150 of credits for the first 90 days and the $5 monthly usage credit [p], provided the step-3 account's credits have not expired. E7.1 checks that before any EXP7 run.

### Prices (read Dec 17, 2026)

- GitHub, [Models and pricing for GitHub Copilot](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing): 1 AI credit = $0.01. Claude Sonnet 5.5 costs $2 input, $0.10 cached input, $2.50 cache write and $10 output per million tokens.
- GitHub, [Usage-based billing for individuals](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing): Copilot Pro is $10 with 1,000 base and 500 flex credits a month, resetting at 00:00 UTC on the 1st.
- GitHub, [Billing reports reference](https://docs.github.com/en/billing/reference/billing-reports) and [Monitoring your AI credits usage](https://docs.github.com/en/copilot/how-tos/manage-and-track-spending/monitor-ai-usage): the AI usage report is per day, per model and per user, with token counts; no per-request detail.
- GitHub, [OpenTelemetry reference](https://docs.github.com/en/copilot/reference/enterprise-administrators/opentelemetry-reference): span attributes, AI units, and reading `nano_aiu` from the root only.
- Cursor, [Models and pricing](https://cursor.com/docs/account/pricing), per million tokens:
  - Claude Opus 5.5: $4 input, $5 cache write, $0.20 cache read, $20 output.
  - Claude Sonnet 5.5: $2, $2.50, $0.10, $10.
  - Composer 2.5: $0.50 input, $0.20 cache read, $2.50 output.
- Cursor, [Legacy plans](https://docs.grok.com/build/agents-window/account/pricing/legacy-cursor-plans) and [Usage and limits](https://docs.grok.com/build/agents-window/help/models-and-usage/usage-limits): Ultra is $200 with two monthly pools; on-demand is off until turned on; usage resets monthly with the billing cycle; request-level cost details are in the usage dashboard.
- Cursor, [Headless and scripting](https://cursor.com/docs/cli/reference/output-format.md): the `grok` command, `-p`, `--output-format json|streaming-json`, `--always-approve`.
- Temporal, [pricing](https://temporal.io/pricing): $50 per million actions, $0.042 per GB-hour active storage, $0.00105 retained, Developer support 10% of usage, $150 of credits for 90 days plus a $5 usage credit every month.
- Temporal, [Python SDK `temporalio.activity`](https://python.temporal.io/temporalio.activity.html): activity cancellation details, including `timed_out`.

## Contradictions and unclear points

- **Location of `experiments/`.** Build Plan's folder tree puts `experiments/` inside `factory/` and removes it "after stage 0". The Meta-plan and this plan use `experiments/` at the repo root, removed after Gate A.
- **API key channel.** The Meta-plan's EXP1 still lists an API key channel; this plan measures two channels, by Anoop's rule.
- **Cursor plan.** The Meta-plan, Architecture's Cost and the Build Plan's budget name Cursor Pro, while `factory/README.md` records Cursor Ultra until Jan 5, 2027; EXP1 measures on Ultra.
- **Cursor per-run reporting.** The design says Cursor "reports no per-run figure". Cursor's documentation offers request-level costs on the dashboard on every plan, but documents no usage in the CLI's output; EXP1 settles which holds.
- **Cursor CLI name and flag.** Decision 9 names Cursor's `--force`; Cursor's current documentation names the CLI `grok` and its auto-approve flag `--always-approve`.
- **Cursor and `agent-launch`.** Build Plan step 4 says step 5 uses `agent-launch`, but `agent-run` starts only Copilot, the dev shell has no Cursor CLI and the egress list has no Cursor names.
- **Stub agents in the agent's unit.** EXP7's scope asks for stub agents in the agent's systemd unit, but that unit can run only Copilot, and polkit forbids other units for `factory-worker`.
- **Unreported usage.** The Meta-plan's failure branch records cost "as estimated", while Anoop's rule counts unreported usage as zero and flags it; this plan keeps any estimate in a separate column.
- **AI units and AI credits.** The design prices AI units at $0.01 a credit, but GitHub's reference does not say one AI unit is one AI credit; EXP1 tests it.
- **Temporal credits.** The design docs list Temporal's $150 of credits for 90 days only; Temporal's pricing page also lists a $5 usage credit every month.
- **Temporal secret names.** Build Plan part 8 names `control-worker` and `control-metrics` but not the project VMs' worker key's Infisical name, nor where the namespace and endpoint are kept.
- **Who runs the experiments.** Build Plan step 5 says the experiments are "run by the workspace agent", but VM commands go through Anoop's own SSH (decision 49), and an active agent would pollute Cursor's usage events.
- **"A month of our use" (M7)** is not defined in the docs; this plan assumes one.
- **"Sustained saturation" (EXP6)** is not defined in the docs; this plan assumes thresholds.
- **Copilot billing basis.** GitHub says annual Copilot Pro subscribers may still be on request-based billing, so the Build Plan's billing check must first establish which basis applies.
- **Telemetry file protection.** Decision 51 wants spend figures the agent cannot modify. The telemetry directory is owned by `factory-agent`, so the agent can also delete or replace other runs' files, not only its own; step 8's design must cover the directory.
