# Step 5 experiments: plan and estimate (EXP1, EXP6, EXP7)

This is the plan and estimate that Architecture v1.0's Meta-plan step 1 asks for, revised after its cross-lab review. Nothing in it has run. Nothing runs until Anoop accepts this estimate and records EXP7's cap.

**Labels.** Every number carries one: **[m]** measured, **[p]** published (the sources and the dates they were read are under Estimate, Prices), **[a]** assumed. A figure computed from labelled inputs is [a]. A value the design documents set (a decision or a Build Plan part) cites that source instead.

**Spike-grade, not factory-grade.** The experiments produce evidence: the engine baseline, and whether the meters can be trusted. The factory's guards are built in step 7 and proven by FT1 to FT15 before Gate B. Each part of this plan is judged by three tests:

- **Evidence.** If an experiment could pass while the property is false, or report a wrong number, the plan fixes it.
- **Unbounded harm.** If a run could leak a secret, leave a live credential, or leave an agent running beyond what provider limits and deadlines bound, the plan fixes it the cheapest way that works.
- **Factory-scale only.** Protection that only matters for unattended or factory-scale operation is left out; step 7 builds it. Attended runs stay bounded by the provider limits, a per-run deadline, and Anoop watching (N4).

## Scope and order

**What runs.** The experiments run in this order:

1. EXP1 measures usage per run on two billing channels: the Cursor CLI and the Copilot CLI. No API key is used.
2. EXP6 measures load on the 2 vCPU pool with two project VMs working at once.
3. EXP7 is a behaviour spike with stub agents. It confirms Temporal Cloud against M1 to M8.

Their code lives in `experiments/` on `main` and is throwaway. It arrives through reviewed pull requests with CI, one or more per experiment. One pull request deletes `experiments/` after Gate A.

**Layout.**

```
experiments/
  PLAN.md                this plan
  pyproject.toml uv.lock one uv project for all three (temporalio, PyYAML, pytest), locked; uv sync --locked
  lib/emit.py            the only writer of results, run logs, replay fixtures and error output; allowlisted fields only
  lib/runlog.py          the plain run log and its per-session summary line
  lib/deadline           as root: writes and removes a run's drop-in (deadline, pinned Copilot model)
  lib/stub-agent         runs inside the agent unit: commits one phase per minute; no network, no spend
  lib/stub-unit          as root: installs, verifies or removes the stub drop-in
  lib/deadline-test      as root: the stub test of the unit-enforced deadline
  exp1/ exp6/ exp7/      scripts, prompts and settings per experiment
  results/               files written by emit.py, and the prose reports built from them
  tests/                 CI tests: emit canary, matchers, EXP6 summary rule, EXP7 workflows, settings pinning, replay
```

The first experiments pull request adds one step to Verify Source: shellcheck over `experiments/` scripts, then `uv run --project experiments --locked pytest experiments`. The deletion pull request removes that step.

### Public repo and secrets

Results and usage numbers will be public.

- **One allowlisting writer.** `lib/emit.py` writes every results file, run log, replay fixture and error message. Each record type lists the fields it may emit and their types (numbers, UTC timestamps, fixed enums, role names, step IDs from this plan). Everything else is dropped:
  - Identifiers are not copied. VM hostnames become VM-A, VM-B and VM-C; runs get run-local sequence numbers; Temporal's namespace, endpoint and worker identities become role names.
  - For replay fixtures, the allowlist is per history event type and holds only the fields replay needs; the replay test proves that is enough.
  - Error paths emit an error code from a fixed list and the exception's class name, never its text.
- **One synthetic-canary test.** `tests/test_emit.py` puts a token-shaped canary and a canary hostname into every input field of every record type, including a sample history and an error path, and fails if a canary appears in any output.
- **Raw data never leaves the Codespace or a VM.** Dashboard figures, usage reports, `stat` logs and samples stay in the Codespace under `/tmp/exp-raw/` or on a VM under `/var/lib/factory-exp/raw/`, and are deleted when the experiment's results pull request merges. Nothing is saved on Anoop's laptop, which is stateless by intent; SSH from it is fine:
  - Dashboard figures: Anoop copies the rows from the browser page into a file in the Codespace, or pastes a report's download link into the Codespace terminal, which fetches it.
  - The `stat` loop runs over his laptop's SSH but writes onto VM-A: `ssh exe.dev stat --json | ssh <VM-A> 'cat >> …'`.
  - VM-B's samples reach VM-A the same way, streamed between two SSH sessions. Only `emit.py` output leaves a VM, and Anoop pastes it into the Codespace.
- **Temporal.** No separate namespace or trial credentials. The workers use the project VMs' worker key. The Codespace observer (`exp7/observe`, run by Anoop) uses the same key, which it fetches at start with Anoop's own Infisical login and holds only in memory.

### Calendar

| When (2026–27) | What | Who |
| --- | --- | --- |
| Dec 17–19 | Cross-lab review and this revision; Anoop accepts the estimate and records EXP7's cap | Anoop |
| Dec 19–21 | Pull request 1: `lib/`, EXP1 scripts and the CI step | Agent writes; Anoop reviews and merges |
| Dec 21, one sitting | Confirm EXP1's provider limits and the Copilot billing check; build VM-A, VM-B and VM-C; deadline stub test on VM-A | Anoop |
| Dec 22, Pacific morning | EXP1 Cursor part: one run, the first-run check, then five runs | Anoop |
| Dec 22–23 | Cursor figures captured into the Codespace and matched | Anoop captures; agent matches |
| UTC day Dec 23 | EXP1 Copilot day A; telemetry permissions probe | Anoop |
| UTC day Dec 24 | EXP1 Copilot day B | Anoop |
| Dec 24–27 | Pull request 2: EXP6 scripts | Agent |
| Dec 26 and 27 | GitHub's AI usage report for days A and B, read twice a day apart; EXP1 results pull request | Anoop; agent |
| Dec 28 | EXP6 run session, about 1.5 h [a] | Anoop |
| Dec 29 | EXP6 results pull request | Agent |
| Dec 22–Jan 1 | Pull requests 3 and 4: the EXP7 spike, VM tools, observer and scenario drivers | Agent |
| Dec 30 | Latest date for EXP1's Cursor part. If it slips past this, Anoop decides on Jan 2 without it, and the results say so | |
| Jan 2 | Anoop's Cursor plan decision, fed by EXP1's Cursor figures. From here the coding agent uses Composer 2.5 | Anoop |
| Jan 3 | EXP7 setup (E7.1, E7.4) and the happy-path run | Anoop |
| Jan 4–9 | EXP7 trials, M1 to M8 | Anoop, attended |
| After Jan 5 | Follow-up: record the Cursor plan Anoop keeps (included usage, reset date, top-up settings) | Anoop; agent |
| Jan 9–12 | EXP7 results pull request, then the Gate A records | Agent; Anoop |
| After Gate A | Teardown: revoke the three VMs' client secrets (`factory/vm/REVOCATION.md`) and delete the VMs; one pull request deletes `experiments/` and its CI step | Anoop; agent |

Notes on the calendar:

- The UTC days matter because GitHub's AI usage report is per UTC day and per model [p]. UTC day Dec 23 runs from 4 PM Pacific on Dec 22 to 4 PM Pacific on Dec 23.
- During the Cursor runs on Dec 22, no Cursor agent or chat is active in this Codespace or anywhere else, so pull request 3's work pauses for that morning.
- Decision: EXP7's two code pull requests are written by Jan 1, on Claude Opus 5.5 from Ultra's pool. From Jan 2, all coding-agent work uses Composer 2.5. Reason: the Ultra budget exception in `factory/README.md` ends on Jan 5, 2027. Composer 2.5 is a first-party model, drawn from the included pool on both the legacy plans and The X Subscription [p].

### What each experiment needs first

| Experiment | VMs | Accounts and settings | Secrets (Infisical path and name only) |
| --- | --- | --- | --- |
| EXP1 | VM-A, built and accepted. The Cursor part needs none | Provider limits confirmed by Anoop (see Limits); the Cursor CLI in the Codespace at a pinned version, in an isolated home, signed in there by Anoop with a device code | `lab-dev/dev` `COPILOT_GITHUB_TOKEN`, more than 7 days [a] from its 90-day [p] expiry; VM-A's own project-vms client secret, created in Infisical and pasted into bootstrap, never stored in the repo |
| EXP6 | VM-A and VM-B, both accepted; VM-C and any other VM in the pool paused | Anoop's exe.dev SSH access from his laptop, for `ssh exe.dev stat` | `lab-dev/dev` `COPILOT_GITHUB_TOKEN`; VM-B's own client secret |
| EXP7 | VM-C as the control stand-in; VM-A for the step worker; VM-B for M8's load | The Temporal Cloud namespace from step 3, with free-credit headroom confirmed at E7.1; Anoop's Infisical login in the Codespace for the observer | `lab-dev/dev`: the project VMs' Temporal worker key (named in pull request 3), and beside it the namespace and endpoint (suggested `TEMPORAL_NAMESPACE`, `TEMPORAL_ADDRESS` [a]), which identify the account and so are not committed. VM-C's own client secret. No `factory-control` key is used |

