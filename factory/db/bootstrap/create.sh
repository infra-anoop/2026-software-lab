#!/usr/bin/env bash
# One-time creation of a platform database login, as admin through the Supabase Management API.
#
#   factory/db/bootstrap/create.sh [--login <name>] [--recover]
#
# --login picks the profile logins/<name>.env (default factory). Run inside `nix develop` after
# `infisical login`. Reads a short-lived Supabase access token at a hidden prompt; revoke it
# right after. --recover gives an existing login a new password when the stored one is lost or
# no longer works. Rotation is rotate.sh (no admin). README.md.
set -euo pipefail

FDB_SCRIPT=create
# shellcheck source=lib.sh
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

usage() { echo "usage: $0 [--login <name>] [--recover]" >&2; exit 2; }
RECOVER=false
while [ "$#" -gt 0 ]; do
    case "$1" in
        --recover) RECOVER=true ;;
        --login) [ "$#" -ge 2 ] || usage; FDB_LOGIN="$2"; shift ;;
        *) usage ;;
    esac
    shift
done

fdb_load_config
fdb_need_tools psql curl jq openssl python3 infisical
FDB_SUPABASE_API="${FACTORY_SUPABASE_API:-https://api.supabase.com}"

TOKEN=""
finish() {
    local rc=$?
    if [ -n "$TOKEN" ]; then
        fdb_say "revoke the Supabase access token now (supabase.com: Account, Access Tokens)"
    fi
    unset TOKEN PASSWORD VERIFIER STORED
    exit "$rc"
}
trap finish EXIT

api() {  # path under /v1/projects/<ref>, [POST body on stdin] → body, newline, HTTP status
    local path="$1"
    shift
    curl -sS --max-time 60 -H @<(printf 'Authorization: Bearer %s\n' "$TOKEN") "$@" \
        -w '\n%{http_code}' "$FDB_SUPABASE_API/v1/projects/$SUPABASE_PROJECT_REF$path"
}

api_query() {  # SQL on stdin → body, newline, HTTP status. Never print the body: it echoes the SQL.
    jq -Rs '{query: .}' | api /database/query -H 'Content-Type: application/json' --data-binary @-
}

fdb_say "checking Infisical write access ($FACTORY_INFISICAL_ENV, ${FACTORY_PASSWORD_KEY}_ROTATED_AT)"
fdb_write_marker

if [ -n "$(fdb_get_password)" ] && ! $RECOVER; then
    fdb_fail "existing password" "$FACTORY_PASSWORD_KEY is already stored; use rotate.sh --login $FDB_LOGIN (or create.sh --login $FDB_LOGIN --recover if the login no longer accepts it)"
fi

if [ -t 0 ]; then
    printf 'Supabase access token (input hidden): ' >&2
fi
IFS= read -rs TOKEN || true
if [ -t 0 ]; then
    printf '\n' >&2
fi
[ -n "$TOKEN" ] || fdb_fail token "no token entered"

fdb_say "looking up the session pooler host"
resp="$(api /config/database/pooler)" || fdb_fail "pooler host" "request failed"
status="${resp##*$'\n'}"
[ "$status" = 200 ] || fdb_fail "pooler host" "Management API returned HTTP $status"
host="$(printf '%s' "${resp%$'\n'*}" | jq -r '
    [(if type == "array" then .[] else . end)
     | select(.database_type == "PRIMARY") | .db_host | strings | select(length > 0)][0] // empty')"
[[ "$host" =~ ^[a-z0-9.-]+$ ]] || fdb_fail "pooler host" "no PRIMARY pooler host in the response"
[ "$FACTORY_PGHOST" = "$host" ] || fdb_fail "pooler host" "Supabase reports $host but $FDB_CONFIG has $FACTORY_PGHOST"

resp="$(printf "SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '%s') AS present;" "$FDB_ROLE" \
    | api_query)" || fdb_fail "role check" "request failed"
status="${resp##*$'\n'}"
[[ "$status" =~ ^2[0-9][0-9]$ ]] || fdb_fail "role check" "Management API returned HTTP $status"
present="$(printf '%s' "${resp%$'\n'*}" | jq -r '.[0].present | if type == "boolean" then tostring else empty end')"
case "$present" in
    true)
        $RECOVER || fdb_fail "role check" "login $FDB_ROLE exists but $FACTORY_PASSWORD_KEY is not stored; rerun create.sh --login $FDB_LOGIN --recover to give it a new password"
        ;;
    false) ;;
    *) fdb_fail "role check" "unexpected response" ;;
esac

PASSWORD="$(fdb_new_password)"
VERIFIER="$(fdb_verifier "$PASSWORD")"

fdb_say "creating the $FDB_ROLE login ($FACTORY_ROLE_SQL)"
resp="$({
    printf 'BEGIN;\n'
    cat "$FDB_DIR/$FACTORY_ROLE_SQL"
    printf "\nALTER ROLE %s PASSWORD '%s';\nCOMMIT;\n" "$FDB_ROLE" "$VERIFIER"
} | api_query)" || fdb_fail "create login" "request failed"
status="${resp##*$'\n'}"
[[ "$status" =~ ^2[0-9][0-9]$ ]] || fdb_fail "create login" "Management API returned HTTP $status; nothing changed"
unset resp

fdb_say "storing the password in Infisical"
if ! fdb_store_password "$PASSWORD" && [ "$(fdb_get_password)" != "$PASSWORD" ]; then
    fdb_fail store "could not store $FACTORY_PASSWORD_KEY, so nobody holds the login's password: rerun create.sh --login $FDB_LOGIN --recover with a new token"
fi
STORED="$(fdb_get_password)"
[ "$STORED" = "$PASSWORD" ] || fdb_fail "read back" "Infisical returned a different value: rerun create.sh --login $FDB_LOGIN --recover"

fdb_say "logging in as $FACTORY_PGUSER"
fdb_wait_login "$STORED" ok || fdb_fail login "the new password is not accepted ($FDB_LAST_LOGIN_STATE)"
fdb_verify "$STORED"

fdb_say "ok: login $FDB_ROLE ready; password in Infisical $FACTORY_INFISICAL_ENV $FACTORY_PASSWORD_KEY"
