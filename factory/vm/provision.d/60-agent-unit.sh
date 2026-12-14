#!/usr/bin/env bash
# The agent unit template (decision 29), the polkit rule that lets factory-worker start and stop only
# those units, the launcher's runtime directory and the run log directory.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"

# systemd asks polkitd before letting a user other than root manage a unit.
if [[ "$(dpkg-query -W -f='${Status}' polkitd 2>/dev/null || true)" != "install ok installed" ]]; then
    apt-get update -q
    DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends polkitd
    changed "installed polkitd $(dpkg-query -W -f='${Version}' polkitd)"
fi
[[ -d /etc/polkit-1/rules.d ]] || die "polkitd is installed but /etc/polkit-1/rules.d is missing"

reload=no
for pair in "${AGENT_FILES[@]}"; do
    read -r src dst <<< "$pair"
    if ! cmp -s "$VM_DIR/$src" "$dst" || [[ "$(stat -c '%U:%G %a' "$dst")" != "root:root 644" ]]; then
        install -D -m 0644 -o root -g root "$VM_DIR/$src" "$dst"
        changed "installed $dst"
        [[ "$dst" != /etc/systemd/system/* ]] || reload=yes
    fi
done

if [[ ! -d "$AGENT_DROPIN_DIR" ]]; then
    install -d -m 0755 -o root -g root "$AGENT_DROPIN_DIR"
    changed "created $AGENT_DROPIN_DIR"
fi
for src in "$VM_DIR/$AGENT_DROPIN_SRC"/*.conf; do
    [[ -e "$src" ]] || continue
    dst="$AGENT_DROPIN_DIR/$(basename "$src")"
    if ! cmp -s "$src" "$dst"; then
        install -m 0644 -o root -g root "$src" "$dst"
        changed "installed $dst"
        reload=yes
    fi
done
for dst in "$AGENT_DROPIN_DIR"/*.conf; do
    [[ -e "$dst" && ! -e "$VM_DIR/$AGENT_DROPIN_SRC/$(basename "$dst")" ]] || continue
    rm -f "$dst"
    changed "removed $dst (not in factory/vm/$AGENT_DROPIN_SRC)"
    reload=yes
done
if [[ $reload == yes ]]; then
    systemctl daemon-reload
fi

if [[ "$(stat -c '%U:%G %a' "$LAUNCH_DIR" 2>/dev/null)" != "factory-worker:factory-worker 700" \
    || "$(stat -c '%U:%G %a' "$RUNS_DIR" 2>/dev/null)" != "root:factory-worker 2750" ]]; then
    systemd-tmpfiles --create /etc/tmpfiles.d/factory.conf
    changed "created $LAUNCH_DIR (factory-worker, 0700) and $RUNS_DIR (root:factory-worker, 2750)"
fi
