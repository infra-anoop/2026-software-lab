# shellcheck shell=bash
# Shared by create.sh and rotate.sh (sourced, not run).
#
# Passwords and tokens live only in shell variables. They never appear in process
# arguments, files, logs or the terminal: psql gets the password through PGPASSWORD,
# Infisical through `KEY=@<(printf ...)`, and SQL holding a verifier goes in on stdin.

FDB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FDB_LOGIN=factory
FDB_PASSWORD_RE='^[0-9a-f]{48}$'

fdb_say() {
    printf '%s: %s\n' "$FDB_SCRIPT" "$1"
}

fdb_fail() {  # step, message
    printf '%s: %s: %s\n' "$FDB_SCRIPT" "$1" "$2" >&2
    exit 1
}

fdb_load_config() {  # loads logins/$FDB_LOGIN.env
    [[ "$FDB_LOGIN" =~ ^[a-z][a-z0-9_-]*$ ]] || fdb_fail config "login profile name must be lowercase letters, digits, _ or -"
    FDB_CONFIG="${FACTORY_LOGINS_DIR:-$FDB_DIR/logins}/$FDB_LOGIN.env"
    [ -f "$FDB_CONFIG" ] || fdb_fail config "missing $FDB_CONFIG (no login profile $FDB_LOGIN)"
    # shellcheck source=logins/factory.env
    . "$FDB_CONFIG"
    local v
    for v in SUPABASE_PROJECT_REF FACTORY_PGHOST FACTORY_PGPORT FACTORY_PGDATABASE FACTORY_PGUSER FACTORY_PGSSLMODE \
        FACTORY_INFISICAL_PROJECT_ID FACTORY_INFISICAL_ENV FACTORY_INFISICAL_PATH FACTORY_PASSWORD_KEY \
        FACTORY_ROLE_SQL FACTORY_VERIFY_SQL; do
        [ -n "${!v:-}" ] || fdb_fail config "$v is empty in $FDB_CONFIG"
    done
    # The login is the pooler user without its ".<project ref>" suffix; it goes into SQL unquoted.
    FDB_ROLE="${FACTORY_PGUSER%%.*}"
    [[ "$FDB_ROLE" =~ ^[a-z_][a-z0-9_]*$ ]] || fdb_fail config "FACTORY_PGUSER in $FDB_CONFIG does not start with a plain login name"
    for v in FACTORY_ROLE_SQL FACTORY_VERIFY_SQL; do
        [[ "${!v}" =~ ^[a-z0-9_]+\.sql$ ]] && [ -f "$FDB_DIR/${!v}" ] \
            || fdb_fail config "$v in $FDB_CONFIG is not a .sql file in $FDB_DIR"
    done
    FDB_WAIT="${FACTORY_LOGIN_WAIT_SECONDS:-60}"
    FDB_INTERVAL="${FACTORY_LOGIN_WAIT_INTERVAL:-5}"
}

fdb_need_tools() {
    local t
    for t in "$@"; do
        command -v "$t" >/dev/null || fdb_fail tools "$t not found (run inside nix develop)"
    done
}

fdb_new_password() {  # prints a new password (capture it)
    local p
    p="$(openssl rand -hex 24 | tr -d '\n')"
    [[ "$p" =~ $FDB_PASSWORD_RE ]] || fdb_fail "generate password" "openssl output is not 48 lowercase hex characters"
    printf '%s' "$p"
}

fdb_verifier() {  # password → SCRAM-SHA-256 verifier
    printf '%s' "$1" | python3 "$FDB_DIR/scram_verifier.py"
}

fdb_infisical() {
    infisical "$@" --projectId "$FACTORY_INFISICAL_PROJECT_ID" --env "$FACTORY_INFISICAL_ENV" \
        --path "$FACTORY_INFISICAL_PATH" --silent
}

fdb_get_password() {  # prints the stored password, or nothing when it is absent or unreadable
    local out
    out="$(fdb_infisical secrets get "$FACTORY_PASSWORD_KEY" --plain 2>/dev/null)" || return 0
    [ "$out" = "*not found*" ] && return 0
    printf '%s' "$out"
}

fdb_store_password() {  # password; up to 3 attempts. The CLI echoes what it set, so output is dropped.
    local attempt
    for attempt in 1 2 3; do
        if fdb_infisical secrets set "$FACTORY_PASSWORD_KEY=@"<(printf '%s' "$1") >/dev/null 2>&1; then
            return 0
        fi
        [ "$attempt" = 3 ] || sleep 2
    done
    return 1
}

fdb_write_marker() {  # proves the Infisical login can write before anything else changes
    local at
    at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    fdb_infisical secrets set "${FACTORY_PASSWORD_KEY}_ROTATED_AT=$at" >/dev/null 2>&1 \
        || fdb_fail "Infisical write check" "cannot write ${FACTORY_PASSWORD_KEY}_ROTATED_AT in Infisical (run infisical login)"
}

fdb_psql() {  # password, psql args...
    local pw="$1"
    shift
    PGPASSWORD="$pw" PGPASSFILE=/dev/null PGHOST="$FACTORY_PGHOST" PGPORT="$FACTORY_PGPORT" \
        PGDATABASE="$FACTORY_PGDATABASE" PGUSER="$FACTORY_PGUSER" PGSSLMODE="$FACTORY_PGSSLMODE" \
        PGCONNECT_TIMEOUT=10 PGAPPNAME=factory-bootstrap \
        psql -X -q -v ON_ERROR_STOP=1 "$@"
}

fdb_login_state() {  # password → prints ok, refused, or error: <psql message>
    local out rc=0
    out="$(fdb_psql "$1" -At -c 'SELECT current_user' 2>&1)" || rc=$?
    if [ "$rc" = 0 ] && [ "$out" = "$FDB_ROLE" ]; then
        echo ok
    elif [ "$rc" != 0 ] && grep -qiE 'authentication failed|wrong password|invalid password' <<<"$out"; then
        echo refused
    else
        echo "error: $(tr '\n' ' ' <<<"$out")"
    fi
}

fdb_wait_login() {  # password, ok|refused. The pooler may cache credentials for a short while.
    local deadline=$((SECONDS + FDB_WAIT))
    while :; do
        FDB_LAST_LOGIN_STATE="$(fdb_login_state "$1")"
        [ "$FDB_LAST_LOGIN_STATE" = "$2" ] && return 0
        [ "$SECONDS" -lt "$deadline" ] || return 1
        sleep "$FDB_INTERVAL"
    done
}

fdb_set_verifier() {  # login password, verifier. Output dropped: errors would echo the statement.
    printf "ALTER ROLE %s PASSWORD '%s';\n" "$FDB_ROLE" "$2" | fdb_psql "$1" -f - >/dev/null 2>&1
}

fdb_verify() {  # password
    fdb_psql "$1" -f "$FDB_DIR/$FACTORY_VERIFY_SQL" >/dev/null \
        || fdb_fail verify "$FACTORY_VERIFY_SQL failed as $FACTORY_PGUSER"
}
