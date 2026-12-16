# Credential revocation (decision 9)

How to revoke each credential a project VM uses, confirm the VM fails closed, and restore it. Use a procedure when a credential may have leaked; each is also drilled on a reference VM (S4-18). Commands run on the VM as Anoop with sudo; paths are the provisioned checkout, `/opt/factory`. No step installs a package or prints a secret. Paste back summary lines only, never a secret. A run ID can be used once per VM, so on a repeat pick new ones (for example `revoke-b-3`).

## a. A VM's project-vms client secret (decision 44)

Every project VM logs in as the one project-vms identity with its own client secret, so revoking one VM's secret leaves the others working.

**Access tokens already issued** die with the client secret: on Infisical Cloud (factory-ref drill, Dec 15) a token issued before the revoke got 401 "client secret has been revoked". No extra step is needed. A leaked access token outlives the leak only while its client secret is not revoked, and then for at most one hour. Steps 3 to 5 and 7 are an optional check of this.

1. Find the VM's project slug and the identity's client ID:
   `grep -E '^FACTORY_(PROJECT|INFISICAL_CLIENT_ID)=' /etc/factory/project.env`
   Expect two lines. bootstrap records the slug and the client ID, not the client secret's ID. The client ID is the same on every VM; it and the lab-dev project ID come from `factory/vm/enrollment.env` in the repo (S4-23). Instead, each VM's client secret is created with the VM's project slug as its description (for example `factory-ref`).
2. In Infisical, open Organization, Access Control, Machine Identities, project-vms, Universal Auth, and find the client secret whose description is that slug.
   Expect exactly one. If there is none or more than one, compare the 4 characters Infisical shows for each secret, on screen, with the output of `sudo head -c 4 /home/factory-worker/secrets/infisical-client-secret; echo`. Never paste or copy those characters anywhere.
3. (Optional check) In a second SSH session, open a shell as factory-worker with the dev shell's tools:
   `sudo bash -c 'source /opt/factory/factory/vm/lib.sh && devshell_run factory-worker bash --norc -i'`
   Expect a bash prompt in `/home/factory-worker`.
4. (Optional check) In that shell, get an access token now and keep it in the shell's environment:
   `source /etc/factory/project.env; IFS= read -r s < "$FACTORY_INFISICAL_CLIENT_SECRET_FILE"; export INFISICAL_TOKEN="$(INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET="$s" infisical login --method=universal-auth --client-id="$FACTORY_INFISICAL_CLIENT_ID" --silent --plain | tr -d '[:space:]')"; unset s; echo "holding a token of ${#INFISICAL_TOKEN} characters"`
   Expect `holding a token of <n> characters`, where n is not 0.
5. (Optional check) Use the held token to read `COPILOT_GITHUB_TOKEN`; this counts lines and never prints the value:
   `infisical secrets get COPILOT_GITHUB_TOKEN --projectId "$FACTORY_INFISICAL_PROJECT_ID" --env dev --path / --plain --silent | awk 'NF { n++ } END { print n + 0, "value line(s)" }'`
   Expect `1 value line(s)`.
6. In Infisical, revoke that client secret (its delete or revoke action, then confirm).
   Expect it to disappear from the list of active client secrets.
7. (Optional check) Repeat step 5 in the held-token shell.
   Expect `0 value line(s)` and an Infisical 401 error saying the client secret has been revoked.

If you opened the factory-worker shell, leave it now with `exit`. factory-worker has no sudo, so run the remaining steps in the first session.

8. Confirm self-check fails closed:
   `sudo /opt/factory/factory/vm/self-check | grep '^FAIL'; echo "self-check exit ${PIPESTATUS[0]}"`
   Expect only `FAIL Infisical login as factory-worker (project-vms): login refused` and `self-check exit 1`. Infisical's own message goes to no terminal or run log (R7).
9. Confirm agent-launch fails closed and starts no agent:
   `printf 'Reply with exactly one word: pineapple\n' > /tmp/smoke-prompt.txt; sudo -u factory-worker /opt/factory/factory/vm/agent-launch --id revoke-a-1 --prompt-file /tmp/smoke-prompt.txt; echo "exit $?"; systemctl is-active factory-agent@revoke-a-1.service`
   Expect `agent-launch: error: cannot read COPILOT_GITHUB_TOKEN from lab-dev/dev: login-failed: login refused`, `exit 1` and `inactive`.
10. In Infisical, on project-vms' Universal Auth, create a client secret with the VM's project slug as its description.
    Expect the secret to be shown once; keep the page open.
11. Store the new client secret on the VM, pasting it at the hidden prompt:
    `sudo /opt/factory/factory/vm/bootstrap --replace-secret`
    Expect `bootstrap: changed: replaced the client secret in /home/factory-worker/secrets/infisical-client-secret (factory-worker, 0400)`, then `bootstrap <slug>: changed (1), Infisical login ok, COPILOT_GITHUB_TOKEN found in lab-dev/dev, queue <queue>`. bootstrap replaces the stored secret only after the new one has logged in and read lab-dev (R7); if it prints `the new client secret was not stored` and exits 1, the old secret and `/etc/factory/project.env` are unchanged, so check the paste and repeat this step.