- Each VM is built by the same three steps: exe.dev's first-boot setup script, which clones the repo and runs `factory/vm/provision`; then `factory/vm/bootstrap`; then the stock `factory/vm/acceptance`. Acceptance runs stay exactly as they are, five Copilot runs each.
- Decision: the three builds happen on a UTC day that is not a Copilot measurement day. Reason: each acceptance makes five Copilot runs.
- VM-C's build is the fresh recipe run that supplies Gate A's rebuild evidence (decision 49): first-boot setup, bootstrap and stock acceptance, recorded with its commit and acceptance summary before any experiment change touches VM-C.

## Limits

**1. Attended (N4).** Anoop starts every run himself, from his laptop's SSH or the Codespace terminal, and watches it. There is no terminal check, typed confirmation or session machinery.

**2. Provider limits, confirmed once per experiment.** At the start of each experiment Anoop confirms the limits and the run log records one line saying he did:

- the GitHub AI credits budget of $60 with stop usage [p, part 5];
- Cursor on-demand usage at $0 [p, part 5], so an empty pool stops work rather than billing;
- the exe.dev pool fixed at 2 vCPU [p];
- for EXP7, the Temporal free-credit headroom (E7.1). Temporal has no provider cap; its bound is the per-workflow execution timeout below.

**3. A deadline the agent unit enforces.** Every agent run has a deadline that holds even if the launcher, the script or the worker dies:

- **Copilot runs on a VM.** `exp1/copilot-run` and `exp6/load` run as root through Anoop's `sudo`. Before each run, `lib/deadline` writes `/run/systemd/system/factory-agent@<run-id>.service.d/zz-exp.conf` with `RuntimeMaxSec` (and the pinned model, see EXP1), runs `systemctl daemon-reload`, then starts `agent-launch` as `factory-worker`. The file name sorts after `limits.conf`, so it replaces the 4-hour backstop for that run only. When the deadline fires, systemd stops the whole unit (`KillMode=control-group`). The drop-in is removed after the run; a leftover one names a run ID that cannot be reused.
- Decision: a root-written drop-in, not a property set at launch. Reason: polkit lets `factory-worker` start, stop and reset agent units and nothing else (decision 29), so `agent-launch` cannot set unit properties, and the recipe does not change for a spike.
- **Stub agents in EXP7.** The stub drop-in on VM-A sets `RuntimeMaxSec=30min` [a] for every instance, so the step worker's launches are bounded without root.
- **Cursor runs in the Codespace.** There is no systemd unit there. `exp1/cursor-run` puts `timeout --kill-after=30s` in its own session as the CLI's direct parent, so nothing between them can die and leave the CLI running. The CLI has its tools disabled, so a run can only make model requests from the included pool.
- **EXP7 workflows.** Each scenario's workflow has a 75-minute [a] execution timeout, so the service closes it even if every script dies.
- Acceptance runs keep the recipe's own 4-hour backstop.

| Run | Likely | Deadline | Reason |
| --- | --- | --- | --- |
| Tiny agent run (both CLIs) | 2 min [a] | 10 min [a] | 5× the likely time, the C3 multiple |
| Copilot multi-turn run | 3 min [a] | 15 min [a] | 5× likely |
| Cancelled Copilot run | 1 min [a] | 5 min [a] | The script cancels it after the first request; the deadline catches a cancel that fails |
| EXP6 edit run | 4 min [a] | 20 min [a] | 5× likely |
| EXP6 build-and-test burst | 3 min cold [a] | 15 min [a] | `timeout` as `factory-worker`; no agent and no model spend |
| Stub agent (EXP7) | 20 min longest [a] | 30 min [a] | Stubs spend nothing; the bound only stops a stray unit |
| EXP7 scenario workflow | 50 min longest (M4) [a] | 75 min [a] | Workflow execution timeout, enforced by the service |

**The deadline stub test.** It runs once on VM-A, on Dec 21, before any EXP1 Copilot run:

1. `lib/stub-unit install` installs the stub drop-in, and `lib/deadline` sets a 2-minute [a] deadline for one run.
2. A stub that would run 10 minutes is started through `agent-launch`.
3. At 30 s [a], `lib/deadline-test` sends SIGKILL to the launcher, so its cleanup trap never runs.
4. The test passes when the unit stops with `Result=timeout` within 15 s [a] of its deadline and the unit's cgroup is gone or shows `populated 0`.
5. `lib/stub-unit remove` restores the stock unit, and the test confirms with `systemctl show` that `ExecStart` is `agent-run` again.

**4. The 5× stop and the 20% report (C3, C6), from a plain run log.**

- `lib/runlog.py` appends one line per run (step ID, start, end, elapsed, credits from the root span or `unreported`, deadline hit or not). It prints a summary line for each session: credits so far, elapsed, and step IDs done out of the experiment's planned list in this plan.
- Anoop reads that line against the likely figures under Estimate. At 5× likely, on credits or time, he stops the experiment. When spend or time first reaches the likely figure with under 20% of the planned steps done, he stops it and opens a decision issue in the private control repo, as the Meta-plan asks.
- Coding work is checked the same way: at each pull request Anoop compares Cursor's usage page with the likely list price below.
- There are no ledgers, reservations, progress files, limits files or CI budget tests.

**5. Usage a harness did not report.** It is recorded as zero with an `unreported` flag and never estimated. An estimated figure may appear only in a separate column, labelled estimated, and is never added to measured totals. Where live dollars cannot be trusted (Cursor always; Copilot within a run), the deadline is the stop.

## EXP1: usage per run by billing channel

### What the documentation says (read Dec 17, 2026)

**Copilot CLI.**

- Each run writes a root `invoke_agent` span with token totals and `github.copilot.nano_aiu`, which counts AI units at 10^9 nano AI units per unit [p]. Each model request writes a `chat` span with that turn's tokens and AI units [p].
- Sub-agents write their own `invoke_agent` spans, nested under the root [p]. The root is the `invoke_agent` span with no parent span ID. GitHub says to read AI units from the root only, because summing across spans double-counts [p].
- `github.copilot.cost` is a billing multiplier, not money [p].
- GitHub's AI usage page and report give credits and tokens per UTC day and per model, not per request [p]. A run therefore matches the report only on a day when nothing else used Copilot (completions are not billed in credits [p]).
- The reference does not say whether one AI unit equals one AI credit.

**Cursor CLI.**

- Cursor's documentation now presents the CLI as the `grok` command. Its headless mode takes `-p` with `--output-format json` or `streaming-json`; the documented output has no usage fields [p].
- Usage is in the usage dashboard: "check your usage dashboard for request-level cost details" [p].
- Neither the dashboard events nor the CLI output carry our run ID, so runs are matched by time window.
- EXP1 measures on Ultra only. Whether the plan Anoop keeps after Jan 5 reports usage the same way or offers the same models is not inferred from it; that is checked when the Cursor adapter is built (EXP3).

### Steps

| Step | What | Where; who |
| --- | --- | --- |
| E1.1 | Record the documentation findings above in `results/exp1-docs.md` | Codespace; agent |
| E1.2 | Preflight, before any Copilot measurement. Anoop confirms the provider limits, then does the Copilot billing check (check b): plan, monthly or annual billing, the billing basis (AI credits or requests), from which date credits apply, and whether the AI usage page shows AI credits | GitHub settings; Anoop |
| E1.3 | Deadline stub test on VM-A (Limits) | VM-A; Anoop |
| E1.4 | Cursor part: six runs with `exp1/cursor-run`, the first followed by the first-run check (details below); figures captured into the Codespace and matched | Codespace; Anoop runs and captures, agent matches |
| E1.5 | Copilot day A: five tiny runs and one multi-turn run (check c) | VM-A; Anoop |
| E1.6 | Telemetry permissions probe (check d): no agent, no token | VM-A; Anoop |
| E1.7 | Copilot day B: three runs cancelled after a confirmed dispatch, and nothing else (check a) | VM-A; Anoop |
| E1.8 | Report comparison: Anoop reads GitHub's AI usage report for days A and B twice, a day apart, into the Codespace. `exp1/match-copilot` compares the settled figures per resolved model with the runs' root spans, and tests whether one AI unit equals one AI credit | Codespace; Anoop reads, agent matches |
| E1.9 | `results/exp1.md`: per-run figures, pass or fail per channel, and the proposed initial price parameters | Codespace; agent |
| E1.10 | Follow-up after Jan 5: record the Cursor plan Anoop keeps (included usage, reset date, top-up settings), without carrying EXP1's reporting or model findings over to it | Codespace; Anoop and agent |

