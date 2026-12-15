# Credential revocation (decision 9)

How to revoke each credential a project VM uses, confirm the VM fails closed, and restore it. Use a procedure when a credential may have leaked; each is also drilled on a reference VM (S4-18). Commands run on the VM as Anoop with sudo; paths are the provisioned checkout, `/opt/factory`. No step installs a package or prints a secret. Paste back summary lines only, never a secret.

## a. A VM's project-vms client secret (decision 44)

Every project VM logs in as the one project-vms identity with its own client secret, so revoking one VM's secret leaves the others working. Steps 3 to 5, 7 and 8 are for the drill only: they answer the open question below.

**Open question:** do access tokens issued before the revoke (they last one hour) keep working after it? If they do, step 8, the [revoke-access-token](https://infisical.com/docs/api-reference/endpoints/universal-auth/revoke-access-token) call, is the extra step. Infisical's current source revokes every token issued from the secret together with it; step 7 shows whether Infisical Cloud does.

1. Find the VM's project slug and the identity's client ID:
   `grep -E '^FACTORY_(PROJECT|INFISICAL_CLIENT_ID)=' /etc/factory/project.env`
   Expect two lines. bootstrap records the slug and the client ID, not the client secret's ID. Instead, each VM's client secret is created with the VM's project slug as its description (for example `factory-ref`).
2. In Infisical, open Organization, Access Control, Machine Identities, project-vms, Universal Auth, and find the client secret whose description is that slug.
   Expect exactly one. If there is none or more than one, match the 4 characters Infisical shows for each secret against `sudo head -c 4 /home/factory-worker/secrets/infisical-client-secret; echo`. Infisical shows those 4 characters to anyone who can see the identity; do not paste them.
3. (Drill) In a second SSH session, open a shell as factory-worker with the dev shell's tools:
   `sudo bash -c 'source /opt/factory/factory/vm/lib.sh && devshell_run factory-worker bash --norc -i'`
   Expect a bash prompt in `/home/factory-worker`.
4. (Drill) In that shell, get an access token now and keep it in the shell's environment:
   `source /etc/factory/project.env; IFS= read -r s < "$FACTORY_INFISICAL_CLIENT_SECRET_FILE"; export INFISICAL_TOKEN="$(INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET="$s" infisical login --method=universal-auth --client-id="$FACTORY_INFISICAL_CLIENT_ID" --silent --plain | tr -d '[:space:]')"; unset s; echo "holding a token of ${#INFISICAL_TOKEN} characters"`
   Expect `holding a token of <n> characters`, where n is not 0.
5. (Drill) Use the held token to read `COPILOT_GITHUB_TOKEN`; this counts lines and never prints the value:
   `infisical secrets get COPILOT_GITHUB_TOKEN --projectId "$FACTORY_INFISICAL_PROJECT_ID" --env dev --path / --plain --silent | awk 'NF { n++ } END { print n + 0, "value line(s)" }'`
   Expect `1 value line(s)`.
6. In Infisical, revoke that client secret (its delete or revoke action, then confirm).
   Expect it to disappear from the list of active client secrets.
   Alternative, the [revoke-client-secret](https://infisical.com/docs/api-reference/endpoints/universal-auth/revoke-client-secret) API, from any shell with `curl`. Enter, with `read -rs T`, an access token that may manage project-vms (not a project-vms token). Take the identity ID from the project-vms page, and the client-secret ID from the `id` beside the slug in `curl -sS -H @<(printf 'Authorization: Bearer %s\n' "$T") https://app.infisical.com/api/v1/auth/universal-auth/identities/<identity-id>/client-secrets`. Then:
   `curl -sS -X POST -H @<(printf 'Authorization: Bearer %s\n' "$T") https://app.infisical.com/api/v1/auth/universal-auth/identities/<identity-id>/client-secrets/<client-secret-id>/revoke`
   Expect JSON with `"isClientSecretRevoked":true`.
7. (Drill) Repeat step 5 in the held-token shell.
   `0 value line(s)` and an Infisical error mean issued tokens were revoked with the secret (the open question's answer: no extra step). `1 value line(s)` means they keep working: do step 8.
8. (Only if step 7 printed 1) Revoke the held token, then repeat step 5:
   `/usr/bin/curl -sS -X POST -H 'Content-Type: application/json' --data @<(printf '{"accessToken":"%s"}' "$INFISICAL_TOKEN") https://app.infisical.com/api/v1/auth/token/revoke`
   Expect a JSON `message` saying the token was revoked, then `0 value line(s)`. A token you do not hold (a leaked one) cannot be revoked this way; it lasts until it expires, at most one hour. Then leave the shell with `exit`.
9. Confirm self-check fails closed:
   `sudo /opt/factory/factory/vm/self-check | grep '^FAIL'; echo "self-check exit ${PIPESTATUS[0]}"`
   Expect only `FAIL Infisical login as factory-worker (project-vms): <Infisical error>` and `self-check exit 1`.
10. Confirm agent-launch fails closed and starts no agent:
    `printf 'Reply with exactly one word: pineapple\n' > /tmp/smoke-prompt.txt; sudo -u factory-worker /opt/factory/factory/vm/agent-launch --id revoke-a-1 --prompt-file /tmp/smoke-prompt.txt; echo "exit $?"; systemctl is-active factory-agent@revoke-a-1.service`
    Expect `agent-launch: error: cannot read COPILOT_GITHUB_TOKEN from lab-dev/dev: login-failed: <Infisical error>`, `exit 1` and `inactive`.
11. In Infisical, on project-vms' Universal Auth, create a client secret with the VM's project slug as its description.
    Expect the secret to be shown once; keep the page open.
12. Store the new client secret on the VM, pasting it at the hidden prompt:
    `sudo /opt/factory/factory/vm/bootstrap --replace-secret`
    Expect `bootstrap: changed: replaced the client secret in /home/factory-worker/secrets/infisical-client-secret (factory-worker, 0400)`, then `bootstrap <slug>: changed (1), Infisical login ok, COPILOT_GITHUB_TOKEN found in lab-dev/dev, queue <queue>`.
13. Confirm the VM works again:
    `sudo /opt/factory/factory/vm/self-check | grep -E '^FAIL|Infisical login'; echo "self-check exit ${PIPESTATUS[0]}"`
    Expect `PASS Infisical login as factory-worker (project-vms)`, no FAIL line and `self-check exit 0`.

## b. The Copilot-only token (decision 9)

One token, Anoop's fine-grained personal access token, serves every project VM through `COPILOT_GITHUB_TOKEN` in lab-dev/dev. agent-launch reads it at the start of every run, so the VM needs no change. Steps 2 and 6 spend a small amount of AI credit.

1. On GitHub, open Settings, Developer settings, Personal access tokens, Fine-grained tokens; open the Copilot-only token and delete it.
   Expect it to be gone from the list.
2. Confirm a run fails with an authentication error:
   `printf 'Reply with exactly one word: pineapple\n' > /tmp/smoke-prompt.txt; sudo -u factory-worker /opt/factory/factory/vm/agent-launch --id revoke-b-1 --prompt-file /tmp/smoke-prompt.txt; echo "exit $?"; sudo -u factory-worker tail -n 5 /var/log/factory-runs/revoke-b-1.log`
   Expect `agent-launch: factory-agent@revoke-b-1.service, agent exited <n>, unit stopped, cgroup empty, exit <n>` with n not 0, and an authentication error in the log's last lines.
3. Confirm the run left no processes:
   `systemctl is-active factory-agent@revoke-b-1.service; pgrep -u factory-agent -l || echo "no factory-agent process"`
   Expect `inactive` and `no factory-agent process`.
4. On the same GitHub page, generate a new fine-grained token with the same settings: resource owner Anoop, expiration 90 days, the same repository access option as before (no repository permissions), and only the Copilot Requests permission.
   Expect the token to be shown once; keep the page open.
5. In Infisical, open project lab-dev, environment dev, path `/`, and paste the new token straight from GitHub's page as the value of `COPILOT_GITHUB_TOKEN`; save. Never pass it through chat, an agent or a file.
   Expect the secret to show a new update time.
6. Confirm the next run passes with no change on the VM:
   `sudo -u factory-worker /opt/factory/factory/vm/agent-launch --id revoke-b-2 --prompt-file /tmp/smoke-prompt.txt && sudo -u factory-worker grep -i pineapple /var/log/factory-runs/revoke-b-2.log`
   Expect `agent-launch: factory-agent@revoke-b-2.service, agent exited 0, unit stopped, cgroup empty, exit 0, ...`, then a line containing `pineapple`.

## c. The Temporal worker key (decision 30)

Joins this runbook in step 6, with the step worker.
