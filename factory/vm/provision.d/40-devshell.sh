#!/usr/bin/env bash
# Build the repo's dev shell from /opt/factory, keep it as a GC root, write its environment to
# DEVSHELL_ENV (generated state, not part of root/), and check both users can use it without Nix.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"
umask 022

before="$(readlink -f "$DEVSHELL_PROFILE" || true)"
"$NIX_BIN/nix" develop --no-update-lock-file --profile "$DEVSHELL_PROFILE" "$FACTORY_DIR" --command true
after="$(readlink -f "$DEVSHELL_PROFILE")"
if [[ "$after" != "$before" ]]; then
    "$NIX_BIN/nix-env" --profile "$DEVSHELL_PROFILE" --delete-generations old
    changed "built dev shell ${after#/nix/store/}, GC root $DEVSHELL_PROFILE"
fi

install -d -m 0755 -o root -g root "$(dirname "$DEVSHELL_ENV")"
env_new="$(mktemp "$DEVSHELL_ENV.XXXXXX")"
trap 'rm -f "$env_new"' EXIT
# print-dev-env embeds the current directory (out, prefix and an -rpath in NIX_LDFLAGS become
# $PWD/outputs/out), so render from FACTORY_DIR to get the same file wherever provision is started;
# self-check compares against a render from the same directory.
(cd "$FACTORY_DIR" && "$NIX_BIN/nix" print-dev-env "$DEVSHELL_PROFILE") > "$env_new"
grep -q '^export PATH' "$env_new" || die "nix print-dev-env $DEVSHELL_PROFILE gave no environment"
if ! cmp -s "$env_new" "$DEVSHELL_ENV" || [[ "$(stat -c '%U:%G %a' "$DEVSHELL_ENV")" != "root:root 644" ]]; then
    chmod 0644 "$env_new"
    mv -f "$env_new" "$DEVSHELL_ENV"
    changed "wrote dev shell environment $DEVSHELL_ENV"
fi

for user in "${FACTORY_USERS[@]}"; do
    out="$(devshell_run "$user" uv --version)" || die "$user: uv --version in $DEVSHELL_ENV failed"
    grep -qE '^uv [0-9]' <<< "$out" || die "$user: no uv version in dev shell output"
    echo "$user: $(grep -E '^uv [0-9]' <<< "$out")"
done
