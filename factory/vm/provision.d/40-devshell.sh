#!/usr/bin/env bash
# Build the repo's dev shell from /opt/factory, keep it as a GC root, and check both users can use it.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"

before="$(readlink -f "$DEVSHELL_PROFILE" || true)"
"$NIX_BIN/nix" develop --no-update-lock-file --profile "$DEVSHELL_PROFILE" "$FACTORY_DIR" --command true
after="$(readlink -f "$DEVSHELL_PROFILE")"
if [[ "$after" != "$before" ]]; then
    "$NIX_BIN/nix-env" --profile "$DEVSHELL_PROFILE" --delete-generations old
    changed "built dev shell ${after#/nix/store/}, GC root $DEVSHELL_PROFILE"
fi

for user in "${FACTORY_USERS[@]}"; do
    out="$(devshell_run "$user" uv --version)" || die "$user: nix develop $FACTORY_DIR --command uv --version failed"
    grep -qE '^uv [0-9]' <<< "$out" || die "$user: no uv version in dev shell output"
    echo "$user: $(grep -E '^uv [0-9]' <<< "$out")"
done
