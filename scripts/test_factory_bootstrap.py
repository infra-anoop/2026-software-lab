"""Platform database logins (factory/db/bootstrap): verifier, profiles, SQL, create.sh and rotate.sh,
for the factory and keepalive profiles, and the Supabase keep-alive workflow.

Unit tests need nothing. The rest need LAB_TEST_PG_ADMIN_URL (a non-superuser CREATEROLE admin
mirroring Supabase's `postgres`, as in db-bootstrap-tests.yml) and psql, curl, jq and openssl on
PATH. A stub replaces the `infisical` CLI; a local fake Management API runs SQL as that admin.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / "factory" / "db" / "bootstrap"
KEEPALIVE_WORKFLOW = ROOT / ".github" / "workflows" / "supabase-keepalive.yml"
REF = "oguydvttuzbbiovvnxoj"
PROJECT_ID = "43a6c122-2fe8-4218-8bf6-7031c4cb4360"
LAB_DEPLOY_PROJECT_ID = "1f6de84f-cb4d-4663-9da8-0ab2ae4f2cd8"
KEY = "FACTORY_DB_PASSWORD"
KA_KEY = "LAB_KEEPALIVE_DB_PASSWORD"
TOKEN = "sbp_test_token_not_real"
PASSWORD_RE = re.compile(r"[0-9a-f]{48}")
ADMIN_URL = os.environ.get("LAB_TEST_PG_ADMIN_URL", "").strip()
TOOLS = ("psql", "curl", "jq", "openssl", "bash")

_spec = importlib.util.spec_from_file_location("scram_verifier", BOOT / "scram_verifier.py")
assert _spec and _spec.loader
scram = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scram)

needs_pg = pytest.mark.skipif(
    not ADMIN_URL or any(shutil.which(t) is None for t in TOOLS),
    reason="LAB_TEST_PG_ADMIN_URL not set or psql/curl/jq/openssl missing (real-Postgres tests)",
)

STUB_INFISICAL = r'''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["STUB_INFISICAL_LOG"], "a") as log:
    log.write(json.dumps(args) + "\n")
def flag(name):
    return args[args.index(name) + 1] if name in args else None
want = {"--projectId": os.environ["STUB_INFISICAL_PROJECT"], "--env": "prod", "--path": "/"}
if any(flag(k) != v for k, v in want.items()) or "--silent" not in args:
    print("stub: wrong project/env/path flags", file=sys.stderr); sys.exit(3)
store_path = os.environ["STUB_INFISICAL_STORE"]
store = json.load(open(store_path)) if os.path.exists(store_path) else {}
if args[:2] == ["secrets", "get"] and "--plain" in args:
    print(store.get(args[2], "*not found*")); sys.exit(0)
if args[:2] == ["secrets", "set"]:
    for item in args[2:]:
        if item.startswith("--"):
            break
        name, _, value = item.partition("=")
        if value.startswith("@"):
            value = open(value[1:]).read()
        if name == os.environ.get("STUB_INFISICAL_FAIL_SET"):
            print("stub: set failed", file=sys.stderr); sys.exit(1)
        store[name] = value
        print(f"{name} {value} SECRET CREATED")
    json.dump(store, open(store_path, "w")); sys.exit(0)
print("stub: unsupported " + " ".join(args), file=sys.stderr); sys.exit(2)
'''


# ── unit ───────────────────────────────────────────────────────────────────────


def test_verifier_format() -> None:
    out = scram.verifier("ab" * 24, salt=b"\x00" * 16)
    assert re.fullmatch(r"SCRAM-SHA-256\$4096:[A-Za-z0-9+/=]+\$[A-Za-z0-9+/=]+:[A-Za-z0-9+/=]+", out)
    assert "ab" * 24 not in out
    assert scram.verifier("ab" * 24) != scram.verifier("ab" * 24)  # random salt


@pytest.mark.parametrize("bad", ["ab" * 24 + "\n", "AB" * 24, "ab" * 23, "zz" * 24, ""])
def test_verifier_rejects_other_formats(bad: str) -> None:
    with pytest.raises(ValueError):
        scram.verifier(bad)


def test_verifier_cli_reads_stdin_only() -> None:
    pw = "0123456789abcdef" * 3
    ok = subprocess.run(
        ["python3", str(BOOT / "scram_verifier.py")], input=pw, capture_output=True, text=True, check=False
    )
    assert ok.returncode == 0 and ok.stdout.startswith("SCRAM-SHA-256$") and pw not in ok.stdout
    bad = subprocess.run(
        ["python3", str(BOOT / "scram_verifier.py")], input=pw + "\n", capture_output=True, text=True,
        check=False,
    )
    assert bad.returncode == 1 and pw not in bad.stderr


@pytest.mark.parametrize("name", ["create.sh", "rotate.sh", "lib.sh"])
def test_scripts_parse(name: str) -> None:
    assert subprocess.run(["bash", "-n", str(BOOT / name)], check=False).returncode == 0


def _profile(login: str) -> dict[str, str]:
    text = (BOOT / "logins" / f"{login}.env").read_text(encoding="utf-8")
    return dict(line.split("=", 1) for line in text.splitlines() if line and not line.startswith("#"))


def test_factory_profile_matches_the_project() -> None:
    text = (BOOT / "logins" / "factory.env").read_text(encoding="utf-8")
    values = _profile("factory")
    deploy_db = (ROOT / "deploy" / "db" / "smart-writer-v2.yml").read_text(encoding="utf-8")
    assert f"supabase_project_ref: {values['SUPABASE_PROJECT_REF']}" in deploy_db
    assert values["FACTORY_PGUSER"] == f"factory.{values['SUPABASE_PROJECT_REF']}"
    assert values["FACTORY_PGHOST"] == "aws-0-us-west-2.pooler.supabase.com"
    assert values["FACTORY_PGPORT"] == "5432" and values["FACTORY_PGSSLMODE"] == "require"
    assert values["FACTORY_INFISICAL_PROJECT_ID"] == PROJECT_ID
    assert "needs the project ID, not its slug" in text
    assert values["FACTORY_INFISICAL_ENV"] == "prod" and values["FACTORY_PASSWORD_KEY"] == KEY
    assert values["FACTORY_ROLE_SQL"] == "factory_role.sql" and values["FACTORY_VERIFY_SQL"] == "verify.sql"


def test_keepalive_profile_shares_the_factory_connection() -> None:
    factory, ka = _profile("factory"), _profile("keepalive")
    for k in ("SUPABASE_PROJECT_REF", "FACTORY_PGHOST", "FACTORY_PGPORT", "FACTORY_PGDATABASE", "FACTORY_PGSSLMODE"):
        assert ka[k] == factory[k], k
    assert ka["FACTORY_PGUSER"] == f"lab_keepalive.{REF}"
    assert ka["FACTORY_INFISICAL_ENV"] == "prod" and ka["FACTORY_INFISICAL_PATH"] == "/"
    assert ka["FACTORY_PASSWORD_KEY"] == KA_KEY
    assert ka["FACTORY_INFISICAL_PROJECT_ID"] == LAB_DEPLOY_PROJECT_ID
    assert ka["FACTORY_ROLE_SQL"] == "keepalive_role.sql"
    assert ka["FACTORY_VERIFY_SQL"] == "keepalive_verify.sql"


def test_keepalive_password_is_a_lab_deploy_tooling_secret() -> None:
    import yaml

    schema = yaml.safe_load((ROOT / "deploy" / "secrets" / "schema.yaml").read_text(encoding="utf-8"))
    assert schema["tooling"][KA_KEY] == {"project": "lab-deploy", "env": "prod", "path": "/", "key": KA_KEY}


@pytest.mark.parametrize(
    ("script", "args", "rc", "message"),
    [
        ("create.sh", ["--login"], 2, "usage"),
        ("create.sh", ["--login", "keepalive", "extra"], 2, "usage"),
        ("rotate.sh", ["--recover"], 2, "usage"),
        ("rotate.sh", ["--login", "../factory"], 1, "login profile name"),
        ("create.sh", ["--login", "nope"], 1, "no login profile nope"),
        ("rotate.sh", ["--login", "nope"], 1, "no login profile nope"),
    ],
)
def test_login_option(script: str, args: list[str], rc: int, message: str) -> None:
    r = subprocess.run(
        ["bash", str(BOOT / script), *args], input="", capture_output=True, text=True, check=False,
        env={k: v for k, v in os.environ.items() if k != "FACTORY_LOGINS_DIR"},
    )
    assert r.returncode == rc and message in r.stderr


def _workflow() -> dict[Any, Any]:
    import yaml

    return yaml.safe_load(KEEPALIVE_WORKFLOW.read_text(encoding="utf-8"))


def test_keepalive_workflow_triggers_and_permissions() -> None:
    wf = _workflow()
    on = wf.get("on", wf.get(True))
    assert set(on) == {"schedule", "workflow_dispatch"}
    (cron,) = [s["cron"] for s in on["schedule"]]
    minute, hour, *rest = cron.split()
    assert rest == ["*", "*", "*"] and minute.isdigit() and int(minute) != 0 and hour.isdigit()
    assert wf["permissions"] == {"contents": "read", "id-token": "write"}
    header = KEEPALIVE_WORKFLOW.read_text(encoding="utf-8").split("\nname:")[0]
    assert "Platform-owned" in header and "part 31" in header and "Supabase Pro" in header


def test_keepalive_workflow_steps() -> None:
    import yaml

    (job,) = _workflow()["jobs"].values()
    steps = job["steps"]
    assert [s.get("name") for s in steps][:3] == ["Checkout", "Install uv", "Infisical auth (OIDC)"]
    ops = yaml.safe_load((ROOT / ".github" / "workflows" / "ops-runtime.yml").read_text(encoding="utf-8"))
    ops_auth = next(s for s in ops["jobs"]["ops"]["steps"] if s.get("name") == "Infisical auth (OIDC)")
    assert steps[2] == ops_auth
    (run,) = [s["run"] for s in steps[3:]]
    assert run.startswith("set -euo pipefail\n")
    assert "PW=$(uv run scripts/read_tooling_secret.py LAB_KEEPALIVE_DB_PASSWORD)" in run
    assert run.index('echo "::add-mask::$PW"') < run.index(". factory/db/bootstrap/logins/keepalive.env")
    assert "PGSSLMODE=require" in run and "-c 'select 1'" in run and "ON_ERROR_STOP=1" in run
    assert 'PGUSER="$FACTORY_PGUSER"' in run and 'PGHOST="$FACTORY_PGHOST"' in run
    assert "set -x" not in run and "GITHUB_ENV" not in run
    pw_lines = [line.strip() for line in run.splitlines() if "$PW" in line]
    assert pw_lines == ['echo "::add-mask::$PW"', 'out=$(PGPASSWORD="$PW" PGPASSFILE=/dev/null PGHOST="$FACTORY_PGHOST" PGPORT="$FACTORY_PGPORT" \\']


# ── real Postgres ──────────────────────────────────────────────────────────────


def _admin_parts() -> dict[str, Any]:
    from psycopg.conninfo import conninfo_to_dict

    return conninfo_to_dict(ADMIN_URL)


def _admin_sql(sql: str) -> list[dict[str, Any]]:
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(ADMIN_URL, autocommit=True, row_factory=dict_row) as conn:
        cur = conn.execute(sql.encode("utf-8"))
        return cur.fetchall() if cur.description else []


def _can_login(password: str, user: str = "factory") -> bool:
    import psycopg

    p = _admin_parts()
    try:
        with psycopg.connect(
            host=p.get("host", "localhost"), port=p.get("port", 5432), dbname=p["dbname"],
            user=user, password=password, connect_timeout=5,
        ) as conn:
            return conn.execute("SELECT current_user").fetchone() == (user,)
    except psycopg.OperationalError:
        return False


def _make_factory(password: str) -> None:
    _admin_sql((BOOT / "factory_role.sql").read_text(encoding="utf-8"))
    _admin_sql(f"ALTER ROLE factory PASSWORD '{scram.verifier(password)}'")


def _make_keepalive(password: str) -> None:
    _admin_sql((BOOT / "keepalive_role.sql").read_text(encoding="utf-8"))
    _admin_sql(f"ALTER ROLE lab_keepalive PASSWORD '{scram.verifier(password)}'")


def _psql_as(user: str, password: str, sql_file: Path) -> subprocess.CompletedProcess[str]:
    p = _admin_parts()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")} | {
        "PGHOST": str(p.get("host", "localhost")), "PGPORT": str(p.get("port", 5432)),
        "PGDATABASE": p["dbname"], "PGUSER": user, "PGPASSWORD": password, "PGPASSFILE": "/dev/null",
    }
    return subprocess.run(
        ["psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-f", str(sql_file)],
        capture_output=True, text=True, env=env, timeout=30, check=False,
    )


class FakeSupabase:
    """Management API: pooler config, and database/query run as the test admin."""

    def __init__(self, host: str) -> None:
        self.host = host
        self.queries: list[str] = []
        self.calls: list[str] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_: Any) -> None:
                pass

            def _reply(self, status: int, body: Any) -> None:
                raw = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _authorized(self) -> bool:
                fake.calls.append(f"{self.command} {self.path}")
                if self.headers.get("Authorization") != f"Bearer {TOKEN}":
                    self._reply(401, {"message": "unauthorized"})
                    return False
                return True

            def do_GET(self) -> None:
                if not self._authorized():
                    return
                if self.path != f"/v1/projects/{REF}/config/database/pooler":
                    return self._reply(404, {})
                self._reply(200, [
                    {"database_type": "READ_REPLICA", "db_host": "replica.example"},
                    {"database_type": "PRIMARY", "db_host": fake.host, "db_port": 6543},
                ])

            def do_POST(self) -> None:
                import psycopg

                if not self._authorized():
                    return
                if self.path != f"/v1/projects/{REF}/database/query":
                    return self._reply(404, {})
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.queries.append(body["query"])
                try:
                    rows = _admin_sql(body["query"])
                except psycopg.Error as e:
                    return self._reply(400, {"message": str(e), "query": body["query"]})
                self._reply(201, rows)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()


class Harness:
    """The repo's logins/<login>.env, pointed at the test Postgres, in a temporary logins dir."""

    def __init__(self, tmp: Path, host_in_config: str | None, login: str = "factory") -> None:
        p = _admin_parts()
        profile = _profile(login)
        self.tmp = tmp
        self.pg_host = p.get("host", "localhost")
        self.store = tmp / "infisical.json"
        self.log = tmp / "infisical-calls.jsonl"
        self.key = profile["FACTORY_PASSWORD_KEY"]
        self.role = profile["FACTORY_PGUSER"].split(".")[0]
        logins = tmp / "logins"
        logins.mkdir()
        self.config = logins / f"{login}.env"
        overrides = {
            "FACTORY_PGHOST": self.pg_host if host_in_config is None else host_in_config,
            "FACTORY_PGPORT": str(p.get("port", 5432)),
            "FACTORY_PGDATABASE": p["dbname"],
            "FACTORY_PGUSER": self.role,
            "FACTORY_PGSSLMODE": "disable",
        }
        lines = (BOOT / "logins" / f"{login}.env").read_text(encoding="utf-8").splitlines()
        self.config.write_text(
            "".join(
                f"{k}={overrides[k]}\n" if (k := line.split("=", 1)[0]) in overrides else line + "\n"
                for line in lines
            ),
            encoding="utf-8",
        )
        bin_dir = tmp / "bin"
        bin_dir.mkdir()
        stub = bin_dir / "infisical"
        stub.write_text(STUB_INFISICAL, encoding="utf-8")
        stub.chmod(0o755)
        self.api = FakeSupabase(self.pg_host)
        self.env = {
            k: v for k, v in os.environ.items() if not k.startswith(("PG", "INFISICAL", "STUB_"))
        } | {
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "FACTORY_LOGINS_DIR": str(logins),
            "FACTORY_SUPABASE_API": self.api.url,
            "FACTORY_LOGIN_WAIT_SECONDS": "2",
            "FACTORY_LOGIN_WAIT_INTERVAL": "1",
            "STUB_INFISICAL_STORE": str(self.store),
            "STUB_INFISICAL_LOG": str(self.log),
            "STUB_INFISICAL_PROJECT": profile["FACTORY_INFISICAL_PROJECT_ID"],
        }

    def stored(self) -> dict[str, str]:
        return json.loads(self.store.read_text()) if self.store.exists() else {}

    def seed(self, value: str, **others: str) -> None:
        self.store.write_text(json.dumps({self.key: value, **others}))

    def argv_log(self) -> str:
        return self.log.read_text() if self.log.exists() else ""

    def run(self, script: str, *args: str, token: str | None = None, **env: str):
        return subprocess.run(
            ["bash", str(BOOT / script), *args],
            input=token if token is not None else "",
            capture_output=True, text=True, env=self.env | env, timeout=120, check=False,
        )


