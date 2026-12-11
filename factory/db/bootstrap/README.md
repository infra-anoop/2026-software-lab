# Factory database login

The factory gets its own login and schema, both named `factory`, in the shared lab Supabase project `2026-software-lab` (Build Plan part 7, decision 4). The login has `USAGE` and `CREATE` on schema `factory` only, so it owns every object it creates there and can't create anything in `public`. Its password is `FACTORY_DB_PASSWORD` in Infisical `factory-control` / `prod` / `/`: 48 lowercase hex characters from `openssl rand -hex 24`, stored without a trailing newline. No tables are created here.

| File | Purpose |
|---|---|
| `factory_role.sql` | Login, schema and grants. Safe to re-run. |
| `verify.sql` | Run as `factory`: checks the login, its `search_path`, and that it can create in `factory` but not in `public`. Changes nothing. |
| `connection.env` | Non-secret settings: pooler host, port, user, Infisical project ID. |
| `create.sh` | One time, as admin, with a short-lived Supabase access token. |
| `rotate.sh` | Any time after that. No admin credential: the login changes its own password. |
| `lib.sh`, `scram_verifier.py` | Shared helpers. Postgres only ever receives the SCRAM-SHA-256 verifier, never the password. |

Both scripts run on your machine or in a Codespace, inside `nix develop` (which provides `psql`, `curl`, `jq`, `openssl` and the `infisical` CLI), after `infisical login` as yourself. They never print, log or save the password or the token.

## Create (once)

1. `nix develop`, then `infisical login`.
2. On supabase.com, go to Account, then Access Tokens, and create a token for this run. Give it the shortest expiry offered and, if scoping is offered, only project `2026-software-lab` with database write and pooler config read.
3. `factory/db/bootstrap/create.sh`, and paste the token at the hidden prompt.
4. Revoke the token as soon as the script ends, whether it passed or failed (it reminds you).
5. If the script recorded `FACTORY_PGHOST` in `connection.env`, commit that change in a pull request. `rotate.sh` needs it.

What `create.sh` does:
1. Writes `FACTORY_DB_PASSWORD_ROTATED_AT` (a timestamp, not secret) in Infisical. This proves the login can write before anything changes.
2. Stops if `FACTORY_DB_PASSWORD` already exists; use `rotate.sh` instead.
3. Looks up the session pooler host and checks it against `connection.env`, filling it in if empty.
4. Stops if the `factory` login already exists without a stored password; see Recover below.
5. Sends `factory_role.sql` and `ALTER ROLE factory PASSWORD '<verifier>'` as one transaction.
6. Stores the password, reads it back, logs in as `factory.<project ref>` through the pooler, and runs `verify.sql`.

It ends with `ok: login factory ready`.

## Rotate

`factory/db/bootstrap/rotate.sh`, inside `nix develop` after `infisical login`. Re-running it is the rotation.

What it does:
1. Reads the current password and logs in with it. If that fails, it stops and changes nothing.
2. Writes the timestamp marker, which proves Infisical write access.
3. As `factory`, runs `ALTER ROLE factory PASSWORD '<verifier of a new password>'`.
4. Stores the new password, then reads it back.
5. If storing fails, it sets the old password back, so the database and Infisical keep matching.
6. Logs in with the new password, runs `verify.sql`, and checks that the old password is refused.

It ends with `ok: password rotated; the old one is refused`.

The pooler may accept the old password, or refuse the new one, for a short while. Login checks retry for up to `FACTORY_LOGIN_WAIT_SECONDS` (default 60).

## Recover

The stored password is lost or no longer logs in: `create.sh --recover` with a fresh token (steps 2 to 4 of Create). It re-runs `factory_role.sql`, which is safe to repeat, and gives the login a new password.

## Tests

`scripts/test_factory_bootstrap.py` runs in the "DB bootstrap tests" workflow against an ephemeral Postgres whose admin login mirrors Supabase's `postgres`. A stub replaces the `infisical` CLI and a local fake replaces the Management API. It covers the verifier, `factory_role.sql` and `verify.sql`, `create.sh` (fresh, host fill-in, host mismatch, refusals, `--recover`) and `rotate.sh` (rotation, rollback when storing fails, a stored password that no longer works).
