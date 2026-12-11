# Factory acceptance checks

Checks that Anoop runs by hand at setup against the real services. **They never run in CI:** no workflow may reference this directory (`scripts/test_workflow_secret_sources.py` enforces it), and nothing here is named `test_*`, so `pytest` never collects it.

## EXP9: the GitHub App can do exactly what the factory needs

`exp9.py` checks Build Plan EXP9 against part 35: as the factory's GitHub App it pushes a scratch branch and opens a pull request on the lab repo, checks that CI starts on that pull request without waiting for approval, opens a decision issue in the private control repo, and checks that GitHub refuses everything else.

| # | What it checks |
|---|---|
| 1 | `GET /app`: the App's permissions are exactly Metadata read, Contents and Pull requests write, Issues write; no checks, statuses, actions, workflows or administration |
| 2 | One installation, on selected repositories only: the lab repo and the control repo |
| 3 | Narrowed tokens report exactly the requested permissions. Lab token: Contents and Pull requests write, Issues and Metadata read. Control token: Issues write, Metadata read |
| 4 | Lab token pushes branch `exp9/<timestamp>` (one probe file) and opens a "do not merge" pull request authored by the App |
| 5 | Unauthenticated (the lab repo is public): a `pull_request` run starts, none waits at `action_required`, and `Verify Source / verify` appears |
| 6 | Refused: approving its own pull request, a commit status, a check run, a commit under `.github/workflows/`, an issue on the lab repo, reading Actions secrets or webhooks, pushing tag `db/exp9-probe/staging` (6h, a control comparison with 4a: see below; 6j then checks with `git/matching-refs` that no `db/exp9-probe` tag exists), and a token for a repo outside the installation |
| 7 | `main` ruleset, read only: at least 1 required approving review, stale approvals dismissed, last-push approval required. The bypass list is not readable by the App: confirm in the GitHub UI that the App is not on it |
| 8 | Control token opens a decision issue assigned to Anoop. Refused: the control token writing contents or opening a pull request, and the lab token opening an issue in the control repo |
| 9 | Cleanup: closes the pull request, deletes the branch, closes the issue, and revokes every token |

It never pushes to `main` and never merges. It prints a table of PASS, FAIL and SKIP rows, with HTTP statuses only, and exits non-zero on any FAIL. The one exception is a 422 on the tag push: there, check 6h also shows GitHub's error texts (the top-level `message` and each `errors[].message`, on one line, with token-like strings redacted), so the reason for the refusal is visible.

### Why 6h compares with 4a instead of reading the message

When the `tags-admin-only` ruleset refuses the App's tag through the create-a-reference API, GitHub answers 422 `"Reference update failed"`. That text is opaque: it never names the ruleset, and other failures can return the same text. The 2026-12-10 runs showed this, so an earlier version of 6h, which passed only on a message about a repository rule, failed although the ruleset had worked. 6h therefore uses a control comparison instead:

- 4a creates the scratch branch with `POST /repos/{lab}/git/refs` at the probe commit. 6h creates the tag with the same endpoint, the same token and the same commit SHA, and the script checks that endpoint and SHA match.
- **PASS** only when 4a got 201, the tag attempt got 422, and 6j finds no `db/exp9-probe` tag. The only difference between the two requests is the ref name, so a 422 for the tag and a 201 for the branch point to the tag rule.
- **FAIL** otherwise, with the reason: no 4a branch push to compare with, a different endpoint or commit, 4a not 201, the tag created (201), the tag answered with something other than 422, or 6j not confirming that no tag exists.

The comparison cannot tell which rule refused the tag. Confirm in the GitHub UI that `tags-admin-only` is active and restricts creations, as for the bypass list (7c).

**Secrets.** The script reads `GITHUB_APP_ID` and `GITHUB_APP_PRIVATE_KEY` from the environment, which `infisical run` fills from `factory-control/prod`. It never prints or saves them, the JWT or any token, and it writes no files. `infisical run` puts every secret at that path into the script's environment; the script reads only these two.

### Run it

From the repo root, on Anoop's machine or the codespace:

```bash
nix develop
infisical login
infisical run --projectId 43a6c122-2fe8-4218-8bf6-7031c4cb4360 --env prod --path / -- \
  uv run factory/acceptance/exp9.py \
    --control-repo infra-anoop/<control-repo> \
    --outside-repo infra-anoop/<a repo the App is not installed on>
```

- `--projectId` is `factory-control`'s ID: the Infisical CLI needs the ID, not the slug.
- `--lab-repo` defaults to `infra-anoop/2026-software-lab`, and `--owner` to `infra-anoop`.
- It takes about a minute, plus up to `--checks-timeout` seconds (default 600) waiting for CI to start.
- `--keep` leaves the branch, pull request and issue open for inspection. Tokens are revoked either way. Remove the leftovers by hand afterwards.
- If a `db/exp9-probe` tag exists after the tag attempt, the script fails 6j and tries to delete it at once (the ruleset may refuse; then delete it by hand as admin). A lab issue it opened must be closed by hand.
