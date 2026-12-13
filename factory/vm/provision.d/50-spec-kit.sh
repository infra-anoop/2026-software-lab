#!/usr/bin/env bash
# Spec Kit (specify) for the agent user, at the version in spec-kit.version.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"

pinned="$(read_pin "$VM_DIR/spec-kit.version")"
pinned="${pinned#v}"

if [[ "$(specify_version factory-agent)" != "$pinned" ]]; then
    devshell_run factory-agent bash "$FACTORY_DIR/factory/vm/install-spec-kit.sh"
    installed="$(specify_version factory-agent)"
    [[ "$installed" == "$pinned" ]] || die "factory-agent: specify reports '${installed:-nothing}', expected $pinned"
    changed "installed spec-kit $pinned for factory-agent"
fi
