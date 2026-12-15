# Shared by provision, its steps in provision.d/ and self-check. Sourced, not run.
# shellcheck shell=bash disable=SC2034

NIX_BIN=/nix/var/nix/profiles/default/bin
FACTORY_DIR=/opt/factory
FACTORY_URL=https://github.com/infra-anoop/2026-software-lab.git
DEVSHELL_PROFILE=/nix/var/nix/profiles/factory-devshell
# The dev shell's environment, written by provision.d/40-devshell.sh from DEVSHELL_PROFILE. Sourcing it
# needs no Nix daemon, which factory-agent may not use (root/etc/nix/nix.conf, allowed-users).
DEVSHELL_ENV=/var/lib/factory/devshell.env
# Tools root installs for the factory users (Spec Kit), on PATH in the dev shell environment.
TOOLS_DIR=/opt/factory-tools
TOOLS_BIN="$TOOLS_DIR/bin"
FACTORY_USERS=(factory-worker factory-agent)
VM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Identity (bootstrap). project.env holds identifiers only; the client secret is in factory-worker's home.
PROJECT_ENV=/etc/factory/project.env
PROJECT_ENV_KEYS=(FACTORY_PROJECT FACTORY_TASK_QUEUE FACTORY_INFISICAL_PROJECT_ID FACTORY_INFISICAL_ENV
    FACTORY_INFISICAL_CLIENT_ID FACTORY_INFISICAL_CLIENT_SECRET_FILE)
# The client ID and lab-dev project ID every VM enrolls with, kept in the repo (S4-23).
ENROLLMENT_ENV="$VM_DIR/enrollment.env"
WORKER_SECRETS_DIR=/home/factory-worker/secrets
CLIENT_SECRET_FILE="$WORKER_SECRETS_DIR/infisical-client-secret"
INFISICAL_ENV=dev
COPILOT_TOKEN_KEY=COPILOT_GITHUB_TOKEN
# Queue version until factory/definition/factory.yaml sets factory_version.
FACTORY_VERSION_UNSET=v0.0.0
SLUG_RE='^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$'
INFISICAL_ID_RE='^[A-Za-z0-9._-]{1,128}$'

# Agent runs (decisions 29, 47). agent-launch, as factory-worker, hands the token and the prompt to one
# factory-agent@<run-id>.service as systemd credentials. The unit file and the polkit rule repeat these.
RUN_ID_RE='^[a-z0-9][a-z0-9-]{0,62}$'
AGENT_UNIT=factory-agent
LAUNCH_DIR=/run/factory-worker
# Held by agent-launch for a whole run: one agent run at a time per VM (R5). Not a run ID (leading dot).
LAUNCH_LOCK="$LAUNCH_DIR/.agent-launch.lock"
RUNS_DIR=/var/log/factory-runs
TOKEN_CREDENTIAL=copilot-github-token
PROMPT_CREDENTIAL=prompt
PROBE_UNIT=factory-polkit-probe.service

# The OS layer (decision 48), applied by provision.d/30-os-layer.sh: root/ mirrors the target paths, and
# the manifest lists the files it installed, so files later dropped from root/ are removed.
OS_TREE="$VM_DIR/root"
OS_PACKAGES="$VM_DIR/packages.txt"
OS_MANIFEST=/var/lib/factory/os-layer.manifest
# Keeps an otherwise empty directory of root/ in git; its directory is created, the file is not installed.
TREE_PLACEHOLDER=.gitkeep

# factory-agent's egress fence (decision 46). root/etc/nftables.d/factory-egress.nft repeats the address.
FACTORY_DNS_ADDR=127.0.10.53
FACTORY_DNS_UNIT=factory-dns.service
FACTORY_DNS_CONF=/run/factory-dns/dnsmasq.conf
EGRESS_UNIT=factory-egress.service
EGRESS_TABLE=(inet factory_egress)
EGRESS_ALLOW=/etc/factory/egress-allow.txt
DOMAIN_RE='^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$'

export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# Steps write their status lines to fd 3 (provision's terminal) and everything else to the log.
if ! { true >&3; } 2>/dev/null; then
    exec 3>&1
fi

changed() {
    echo "${STEP_NAME:-step}: changed: $*" >&3
    if [[ -n "${PROVISION_CHANGES:-}" ]]; then
        echo "${STEP_NAME:-step}: $*" >> "$PROVISION_CHANGES"
    fi
}

die() {
    echo "${STEP_NAME:-${0##*/}}: error: $*" >&2
    exit 1
}

require_root() {
    if [[ $EUID -ne 0 ]]; then
        echo "${0##*/}: must run as root (sudo $0)" >&2
        exit 1
    fi
}

read_pin() {
    local value
    value="$(tr -d '[:space:]' < "$1")"
    [[ -n "$value" ]] || die "$1 is empty"
    echo "$value"
}

