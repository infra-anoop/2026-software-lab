#!/usr/bin/env bash
# The OS layer (decision 48): the packages in packages.txt, the files in root/ at their target paths
# (root:root 0644), then the users, directories and units those files declare. Runs after 20-repo.sh
# because units run scripts from the checkout in /opt/factory (factory-dns.service).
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
        if [[ "$dst" =~ ^/etc/systemd/system/[^/]+$ && "$dst" != *@.* ]]; then
            # R8: a unit that cannot be stopped and disabled is an error, not left behind.
            systemctl disable --now "${dst##*/}" || die "cannot stop and disable ${dst##*/}; $dst kept"
        fi
        rm -f "$dst"
        changed "removed $dst (no longer in factory/vm/root)"
        touched+=("$dst")
    fi
done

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
        /etc/nftables.d/*) restart[$EGRESS_UNIT]=1 ;;
    esac
done
if [[ $reload == yes ]]; then
    systemctl daemon-reload
fi

# Units in the tree with an [Install] section start at boot; the tree holds no symlinks, so enable them here.
declare -A started=()
for dst in "${files[@]}"; do
    [[ "$dst" =~ ^/etc/systemd/system/[^/]+$ && "$dst" != *@.* ]] || continue
    grep -q '^\[Install\]' "$dst" || continue
    unit="${dst##*/}"
    if ! systemctl is-enabled --quiet "$unit" || ! systemctl is-active --quiet "$unit"; then
        systemctl enable --now "$unit"
        changed "enabled and started $unit"
        started[$unit]=1
    fi
done

# factory-dns renders its configuration at start from the allow list, its render script (in the
# checkout) and resolv.conf; restart it when that rendering would now differ.
if systemctl is-active --quiet "$FACTORY_DNS_UNIT"; then
    rendered="$(mktemp)"
    "$FACTORY_DIR/factory/vm/factory-dns-config" "$rendered"
    if ! cmp -s "$rendered" "$FACTORY_DNS_CONF"; then
        restart[$FACTORY_DNS_UNIT]=1
        changed "$FACTORY_DNS_UNIT: configuration changed"
    fi
    rm -f "$rendered"
fi

for unit in "${!restart[@]}"; do
    [[ -z "${started[$unit]:-}" ]] || continue
    [[ "$(systemctl show -P LoadState "$unit")" == loaded ]] || continue
    systemctl try-restart "$unit"
    echo "restarted $unit if it was running"
done

# R8: recorded last, once the reload, removals and restarts above have all succeeded, so a failed run
# leaves the old manifest and the next run retries the removals.
manifest="$(printf '%s\n' "${files[@]}")"
if [[ "$(cat "$OS_MANIFEST" 2>/dev/null || true)" != "$manifest" ]]; then
    install -d -m 0755 -o root -g root "$(dirname "$OS_MANIFEST")"
    printf '%s\n' "$manifest" > "$OS_MANIFEST.new"
    chmod 0644 "$OS_MANIFEST.new"
    mv -f "$OS_MANIFEST.new" "$OS_MANIFEST"
    changed "recorded ${#files[@]} files in $OS_MANIFEST"
fi