Details of the billing check (E1.2), for the price table (part 13):

- GitHub's documentation says individual plans now bill in AI credits, except annual Pro and Pro+ subscribers who are still on request-based billing [p]. If Anoop's plan is still request-based, the Copilot comparison is in requests, and the results say so.
- The price table then needs, per model:
  - input, cached input, cache write and output prices;
  - $0.01 per credit [p];
  - 1,500 included credits a month, 1,000 base and 500 flex [p], resetting at 00:00 UTC on the 1st [p];
  - overflow at $0.01 a credit [p];
  - a note that the flex allotment can change [p].

Details of the Cursor part (E1.4):

- **Pinned and isolated.** Cursor's documented installer puts the CLI into the Codespace user's home at a pinned version, recorded in pull request 1. `cursor-run` refuses to start if `grok --version` differs, and auto-update is off in the isolated config.
  - Each run starts under `env -i` with only `PATH`, and with `HOME` and the XDG directories set to an isolated home in `/tmp/exp1-cursor/`. Anoop's login lives there and nowhere else.
  - So the run gets no API keys, no `GITHUB_TOKEN`, no user rules, MCP servers or tool grants inherited from Anoop's setup, and no project `.cursor/`: each run works in an empty `/tmp` directory.
  - The isolated config denies every tool, and no auto-approve flag is passed.
  - When EXP1 ends, Anoop logs out and the CLI and the isolated home are removed.
- **Runs.** Three runs use a first-party model (Composer 2.5) and three a third-party model (Claude Sonnet 5.5), each chosen by name with the CLI's model option, five minutes apart [a], in the Pacific morning of Dec 22.
- **First-run check.** After the first Composer run, Anoop waits for its event on the dashboard (up to 1 h [a]) and records:
  - whether the debit came from the Ultra included pool, not on-demand;
  - the model the event names;
  - which usage fields the event and the CLI's JSON carry.

  If the debit is not from the included pool, or the model is not the one requested, the Cursor part stops there and the results say so.
- **Recording.** `cursor-run` records each run's start and end in UTC and any usage fields in the CLI's JSON output. If there are none, it records zero with the `unreported` flag.
- **Capture.** If the dashboard has an export, Anoop fetches it into the Codespace. If not, he copies the window's rows from the page, or records the included pool's remaining figure before and after each run (pool deltas).
- **Matching.** `exp1/match-cursor` assigns events to runs by time window. It rejects every ambiguous match rather than splitting it: an event inside two windows, a window holding events of an unexpected model or more events than requests made, or a pool delta that spans other use. A rejected run counts as unmatched.

Details of Copilot day A (E1.5):

- **Pinned.** The CLI is the recipe's pinned 1.0.125 [m, `flake.nix`], recorded per run. The model is pinned to Claude Sonnet 5.5 through each run's drop-in, which `lib/deadline` writes. The root span's response model is checked on every run; a run on any other model is excluded and flagged.
- **Tiny runs.** Five runs of the tiny task, two minutes apart [a].
- **Multi-turn run (check c).** One run of the multi-turn task, with `exp1/telemetry-watch` recording when each span line arrives, to see whether `chat` spans appear during the run. `exp1/telemetry-fields` then lists the attributes each span kind carries, compared with GitHub's reference, and tells the root `invoke_agent` span from nested ones by its missing parent span ID.
- **No other Copilot use.** Anoop uses no Copilot chat, CLI, cloud agent or code review on that UTC day.

Details of the permissions probe (E1.6, check d). `exp1/telemetry-perms`, as root:

1. creates two synthetic telemetry files in `/var/lib/factory-telemetry`, owned and moded as a run's file would be (one standing for "this run", one for "another run");
2. as `factory-agent` (`runuser`), tries to append to, replace and delete each file, and to create a new file in the directory;
3. reports each result through `emit.py`, then removes the files.

No agent runs and no token is staged.

Details of Copilot day B (E1.7):

- Three runs of the multi-turn task, all cancelled at the same point: 5 s [a] after the first evidence that a model request was dispatched and answered. That evidence is the first `chat` span, if check c shows they arrive during a run, or otherwise the first tool call in the run's log.
- A run with no such evidence within 2 min [a] is recorded as not dispatched and left out of check a.

Decision: both channels run the same tiny task, the acceptance smoke prompt "Reply with exactly one word: pineapple". Reason: the Cursor runs have tools disabled because they run in Anoop's Codespace, which holds his GitHub credentials, and the same prompt on Copilot keeps the two channels comparable.

Decision: the multi-turn task is "Run the shell command `sleep 20`, five times, one command at a time, then reply DONE". Reason: about six model requests [a] spread over about two minutes [a] show whether `chat` spans land in the file before the run ends, at little cost. It is used only for check c and the cancels, not as load.

### Scripts

| Script | One line |
| --- | --- |
| `lib/emit.py`, `lib/runlog.py`, `lib/deadline`, `lib/stub-agent`, `lib/stub-unit`, `lib/deadline-test` | As in Layout and Limits |
| `exp1/copilot-run` | As root: writes the run's drop-in, runs `agent-launch` as `factory-worker`, optionally cancels after a confirmed dispatch, logs the root span's figures, removes the drop-in |
| `exp1/telemetry-watch` | Polls a run's telemetry file every 2 s [a] and logs each span line's arrival time and name |
| `exp1/telemetry-fields` | Lists attribute names and usage values per span kind, root and nested apart |
| `exp1/telemetry-perms` | As root: the synthetic-file probe of check d |
| `exp1/cursor-run` | In the Codespace: the pinned CLI, isolated and tool-less, under `timeout`; records times and any usage fields |
| `exp1/match-cursor` | Assigns captured Cursor events or pool deltas to runs by window; rejects ambiguous matches |
| `exp1/match-copilot` | Compares settled daily report rows with root spans per resolved model |
| `exp1/prompts/` | The tiny and multi-turn prompts |
| `tests/test_match.py` | Synthetic cases: ambiguous windows rejected, residuals never allocated, tolerances from the report's precision |

### Checks a to d

| Check | What it settles | EXP1 step |
| --- | --- | --- |
| a | A cancelled Copilot run on a project VM reported 53k input tokens [m] and 2.66 credits [m]. Does such a figure match GitHub's report, so the factory can trust cancel figures? Also, which spans a cancelled run's file holds | E1.7, then E1.8 |
| b | The billing basis that applies to Anoop's plan, and what the price table needs | E1.2, used in E1.9 |
| c | Which fields the `chat` spans and the root `invoke_agent` span carry, and whether `chat` spans arrive during the run (decision 31) | E1.5 |
| d | Whether the agent's user can modify telemetry files. The recipe makes `/var/lib/factory-telemetry` `factory-agent:factory-worker 2750` [p, `tmpfiles.d/factory.conf`]; the probe tests it as that user | E1.6 |

### Pass or fail

EXP1 passes when each channel gives a per-run figure, or a daily total that can be matched to runs (Meta-plan):

- **Copilot passes** when every run's root span gives AI units. For each measured UTC day and each resolved model, the settled report's credits and tokens must equal the sum of that day's root spans within the report's precision: half of its last displayed digit for each row compared [a].
  - The report is settled when two reads a day apart agree.
  - Day totals are labelled as day totals. A residual between the report and the runs is reported as unexplained; it is never spread over runs.
  - Also recorded: whether `chat` spans arrive during the run, and whether one AI unit equals one credit.
- **Cursor passes**, per model, when the first-run check confirms an included-pool debit on the requested model and all three runs match without ambiguity. If the CLI reports per-run tokens, they must agree with the matched events within 5% [a].
- **Cancel figures are trusted** only if day B's settled report matches the dispatched cancelled runs by the Copilot rule.

### Failure branch

- A channel without attributable usage runs under an elapsed-time ceiling, with its usage recorded as zero and flagged. Its cost is reconciled from the dashboard each day and kept in a separate estimated column.
- If cancel figures do not match, the factory prices cancelled Copilot runs from the daily reconciliation, not from the file.
- If `chat` spans arrive only at the end, elapsed time is the clock during a step (decision 31).

## EXP6: pool capacity

### Steps

