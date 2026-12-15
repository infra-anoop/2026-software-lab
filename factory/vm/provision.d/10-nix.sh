#!/usr/bin/env bash
# Multi-user (daemon) Nix at the version pinned in nix.version. Its settings, nix-command and flakes
# included, are in the OS layer (root/etc/nix/nix.conf, provision.d/20-os-layer.sh).
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"

pinned="$(read_pin "$VM_DIR/nix.version")"
installer_sha256="$(read_pin "$VM_DIR/nix-install.sha256")"
installed="$(nix_version)"

if [[ -z "$installed" ]]; then
    for tool in curl tar xz sha256sum; do
        command -v "$tool" >/dev/null || die "$tool is needed to install Nix"
    done
    tmp="$(mktemp -d)"
    trap 'rm -rf "$tmp"' EXIT
    curl -fsSL --retry 3 -o "$tmp/install" "https://releases.nixos.org/nix/nix-$pinned/install"
    echo "$installer_sha256  $tmp/install" | sha256sum --check --quiet - \
        || die "installer for nix $pinned does not match nix-install.sha256"
    # No channel: every tool comes from the repo's flake pins (decision 45, part 6).
    sh "$tmp/install" --daemon --yes --no-channel-add < /dev/null
    installed="$(nix_version)"
    [[ "$installed" == "$pinned" ]] || die "installed nix reports '${installed:-nothing}', expected $pinned"
    changed "installed nix $pinned (multi-user)"
elif [[ "$installed" != "$pinned" ]]; then
    die "nix $installed is installed but nix.version pins $pinned; upgrading an existing Nix is not automated yet"
fi

if ! systemctl is-enabled --quiet nix-daemon.socket || ! systemctl is-active --quiet nix-daemon.socket; then
    systemctl enable --now nix-daemon.socket
    changed "enabled nix-daemon.socket"
fi
