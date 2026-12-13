#!/usr/bin/env bash
# Read-only checkout of the lab repo at /opt/factory, at the commit provision runs from.
set -euo pipefail
# shellcheck source=../lib.sh
source "$(dirname "${BASH_SOURCE[0]}")/../lib.sh"

: "${FACTORY_SRC:?run from provision}" "${FACTORY_COMMIT:?run from provision}"
umask 022
git_f() { git -C "$FACTORY_DIR" "$@"; }

if [[ ! -d "$FACTORY_DIR/.git" ]]; then
    [[ ! -e "$FACTORY_DIR" ]] || die "$FACTORY_DIR exists but is not a git checkout; remove it first"
    git init --quiet "$FACTORY_DIR"
    git_f remote add origin "$FACTORY_URL"
    changed "created $FACTORY_DIR"
fi
exclude="$FACTORY_DIR/.git/info/exclude"
if ! grep -qxF /.provisioned-commit "$exclude" 2>/dev/null; then
    mkdir -p "$(dirname "$exclude")"
    echo /.provisioned-commit >> "$exclude"
fi

if [[ "$(git_f remote get-url origin 2>/dev/null || true)" != "$FACTORY_URL" ]]; then
    git_f remote remove origin 2>/dev/null || true
    git_f remote add origin "$FACTORY_URL"
    changed "origin set to $FACTORY_URL"
fi

if ! git_f cat-file -e "$FACTORY_COMMIT^{commit}" 2>/dev/null; then
    git_f -c safe.directory="$FACTORY_SRC" fetch --quiet --no-tags "$FACTORY_SRC" HEAD
fi
if [[ "$(git_f rev-parse --verify --quiet HEAD || true)" != "$FACTORY_COMMIT" ]]; then
    git_f checkout --quiet --force --detach "$FACTORY_COMMIT"
    changed "checked out ${FACTORY_COMMIT:0:12}"
fi
if [[ -n "$(git_f status --porcelain)" ]]; then
    git_f reset --quiet --hard
    git_f clean --quiet -fd
    changed "discarded local changes in $FACTORY_DIR"
fi

if [[ "$(cat "$FACTORY_DIR/.provisioned-commit" 2>/dev/null || true)" != "$FACTORY_COMMIT" ]]; then
    echo "$FACTORY_COMMIT" > "$FACTORY_DIR/.provisioned-commit"
    changed "recorded commit in $FACTORY_DIR/.provisioned-commit"
fi

if [[ -n "$(find "$FACTORY_DIR" \( ! -user root -o ! -group root -o \( ! -type l \( -perm /022 -o ! -perm -004 -o \( -type d ! -perm -001 \) \) \) \) -print -quit)" ]]; then
    chown -R -h root:root "$FACTORY_DIR"
    chmod -R a+rX,go-w "$FACTORY_DIR"
    changed "$FACTORY_DIR set to root-owned, world-readable"
fi

# Lets the factory users' git and Nix (libgit2) open a checkout they do not own.
safe_dirs="$(git config --system --get-all safe.directory 2>/dev/null || true)"
if ! grep -qxF "$FACTORY_DIR" <<< "$safe_dirs"; then
    git config --system --add safe.directory "$FACTORY_DIR"
    changed "added $FACTORY_DIR to safe.directory in /etc/gitconfig"
fi