@pytest.fixture
def clean_factory() -> Iterator[None]:
    reset = "DROP SCHEMA IF EXISTS factory CASCADE; DROP ROLE IF EXISTS factory;"
    _admin_sql(reset)
    yield
    _admin_sql(reset)


@pytest.fixture
def harness(tmp_path: Path, clean_factory: None) -> Iterator[Harness]:
    h = Harness(tmp_path, None)
    yield h
    h.api.close()


@pytest.fixture
def clean_keepalive() -> Iterator[None]:
    _admin_sql("DROP ROLE IF EXISTS lab_keepalive;")
    yield
    _admin_sql("DROP ROLE IF EXISTS lab_keepalive;")


@pytest.fixture
def keepalive(tmp_path: Path, clean_factory: None, clean_keepalive: None) -> Iterator[Harness]:
    h = Harness(tmp_path, None, "keepalive")
    yield h
    h.api.close()


def _assert_no_leak(h: Harness, result: subprocess.CompletedProcess[str], *secrets: str) -> None:
    for s in (*secrets, TOKEN):
        assert s not in result.stdout and s not in result.stderr
        assert s not in h.argv_log()


@needs_pg
def test_postgres_accepts_the_verifier(clean_factory: None) -> None:
    pw = "5" * 48
    _make_factory(pw)
    assert _can_login(pw)
    assert not _can_login("6" * 48)


