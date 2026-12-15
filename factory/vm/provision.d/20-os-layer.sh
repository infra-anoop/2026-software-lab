#!/usr/bin/env bash
# The OS layer (decision 48): the packages in packages.txt, the files in root/ at their target paths
# (root:root 0644), then the users, directories and units those files declare.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"
umask 022

missing=()
while read -r pkg; do
    package_installed "$pkg" || missing+=("$pkg")
done < <(os_packages)
if [[ ${#missing[@]} -gt 0 ]]; then
    apt-get update -q
    DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends "${missing[@]}"
    for pkg in "${missing[@]}"; do
        changed "installed package $pkg $(dpkg-query -W -f='${Version}' "$pkg")"
    done
fi

while read -r dir; do
    if [[ ! -d "$dir" ]]; then
        install -d -m 0755 -o root -g root "$dir"
        changed "created $dir"
    fi
done < <(tree_dirs)

mapfile -t files < <(tree_files)
declare -A in_tree=()
touched=()
for dst in "${files[@]}"; do
    in_tree[$dst]=1
    if ! cmp -s "$OS_TREE$dst" "$dst" || [[ "$(stat -c '%U:%G %a' "$dst")" != "root:root 644" ]]; then
        install -m 0644 -o root -g root "$OS_TREE$dst" "$dst"
        changed "installed $dst"
        touched+=("$dst")
    fi
done

previous=()
[[ ! -f "$OS_MANIFEST" ]] || mapfile -t previous < "$OS_MANIFEST"
for dst in "${previous[@]}"; do
    [[ -n "$dst" && -z "${in_tree[$dst]:-}" ]] || continue
    if [[ -e "$dst" || -L "$dst" ]]; then
        rm -f "$dst"
        changed "removed $dst (no longer in factory/vm/root)"
        touched+=("$dst")
    fi
done
manifest="$(printf '%s\n' "${files[@]}")"
if [[ "$(cat "$OS_MANIFEST" 2>/dev/null || true)" != "$manifest" ]]; then
    install -d -m 0755 -o root -g root "$(dirname "$OS_MANIFEST")"
    printf '%s\n' "$manifest" > "$OS_MANIFEST.new"
    chmod 0644 "$OS_MANIFEST.new"
    mv -f "$OS_MANIFEST.new" "$OS_MANIFEST"
    changed "recorded ${#files[@]} files in $OS_MANIFEST"
fi

mapfile -t sysusers_files < <(printf '%s\n' "${files[@]}" | grep '^/etc/sysusers\.d/.*\.conf$' || true)
if [[ ${#sysusers_files[@]} -gt 0 ]]; then
    accounts() { { getent passwd | sed 's/:.*//; s/^/user /'; getent group | sed 's/:.*//; s/^/group /'; } | LC_ALL=C sort; }
    before="$(accounts)"
    systemd-sysusers "${sysusers_files[@]}"
    while read -r kind name; do
        changed "created $kind $name"
    done < <(LC_ALL=C comm -13 <(echo "$before") <(accounts))
fi

mapfile -t tmpfiles_files < <(printf '%s\n' "${files[@]}" | grep '^/etc/tmpfiles\.d/.*\.conf$' || true)
if [[ ${#tmpfiles_files[@]} -gt 0 ]]; then
    paths_state() {
        local path
        awk '!/^[[:space:]]*(#|$)/ { print $2 }' "${tmpfiles_files[@]}" | while read -r path; do
            echo "$path $(stat -c '%U:%G %a' "$path" 2>/dev/null || echo missing)"
        done | LC_ALL=C sort
    }
    before="$(paths_state)"
    systemd-tmpfiles --create "${tmpfiles_files[@]}"
    while read -r path state; do
        changed "$path set to $state"
    done < <(LC_ALL=C comm -13 <(echo "$before") <(paths_state))
fi

# Restart only services whose own files changed. A template's running instances keep their settings.
reload=no
declare -A restart=()
for dst in "${touched[@]}"; do
    case "$dst" in
        /etc/systemd/system/*)
            reload=yes
            unit="${dst#/etc/systemd/system/}"
            unit="${unit%%/*}"
            unit="${unit%.d}"
            [[ "$unit" == *@.* ]] || restart[$unit]=1
            ;;
        /etc/nix/nix.conf) restart[nix-daemon.service]=1 ;;
        /etc/sysctl.d/*) restart[systemd-sysctl.service]=1 ;;
    esac
done
if [[ $reload == yes ]]; then
    systemctl daemon-reload
fi
for unit in "${!restart[@]}"; do
    systemctl try-restart "$unit"
    echo "restarted $unit if it was running"
done
