"""Factory database login (factory/db/bootstrap): verifier, SQL, create.sh and rotate.sh.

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
REF = "oguydvttuzbbiovvnxoj"
PROJECT_ID = "43a6c122-2fe8-4218-8bf6-7031c4cb4360"
KEY = "FACTORY_DB_PASSWORD"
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


def test_connection_env_matches_the_project() -> None:
    text = (BOOT / "connection.env").read_text(encoding="utf-8")
    values = dict(
        line.split("=", 1) for line in text.splitlines() if line and not line.startswith("#")
    )
    deploy_db = (ROOT / "deploy" / "db" / "smart-writer-v2.yml").read_text(encoding="utf-8")
    assert f"supabase_project_ref: {values['SUPABASE_PROJECT_REF']}" in deploy_db
    assert values["FACTORY_PGUSER"] == f"factory.{values['SUPABASE_PROJECT_REF']}"
    assert values["FACTORY_PGPORT"] == "5432" and values["FACTORY_PGSSLMODE"] == "require"
    assert values["FACTORY_INFISICAL_PROJECT_ID"] == PROJECT_ID
    assert "needs the project ID, not its slug" in text
    assert values["FACTORY_INFISICAL_ENV"] == "prod" and values["FACTORY_PASSWORD_KEY"] == KEY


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


def _can_login(password: str) -> bool:
    import psycopg

    p = _admin_parts()
    try:
        with psycopg.connect(
            host=p.get("host", "localhost"), port=p.get("port", 5432), dbname=p["dbname"],
            user="factory", password=password, connect_timeout=5,
        ) as conn:
            return conn.execute("SELECT current_user").fetchone() == ("factory",)
    except psycopg.OperationalError:
        return False


def _make_factory(password: str) -> None:
    _admin_sql((BOOT / "factory_role.sql").read_text(encoding="utf-8"))
    _admin_sql(f"ALTER ROLE factory PASSWORD '{scram.verifier(password)}'")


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
    def __init__(self, tmp: Path, host_in_config: str | None) -> None:
        p = _admin_parts()
        self.tmp = tmp
        self.pg_host = p.get("host", "localhost")
        self.store = tmp / "infisical.json"
        self.log = tmp / "infisical-calls.jsonl"
        self.config = tmp / "connection.env"
        host = self.pg_host if host_in_config is None else host_in_config
        self.config.write_text(
            f"SUPABASE_PROJECT_REF={REF}\nFACTORY_PGHOST={host}\nFACTORY_PGPORT={p.get('port', 5432)}\n"
            f"FACTORY_PGDATABASE={p['dbname']}\nFACTORY_PGUSER=factory\nFACTORY_PGSSLMODE=disable\n"
            f"FACTORY_INFISICAL_PROJECT_ID={PROJECT_ID}\nFACTORY_INFISICAL_ENV=prod\n"
            f"FACTORY_INFISICAL_PATH=/\nFACTORY_PASSWORD_KEY={KEY}\n",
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
            "FACTORY_CONNECTION_ENV": str(self.config),
            "FACTORY_SUPABASE_API": self.api.url,
            "FACTORY_LOGIN_WAIT_SECONDS": "2",
            "FACTORY_LOGIN_WAIT_INTERVAL": "1",
            "STUB_INFISICAL_STORE": str(self.store),
            "STUB_INFISICAL_LOG": str(self.log),
            "STUB_INFISICAL_PROJECT": PROJECT_ID,
        }

    def stored(self) -> dict[str, str]:
        return json.loads(self.store.read_text()) if self.store.exists() else {}

    def seed(self, value: str) -> None:
        self.store.write_text(json.dumps({KEY: value}))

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
def test_create_fills_in_an_empty_pooler_host(tmp_path: Path, clean_factory: None) -> None:
    h = Harness(tmp_path, "")
    try:
        r = h.run("create.sh", token=TOKEN)
        assert r.returncode == 0, r.stderr
        assert f"FACTORY_PGHOST={h.pg_host}\n" in h.config.read_text()
        assert "commit it" in r.stdout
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


@needs_pg
def test_rotate_needs_the_pooler_host(tmp_path: Path, clean_factory: None) -> None:
    h = Harness(tmp_path, "")
    try:
        r = h.run("rotate.sh")
        assert r.returncode != 0 and "FACTORY_PGHOST is empty" in r.stderr
        assert h.argv_log() == ""
    finally:
        h.api.close()
