#!/usr/bin/env bash
# Rotate the factory database password. No admin credential: the login changes its own password.
#
#   factory/db/bootstrap/rotate.sh
#
# Run inside `nix develop` after `infisical login`. The new password goes to Infisical only
# after ALTER ROLE succeeds; if storing fails, the change is rolled back. README.md.
set -euo pipefail

FDB_SCRIPT=rotate
# shellcheck source=lib.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

[ "$#" = 0 ] || { echo "usage: $0" >&2; exit 2; }

fdb_load_config
[ -n "$FACTORY_PGHOST" ] || fdb_fail config "FACTORY_PGHOST is empty in $FDB_CONFIG (create.sh records it)"
fdb_need_tools psql openssl python3 infisical
trap 'unset OLD NEW NEW_VERIFIER OLD_VERIFIER STORED' EXIT

OLD="$(fdb_get_password)"
[[ "$OLD" =~ $FDB_PASSWORD_RE ]] \
    || fdb_fail "current password" "$FACTORY_PASSWORD_KEY is missing or not 48 lowercase hex characters (run infisical login; if it is lost, create.sh --recover)"
state="$(fdb_login_state "$OLD")"
[ "$state" = ok ] \
    || fdb_fail "current password" "the stored password does not log in ($state); nothing changed (if it is lost, create.sh --recover)"

fdb_say "checking Infisical write access (factory-control/$FACTORY_INFISICAL_ENV)"
fdb_write_marker

NEW="$(fdb_new_password)"
NEW_VERIFIER="$(fdb_verifier "$NEW")"

fdb_say "changing the password (as $FACTORY_PGUSER)"
fdb_set_verifier "$OLD" "$NEW_VERIFIER" || fdb_fail "change password" "ALTER ROLE failed; nothing changed"

fdb_say "storing the new password in Infisical"
if ! fdb_store_password "$NEW" && [ "$(fdb_get_password)" != "$NEW" ]; then
    fdb_say "could not store the new password; rolling back"
    OLD_VERIFIER="$(fdb_verifier "$OLD")"
    fdb_wait_login "$NEW" ok \
        || fdb_fail rollback "the new password is not accepted ($FDB_LAST_LOGIN_STATE); use create.sh --recover"
    fdb_set_verifier "$NEW" "$OLD_VERIFIER" || fdb_fail rollback "ALTER ROLE back failed; use create.sh --recover"
    fdb_wait_login "$OLD" ok \
        || fdb_fail rollback "the old password is not accepted after rollback ($FDB_LAST_LOGIN_STATE); use create.sh --recover"
    fdb_fail store "rotation rolled back: the database and Infisical still hold the old password"
fi
STORED="$(fdb_get_password)"
[ "$STORED" = "$NEW" ] || fdb_fail "read back" "Infisical returned a different value; use create.sh --recover"

fdb_say "logging in with the new password"
fdb_wait_login "$STORED" ok || fdb_fail login "the new password is not accepted ($FDB_LAST_LOGIN_STATE)"
fdb_verify "$STORED"
fdb_wait_login "$OLD" refused \
    || fdb_fail "old password" "still not refused after ${FDB_WAIT}s ($FDB_LAST_LOGIN_STATE)"

fdb_say "ok: password rotated; the old one is refused"