@needs_pg
def test_create_fresh(harness: Harness) -> None:
    r = harness.run("create.sh", token=TOKEN + "\n")
    assert r.returncode == 0, r.stderr
    assert "ok: login factory ready" in r.stdout
    assert "revoke the Supabase access token now" in r.stdout
    pw = harness.stored()[KEY]
    assert PASSWORD_RE.fullmatch(pw)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", harness.stored()[f"{KEY}_ROTATED_AT"])
    assert _can_login(pw)
    assert all(pw not in q for q in harness.api.queries)
    assert any("SCRAM-SHA-256$" in q for q in harness.api.queries)
    _assert_no_leak(harness, r, pw)
    assert _admin_sql(
        "SELECT has_schema_privilege('factory', 'public', 'CREATE') AS c"
    ) == [{"c": False}]


@needs_pg
@pytest.mark.parametrize("script", ["create.sh", "rotate.sh"])
def test_scripts_need_the_pooler_host(tmp_path: Path, clean_factory: None, script: str) -> None:
    h = Harness(tmp_path, "")
    try:
        before = h.config.read_text()
        r = h.run(script, token=TOKEN)
        assert r.returncode != 0 and "FACTORY_PGHOST is empty" in r.stderr
        assert h.argv_log() == "" and h.api.calls == []
        assert h.config.read_text() == before
    finally:
        h.api.close()