| Step | What | Where; who |
| --- | --- | --- |
| E6.1 | Anoop confirms the provider limits, pauses VM-C and any other VM in the pool, and confirms with `ssh exe.dev ls` that only VM-A and VM-B run | Laptop SSH; Anoop |
| E6.2 | On both VMs, as root: a source copy of smart-writer-v2 at the recorded commit for each cycle, writable by `factory-agent`, and an empty build area for `factory-worker` | VM-A, VM-B; Anoop |
| E6.3 | Phase 0: 5 min [a] idle baseline, with the sampler on both VMs and the `stat` relay writing onto VM-A | Both VMs; Anoop |
| E6.4 | Phase 1: VM-A alone runs three cycles of `exp6/load` | VM-A; Anoop |
| E6.5 | Phase 2: both VMs run three cycles each, started together | Both VMs; Anoop |
| E6.6 | VM-B's samples streamed to VM-A; `exp6/summarize` on VM-A writes the summary through `emit.py`; Anoop pastes it into the Codespace; `results/exp6.md` | VM-A, Codespace; Anoop, agent |

Each phase runs once. An inconclusive result goes to Anoop; it is not rerun on the agent's initiative.

**The load.** Each cycle is one bounded task: an edit, then a build and the tests:

- **Edit.** One Copilot run through `agent-launch`, with its deadline. The prompt asks for a small, fixed edit in named files of the cycle's source copy (for example, add type hints to two named functions), then the reply DONE. It spends real model requests on reading and editing code.
- **Build and test.** As `factory-worker`: copy the edited tree into the build area, then `uv sync --locked`, then `uv run pytest tests/unit tests/contract`. The first cycle on each VM in each phase builds cold, with an empty uv cache and no environment; the rest are warm. Each part logs its start and end.
- Decision: the agent edits and `factory-worker` builds. Reason: the egress fence gives `factory-agent` no package registry (decision 46), and in the factory the evidence checks run outside the agent, as here.
- Decision: smart-writer-v2 is the build. Reason: it is the first real project (step 10). Its unit and contract tests need no service or secret.

### Scripts

| Script | One line |
| --- | --- |
| `exp6/load` | As root: for each cycle, the edit run through `lib/deadline` and `agent-launch`, then the build-and-test burst as `factory-worker` under `timeout`; logs every start and end |
| `exp6/sample` | Every 5 s [a]: CPU busy and steal from `/proc/stat`; CPU, memory and IO pressure from `/proc/pressure`; run-queue wait from `/proc/schedstat`; load average; CPU use of `factory_agents.slice` and of the burst |
| `exp6/stat-relay.txt` | The one-line loop Anoop pastes into his laptop's terminal: `ssh exe.dev stat --json` every 60 s [a], piped onto VM-A |
| `exp6/summarize` | On VM-A: merges both VMs' samples, the load logs and the `stat` file by time; applies the rule below; writes through `emit.py` |
| `tests/test_summarize.py` | Synthetic samples: the saturation rule, and gaps giving inconclusive |

### Pass or fail

The Meta-plan's rule is "no sustained saturation of the 2 vCPU pool". Here it is made concrete with thresholds [a]. Saturation is sustained when any of these lasts 5 consecutive minutes in phase 2:

- pool CPU use at or above 90% of 2 vCPU;
- CPU steal above 20% on either VM;
- CPU pressure (`some avg60`) above 50% on either VM.

Reported beside that rule, as evidence that phase 2 tested contention:

- **Real overlap.** The minutes during which both VMs ran a build-and-test burst at once, from the load logs.
- **Build slowdown.** Phase 2 burst durations against phase 1, cold and warm apart.
- **Queue latency.** Run-queue wait per burst and CPU pressure totals.

The result is **inconclusive**, not a pass, if any VM's samples have a gap over 15 s [a], the `stat` file has a gap over 2 min [a], or the bursts overlapped for under 5 min [a].

### Failure branch

Sustained saturation meets the revisit trigger, and the choice is Anoop's, because factory credentials cannot resize the pool:

