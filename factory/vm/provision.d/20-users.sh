#!/usr/bin/env bash
# The step worker's and the agent's system users: own home (0700), no password, no sudo.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"

for user in "${FACTORY_USERS[@]}"; do
    home="/home/$user"

    if ! id "$user" >/dev/null 2>&1; then
        useradd --system --user-group --create-home --home-dir "$home" --shell /bin/bash "$user"
        chmod 0700 "$home"
        changed "created $user"
    fi

    if [[ "$(user_home "$user")" != "$home" ]]; then
        usermod --home "$home" "$user"
        changed "$user: home set to $home"
    fi
    if [[ "$(getent passwd "$user" | cut -d: -f7)" != /bin/bash ]]; then
        usermod --shell /bin/bash "$user"
        changed "$user: shell set to /bin/bash"
    fi

    group="$(id -gn "$user")"
    if [[ ! -d "$home" ]]; then
        install -d -m 0700 -o "$user" -g "$group" "$home"
        changed "$user: created $home"
    fi
    current="$(stat -c '%U:%G %a' "$home")"
    if [[ "$current" != "$user:$group 700" ]]; then
        chown "$user:$group" "$home"
        chmod 0700 "$home"
        changed "$user: $home set to $user:$group 0700 (was $current)"
    fi

    if [[ ! "$(getent shadow "$user" | cut -d: -f2)" =~ ^[!*]+$ ]]; then
        usermod --password '!' "$user"
        changed "$user: password removed"
    fi

    for admin_group in sudo admin wheel; do
        if [[ " $(id -nG "$user") " == *" $admin_group "* ]]; then
            gpasswd --delete "$user" "$admin_group" >/dev/null
            changed "$user: removed from group $admin_group"
        fi
    done
    sudo_rights="$(sudo -n -l -U "$user" 2>&1 || true)"
    if [[ "$sudo_rights" != *"is not allowed to run sudo"* ]]; then
        die "$user has sudo rights from a sudoers file; remove them by hand"
    fi
done
