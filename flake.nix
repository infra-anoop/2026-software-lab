{
  # ═══════════════════════════════════════════════════════════════════════════
  # MULTI-TARGET NIX FLAKE (parameterized by apps/registry.json)
  # ═══════════════════════════════════════════════════════════════════════════
  #
  # This file used to hard-code a single app (research-auditor). It now reads
  # apps/registry.json (generated from apps/registry.yaml — see
  # scripts/validate_app_registry.py) so every registered application gets the
  # same *kinds* of build artifacts without duplicating Nix logic per app.
  #
  # ───────────────────────────────────────────────────────────────────────────
  # The “four deployment targets” (same mental model as before; see below)
  # ───────────────────────────────────────────────────────────────────────────
  #
  # Historically this flake described FOUR CATEGORIES of output — not “four
  # copies of the world per app.” Those categories are unchanged in meaning:
  #
  #   1. DEVELOPMENT SHELL — devShells.default
  #      - One shared interactive environment for the whole monorepo (uv, Python,
  #        git, compilers, …). You still `cd apps/<id>` for a specific app.
  #      - We do NOT emit one devShell per app: that would fragment tool versions
  #        and duplicate devcontainers; one shell matches how you actually work.
  #
  #   2. CLI APPLICATION — packages.<app-id>  (+ packages.default alias)
  #      - Per app: a small wrapper that runs `uv run … python -m app.main`.
  #      - `nix run .#<id>` picks the app by registry id (e.g. smart-writer).
  #      - `packages.default` points at the first app in the registry (stable
  #        entry for scripts and muscle memory); change registry order if the
  #        “primary” CLI should differ.
  #
  #   3. CI/CD CHECKS — checks.lint-<id>, checks.test-unit-<id>, …
  #      - Per app: ruff + bandit, pytest unit, pytest integration (same stages
  #        as the old single-app flake, now duplicated per registry entry).
  #      - `nix flake check` runs the matrix for every app + validate-container.
  #      - Integration checks still pull in that app’s CLI package so
  #        `<id> --version` exercises the same wrapper as local use.
  #
  #   4. DEPLOYMENT CONTAINER — packages.container-<id>  (+ packages.container)
  #      - Per app with ship.publish_container: a layered Docker image (HTTP
  #        entrypoint: uvicorn app.entrypoints.http:app). Image name comes from
  #        registry oci.image_name (for GHCR / Railway tagging).
  #      - `packages.container` is an alias for the *first* ship app in registry
  #        order (backward-compatible default for `nix build .#container`).
  #      - Nix requires flat `packages.<system>.<name>` values to be derivations;
  #        we cannot nest `packages.apps.<id>` — hence names like
  #        `container-smart-writer` instead of `containers.<id>`.
  #
  # So: you still have four *target types*; types 2–4 *fan out* per application.
  # Type 1 stays singular on purpose.
  #
  # ───────────────────────────────────────────────────────────────────────────
  # Common commands
  # ───────────────────────────────────────────────────────────────────────────
  #   nix develop
  #   nix flake check
  #   nix run .#default -- --help
  #   nix run .#smart-writer -- --help
  #   nix build .#container
  #   nix build .#container-smart-writer
  #
  # Vendor tools not in nixpkgs (or lagging there) come from our own pinned
  # recipes via mkVendorBinary (x86_64-linux only today), e.g. packages.copilot-cli.
  #
  # ═══════════════════════════════════════════════════════════════════════════

  description = "2026 Multi-Agent Lab - Complete Build Pipeline";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-24.11";
    # Only for the infisical CLI in the dev shell (24.11 ships 0.31.2); pinned commit.
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/9215894a320ddc5c43b6bae70a5aee66b7fe061a";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, nixpkgs-unstable, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs { inherit system; };
        pkgsUnstable = import nixpkgs-unstable { inherit system; };
        lib = pkgs.lib;

        # ─────────────────────────────────────────────────────────────────────
        # Registry (single source of truth for app list + metadata)
        # ─────────────────────────────────────────────────────────────────────
        # JSON is committed next to YAML so Nix can read it with builtins.fromJSON
        # without YAML tooling at eval time. Regenerate after editing YAML:
        #   uv run scripts/validate_app_registry.py --write-json
        registry = builtins.fromJSON (builtins.readFile ./apps/registry.json);
        applications = registry.applications;
        # Subset used for OCI builds (you can turn publish_container off per app).
        shipApps = builtins.filter (a: a.ship.publish_container) applications;

        # ─────────────────────────────────────────────────────────────────────
        # SHARED RUNTIME / DEV INPUTS (reused across CLI, checks, containers)
        # ─────────────────────────────────────────────────────────────────────
        runtimeDeps = with pkgs; [
          python312
          uv
          libffi
          zlib
          openssl
        ];

        devOnlyTools = (with pkgs; [
          git
          gh
          gcc
          pkg-config
          postgresql_16 # psql for factory/db/bootstrap
          curl
          jq
        ]) ++ [ pkgsUnstable.infisical ]
          ++ lib.attrValues vendorBinaries;

        # ─────────────────────────────────────────────────────────────────────
        # VENDOR BINARIES (our own small recipes, pinned by version + hash)
        # ─────────────────────────────────────────────────────────────────────
        # When to use: a fast-moving vendor tool that nixpkgs lags, shipped by
        # the vendor as one self-contained executable inside an archive. The
        # executable is copied byte for byte: no strip, no patchelf, no fixup
        # (large single-file executables break if rewritten). It still links
        # against the host's glibc/libstdc++, so it suits Ubuntu/Debian hosts
        # (Codespaces, project VMs), not NixOS.
        #
        # How to upgrade: change `version` and `hash` together. For npm
        # packages read both from the registry:
        #   npm view <package>@<version> dist.tarball dist.integrity
        #   (or https://registry.npmjs.org/<scope>%2f<name>/<version>)
        # dist.integrity is an SRI sha512 string that fetchurl takes as `hash`.
        # Then `nix develop --command <binName> --version` to confirm.
        mkVendorBinary = { pname, version, url, hash, binPath, binName }:
          pkgs.stdenvNoCC.mkDerivation {
            inherit pname version;
            src = pkgs.fetchurl { inherit url hash; };
            sourceRoot = ".";
            dontConfigure = true;
            dontBuild = true;
            dontStrip = true;
            dontPatchELF = true;
            dontFixup = true;
            installPhase = ''
              runHook preInstall
              install -Dm755 ${lib.escapeShellArg binPath} "$out/bin/${binName}"
              runHook postInstall
            '';
            meta = {
              mainProgram = binName;
              platforms = [ system ];
              sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
            };
          };

        # Per system; systems without an entry simply do not get the tool.
        vendorBinaries = lib.optionalAttrs (system == "x86_64-linux") {
          # GitHub Copilot CLI: npm platform package; tarball holds package/copilot.
          copilot-cli = mkVendorBinary rec {
            pname = "copilot-cli";
            version = "1.0.125";
            url = "https://registry.npmjs.org/@github/copilot-linux-x64/-/copilot-linux-x64-${version}.tgz";
            hash = "sha512-B1u13b9/zi1Q04lkZQv0liBHrbMeO4shFJEy59qQwrXRyZ2xcqM+oVgPcw0OLvb/TomtPBy/oCiDwkmaYM+GUQ==";
            binPath = "package/copilot";
            binName = "copilot";
          };
        };

        # Resolve apps/<id> from flake root; `app.path` must match registry (validated in YAML).
        appSrc = app: ./. + "/${app.path}";
        labSharedSrc = ./modules/lab_shared;

        # Mini monorepo slice so uv path dep ../../modules/lab_shared resolves
        # (apps keep package = false + [tool.uv.sources] lab-shared).
        # db/supabase is optional (P6); included when present for schema contract tests.
        mkAppTree = app:
          pkgs.runCommand "${app.id}-src-tree" { } ''
            mkdir -p "$out/apps" "$out/modules"
            cp -r ${appSrc app} "$out/apps/${app.id}"
            cp -r ${labSharedSrc} "$out/modules/lab_shared"
            ${lib.optionalString (builtins.pathExists ./db/supabase) ''
              mkdir -p "$out/db"
              cp -r ${./db/supabase} "$out/db/supabase"
            ''}
            chmod -R u+w "$out"
          '';

        # Dev dependencies differ per app: optional-dependencies use --extra dev;
        # dependency-groups use --group dev. Declared in registry JSON as
        # python.uv.sync_dev_args (shell-escaped for use in runCommand scripts).
        uvSyncDevArgsStr = app:
          lib.concatStringsSep " " (map lib.escapeShellArg app.python.uv.sync_dev_args);

        # ═════════════════════════════════════════════════════════════════════
        # TARGET 2 (per app): CLI — writeShellApplication wrapping app.main
        # ═════════════════════════════════════════════════════════════════════
        mkCliPackage = app:
          let tree = mkAppTree app;
          in pkgs.writeShellApplication {
            name = app.id;
            runtimeInputs = runtimeDeps;
            text = ''
              cd ${tree}/apps/${app.id}
              exec uv run --frozen python -m app.main "$@"
            '';
          };

        # Attrset: { research-auditor = <drv>; smart-writer = <drv>; ... }
        cliPackages = lib.listToAttrs (
          map (app: lib.nameValuePair app.id (mkCliPackage app)) applications
        );

        # ═════════════════════════════════════════════════════════════════════
        # TARGET 4 (per app): CONTAINER — dockerTools.buildLayeredImage
        # ═════════════════════════════════════════════════════════════════════
        # Defined before per-app package names so we can reuse mkContainer in
        # both `container-<id>` (explicit) and `container` (default alias).
        #
        # Deps are baked at *image build* (`uv sync --frozen --no-dev` → /app/.venv).
        # Boot is uvicorn only — no uv, no PyPI at start.
        # The bake needs network (PyPI). CI sets `sandbox = false`; locally:
        #   nix build .#container --option sandbox false
        # Path dep: bake under apps/<id> + modules/lab_shared; symlink /app → apps/<id>
        # so Railway start_command can stay on /app/.venv (architect A4).
        mkContainer = app:
          let
            # Bake layout: apps/<id> + modules/lab_shared so ../../modules/lab_shared
            # resolves during uv sync. Symlink /app → apps/<id> keeps Railway CMD
            # and verify-source on /app/.venv (A4).
            appRuntime = pkgs.runCommand "${app.id}-app-runtime" {
              nativeBuildInputs = [ pkgs.uv pkgs.python312 pkgs.cacert ];
              SSL_CERT_FILE = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
              NIX_SSL_CERT_FILE = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
              # Keep uv's venv/scripts as written; stdenv fixup would rewrite shebangs.
              dontFixup = true;
            } ''
              set -eu
              mkdir -p "$out/apps" "$out/modules"
              cp -r ${appSrc app} "$out/apps/${app.id}"
              cp -r ${labSharedSrc} "$out/modules/lab_shared"
              ln -sfn "apps/${app.id}" "$out/app"
              chmod -R u+w "$out"

              export UV_PROJECT_ENVIRONMENT="$out/apps/${app.id}/.venv"
              export UV_CACHE_DIR="$TMPDIR/uv-cache"
              export UV_PYTHON="${pkgs.python312}/bin/python"
              export SSL_CERT_FILE="${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"

              cd "$out/apps/${app.id}"
              uv sync --frozen --no-dev
            '';
          in
          pkgs.dockerTools.buildLayeredImage {
            name = app.oci.image_name;
            tag = "latest";
            created = "now";

            contents = [
              pkgs.bash
              pkgs.coreutils
              pkgs.python312
              pkgs.cacert
              pkgs.stdenv.cc.cc.lib
              pkgs.libffi
              pkgs.zlib
              pkgs.openssl
              appRuntime
            ];

            config = {
              # Deps baked at build; boot is uvicorn only (see appRuntime above).
              Cmd = [
                "bash" "-c"
                "exec /app/.venv/bin/uvicorn app.entrypoints.http:app --host 0.0.0.0 --port \${PORT:-8080}"
              ];
              WorkingDir = "/app";
              ExposedPorts = { "8080/tcp" = { }; };
              Env = [
                "PYTHONUNBUFFERED=1"
                "PATH=/app/.venv/bin:/bin"
                "VIRTUAL_ENV=/app/.venv"
                "PORT=8080"
                "ENVIRONMENT=production"
                "SSL_CERT_FILE=${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
              ];
              Labels = {
                "org.opencontainers.image.source" =
                  "https://github.com/" + (
                    if builtins.getEnv "GITHUB_REPOSITORY" != ""
                    then builtins.getEnv "GITHUB_REPOSITORY"
                    else "OWNER/REPO"
                  );
                "org.opencontainers.image.description" = app.title;
                "org.opencontainers.image.version" = "1.0.0";
              };
            };
          };

        # Map app.id → image drv (used by validate-container and packages.container alias).
        containerPkgs = lib.listToAttrs (
          map (app: lib.nameValuePair app.id (mkContainer app)) shipApps
        );

        # Human-friendly flake attribute names: container-<id> (e.g. container-smart-writer).
        containerNamedPkgs = lib.listToAttrs (
          map (app: lib.nameValuePair "container-${app.id}" (mkContainer app)) shipApps
        );

        # ═════════════════════════════════════════════════════════════════════
        # TARGET 3 (per app): CHECKS — lint, unit tests, integration tests
        # ═════════════════════════════════════════════════════════════════════
        # Same stages as the original single-app flake; only the app source and
        # uv sync line vary via registry (sync_dev_args).

        mkLint = app:
          let
            syncArgs = uvSyncDevArgsStr app;
            tree = mkAppTree app;
          in
          pkgs.runCommand "lint-${app.id}" {
            buildInputs = runtimeDeps;
          } ''
            export UV_CACHE_DIR="$TMPDIR/uv-cache"
            export UV_PROJECT_ENVIRONMENT="$TMPDIR/venv"
            cp -r ${tree} "$TMPDIR/repo"
            chmod -R u+w "$TMPDIR/repo"
            cd "$TMPDIR/repo/apps/${app.id}"

            echo "🔍 Running code quality checks (${app.id})..."

            uv sync --frozen ${syncArgs}

            export RUFF_CACHE_DIR="$TMPDIR/ruff-cache"
            echo "  - Linting with ruff..."
            uv run ruff check app/
            # Shared module once per app check (same sources; cheap, keeps drift visible).
            uv run ruff check ../../modules/lab_shared/src/lab_shared/

            echo "  - Security scan with bandit..."
            uv run bandit -r app/

            echo "✅ All quality checks passed for ${app.id}!"
            touch $out
          '';

        mkTestUnit = app:
          let
            syncArgs = uvSyncDevArgsStr app;
            tree = mkAppTree app;
          in
          pkgs.runCommand "test-unit-${app.id}" {
            buildInputs = runtimeDeps ++ [ pkgs.cacert ];
            SSL_CERT_FILE = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
          } ''
            export UV_CACHE_DIR="$TMPDIR/uv-cache"
            export UV_PROJECT_ENVIRONMENT="$TMPDIR/venv"
            cp -r ${tree} "$TMPDIR/repo"
            chmod -R u+w "$TMPDIR/repo"
            cd "$TMPDIR/repo/apps/${app.id}"

            echo "🧪 Running unit tests (${app.id})..."

            uv sync --frozen ${syncArgs}

            export COVERAGE_FILE="$TMPDIR/.coverage"

            uv run pytest tests/unit/ \
              --cov=app \
              --cov-report=term-missing \
              --cov-fail-under=0

            echo "✅ Unit tests passed for ${app.id}!"
            touch $out
          '';

        # Pass the corresponding CLI derivation so `nix run`-style behavior is on PATH
        # as the binary named `app.id` (matches writeShellApplication name).
        mkTestIntegration = app: cliPkg:
          let
            syncArgs = uvSyncDevArgsStr app;
            tree = mkAppTree app;
          in
          pkgs.runCommand "test-integration-${app.id}" {
            buildInputs = runtimeDeps ++ [ pkgs.cacert cliPkg ];
            SSL_CERT_FILE = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
          } ''
            export UV_CACHE_DIR="$TMPDIR/uv-cache"
            export UV_PROJECT_ENVIRONMENT="$TMPDIR/venv"
            cp -r ${tree} "$TMPDIR/repo"
            chmod -R u+w "$TMPDIR/repo"
            cd "$TMPDIR/repo/apps/${app.id}"

            echo "🔗 Running integration tests (${app.id})..."

            uv sync --frozen ${syncArgs}

            ${app.id} --version

            uv run pytest tests/integration/ -v

            echo "✅ Integration tests passed for ${app.id}!"
            touch $out
          '';

        perAppChecks =
          lib.foldl' (
            acc: app:
            acc // {
              "lint-${app.id}" = mkLint app;
              "test-unit-${app.id}" = mkTestUnit app;
              "test-integration-${app.id}" = mkTestIntegration app cliPackages.${app.id};
            }
          ) { } applications;

        # One aggregate check: skopeo inspect each built image tarball (per ship app).
        validateContainers = pkgs.runCommand "validate-containers" {
          buildInputs = [ pkgs.skopeo pkgs.jq ];
        } (
          let
            inspectOne = app: ''
              echo "🐳 Validating container ${app.id}..."
              skopeo inspect "docker-archive:${containerPkgs.${app.id}}" | jq .
              # Default inspect has no Cmd; --config is the image config JSON.
              cfg=$(skopeo inspect --config "docker-archive:${containerPkgs.${app.id}}")
              cmd=$(echo "$cfg" | jq -r '.config.Cmd // .Cmd | join(" ")')
              echo "Cmd: $cmd"
              case "$cmd" in
                *"uv sync"*)
                  echo "FAIL: ${app.id} Cmd still runs uv sync"
                  exit 1
                  ;;
              esac
              echo "$cmd" | grep -q uvicorn || {
                echo "FAIL: ${app.id} Cmd does not invoke uvicorn"
                exit 1
              }
            '';
            body = lib.concatStringsSep "\n" (map inspectOne shipApps);
          in
          ''
            ${body}
            echo "✅ Container validation passed!"
            touch $out
          ''
        );

        # Registry order picks “default” CLI and default container (first ship-enabled app).
        firstApp = builtins.head applications;
        firstShip = builtins.head shipApps;
      in
      {
        # ═════════════════════════════════════════════════════════════════════
        # TARGET 1: DEVELOPMENT SHELL (one for the repo)
        # ═════════════════════════════════════════════════════════════════════
        devShells.default = pkgs.mkShell {
          buildInputs = runtimeDeps ++ devOnlyTools;

          # The pinned Copilot CLI must be the one that runs, not a self-downloaded update (decision 9).
          COPILOT_AUTO_UPDATE = "false";

          shellHook = ''
            export UV_PYTHON="''${UV_PYTHON:-$(command -v python)}"

            echo "🚀 Multi-Agent Lab Development Environment"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
            echo "📦 Available Tools:"
            echo "  Python:  $(python --version 2>&1)"
            echo "  uv:      $(uv --version 2>&1)"
            echo "  Git:     $(git --version 2>&1)"
            echo ""
            echo "💡 Applications (see apps/registry.yaml):"
            echo "  cd apps/<name> && uv sync && uv run python -m app.main"
            echo ""
            echo "🔬 Run Tests:  nix flake check"
            echo "🐳 Containers: nix build .#container   # default: ${firstShip.id}"
            echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
          '';
        };

        # ═════════════════════════════════════════════════════════════════════
        # TARGETS 2 + 4: PACKAGES (flat attrset — Nix flake schema requirement)
        # ═════════════════════════════════════════════════════════════════════
        # Merged: per-app CLI attrs, per-app container-* attrs, and legacy aliases
        # `default` + `container` for the first registry / first ship app.
        packages =
          cliPackages
          // containerNamedPkgs
          // vendorBinaries
          // {
            default = cliPackages.${firstApp.id};
            container = containerPkgs.${firstShip.id};
          };

        # ═════════════════════════════════════════════════════════════════════
        # TARGET 3: CHECKS (per-app checks + validate-container)
        # ═════════════════════════════════════════════════════════════════════
        checks = perAppChecks // {
          validate-container = validateContainers;
        };
      }
    );
}

# ═══════════════════════════════════════════════════════════════════════════
# USAGE REMINDERS
# ═══════════════════════════════════════════════════════════════════════════
#
# Development:
#   nix develop
#   cd apps/<id> && uv sync && uv run python -m app.main
#
# CLI:
#   nix run .#<id> -- --help
#
# CI (local):
#   nix flake check
#
# Container images (needs network / sandbox false — deps baked from uv.lock):
#   nix build .#container --option sandbox false
#   nix build .#container-<id> --option sandbox false
#   docker load < result
#
# Each app expects (same as before parameterization):
#   apps/<id>/
#     app/main.py
#     app/entrypoints/http.py
#     tests/unit/   tests/integration/
#     pyproject.toml  uv.lock
#
# Shared path dep (P5):
#   modules/lab_shared/   # lab-shared; apps declare [tool.uv.sources] path
#
# ═══════════════════════════════════════════════════════════════════════════