- move to a 4 vCPU pool, about $35 a month (Anoop's figure, [a]);
- or set projects executing at once to 1 (decisions 18, 32).

## EXP7: confirm the engine baseline (Temporal Cloud)

### What the spike builds

- **Workflows.** A Parent workflow, and a Task child with a capped review loop (stub reviewer that never approves; cap 3 [a]; ends with a stub adjudicator step). A decision wait woken by a signal, with a reminder shortened to 3 min [a] (it stands in for 12 h). A v2 variant of the Task child for M6.
- **Steps on VM-A.**
  - `agent_step`, which runs `lib/stub-agent` inside the real `factory-agent@<run-id>.service`, through `agent-launch`, with the fence and the Lost contact guard. It heartbeats with the last committed phase.
  - **Phases are committed inside the running step.** The stub works in a git repository at `/var/lib/factory-exp/exp7/work`, owned by `factory-agent`. At start it discards any uncommitted change and resumes after the last committed phase. Each phase writes its effect and commits it, with the step ID and attempt in the message. There is no separate checkpoint step.
  - `short_step`, a 1-minute [a] step whose effect is one appended, fsynced line in `factory-worker`'s effects log, keyed by step ID and attempt.
  - `cleanup_agent`, which stops a step's unit and confirms its cgroup is empty.
- **Steps on VM-C** (the control stand-in): `load_settings`, `remind` (writes a local log line, nothing external) and `claim_capacity` (a stub that answers "full" a set number of times).
- **Workers: the three the design plans.** A workflow worker on VM-C under Worker Versioning, with pinned behaviour and deployment versions v1 and v2. A control step worker on VM-C. A project step worker on VM-A, on the queue `step.exp7.v1`, later `step.exp7.v2`. Each runs as a transient systemd service with automatic restart, as `factory-worker`.
- **`exp7/check-effects`, run as root**, checks effects independently of the launcher and the workers. It reads the work repository's commits, the effects log and the agent units' journal, and reports each phase or step effect with its attempt, any repeats, and any overlap between units of one step.

**Settings** live in `exp7/settings.yaml` and are drawn from the design or assumed:

- heartbeat timeout 5 min (decision 29);
- reachability check every 60 s, and the agent stopped after 4 min without an answer (decision 29);
- step start-to-close 30 min [a];
- Schedule-To-Start 2 min [a], except where a scenario sets it longer than its outage;
- at most 3 attempts per step [a], except where a scenario turns retry off.

**Decisions on how the spike is built.**

- Decision: on VM-A only, after EXP1 and EXP6 are finished there, `lib/stub-unit install` puts `/etc/systemd/system/factory-agent@.service.d/zz-exp7-stub.conf` in place. It points `ExecStart` at `lib/stub-agent`, resets `LoadCredential` so that only the prompt credential is loaded, and sets the 30-minute deadline. Reason: EXP7 needs stub agents in the agent's own unit (M4), polkit stops `factory-worker` from starting any other unit, and the Copilot credential must not enter a stub's unit.
  - `lib/stub-unit verify` uses `systemctl show` to check that user, slice, limits, the egress `Requires` and `BindsTo`, and the fence's `ExecStartPre` are unchanged, and that `LoadCredential` lists only the prompt. The stub also exits at once if a Copilot credential file is present.
  - `agent_step` refuses to launch unless `ExecStart` is the stub, so a lost drop-in can never turn a stub prompt into a Copilot run.
  - `agent-launch` still reads and stages the token in `factory-worker`'s 0700 directory and deletes it after start, as for every run; the stub's unit never loads it.
  - Provision is not re-run on VM-A while the stub is installed, and the VM is deleted after Gate A.
- Decision: VM-C keeps its stock acceptance, whose five Copilot runs are harmless. Then `exp7/role control` masks `factory-agent@.service`, and a refusal check confirms the mask: `sudo -u factory-worker systemctl start factory-agent@refusal-check.service` must fail, without staging any token. The worker scripts refuse to start a project step worker on VM-C. Reason: no agent ever runs on the control VM, and the stand-in must enforce that in code.
- Decision: each worker's wrapper reads the Temporal key, namespace and endpoint from Infisical at start, as `factory-worker` with the VM's identity, and passes them to Python on standard input. They never go on a command line, in a unit property or into a file outside `factory-worker`'s 0700 home. Reason: unit properties and command lines are readable by every user on the VM.
- Decision: no custom search attributes. Reason: they serve factory-scale dashboards; EXP7 times finding a stuck run with Temporal's default workflow list instead.

**Patterns built into the spike.**

- **Replay fixtures (decision 35's replay tests).**
  - After each scenario passes, `exp7/observe` exports its history through `emit.py`'s fixture allowlist as `fixtures/<scenario>@<git-sha>.json`. The SHA is the commit that the VM workers ran from `/opt/factory-exp`.
  - `tests/test_replay.py` replays each fixture against the spike's workflow code at the commit that recorded it. It fetches that commit and loads `exp7/spike/` from it, so a v1 history is never replayed against v2 code.
  - A fixture manifest, `fixtures/MANIFEST.yaml`, lists the fixture for each scenario and version. It is required in the EXP7 results pull request for Gate A, not in the first pull request.
- **Settings read once inside a step.** Configuration (settings, caps, spend limits) is read only by the `load_settings` step and passed into the workflow; workflow code never reads it, and Temporal's sandbox blocks file access there. `tests/test_settings_pinned.py` checks this across a restart in Temporal's test environment: it starts a run, changes `settings.yaml`, replaces the worker, and checks that the run still uses the settings it recorded.
- **Waits are workflow timers.** Waiting for capacity or a decision is a durable timer, not a failing, retrying step. `claim_capacity` answering "full" leads to a timer backing off from 1 to 2 min [a], never to a step failure (M5).
- **Cleanup survives the cancel and re-raises it.** On cancellation, the workflow runs `cleanup_agent` in a detached cancellation scope: in Python, the cleanup step is awaited under `asyncio.shield` after catching the cancellation. Afterwards the workflow re-raises the cancellation, so the run closes as cancelled. After 3 failed tries [a] the cleanup fails with "cleanup handed off" in the history; the unit's deadline still stops the agent (M4).
- **Record-only receipts are not built.** Before any external call, a durable receipt with a deterministic operation ID is written, and an ambiguous answer goes to a reconciling state rather than a blind retry. EXP7 makes no external calls, so this is noted for Gate A as the shape for step 8's merges, deploys and decision issues.
- **Tests in Temporal's test environment** are kept only where they save debugging against the real service: the capped loop and adjudicator, the reminder and signal dedupe (time skipping saves the waits), the detached cleanup with mocked steps, and the settings test. Everything else is tested by the trials.

### Steps

| Step | What | Where; who |
| --- | --- | --- |
| E7.1 | Anoop confirms the provider limits, the Temporal free credits' expiry and headroom (once, for all of EXP7), and the `lab-dev/dev` names | Temporal UI, Infisical; Anoop |
| E7.2 | Pull request 3: workflows, steps, workers, settings, and the test-environment tests | Codespace; agent |
| E7.3 | Pull request 4: VM tools, `exp7/observe`, `exp7/check-effects` and the scenario drivers | Codespace; agent |
| E7.4 | VM-C: `exp7/role control`, the refusal check, then the workflow worker and the control step worker. VM-A: `lib/stub-unit install` and `verify`, then the project step worker | VMs; Anoop |
| E7.5 | One happy-path run end to end, with a 2-minute [a] stub agent | VMs; Anoop |
| E7.6 | M1 to M6 and M8 in order, then M7 from the usage page and all histories | VMs, Codespace; Anoop |
| E7.7 | Fixtures and manifest; replay tests green in CI; `results/exp7.md` and `results/exp7-protocol.md`, which holds the detailed workflow runtime protocol and replay-test pattern | Codespace; agent |

A timing-sensitive trial is rerun once, only if its result is ambiguous.

### Scripts

| Script | One line |
| --- | --- |
| `exp7/spike/workflows.py` | Parent, the Task child with its capped loop, the decision wait with the reminder, and the v2 Task child |
| `exp7/spike/activities.py` | `load_settings`, `agent_step` (fence, launch, Lost contact guard, heartbeats, hold point), `short_step`, `remind`, `claim_capacity`, `cleanup_agent` |
| `exp7/spike/workers.py` | The workflow worker with Worker Versioning, the control step worker, and the project step worker on a version-named queue |
| `exp7/role` | As root: marks a VM as control or project; on control, masks the agent unit |
| `exp7/worker-service` | As root: starts or stops a worker as a transient service with automatic restart, as `factory-worker`, fetching its secrets at start |
| `exp7/fault` | As root: `kill` (SIGKILL), `freeze` (SIGSTOP) and `down` (stop without restart) for a worker; `hold` to make `agent_step` wait after its last effect; `netcut <minutes>` drops `factory-worker`'s traffic to Temporal (port 7233), established connections included, and restores it on a root timer; `mark` prints a UTC timestamp |
| `exp7/observe` | In the Codespace, run by Anoop: histories, pending steps with their last recorded heartbeat, task-queue pollers, and workflows described by ID; exports fixtures |
| `exp7/check-effects` | As root on VM-A: effects and units per step, independent of the launcher |
| `exp7/scenario` | Starts a scenario's runs, records their workflow and run IDs, prints the fault command at the injection point, collects evidence and applies the pass rule |
| `exp7/count-actions` | Counts billable actions per history, by kind (M7) |
| `exp7/set-version` | Sets the current worker deployment version, reports drain status, and upgrades VM-A's step worker only when the known runs are closed |
| `tests/test_workflows.py`, `tests/test_settings_pinned.py`, `tests/test_replay.py` | The kept test-environment tests and replay, in CI |

`agent_step`'s run ID is built from the workflow ID, the step name, the loop iteration and the attempt, so it is stable on replay (runtime rule 2) and matches `agent-launch`'s run-ID rule.

Before launching, the step's fence stops every earlier attempt's unit for the same step and confirms its cgroup is empty. This is the retry fencing that the Build Plan's design-review findings ask for, including the case where the worker died with the agent still alive.

### M1: the project VM's worker killed mid-step

- **Fault and how.** A 20-minute [a] agent step of 20 one-minute phases. Two trials [a]:
  - **Mid-phase.** When a phase has started but not committed, about 5 min [a] in, `exp7/fault kill step-worker` on VM-A. systemd restarts the worker, and the agent unit keeps running, because it is a separate unit.
  - **After the last effect.** With `exp7/fault hold` set, `agent_step` waits after the stub's last commit and before returning. Then the worker is killed, so Temporal never records the completion.
- **Evidence.** The history: attempts, the heartbeat time-out, a single completion. From `check-effects`: every phase's commits with their attempt, any repeats, and the agent units' start and stop times.
- **Pass rule.**
  - The step completes exactly once.
  - No two agent units for the step are active at the same moment.
  - Each retry's first phase is the one after the last commit, with any uncommitted partial phase discarded.
  - No completed effect is repeated. In the second trial the retry commits nothing.
  - No `factory-agent` process remains.

### M2: the control stand-in's worker killed mid-workflow

- **Fault and how.** One trial with two kills [a], on a run of short steps:
  - **An in-flight workflow task.** `exp7/fault freeze workflow-worker` on VM-C. A signal then makes Temporal hand a workflow task to the frozen worker. When `exp7/observe` shows that task started with no completion, `exp7/fault kill workflow-worker`; systemd restarts it.
  - **Just after a step completes.** When `exp7/observe` shows a `short_step`'s completion recorded, the worker is killed before the next workflow task completes.
- **Evidence.** The history: the started workflow task timed out and was redone by the new worker; the completed step's result appears as input to the next step. From `check-effects`: each step's effect lines.
- **Pass rule.** The run completes. The new worker uses the completed step's recorded result. That step is not scheduled again and its effect appears once.

### M3: the control stand-in down during a long step

- **Deadline probe.** The step's start-to-close timeout is 8 min [a] while the stub runs 20 min [a], with automatic retry off (one attempt).
  1. At 3 min [a] Anoop pauses VM-C with exe.dev's stop command.
  2. The pause is verified from outside VM-C: `ssh exe.dev ls` shows it stopped, and `exp7/observe` shows no VM-C pollers on its queues.
  3. Before resuming VM-C, Anoop reads from the Codespace with `exp7/observe` the step's recorded start-to-close time-out, and checks it against the step's start plus 8 min.
  4. He checks on VM-A that the step learned it timed out (cancellation details show `timed_out`), stopped the agent, and left the unit's cgroup empty.
  5. Then he resumes VM-C, at about 12 min [a].
- **Recovery policy, a separate trial.** A 4-minute [a] start-to-close timeout on an 8-minute stub, with VM-C paused from minute 2 to 6 [a]. After the resume, the workflow handles the time-out by its policy and runs the step again. `check-effects` shows the new attempt starting after the last commit, VM-A's earlier unit empty before it, and no repeated effect.
- **Pass rule.** The time-out is recorded within 1 min [a] of its deadline while VM-C was verified paused. The recovery trial resumes from the last commit with no repeat. No agent process is left. Two trials [a].

### M4: network to the project VM cut

- **Fault and how.** During a 20-minute [a] agent step, `exp7/fault netcut 9` on VM-A drops `factory-worker`'s traffic to Temporal, established connections included, and restores itself after 9 min [a].
  - The cut is confirmed at its start: the worker's live connection on port 7233 shows unacknowledged sends and the SDK logs failed calls, while Anoop's SSH session stays up.
  - Schedule-To-Start is set to 15 min [a], longer than the cut, so the retry is not failed as "no worker" while VM-A is cut off.
- **Trials.** Four [a]:
  - Guard on, twice, at different offsets: one cut just after a heartbeat and a successful probe, one about 30 s [a] later in the interval.
  - Guard off, once: does the SDK's own local timeout stop the step? If nothing stops it, the unit's 30-minute deadline does.
  - One control-side cancel during an agent step, with the step's own local stop disabled by a spike flag, so the unit is still live when `cleanup_agent` runs.
- **Evidence.**
  - The guard's log: each probe and the stop time.
  - The service's heartbeat deadline: the last heartbeat it recorded, read from the Codespace with `exp7/observe` during the cut, plus 5 min.
  - `agent-launch`'s summary line and the unit journal.
  - The step's cancellation details and their time.
  - The history: heartbeat time-out, and attempt 2's start after reconnection.
  - From `check-effects`: attempt 2's first phase.
- **Pass rule.**
  - With the guard on, the agent unit stops before the service's heartbeat deadline, in both offset trials.
  - After reconnection, the step is retried from the last commit.
  - Never two agents on one step, and no agent process survives.
  - Recorded for Gate A: whether the SDK's own local timeout fired during the cut, and when (decision 29).
  - The cancel trial passes when `cleanup_agent` stops the still-live unit, confirms its cgroup empty, and the run then closes as cancelled. The unit's deadline (Limits) covers the case where the cleanup cannot run.

### M5: a wait unanswered across a worker restart

- **Reminder.** A run waits for a decision signal, with the reminder at 3 min [a].
  1. At 1 min [a], `exp7/fault down workflow-worker` stops the workflow worker, and it stays down across the timer's expiry until 5 min [a].
  2. After it returns, the same decision signal is sent twice with one request ID, 10 s [a] apart.
  3. The run stays open until a later close signal, so both copies land while it is running.
- **Capacity.** A second run meets `claim_capacity` answering "full" twice.
- **Evidence.**
  - The history: the timer fired while the worker was down, `remind` ran once, and both signals were received.
  - The run's result: its state transitions.
  - VM-C's remind log: its effect lines. The capacity waits appear as timers.
  - Also, the time Anoop takes to find a run described only as "stuck", using Temporal's default workflow list.
- **Pass rule.** One reminder effect, on time once the worker returns. One state transition for the two signals. Capacity waits are timers, with no failed step. Two trials [a].

### M6: a new version deployed with a run in flight

- **Fault and how.** One trial [a]:
  1. Two v1 runs are in flight, with their parent and child workflow and run IDs recorded by `exp7/scenario`: one in an agent step, one waiting on a signal.
  2. v2, a Task child with one extra step, is deployed as a new worker deployment version and made current with `exp7/set-version`.
  3. A new run starts on v2. Its child's step is scheduled on `step.exp7.v2`, which has no worker yet, with Schedule-To-Start 30 min [a].
  4. An early upgrade of VM-A's step worker is attempted, and `exp7/set-version` refuses it, because describing the known v1 runs by ID shows them open.
  5. The waiting v1 run is signalled, and the other finishes its step.
  6. Once both are described closed by ID, the upgrade goes ahead: the v1 step worker stops and the v2 one starts.
- **Evidence.**
  - For parent and child alike: the deployment version on each workflow task, and the task queue on each scheduled step.
  - Temporal's drain status for v1.
  - The step workers' logs.
  - The v2 run's step: scheduled, with no start until the v2 worker started.
- **Pass rule.**
  - Both v1 runs, parents and children, finish on v1, and the new run runs on v2.
  - The early upgrade was refused.
  - The v2 step stayed queued without being dispatched until the project worker was replaced (decision 33).
  - v1's workflow workers stop only after Temporal reports v1 drained.
  - No step runs on another version's queue.
  - Recorded for Gate A: how Worker Versioning behaved.

### M7: monthly cost under $10

- **What is counted.** No fault. Anoop reads Temporal's usage page for the EXP7 days into the Codespace; that is the reference figure. `exp7/count-actions` counts billable actions in every EXP7 history by kind: workflow and child starts, step starts and retries, heartbeats recorded, timers and signals. Its per-step and per-heartbeat-minute rates are scaled to agree with the usage page for the same days.
- **Extrapolation.** The reconciled rates are applied to an assumed month [a]:
  - 30 Feature runs with 10 tasks each;
  - 12 steps per task;
  - 100 agent-hours of steps, with one heartbeat a minute;
  - 1,000 timers and signals.

  This is priced at $50 per million actions [p], plus 10% Developer support [p]. Storage is modelled from the measured history sizes, the open duration per run and the namespace's retention: $0.042 per GB-hour active and $0.00105 per GB-hour retained [p]. The same assumptions with the design's own counts give about 11,000 actions, under $1 a month [a].
- **Pass rule.** The monthly figure is under $10. The history count agrees with the usage page within 20% [a]; past that, the usage page's figure is used and the gap is reported.

### M8: the workers fit the pool next to a build

- **Load.** All three workers run during an M1-shaped 20-minute [a] agent step, without the fault, under EXP6's build load. VM-B runs EXP6's cycle: three Copilot edit runs with build-and-test bursts, the first cold. VM-A runs the same build-and-test bursts beside its step worker; it runs no Copilot edits, because its unit runs the stub. One trial [a].
- **Evidence.** Each worker service's `CPUUsageNSec` and `MemoryCurrent`; schedule-to-start times for workflow tasks and steps from the histories; `exp6/sample` on all three VMs; the `stat` relay; and the bursts' overlap and durations against EXP6's phase 2.
- **Pass rule.** Together, the three workers use under 10% of one vCPU on average and under 300 MB of memory [a]. Schedule-to-start stays under 5 s [a]. The pool shows no sustained saturation by EXP6's rule. Missing samples make the trial inconclusive.

### Trials

| Scenario | Trials [a] | Each, about [a] |
| --- | --- | --- |
| Happy path | 1 | 10 min |
| M1 | 2 | 25 min |
| M2 | 1 | 10 min |
| M3 | 2 | 15 and 10 min |
| M4 | 4 | 25 min, cancel trial 8 min |
| M5 | 2 | 10 and 6 min |
| M6 | 1 | 25 min |
| M8 | 1 | 20 min, with 3 Copilot edit runs on VM-B |
| **Total** | **14** | **about 4 h of trial time** |

### Also recorded

Agent-hours spent, from the run log and Cursor's usage page; the time to find a stuck run (M5); and learning notes on Temporal's idioms. The notes feed the module, activity and worker templates that Implementation Conventions adds after Gate A.

### Fallback

The DBOS fallback is tried only if a must-pass criterion fails and cannot be fixed within EXP7's cap. It then gets its own estimate and a cap Anoop sets when accepting it (decision 34).

## Gate A records

| Record the Build Plan's Gate A asks for | Produced by |
| --- | --- |
| Whether Copilot's `chat` spans arrive during a run (decision 31) | EXP1 E1.5: the multi-turn run with `telemetry-watch`; reported in E1.9 |
| The detailed workflow runtime protocol and replay tests (decision 35) | EXP7 E7.7: `results/exp7-protocol.md`, the fixtures with their manifest, and replay against each recording version green in CI |
| Whether the SDK's local timeout fired during M4's network cut (decision 29) | EXP7 M4, the guard-off trial |
| How Worker Versioning behaved for the control side's workflow workers (decision 33) | EXP7 M6 |
| Initial price parameters | EXP1 E1.9: Copilot's per-model prices and allowance from E1.2, credits per run from E1.5 to E1.8, Cursor's per-request costs from E1.4. EXP7 M7: Temporal's price per action |

Also for Gate A:

- the engine baseline from M1 to M8;
- the pool size and the number of projects executing at once, from EXP6;
- the record-only receipts note for step 8;
- the rebuild evidence: VM-C's fresh recipe build and stock acceptance (decision 49);
- Gate A also decides the layer-1 tool (OpenTofu or Pulumi) for the online services' settings and the control VM; the experiments supply no evidence for it.

## Estimate

### Method

- **Coding agent.** This is the workspace agent writing scripts and results in the Codespace on Cursor, priced at Cursor's list prices [p]:
  - EXP1, EXP6, and EXP7's two code pull requests (to Jan 1): Claude Opus 5.5, from Ultra's included pool.
  - EXP7 from Jan 2 (debugging during the trials, results, protocol, fix rounds): Composer 2.5, first-party, from the included pool of either plan.
  - Per turn, of a context of C tokens: 90% read from cache, 10% written to cache, and 1,500 output tokens [a]. Composer 2.5 publishes no cache-write price, so its writes are priced as input [a].
  - Opus 5.5: $0.078 a turn at C = 70k, $0.091 at 90k, $0.101 at 105k, $0.122 at 135k [a].
  - Composer 2.5: $0.024 a turn at 90k and $0.035 at 135k [a].
  - Agent-hours assume 30 s of agent time per turn [a], plus the experiment agent runs at their likely durations. Stub agents spend nothing and are not counted.
- **Experiment agent runs.**
  - Copilot runs are priced from the measured cancelled run: 53k input tokens [m] for 2.66 credits [m], about 20k tokens a credit [a]. A tiny run is 3 credits [a], a multi-turn run 10 [a], a cancelled run 3 [a], an EXP6 edit run 12 [a], and each acceptance 15 [a]. A credit is $0.01 [p].
  - A Cursor CLI tiny run is 3 requests of 20k context plus 0.5k output each [a], priced uncached, because each run starts in a fresh config and Cursor does not document caching across runs [a]: $0.034 on Composer 2.5 and $0.135 on Claude Sonnet 5.5 [a].
- **Tokens** are the coding agent's (context plus output per turn), plus the experiment runs at about 20k tokens a Copilot credit [a] and 61.5k per Cursor run [a].
- **Pessimistic figures** double the turns and multiply context by 1.5, about 3× likely, as the estimator does while history is thin. Experiment runs are 3× likely in credits and in duration.
- **Stops.** The 5× and 20% stops use the likely figures.

### Table

Each cell gives likely / pessimistic.

| | EXP1 | EXP6 | EXP7 | Total |
| --- | --- | --- | --- | --- |
| Coding model | Opus 5.5 | Opus 5.5 | Opus 5.5 to Jan 1 (560 / 1,120 turns); Composer 2.5 from Jan 2 (320 / 640) | |
| Coding agent turns [a] | 170 / 340 | 110 / 220 | 880 / 1,760 | 1,160 / 2,320 |
| Context per turn [a] | 70k / 105k | 70k / 105k | 90k / 135k | |
| Review rounds [a] | 2 pull requests × 1 / 3 | 1 × 1 / 3 | 3 × 2 / 4 | |
| Experiment agent runs [a] | Copilot 14, Cursor 6 | Copilot 14 | Copilot 8; stubs in 14 trials | Copilot 36, Cursor 6 |
| Copilot credits [a] | 49 / 147 | 123 / 369 | 51 / 153 | 223 / 669 |
| Temporal actions [a] | | | 1,400 / 4,300 | 1,400 / 4,300 |
| Tokens [a] | 13.5M / 40.3M | 10.3M / 30.8M | 81.5M / 243.3M | 105.4M / 314.4M |
| Dollars at list price [a] | $14 / $37 | $10 / $26 | $59 / $160 | $83 / $224 |
| Marginal dollars under Anoop's plans [a] | $0 / $1 | $0 / $4 | $0 / $2 | $0 / $7 |
| Agent-hours [a] | 2.0 / 4.7 | 1.7 / 4.1 | 7.7 / 15.8 | 11.4 / 24.6 |
| Elapsed, calendar days [a] | 9 / 16 | 6 / 12 | 22 / 44 | 25 / 47, overlapping |
| Anoop's hours [a] | 6.25 / 12.5 | 3.5 / 7 | 12 / 24 | 21.75 / 43.5 |

Change from the first draft, per experiment:

- **EXP1:** list price $13 / $35 → $14 / $37; agent-hours 1.8 / 3.7 → 2.0 / 4.7; elapsed 6 / 11 → 9 / 16 days; Anoop's hours 6 / 12 → 6.25 / 12.5. Main cause: the budget ledger, attendance checks and permissions run are gone, but the allowlisting writer, the unit deadline and its stub test, the isolated Cursor config and settled-report matching add about as much. Elapsed now runs to the settled report, and pessimistic run time is now 3×.
- **EXP6:** list price $9 / $25 → $10 / $26; agent-hours 1.6 / 3.3 → 1.7 / 4.1; elapsed 3 / 6 → 6 / 12 days; Anoop's hours unchanged at 3.5 / 7. Main cause: a real edit, build and test task with a cold build and overlap evidence replaces the sleep prompt, with 9 edit runs at 12 credits instead of 15 sleep runs at 10. Elapsed now counts from the pull request's start.
- **EXP7:** list price $82 / $220 → $59 / $160; marginal $0 / $220 → $0 / $2; agent-hours 7.7 / 15.4 → 7.7 / 15.8; elapsed 12 / 24 → 22 / 44 days; Anoop's hours 12.5 / 25 → 12 / 24. Main cause: work from Jan 2 is priced on Composer 2.5 from the included pool, and on-demand at $0 means an empty pool stops work rather than billing. Elapsed now matches the Dec 22 to Jan 12 calendar. Synchronized faults and replay by version roughly offset the dropped patching comparison, checkpoint step and search attributes. M8's Copilot runs and teardown are now counted.

EXP7 hard cap, set by Anoop when accepting this estimate: ____ agent-hours, ____ calendar days.

### Reasons

**EXP1.**

- **Turns.** About 125 turns write `lib/` (writer, run log, deadline, stub agent and unit, deadline test), ten EXP1 scripts, the prompts, the canary and matcher tests, and the CI step, at about ten turns each plus fixes. About 45 match the Cursor and Copilot figures and write E1.9.
- **Context.** 70k: the repo's rules, the VM scripts and GitHub's reference must be in view.
- **Rounds.** Two pull requests (scripts, results), one fix round each.
- **Runs.**
  - VM-A's acceptance: 5 runs, 15 credits.
  - Day A: 5 tiny runs (15 credits) and 1 multi-turn run (10).
  - Day B: 3 cancelled runs (9).
  - Cursor: 6 tiny runs, $0.51 [a].
- **Elapsed.** From pull request 1 on Dec 19 to the results pull request on Dec 27, after the report has settled. Pessimistic adds a failed VM build, a repeated Copilot day and a slow report.
- **Anoop's hours.**
  - Provider limits and billing check: 0.25 h.
  - VM-A build: 1 h.
  - Deadline stub test: 0.25 h.
  - Cursor session, first-run check and capture: 1.5 h.
  - Copilot days A and B, with the permissions probe: 1.5 h.
  - GitHub reports, read twice: 0.5 h.
  - Two reviews: 1 h.
  - The Jan 5 follow-up: 0.25 h.

**EXP6.**

- **Turns.** About 80 turns write the load, sampler, summary and its test; about 30 summarise.
- **Context.** 70k, as for EXP1.
- **Rounds.** One pull request, one fix round.
- **Runs.** VM-B's acceptance (15 credits), and 9 edit runs at 12 credits each: three in phase 1, six in phase 2.
- **Elapsed.** From pull request 2 on Dec 24 to the results pull request on Dec 29, with one session of about 1.5 h.
- **Anoop's hours.**
  - VM-B build: 1 h.
  - Run session: limits, pausing VM-C, setup, three phases, relaying samples: 1.5 h.
  - Review: 0.75 h.
  - Results: 0.25 h.

**EXP7.**

- **Turns.**
  - About 430 turns write about 2,000 lines [a] in a dozen modules and scripts. The stub agent and its drop-in are already written under EXP1.
  - About 130 go to tests and fixtures.
  - About 220 go to debugging against the real service and VMs, which goes slowly because Anoop relays VM output and the faults are synchronized.
  - About 100 write the results and the protocol.
  - The first 560 fall before Jan 2, on Opus 5.5; the last 320 fall from Jan 2, on Composer 2.5.
- **Context.** 90k: a larger code base plus Temporal's documentation and samples.
- **Rounds.** Three pull requests (spike, VM tools, results), two fix rounds each.
- **Runs.** VM-C's acceptance (15 credits) and M8's 3 edit runs on VM-B (36). The stubs spend nothing.
- **Temporal actions.**
  - 8 trials with a long step at about 50 actions each [a], mostly heartbeats at about one a minute: 400.
  - 6 short trials at about 20 [a]: 120.
  - About 60 short development runs at about 15 [a]: 900.
  - That is about 1,400 likely, and 4,300 at three times as many runs.
- **Elapsed.** Code from Dec 22, trials Jan 4 to 9, results and Gate A records by Jan 12: 22 days. Pessimistic doubles it.
- **Anoop's hours.**
  - Provider limits and free-credit headroom: 0.25 h.
  - VM-C build and refusal check: 1.1 h.
  - Three reviews: 3 h.
  - Setup of roles, stub unit and workers: 0.5 h.
  - Fourteen trials, about 4 h of trial time plus about 6 min [a] each of setup and evidence: 5.5 h.
  - Stuck-run test and usage page: 0.5 h.
  - Gate A records: 0.5 h.
  - Teardown (three client secrets revoked, three VMs deleted, the deletion pull request reviewed): 0.75 h.

**Marginal cost under Anoop's plans.**

- **Copilot.** 223 credits likely [a] fit inside 1,500 included a month [p], so $0. The pessimistic case assumes the month's allowance is already used by other work, so 669 credits overflow at $0.01 a credit [p]: about $7, bounded by the $60 budget [p].
- **Cursor.** All coding and CLI runs draw from included pools: Ultra's to Jan 1, then Composer 2.5 from the included pool of whichever plan Anoop keeps [p]. On-demand usage is $0 and there are no automatic top-ups (C2), so an empty pool stops work instead of billing [p]. The risk is delay, which the elapsed column carries, not dollars; so $0 on both cases.
- **Temporal.** About $0.08 likely and $0.25 pessimistic at list price [a], inside the free credits [p] if E7.1 finds headroom, so $0.
- **Codespaces and exe.dev.** Both stay inside included amounts: the 180 Codespaces core-hours [p] and the fixed $15 exe.dev pool [p]. So $0 [a].

### Temporal charges (M7) and the free credits

- EXP7's own runs: about 1,400 actions likely and 4,300 pessimistic [a] (counts under Reasons).
- Priced: $0.07 / $0.22 for actions, plus 10% support, plus under $0.01 of storage (about 80 histories of about 50 KB [a] each, open for under an hour and kept for the namespace's retention). That is about $0.08 likely and $0.25 pessimistic [a].
- This is inside the $150 of credits for the first 90 days and the $5 monthly usage credit [p], provided the step-3 account's credits have not expired. E7.1 checks the headroom once; there are no per-scenario reservations.

### Prices (read Dec 17, 2026)

- GitHub, [Models and pricing for GitHub Copilot](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing): 1 AI credit = $0.01. Claude Sonnet 5.5 costs $2 input, $0.10 cached input, $2.50 cache write and $10 output per million tokens.
- GitHub, [Usage-based billing for individuals](https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing): Copilot Pro is $10 with 1,000 base and 500 flex credits a month, resetting at 00:00 UTC on the 1st.
- GitHub, [Billing reports reference](https://docs.github.com/en/billing/reference/billing-reports) and [Monitoring your AI credits usage](https://docs.github.com/en/copilot/how-tos/manage-and-track-spending/monitor-ai-usage): the AI usage report is per day, per model and per user, with token counts; no per-request detail.
- GitHub, [OpenTelemetry reference](https://docs.github.com/en/copilot/reference/enterprise-administrators/opentelemetry-reference): span attributes, nested `invoke_agent` spans, AI units, and reading `nano_aiu` from the root only.
- Cursor, [Models and pricing](https://cursor.com/docs/account/pricing), per million tokens:
  - Claude Opus 5.5: $4 input, $5 cache write, $0.20 cache read, $20 output.
  - Claude Sonnet 5.5: $2, $2.50, $0.10, $10.
  - Composer 2.5: $0.50 input, $0.20 cache read, $2.50 output.
- Cursor, [Legacy plans](https://docs.grok.com/build/agents-window/account/pricing/legacy-cursor-plans) and [Usage and limits](https://docs.grok.com/build/agents-window/help/models-and-usage/usage-limits): Ultra is $200 with two monthly pools (first-party models and Other Models); The X Subscription has one weekly pool for first-party models, with third-party models paid from prepaid credit; on-demand is off until turned on; request-level cost details are in the usage dashboard.
- Cursor, [Headless and scripting](https://cursor.com/docs/cli/reference/output-format.md): the `grok` command, `-p`, `--output-format json|streaming-json`, `--always-approve`.
- Temporal, [pricing](https://temporal.io/pricing): $50 per million actions, $0.042 per GB-hour active storage, $0.00105 retained, Developer support 10% of usage, $150 of credits for 90 days plus a $5 usage credit every month.
- Temporal, [Python SDK `temporalio.activity`](https://python.temporal.io/temporalio.activity.html): activity cancellation details, including `timed_out`.

## Contradictions and unclear points

### Resolved for this plan

- **Root placement and deletion.** Build Plan's folder tree puts `experiments/` inside `factory/` and removes it "after stage 0". This plan uses `experiments/` at the repo root, as the Meta-plan does, and one pull request deletes it after Gate A.
- **Two channels.** The Meta-plan's EXP1 still lists an API key channel; this plan measures the Cursor CLI and the Copilot CLI only, by Anoop's rule.
- **Ultra timing.** EXP1's Cursor part runs on Ultra before Jan 2. EXP7's code pull requests are written on Ultra by Jan 1, and coding work from Jan 2 uses Composer 2.5 from the included pool. Nothing measured on Ultra is carried over to the plan kept after Jan 5.
- **Zero-and-flag accounting.** The Meta-plan's failure branch records cost "as estimated"; this plan records unreported usage as zero with a flag, and keeps any estimate in a separate column.
- **Copilot credit billing.** Copilot is priced in AI credits at $0.01; the billing basis for Anoop's plan (credits or requests) is established by the preflight in E1.2 before any Copilot measurement.

### Implementation decisions

- **CLI name and flag.** Decision 9 names Cursor's `--force`; Cursor's documentation now names the CLI `grok` and its auto-approve flag `--always-approve`. EXP1 uses neither flag, and the tools are disabled in the isolated config.
- **Launcher.** Copilot runs and stub agents go through `factory/vm/agent-launch`, the entry point Build Plan step 4 names. The per-run deadline and model pin come from a root-written drop-in, because polkit lets `factory-worker` only start, stop and reset agent units. Cursor runs use `cursor-run` in the Codespace, because the VM recipe has no Cursor CLI, `agent-run` starts only Copilot, and the egress list has no Cursor names.
- **Copilot model pin.** The drop-in carries the pinned model through the CLI's model setting at version 1.0.125: an environment variable if the CLI documents one, otherwise a config file written into the run's fresh home by an `ExecStartPre` in the same drop-in. Pull request 1 records which.
- **Stub unit.** EXP7's scope asks for stub agents in the agent's systemd unit, which can run only Copilot. The stub drop-in on VM-A, verified as under EXP7, covers this; it loads no Copilot credential.
- **Credential names.** Build Plan part 8 names `control-worker` and `control-metrics` but not the project VMs' worker key's Infisical name, nor where the namespace and endpoint are kept. Pull request 3 names them in `lab-dev/dev`.
- **Who runs what.** Build Plan step 5 says the experiments are "run by the workspace agent". The workspace agent writes the scripts and analyses the results in the Codespace. Anoop runs every command on a VM from his laptop's SSH (decision 49), every Cursor CLI run, and `exp7/observe`. An agent working in this checkout during a Cursor run would mix its own requests into the events being measured.
- **Experiment checkout on VMs.** VM-side scripts run from a root-owned, read-only clone of `main` at a recorded commit, at `/opt/factory-exp`, and keep their state in `/var/lib/factory-exp`. `/opt/factory` stays at its provisioned commit, and root-run scripts must not be writable by `factory-worker`.

### Open evidence questions

- **AI units against AI credits.** The design prices AI units at $0.01 a credit, but GitHub's reference does not say one AI unit is one AI credit; E1.8 tests it.
- **Telemetry trust.** Decision 51 wants spend figures the agent cannot modify. Check d shows what `factory-agent` can do to telemetry files; Cursor's per-run reporting ("reports no per-run figure" in the design) is settled by E1.4.
- **Representative workload.** EXP6's edit task and M7's assumed month stand in for real factory work; the first real project (step 10) tests both.
- **Saturation.** "Sustained saturation" is not defined in the docs; EXP6's thresholds are assumed, and the overlap evidence says whether phase 2 tested contention at all.

### Documentation updates for Gate A

- Temporal's credits: the design lists $150 for 90 days only; Temporal's pricing page also lists a $5 usage credit every month.
- The Cursor plan: the Meta-plan, Architecture's Cost and the Build Plan's budget name Cursor Pro, while `factory/README.md` records Cursor Ultra until Jan 5, 2027; record the plan kept (E1.10).
- Decision 9's Cursor flag, and the CLI's name `grok`.
- Build Plan's folder tree: `experiments/` at the root, removed after Gate A.
- The Meta-plan's EXP1: two channels, and zero-and-flag accounting.
- Build Plan part 8: the worker key's name and where the namespace and endpoint live.
- Build Plan step 5: who runs the experiments.
- Step 8's design of telemetry protection (decision 51), from check d's result: the directory, not only each run's file.
- Decision 26's search attributes were not exercised by EXP7; they stay for step 6.