@needs_pg
def test_create_stops_on_pooler_host_mismatch(tmp_path: Path, clean_factory: None) -> None:
    h = Harness(tmp_path, "other.pooler.example")
    try:
        r = h.run("create.sh", token=TOKEN)
        assert r.returncode != 0 and "pooler host" in r.stderr
        assert h.api.queries == []
        assert KEY not in h.stored()
        assert "FACTORY_PGHOST=other.pooler.example\n" in h.config.read_text()
    finally:
        h.api.close()


@needs_pg
def test_create_refuses_when_a_password_is_stored(harness: Harness) -> None:
    harness.seed("1" * 48)
    r = harness.run("create.sh", token=TOKEN)
    assert r.returncode != 0 and "rotate.sh" in r.stderr
    assert harness.api.calls == []
    assert harness.stored()[KEY] == "1" * 48


@needs_pg
def test_create_refuses_an_existing_login_without_recover(harness: Harness) -> None:
    _make_factory("2" * 48)
    r = harness.run("create.sh", token=TOKEN)
    assert r.returncode != 0 and "--recover" in r.stderr
    assert len(harness.api.queries) == 1 and "pg_roles" in harness.api.queries[0]
    assert _can_login("2" * 48)


@needs_pg
def test_create_recover_gives_the_login_a_new_password(harness: Harness) -> None:
    _make_factory("2" * 48)
    harness.seed("3" * 48)
    r = harness.run("create.sh", "--recover", token=TOKEN)
    assert r.returncode == 0, r.stderr
    pw = harness.stored()[KEY]
    assert pw != "3" * 48 and _can_login(pw) and not _can_login("2" * 48)


