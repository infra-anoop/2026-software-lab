"""Contract: workflow secrets come from Infisical through GitHub OIDC only (no repo-secret fallbacks)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
RAILWAY_WORKFLOWS = (
    "deploy.yml",
    "smoke-test.yml",
    "provision-runtime.yml",
    "verify-runtime-bootstrap.yml",
    "sync-runtime-secrets.yml",
    "ops-runtime.yml",
)
BANNED = (
    "RAILWAY_WORKSPACE_TOKEN",
    "RAILWAY_TOKEN_EFFECTIVE",
    "secrets.RAILWAY_TOKEN",
    "secrets.INFISICAL_TOKEN",
)


def _load(name: str) -> dict:
    raw = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    assert isinstance(raw, dict)
    return raw


def _steps(name: str) -> list[dict]:
    jobs = _load(name)["jobs"]
    assert len(jobs) == 1
    return next(iter(jobs.values()))["steps"]


def _index(steps: list[dict], name_part: str) -> int:
    hits = [i for i, s in enumerate(steps) if name_part in str(s.get("name", ""))]
    assert len(hits) == 1, (name_part, hits)
    return hits[0]


def _grants_id_token(block: dict) -> bool:
    return (block.get("permissions") or {}).get("id-token") == "write"


@pytest.mark.parametrize("name", RAILWAY_WORKFLOWS)
def test_railway_token_comes_from_infisical_after_oidc_login(name: str) -> None:
    data = _load(name)
    job = next(iter(data["jobs"].values()))
    assert _grants_id_token(data) or _grants_id_token(job)
    steps = _steps(name)
    i_auth = _index(steps, "Infisical auth (OIDC)")
    i_rw = _index(steps, "Railway token from Infisical (lab-deploy/prod)")
    assert i_auth < i_rw
    assert "scripts/infisical_oidc_login.py" in steps[i_auth]["run"]
    assert "read_tooling_secret.py RAILWAY_TOKEN" in steps[i_rw]["run"]
    users = [
        i for i, s in enumerate(steps)
        if "RAILWAY_TOKEN" in yaml.safe_dump(s) and i not in (i_auth, i_rw)
    ]
    assert all(i > i_rw for i in users)


@pytest.mark.parametrize("name", sorted(p.name for p in WORKFLOWS.glob("*.yml")))
def test_no_repo_secret_fallbacks(name: str) -> None:
    text = (WORKFLOWS / name).read_text(encoding="utf-8")
    for banned in BANNED:
        assert banned not in text, f"{name} still has {banned}"


@pytest.mark.parametrize(
    ("caller", "jobs"),
    [("ship-one.yml", ("deploy", "smoke")), ("ci-cd-pipeline.yml", ("deploy", "smoke"))],
)
def test_callers_grant_id_token_to_deploy_and_smoke(caller: str, jobs: tuple[str, ...]) -> None:
    data = _load(caller)
    for job in jobs:
        assert _grants_id_token(data["jobs"][job]), f"{caller} job {job}"


def test_verify_jobs_get_no_id_token() -> None:
    ci = _load("ci-cd-pipeline.yml")
    assert not _grants_id_token(ci)
    assert not _grants_id_token(ci["jobs"]["verify"])
    assert not _grants_id_token(_load("verify-source.yml")["jobs"]["verify"])
    assert "id-token" not in (WORKFLOWS / "db-bootstrap-tests.yml").read_text(encoding="utf-8")
