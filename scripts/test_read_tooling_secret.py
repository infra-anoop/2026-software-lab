"""Tests for scripts/read_tooling_secret.py (in-memory vault; no live Infisical)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import read_tooling_secret as rts  # noqa: E402
from secrets_sync.schema import load_schema, load_tooling_ref  # noqa: E402
from secrets_sync.vault_infisical import DictVaultBackend  # noqa: E402

RAILWAY_KEY = ("lab-deploy", "prod", "/", "RAILWAY_TOKEN")


def test_repo_schema_railway_token_is_lab_deploy_prod() -> None:
    assert load_tooling_ref("RAILWAY_TOKEN") == {
        "project": "lab-deploy",
        "env": "prod",
        "path": "/",
        "key": "RAILWAY_TOKEN",
    }


def test_repo_schema_reads_only_lab_deploy_prod() -> None:
    schema = load_schema()
    homes = {(r["project"], r["env"]) for r in schema["tooling"].values()}
    for app in schema["applications"].values():
        for env in app["environments"].values():
            homes |= {(s["vault_ref"]["project"], s["vault_ref"]["env"]) for s in env["secrets"]}
    assert homes == {("lab-deploy", "prod")}


def test_prints_value_only(capsys: pytest.CaptureFixture[str]) -> None:
    vault = DictVaultBackend({RAILWAY_KEY: "rw-secret-value"})
    assert rts.main(["RAILWAY_TOKEN"], vault=vault) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == "rw-secret-value"
    assert "rw-secret-value" not in captured.err


def test_missing_value_fails_closed(capsys: pytest.CaptureFixture[str]) -> None:
    assert rts.main(["RAILWAY_TOKEN"], vault=DictVaultBackend({})) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "RAILWAY_TOKEN is missing" in captured.err


def test_unknown_name_fails_closed(capsys: pytest.CaptureFixture[str]) -> None:
    assert rts.main(["NOT_A_TOOLING_SECRET"], vault=DictVaultBackend({})) == 1
    assert "not in secrets schema" in capsys.readouterr().err


def test_vault_error_text_is_not_echoed(capsys: pytest.CaptureFixture[str]) -> None:
    class Boom:
        def get_secrets(self, refs: list) -> dict[str, str]:
            raise RuntimeError("leaky detail with rw-secret-value")

    assert rts.main(["RAILWAY_TOKEN"], vault=Boom()) == 1
    err = capsys.readouterr().err
    assert "RuntimeError" in err
    assert "rw-secret-value" not in err


def test_live_path_requires_infisical_token(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("INFISICAL_TOKEN", raising=False)
    assert rts.main(["RAILWAY_TOKEN"]) == 1
    assert "INFISICAL_TOKEN" in capsys.readouterr().err