@needs_pg
def test_create_without_token_changes_nothing(harness: Harness) -> None:
    r = harness.run("create.sh", token="")
    assert r.returncode != 0 and "no token" in r.stderr
    assert harness.api.calls == []


@needs_pg
def test_rotate(harness: Harness) -> None:
    old = "4" * 48
    _make_factory(old)
    harness.seed(old)
    r = harness.run("rotate.sh")
    assert r.returncode == 0, r.stderr
    assert "ok: password rotated; the old one is refused" in r.stdout
    new = harness.stored()[KEY]
    assert PASSWORD_RE.fullmatch(new) and new != old
    assert _can_login(new) and not _can_login(old)
    assert f"{KEY}_ROTATED_AT" in harness.stored()
    _assert_no_leak(harness, r, old, new)


@needs_pg
def test_rotate_rolls_back_when_storing_fails(harness: Harness) -> None:
    old = "4" * 48
    _make_factory(old)
    harness.seed(old)
    r = harness.run("rotate.sh", STUB_INFISICAL_FAIL_SET=KEY)
    assert r.returncode != 0 and "rotation rolled back" in r.stderr
    assert harness.stored()[KEY] == old
    assert _can_login(old)
    _assert_no_leak(harness, r, old)


@needs_pg
def test_rotate_stops_when_the_stored_password_does_not_log_in(harness: Harness) -> None:
    actual = "4" * 48
    _make_factory(actual)
    harness.seed("7" * 48)
    r = harness.run("rotate.sh")
    assert r.returncode != 0 and "nothing changed" in r.stderr
    assert harness.stored()[KEY] == "7" * 48
    assert _can_login(actual)