nix_version() {
    "$NIX_BIN/nix" --version 2>/dev/null | awk '{print $NF}' || true
}

user_home() {
    getent passwd "$1" | cut -d: -f6
}

# Target paths of the files in root/, one per line, sorted.
tree_files() {
    (cd "$OS_TREE" && find . -type f ! -name "$TREE_PLACEHOLDER" -printf '/%P\n') | LC_ALL=C sort
}

# Target paths of the directories in root/, parents first.
tree_dirs() {
    (cd "$OS_TREE" && find . -mindepth 1 -type d -printf '/%P\n') | LC_ALL=C sort
}

# Package names in packages.txt, one per line.
os_packages() {
    sed -e 's/#.*//' -e 's/[[:space:]]//g' "$OS_PACKAGES" | grep -v '^$' || true
}

package_installed() {
    [[ "$(dpkg-query -W -f='${Status}' "$1" 2>/dev/null || true)" == "install ok installed" ]]
}

# Run a command as a factory user with a clean environment, from that user's home. Root switches with
# runuser; the user itself (agent-launch as factory-worker) runs the command directly.
as_user() {
    local user="$1" home switch=()
    shift
    home="$(user_home "$user")"
    [[ -n "$home" ]] || return 1
    [[ "$(id -un)" == "$user" ]] || switch=(runuser -u "$user" --)
    "${switch[@]}" env -i -C "$home" HOME="$home" USER="$user" LOGNAME="$user" \
        PATH="$NIX_BIN:/usr/local/bin:/usr/bin:/bin" "$@"
}

# Args: environment file, tools directory, command. Sources the dev shell environment without its
# shellHook's banner, puts the tools directory first on PATH, runs the command and removes the
# environment's temporary directory.
read -r -d '' DEVSHELL_SCRIPT <<'EOF' || true
env_file="$1" tools="$2"
shift 2
source "$env_file" > /dev/null 2>&1 < /dev/null
trap 'rm -rf -- "${NIX_BUILD_TOP:-/nonexistent}"' EXIT
PATH="$tools:$PATH"
"$@"
EOF

# Run a command in the dev shell's environment as a factory user or root, from DEVSHELL_ENV.
devshell_run() {
    local user="$1"
    shift
    if [[ ! -r "$DEVSHELL_ENV" ]]; then
        echo "$DEVSHELL_ENV is missing; run provision" >&2
        return 1
    fi
    as_user "$user" bash -c "$DEVSHELL_SCRIPT" devshell "$DEVSHELL_ENV" "$TOOLS_BIN" "$@"
}

specify_version() {
    devshell_run "$1" bash -c 'command -v specify >/dev/null || exit 0; specify version' 2>/dev/null \
        | grep 'CLI Version' | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n 1 || true
}

# Lines of EGRESS_ALLOW (or the given file) that are not comments or blank, one per line.
egress_domains() {
    sed -e 's/#.*//' -e 's/[[:space:]]//g' "${1:-$EGRESS_ALLOW}" | grep -v '^$' || true
}

# Args: key, optional file (default PROJECT_ENV; ENROLLMENT_ENV for the repo's identifiers, S4-23).
project_setting() {
    local file="${2:-$PROJECT_ENV}"
    [[ -f "$file" ]] || return 0
    sed -n "s/^$1=//p" "$file" | tail -n 1
}

# vX.Y.Z from factory_version in the provisioned checkout's definition/factory.yaml, else FACTORY_VERSION_UNSET.
factory_version() {
    local file="$FACTORY_DIR/factory/definition/factory.yaml" v
    if [[ ! -f "$file" ]]; then
        echo "$FACTORY_VERSION_UNSET"
        return 0
    fi
    v="$(sed -n 's/^factory_version:[[:space:]]*//p' "$file" | head -n 1 | tr -d "\"' \r")"
    v="${v%%#*}"
    v="${v#factory-}"
    [[ "$v" =~ ^v?[0-9]+\.[0-9]+\.[0-9]+$ ]] || return 1
    echo "v${v#v}"
}

