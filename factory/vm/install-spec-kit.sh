#!/usr/bin/env bash
# Install the pinned Spec Kit CLI (specify) with uv; idempotent.
# Used by the devcontainer (postCreateCommand) and, from step 4.2, by factory/vm/provision.
# The pinned tag lives in spec-kit.version next to this script.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
tag="$(tr -d '[:space:]' < "$script_dir/spec-kit.version")"
version="${tag#v}"

if [[ -z "$tag" ]]; then
    echo "error: $script_dir/spec-kit.version is empty" >&2
    exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
    echo "error: uv is not on PATH; run this inside the repo's Nix dev shell (nix develop --command bash $0)" >&2
    exit 1
fi

PATH="$(uv tool dir --bin):$PATH"

installed_version() {
    command -v specify >/dev/null 2>&1 || return 0
    specify version 2>/dev/null | grep 'CLI Version' | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n 1 || true
}

if [[ "$(installed_version)" == "$version" ]]; then
    echo "spec-kit $tag already installed"
    exit 0
fi

uv tool install specify-cli --force --from "git+https://github.com/github/spec-kit.git@$tag"

echo "spec-kit installed: $(installed_version)"
