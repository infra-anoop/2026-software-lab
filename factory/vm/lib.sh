# Shared by provision, its steps in provision.d/ and self-check. Sourced, not run.
# shellcheck shell=bash disable=SC2034

NIX_BIN=/nix/var/nix/profiles/default/bin
FACTORY_DIR=/opt/factory
FACTORY_URL=https://github.com/infra-anoop/2026-software-lab.git
DEVSHELL_PROFILE=/nix/var/nix/profiles/factory-devshell
FACTORY_USERS=(factory-worker factory-agent)
VM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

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

# Run a command as a factory user with a clean environment, from that user's home.
as_user() {
    local user="$1" home
    shift
    home="$(user_home "$user")"
    [[ -n "$home" ]] || return 1
    runuser -u "$user" -- env -i -C "$home" HOME="$home" USER="$user" LOGNAME="$user" \
        PATH="$NIX_BIN:/usr/local/bin:/usr/bin:/bin" "$@"
}

devshell_run() {
    local user="$1"
    shift
    as_user "$user" nix develop "$FACTORY_DIR" --command "$@"
}

specify_version() {
    # shellcheck disable=SC2016 # expanded inside the dev shell
    devshell_run "$1" bash -c 'PATH="$(uv tool dir --bin):$PATH"; command -v specify >/dev/null || exit 0; specify version' 2>/dev/null \
        | grep 'CLI Version' | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n 1 || true
}
