# Platform database logins

Logins the lab platform owns in the shared lab Supabase project `2026-software-lab`, as opposed to each app's own login (`db/supabase/README.md`). One mechanism serves them all: `create.sh` and `rotate.sh` take `--login <name>` (default `factory`) and read the profile `logins/<name>.env`.

| Profile | Login | Privilege | Password in Infisical (`prod`, `/`) |
|---|---|---|---|
| `factory` | `factory` | `USAGE` and `CREATE` on schema `factory` only (Build Plan part 7, decision 4); owns what it creates there, can't create in `public` | `factory-control` `FACTORY_DB_PASSWORD` |
| `keepalive` | `lab_keepalive` | Connect only: no schema, no grants beyond what any login gets to connect to `postgres` | `lab-deploy` `LAB_KEEPALIVE_DB_PASSWORD` |

Passwords are 48 lowercase hex characters from `openssl rand -hex 24`, stored without a trailing newline. No tables are created here.

**Keep-alive.** A Free-plan Supabase project pauses after 7 days without database activity, and every request fails until it is resumed by hand. `.github/workflows/supabase-keepalive.yml` runs `select 1` as `lab_keepalive` once a day. It is platform-owned so it never depends on an app's login (an app can be retired). It is retired, with the `keepalive` profile, when the control VM's daily job touches the database (Build Plan part 31) or the project moves to Supabase Pro.

| File | Purpose |
|---|---|
| `logins/<name>.env` | A profile's non-secret settings: pooler host, port, user, Infisical project ID, password key, and its role and verify SQL files. The login is the pooler user before the `.`. |
| `factory_role.sql`, `keepalive_role.sql` | Login (and, for factory, schema and grants). Safe to re-run. |
| `verify.sql`, `keepalive_verify.sql` | Run as the login. Factory: its `search_path`, and that it can create in `factory` but not in `public`. Keepalive: `select 1` works and it can't create in `public`. Change nothing. |
| `create.sh` | One time per login, as admin, with a short-lived Supabase access token. |
| `rotate.sh` | Any time after that. No admin credential: the login changes its own password. |
| `lib.sh`, `scram_verifier.py` | Shared helpers. Postgres only ever receives the SCRAM-SHA-256 verifier, never the password. |

Both scripts run on your machine or in a Codespace, inside `nix develop` (which provides `psql`, `curl`, `jq`, `openssl` and the `infisical` CLI), after `infisical login` as yourself. They never print, log or save the password or the token. The examples below use the factory login; add `--login keepalive` for the other.

## Create (once per login)

1. `nix develop`, then `infisical login`.
2. On supabase.com, go to Account, then Access Tokens, and create a token for this run. Give it the shortest expiry offered and, if scoping is offered, only project `2026-software-lab` with database write and pooler config read.
3. `factory/db/bootstrap/create.sh --login factory` (or `--login keepalive`), and paste the token at the hidden prompt.
4. Revoke the token as soon as the script ends, whether it passed or failed (it reminds you).

What `create.sh` does:
1. Writes `<password key>_ROTATED_AT` (a timestamp, not secret) in Infisical. This proves the login can write before anything changes.
2. Stops if the password key already exists; use `rotate.sh` instead.
3. Looks up the session pooler host and stops if it differs from the profile.
4. Stops if the login already exists without a stored password; see Recover below.
5. Sends the profile's role SQL and `ALTER ROLE <login> PASSWORD '<verifier>'` as one transaction.
6. Stores the password, reads it back, logs in as `<login>.<project ref>` through the pooler, and runs the profile's verify SQL.

It ends with `ok: login <login> ready`.

## Rotate

`factory/db/bootstrap/rotate.sh --login factory` (or `--login keepalive`), inside `nix develop` after `infisical login`. Re-running it is the rotation.

What it does:
1. Reads the current password and logs in with it. If that fails, it stops and changes nothing.
2. Writes the timestamp marker, which proves Infisical write access.
3. As the login, runs `ALTER ROLE <login> PASSWORD '<verifier of a new password>'`.
4. Stores the new password, then reads it back.
5. If storing fails, it sets the old password back, so the database and Infisical keep matching.
6. Logs in with the new password, runs the verify SQL, and checks that the old password is refused.

It ends with `ok: password rotated; the old one is refused`.

The pooler may accept the old password, or refuse the new one, for a short while. Login checks retry for up to `FACTORY_LOGIN_WAIT_SECONDS` (default 60).

## Recover

The stored password is lost or no longer logs in: `create.sh --login <name> --recover` with a fresh token (steps 2 to 4 of Create). It re-runs the role SQL, which is safe to repeat, and gives the login a new password.

## Tests

`scripts/test_factory_bootstrap.py` runs in the "DB bootstrap tests" workflow against an ephemeral Postgres whose admin login mirrors Supabase's `postgres`. A stub replaces the `infisical` CLI and a local fake replaces the Management API. It covers the verifier, both profiles, the role and verify SQL, `--login`, `create.sh` (fresh, host mismatch, missing host, refusals, `--recover`), `rotate.sh` (rotation, rollback when storing fails, a stored password that no longer works) and the keep-alive workflow's shape.
