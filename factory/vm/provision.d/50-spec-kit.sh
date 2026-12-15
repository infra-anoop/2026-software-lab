#!/usr/bin/env bash
# Spec Kit (specify) at the version in spec-kit.version, installed by root into TOOLS_DIR, which the dev
# shell environment puts on the factory users' PATH. Root installs it because factory-agent's network
# is fenced (decision 46) and Spec Kit's dependencies come from PyPI; the agent cannot change it either.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"
umask 022

pinned="$(read_pin "$VM_DIR/spec-kit.version")"
pinned="${pinned#v}"

if [[ "$(specify_version factory-agent)" != "$pinned" ]]; then
    install -d -m 0755 -o root -g root "$TOOLS_DIR"
    devshell_run root env UV_TOOL_DIR="$TOOLS_DIR/uv-tools" UV_TOOL_BIN_DIR="$TOOLS_BIN" \
        bash "$FACTORY_DIR/factory/vm/install-spec-kit.sh"
    installed="$(specify_version factory-agent)"
    [[ "$installed" == "$pinned" ]] || die "factory-agent: specify reports '${installed:-nothing}', expected $pinned"
    changed "installed spec-kit $pinned in $TOOLS_DIR"
fi