# ── keepalive profile ──────────────────────────────────────────────────────────


@needs_pg
def test_keepalive_role_is_login_only_and_rerunnable(clean_keepalive: None) -> None:
    for _ in range(2):
        _admin_sql((BOOT / "keepalive_role.sql").read_text(encoding="utf-8"))
    (role,) = _admin_sql(
        "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls, rolconfig"
        " FROM pg_roles WHERE rolname = 'lab_keepalive'"
    )
    assert role == {
        "rolcanlogin": True, "rolsuper": False, "rolcreatedb": False, "rolcreaterole": False,
        "rolreplication": False, "rolbypassrls": False, "rolconfig": None,
    }
    assert _admin_sql(
        "SELECT has_database_privilege('lab_keepalive', current_database(), 'CONNECT') AS connect,"
        " has_schema_privilege('lab_keepalive', 'public', 'CREATE') AS create_public,"
        " (SELECT count(*) FROM pg_auth_members WHERE member = 'lab_keepalive'::regrole) AS memberships,"
        " (SELECT count(*) FROM pg_namespace WHERE nspowner = 'lab_keepalive'::regrole) AS schemas,"
        " (SELECT count(*) FROM pg_database, aclexplode(datacl) a"
        "   WHERE a.grantee = 'lab_keepalive'::regrole) AS database_grants"
    ) == [{"connect": True, "create_public": False, "memberships": 0, "schemas": 0, "database_grants": 0}]