# Runs as factory-worker inside the dev shell. Args: secret file, client ID, project ID, environment,
# optional key, optional output file. The client secret reaches `infisical login` only through that
# process's environment (INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET), and the access token reaches
# `infisical secrets get` only through INFISICAL_TOKEN; /proc/<pid>/environ is readable only by the
# same user and root. Neither value is printed. The key's value goes straight into awk, which only
# counts non-empty lines, or, with an output file, into that new file (mode 0600), which awk then counts.
# A CLI failure is reported as a fixed category matched from its output (R7); the output itself, with
# the secret and the token redacted, goes only to an "identity-test-raw:" line for the caller's log.
read -r -d '' IDENTITY_TEST_SCRIPT <<'EOF' || true
set -uo pipefail
secret_file="$1" client_id="$2" project_id="$3" env="$4" key="${5:-}" out="${6:-}"
say() { echo "identity-test: $*"; exit 0; }
export INFISICAL_DISABLE_UPDATE_CHECK=true INFISICAL_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
command -v infisical >/dev/null || say "login-failed: infisical is not in the dev shell"
secret="" token=""
IFS= read -r secret < "$secret_file" || [[ -n "$secret" ]] || say "login-failed: cannot read $secret_file"
err="$(mktemp "$HOME/.identity-test.XXXXXX")" || say "login-failed: cannot create a temporary file"
trap 'rm -f "$err"' EXIT
# Arg: login or read. Prints the redacted output as a raw line, then one category (Infisical CLI 0.45).
category() {
    local t raw
    t="$(tr -d '\r' < "$err")"
    raw="$(grep -v '^[[:space:]]*$' <<< "$t" | tail -n 5 | tr '\n' ' ')"
    [[ -n "$secret" ]] && raw="${raw//"$secret"/[redacted]}"
    [[ -n "$token" ]] && raw="${raw//"$token"/[redacted]}"
    echo "identity-test-raw: $1: ${raw:-no error output}"
    if [[ "$t" =~ unable\ to\ complete\ api\ request|dial\ tcp|no\ such\ host|connection\ refused|i/o\ timeout|deadline\ exceeded|TLS\ handshake|network\ is\ unreachable ]]; then
        echo "network error"
    elif [[ "$t" =~ (status-code=|Response\ Code:\ )40[13]|Invalid\ credentials|revoked ]]; then
        if [[ $1 == login ]]; then echo "login refused"; else echo "access denied"; fi
    elif [[ $1 == read && "$t" =~ (status-code=|Response\ Code:\ )404|[Nn]ot\ found ]]; then
        echo "project or environment not found"
    else
        echo "unexpected output"
    fi
}
fail_with() {
    local lines
    lines="$(category "$2")"
    echo "${lines%$'\n'*}"
    say "$1: ${lines##*$'\n'}"
}
token="$(INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET="$secret" infisical login --method=universal-auth \
    --client-id="$client_id" --silent --plain 2>"$err")"
rc=$?
token="${token//[[:space:]]/}"
[[ $rc == 0 && -n "$token" ]] || fail_with login-failed login
[[ -n "$key" ]] || say "ok: login"
get_value() {
    INFISICAL_TOKEN="$token" infisical secrets get "$key" --projectId "$project_id" --env "$env" \
        --path / --plain --silent 2>"$err"
}
count_lines() { awk 'NF && $0 != "*not found*" { n++ } END { print n + 0 }' "$@"; }
if [[ -z "$out" ]]; then
    found="$(get_value | count_lines; exit "${PIPESTATUS[0]}")"
    rc=$?
    [[ $rc == 0 ]] || fail_with read-failed read
    [[ "$found" == 1 ]] || say "missing: secret not found"
    say "ok: $key found"
fi
[[ ! -e "$out" ]] || say "read-failed: $out already exists"
(umask 077 && : > "$out" && chmod 0600 "$out" && get_value > "$out")
rc=$?
found="$(count_lines "$out" 2>/dev/null)"
[[ $rc == 0 ]] || { rm -f "$out"; fail_with read-failed read; }
[[ "$found" == 1 ]] || { rm -f "$out"; say "missing: secret not found"; }
say "ok: $key written to $out"
EOF

# When set (bootstrap: its root-only log), worker_identity_test appends the redacted CLI output there (R7).
IDENTITY_TEST_LOG=""

# Args: secret file, client ID, project ID, environment, optional key, optional output file (which
# receives the key's value). Prints "<status>: <detail>" (ok, login-failed, read-failed or missing),
# where a failure's detail is a fixed category, never the CLI's output (R7); returns 0 only for ok.
worker_identity_test() {
    local out result
    out="$(devshell_run factory-worker bash -c "$IDENTITY_TEST_SCRIPT" identity-test "$@" < /dev/null 2>&1 || true)"
    result="$(grep '^identity-test: ' <<< "$out" | tail -n 1 || true)"
    if [[ -n "$IDENTITY_TEST_LOG" ]]; then
        if [[ -n "$result" ]]; then
            grep '^identity-test-raw: ' <<< "$out" >> "$IDENTITY_TEST_LOG" || true
        else
            tail -n 2 <<< "$out" | sed 's/^/identity-test-raw: dev shell: /' >> "$IDENTITY_TEST_LOG" || true
        fi
    fi
    if [[ -z "$result" ]]; then
        echo "login-failed: unexpected output (the test did not run in the dev shell)"
        return 1
    fi
    result="${result#identity-test: }"
    echo "$result"
    [[ "$result" == ok:* ]]
}