12. Confirm the VM works again:
    `sudo /opt/factory/factory/vm/self-check | grep -E '^FAIL|Infisical login'; echo "self-check exit ${PIPESTATUS[0]}"`
    Expect `PASS Infisical login as factory-worker (project-vms)`, no FAIL line and `self-check exit 0`.

**API alternative to step 6:** the [revoke-client-secret](https://infisical.com/docs/api-reference/endpoints/universal-auth/revoke-client-secret) call, from any shell with `curl`. Enter, with `read -rs T`, an access token that may manage project-vms (not a project-vms token). Take the identity ID from the project-vms page, and the client-secret ID from the `id` beside the slug in `curl -sS -H @<(printf 'Authorization: Bearer %s\n' "$T") https://app.infisical.com/api/v1/auth/universal-auth/identities/<identity-id>/client-secrets`. Then run `curl -sS -X POST -H @<(printf 'Authorization: Bearer %s\n' "$T") https://app.infisical.com/api/v1/auth/universal-auth/identities/<identity-id>/client-secrets/<client-secret-id>/revoke` and expect JSON with `"isClientSecretRevoked":true`.

## b. The Copilot-only token (decision 9)

One token, Anoop's fine-grained personal access token, serves every project VM through `COPILOT_GITHUB_TOKEN` in lab-dev/dev. agent-launch reads it at the start of every run, so the VM needs no change. Steps 3 and 7 spend a small amount of AI credit.

1. On GitHub, open Settings, Developer settings, Personal access tokens, Fine-grained tokens; open the Copilot-only token and delete it.
   Expect GitHub to confirm the deletion.
2. Reload the Fine-grained tokens page.
   Expect the old token to be gone from the list. Do not go on until it is.
3. Confirm runs fail with GitHub's 401. Every run starts in a fresh, empty home (R5), so no saved `copilot login` or `gh` login can stand in for the deleted token; a run that still succeeds means GitHub has not applied the deletion yet. This makes up to six attempts, one a minute, each with a new run ID, and stops at the first that exits non-zero with a 401 in its run log:
   `printf 'Reply with exactly one word: pineapple\n' > /tmp/smoke-prompt.txt; for i in 1 2 3 4 5 6; do id="revoke-b-$(date +%s)"; sudo -u factory-worker /opt/factory/factory/vm/agent-launch --id "$id" --prompt-file /tmp/smoke-prompt.txt; rc=$?; if [ "$rc" -ne 0 ] && sudo -u factory-worker grep -qw 401 "/var/log/factory-runs/$id.log"; then echo "PASS attempt $i ($id): exit $rc, 401 in the run log"; break; fi; echo "attempt $i ($id): exit $rc, no 401 in the run log"; if [ "$i" -eq 6 ]; then echo "FAIL still not refused after 5 minutes"; else sleep 60; fi; done`
   Expect, within 5 minutes, `agent-launch: factory-agent@revoke-b-<n>.service, agent exited 1, unit stopped, cgroup empty, exit 1, ...` and `PASS attempt <i> (revoke-b-<n>): exit 1, 401 in the run log`; the run log's lines are `Error: Authentication token found but could not be validated.` and `Failed to fetch PAT user login (401): GitHub returned: Bad credentials`. `FAIL still not refused after 5 minutes` is a failed drill: record it, then go on with step 4 to restore the token. The 5 minutes are this drill's budget, not a GitHub guarantee; GitHub states no time within which a deleted token stops working.
4. Confirm the runs left no agent unit or process:
   `systemctl list-units 'factory-agent@*' --state=active --no-legend | wc -l; pgrep -u factory-agent -l || echo "no factory-agent process"`
   Expect `0` and `no factory-agent process`.
5. On the same GitHub page, generate a new fine-grained token with exactly these settings (decision 9): resource owner `infra-anoop`; expiration 90 days; Repository access "Public repositories"; no repository permissions; Account permissions: Copilot Requests only.
   Expect the Repositories tab to show 0 permissions and the Account tab 1, then the token shown once; keep the page open.
6. In Infisical, open project lab-dev, environment dev, path `/`, and paste the new token straight from GitHub's page as the value of `COPILOT_GITHUB_TOKEN`; save. Never pass it through chat, an agent or a file.
   Expect the secret to show a new update time.
7. Confirm the next run passes with no change on the VM:
   `sudo -u factory-worker /opt/factory/factory/vm/agent-launch --id revoke-b-2 --prompt-file /tmp/smoke-prompt.txt && sudo -u factory-worker grep -i pineapple /var/log/factory-runs/revoke-b-2.log`
   Expect `agent-launch: factory-agent@revoke-b-2.service, agent exited 0, unit stopped, cgroup empty, exit 0, ...`, then a line containing `pineapple`.

## c. The Temporal worker key (decision 30)

Joins this runbook in step 6, with the step worker.