@needs_pg
def test_keepalive_verify(clean_keepalive: None) -> None:
    pw = "8" * 48
    _make_keepalive(pw)
    ok = _psql_as("lab_keepalive", pw, BOOT / "keepalive_verify.sql")
    assert ok.returncode == 0, ok.stderr
    _admin_sql("GRANT CREATE ON SCHEMA public TO lab_keepalive")
    try:
        bad = _psql_as("lab_keepalive", pw, BOOT / "keepalive_verify.sql")
        assert bad.returncode != 0 and "lab_keepalive can create tables in public" in bad.stderr
    finally:
        _admin_sql("REVOKE CREATE ON SCHEMA public FROM lab_keepalive")
    assert _admin_sql(
        "SELECT count(*) AS n FROM pg_tables WHERE tablename = 'keepalive_verify_probe'"
    ) == [{"n": 0}]


@needs_pg
def test_create_keepalive(keepalive: Harness) -> None:
    r = keepalive.run("create.sh", "--login", "keepalive", token=TOKEN + "\n")
    assert r.returncode == 0, r.stderr
    assert "ok: login lab_keepalive ready" in r.stdout
    pw = keepalive.stored()[KA_KEY]
    assert PASSWORD_RE.fullmatch(pw)
    assert f"{KA_KEY}_ROTATED_AT" in keepalive.stored() and KEY not in keepalive.stored()
    assert _can_login(pw, "lab_keepalive")
    assert any("CREATE ROLE lab_keepalive" in q for q in keepalive.api.queries)
    assert all("factory" not in q for q in keepalive.api.queries)
    assert all(pw not in q for q in keepalive.api.queries)
    _assert_no_leak(keepalive, r, pw)
    assert _admin_sql("SELECT count(*) AS n FROM pg_roles WHERE rolname = 'factory'") == [{"n": 0}]


@needs_pg
def test_create_keepalive_recover(keepalive: Harness) -> None:
    _make_keepalive("2" * 48)
    r = keepalive.run("create.sh", "--login", "keepalive", token=TOKEN)
    assert r.returncode != 0 and "create.sh --login keepalive --recover" in r.stderr
    r = keepalive.run("create.sh", "--login", "keepalive", "--recover", token=TOKEN)
    assert r.returncode == 0, r.stderr
    pw = keepalive.stored()[KA_KEY]
    assert _can_login(pw, "lab_keepalive") and not _can_login("2" * 48, "lab_keepalive")


@needs_pg
def test_rotate_keepalive(keepalive: Harness) -> None:
    old = "4" * 48
    _make_keepalive(old)
    keepalive.seed(old, **{KEY: "9" * 48})
    r = keepalive.run("rotate.sh", "--login", "keepalive")
    assert r.returncode == 0, r.stderr
    assert "ok: password rotated; the old one is refused" in r.stdout
    new = keepalive.stored()[KA_KEY]
    assert PASSWORD_RE.fullmatch(new) and new != old
    assert _can_login(new, "lab_keepalive") and not _can_login(old, "lab_keepalive")
    assert keepalive.stored()[KEY] == "9" * 48
    _assert_no_leak(keepalive, r, old, new)


@needs_pg
def test_rotate_keepalive_rolls_back_when_storing_fails(keepalive: Harness) -> None:
    old = "4" * 48
    _make_keepalive(old)
    keepalive.seed(old)
    r = keepalive.run("rotate.sh", "--login", "keepalive", STUB_INFISICAL_FAIL_SET=KA_KEY)
    assert r.returncode != 0 and "rotation rolled back" in r.stderr
    assert keepalive.stored()[KA_KEY] == old
    assert _can_login(old, "lab_keepalive")
    _assert_no_leak(keepalive, r, old)
