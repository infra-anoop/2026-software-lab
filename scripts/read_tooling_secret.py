#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "httpx>=0.27",
#   "pyyaml>=6",
# ]
# ///
"""Print one workflow tooling secret (``tooling`` in deploy/secrets/schema.yaml) from Infisical.

Prints the value to stdout only (callers must ``::add-mask::`` it). Never logs the
value or the Infisical token; errors name the secret and the step only.

Auth: INFISICAL_TOKEN from scripts/infisical_oidc_login.py (GitHub OIDC).
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from secrets_sync.protocols import VaultBackend  # noqa: E402
from secrets_sync.schema import DEFAULT_SCHEMA_PATH, load_tooling_ref  # noqa: E402
from secrets_sync.vault_infisical import InfisicalCloudBackend  # noqa: E402


def _err(msg: str) -> None:
    print(f"read_tooling_secret error: {msg}", file=sys.stderr)


def main(
    argv: Sequence[str] | None = None,
    *,
    vault: VaultBackend | None = None,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name", help="Tooling secret name, e.g. RAILWAY_TOKEN")
    args = p.parse_args(list(argv) if argv is not None else None)

    try:
        ref = load_tooling_ref(args.name, schema_path=schema_path)
    except (OSError, ValueError) as e:
        _err(str(e))
        return 1

    if vault is None:
        token = os.environ.get("INFISICAL_TOKEN", "").strip()
        if not token:
            _err("INFISICAL_TOKEN is not set (run the OIDC login step first)")
            return 1
        vault = InfisicalCloudBackend(token=token)

    try:
        values = vault.get_secrets([ref])
    except Exception as e:  # noqa: BLE001 — collaborator text is never echoed
        _err(f"vault read failed for {args.name} ({type(e).__name__})")
        return 1

    value = (values.get(ref["key"]) or "").strip()
    if not value:
        _err(f"{args.name} is missing or empty at {ref['project']}/{ref['env']}{ref['path']}")
        return 1
    print(value)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
