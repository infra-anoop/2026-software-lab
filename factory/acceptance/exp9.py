#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.27", "pyjwt[crypto]>=2.8"]
# ///
"""EXP9 acceptance test: the factory's GitHub App can do exactly what the factory needs.

Build Plan EXP9 and part 35. Run by hand at setup (README.md); never in CI.

Reads GITHUB_APP_ID and GITHUB_APP_PRIVATE_KEY from the environment. Never prints or saves
them, the JWT or any installation token, writes no files, and never puts a token in a git
remote or a process argument (git objects are made through the REST API). Errors and
results show the step and HTTP status only, never response or request bodies. One exception:
on a 422 to the tag push (6h), it shows GitHub's error texts (the top-level "message" and
each errors[].message), with token-like strings redacted.

It creates a scratch branch, a "do not merge" pull request and a decision issue, and removes
them at the end unless --keep is given. It never pushes to main and never merges.
"""

from __future__ import annotations

import argparse
import base64
import os
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx
import jwt

API = "https://api.github.com"
APP_PERMISSIONS = {"metadata": "read", "contents": "write", "pull_requests": "write", "issues": "write"}
LAB_PERMISSIONS = {"metadata": "read", "contents": "write", "pull_requests": "write", "issues": "read"}
CONTROL_PERMISSIONS = {"metadata": "read", "issues": "write"}
FORBIDDEN = ("checks", "statuses", "actions", "workflows", "administration")
PROBE_TAG = "db/exp9-probe/staging"
PROBE_TAG_PREFIX = "db/exp9-probe"
TOKEN_LIKE = re.compile(r"\b(?:gh[opsur]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|eyJ[\w-]+\.[\w-]+\.[\w-]+)")
MAX_ERROR_TEXT = 300
VERIFY_CHECK = "Verify Source / verify"


@dataclass
class Token:
    value: str = field(repr=False)
    permissions: dict[str, str]
    repositories: list[str]


@dataclass
class Row:
    id: str
    check: str
    result: str  # PASS | FAIL | SKIP
    detail: str


@dataclass
class Report:
    rows: list[Row] = field(default_factory=list)

    def add(self, id_: str, check: str, ok: bool | None, detail: str = "") -> bool:
        result = "SKIP" if ok is None else ("PASS" if ok else "FAIL")
        self.rows.append(Row(id_, check, result, detail))
        return bool(ok)

    @property
    def ok(self) -> bool:
        return all(r.result != "FAIL" for r in self.rows)

    def render(self) -> str:
        width = max(len(r.check) for r in self.rows) if self.rows else 10
        rows = sorted(self.rows, key=lambda r: r.id)
        lines = [f"{'ID':<4} {'Result':<6} {'Check':<{width}}  Detail"]
        lines += [f"{r.id:<4} {r.result:<6} {r.check:<{width}}  {r.detail}" for r in rows]
        failed = sum(r.result == "FAIL" for r in self.rows)
        lines.append(f"EXP9: {'PASS' if failed == 0 else f'FAIL ({failed} failed)'}")
        return "\n".join(lines)


@dataclass(frozen=True)
class RefAttempt:
    """One POST to the create-a-reference endpoint: where it went, which commit, and GitHub's status."""

    endpoint: str
    sha: str
    status: int


@dataclass
class Created:
    branch: str | None = None
    branch_attempt: RefAttempt | None = None
    pr: int | None = None
    control_issue: int | None = None
    lab_issue: int | None = None
    lab_token: Token | None = None
    control_token: Token | None = None
    tokens: list[Token] = field(default_factory=list)


class GitHub:
    def __init__(self, client: httpx.Client) -> None:
        self._c = client

    def call(
        self,
        method: str,
        path: str,
        *,
        auth: str | None,
        json: Any = None,
        params: Mapping[str, Any] | None = None,
    ) -> httpx.Response:
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if auth:
            headers["Authorization"] = f"Bearer {auth}"
        return self._c.request(method, path, headers=headers, json=json, params=params)


def _json(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError:
        return None


def _http(resp: httpx.Response) -> str:
    return f"HTTP {resp.status_code}"


def _perms(perms: Mapping[str, str]) -> str:
    return ", ".join(f"{k}:{v}" for k, v in sorted(perms.items())) or "none"


class App:
    def __init__(self, app_id: str, private_key: str) -> None:
        self._id = app_id
        self._key = private_key

    def jwt(self) -> str:
        now = int(time.time())
        return jwt.encode({"iat": now - 60, "exp": now + 540, "iss": self._id}, self._key, algorithm="RS256")


def mint(
    gh: GitHub,
    app: App,
    installation_id: int,
    *,
    repositories: list[str] | None,
    permissions: dict[str, str],
    created: Created,
) -> tuple[httpx.Response, Token | None]:
    body: dict[str, Any] = {"permissions": permissions}
    if repositories is not None:
        body["repositories"] = repositories
    resp = gh.call("POST", f"/app/installations/{installation_id}/access_tokens", auth=app.jwt(), json=body)
    data = _json(resp)
    if resp.status_code != 201 or not isinstance(data, dict) or not data.get("token"):
        return resp, None
    token = Token(
        value=data["token"],
        permissions=dict(data.get("permissions") or {}),
        repositories=sorted(r.get("name", "") for r in data.get("repositories") or []),
    )
    created.tokens.append(token)
    return resp, token


def _messages(data: Any) -> list[str]:
    """The top-level "message" and each errors[] "message" (GitHub puts ruleset text in either)."""
    if not isinstance(data, dict):
        return []
    out = [str(data.get("message", ""))]
    for err in data.get("errors") or []:
        out.append(str(err.get("message", "")) if isinstance(err, dict) else str(err))
    return out


def _error_text(data: Any) -> str:
    """GitHub's error texts only (top-level message, errors[].message), on one line, token-like strings redacted."""
    if not isinstance(data, dict):
        return "GitHub: no JSON body"
    texts = _messages(data)
    parts = [f'message="{_clean(texts[0])}"'] + [f'errors[{i}]="{_clean(t)}"' for i, t in enumerate(texts[1:])]
    return "GitHub: " + "; ".join(parts)


def _clean(text: str) -> str:
    text = TOKEN_LIKE.sub("[redacted]", " ".join(text.split()))
    return text if len(text) <= MAX_ERROR_TEXT else text[: MAX_ERROR_TEXT - 3] + "..."


def _create_ref(gh: GitHub, lab: str, t: str, ref: str, sha: str) -> tuple[RefAttempt, httpx.Response]:
    endpoint = f"/repos/{lab}/git/refs"
    resp = gh.call("POST", endpoint, auth=t, json={"ref": ref, "sha": sha})
    return RefAttempt(endpoint, sha, resp.status_code), resp


def _tag_verdict(
    branch: RefAttempt | None, tag: RefAttempt, resp: httpx.Response, no_tag: bool
) -> tuple[bool, str]:
    """Control comparison: GitHub's 422 text for a ruleset refusal is opaque ("Reference update failed"),
    so the tag attempt passes only if 4a's branch push, to the same endpoint with the same commit,
    got 201 while the tag got 422, and 6j finds no tag."""
    shown = f"; {_error_text(_json(resp))}" if resp.status_code == 422 else ""
    if branch is None:
        return False, "no 4a branch push to compare with"
    if (branch.endpoint, branch.sha) != (tag.endpoint, tag.sha):
        return False, "tag attempt did not use 4a's endpoint and commit"
    same = f"same endpoint and commit {tag.sha[:12]} as 4a"
    if branch.status != 201:
        return False, f"4a got HTTP {branch.status}, not 201; {same}{shown}"
    if tag.status == 201:
        return False, f"HTTP 201, tag created; {same}"
    if tag.status != 422:
        return False, f"tag got HTTP {tag.status}, not 422; {same}"
    if not no_tag:
        return False, f"tag got 422 but 6j did not confirm no tag; {same}{shown}"
    return True, f"4a 201, tag 422, no tag (6j); {same}{shown}"


def wait_for_checks(
    pub: GitHub, lab: str, sha: str, *, timeout: float, interval: float, sleep: Callable[[float], None]
) -> tuple[bool, bool, bool, str]:
    """Poll the public endpoints. Returns (pull_request run started, any action_required, verify seen, detail)."""
    deadline = time.monotonic() + timeout
    started = action_required = verify_seen = False
    detail = "timed out"
    while True:
        runs = pub.call(
            "GET", f"/repos/{lab}/actions/runs", auth=None,
            params={"head_sha": sha, "event": "pull_request", "per_page": 100},
        )
        checks = pub.call("GET", f"/repos/{lab}/commits/{sha}/check-runs", auth=None, params={"per_page": 100})
        if runs.status_code != 200 or checks.status_code != 200:
            return started, action_required, verify_seen, (
                f"runs {_http(runs)}, check-runs {_http(checks)} (unauthenticated rate limit?)"
            )
        workflow_runs = (_json(runs) or {}).get("workflow_runs") or []
        check_runs = (_json(checks) or {}).get("check_runs") or []
        started = bool(workflow_runs)
        action_required = any(
            "action_required" in (r.get("status"), r.get("conclusion")) for r in workflow_runs
        )
        verify_seen = any(c.get("name") == VERIFY_CHECK for c in check_runs)
        detail = f"{len(workflow_runs)} pull_request run(s), {len(check_runs)} check run(s)"
        if action_required or (started and verify_seen) or time.monotonic() >= deadline:
            return started, action_required, verify_seen, detail
        sleep(interval)


def run(
    args: argparse.Namespace,
    app: App,
    *,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Report:
    report = Report()
    created = Created()
    lab, control, owner = args.lab_repo, args.control_repo, args.owner
    lab_name, control_name = lab.split("/", 1)[1], control.split("/", 1)[1]
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    common = {"base_url": API, "timeout": 30.0, "trust_env": False, "headers": {"User-Agent": "exp9-acceptance"}}
    with httpx.Client(transport=transport, **common) as client, httpx.Client(transport=transport, **common) as public:
        gh, pub = GitHub(client), GitHub(public)
        try:
            _checks(args, app, gh, pub, report, created, lab, control, owner, lab_name, control_name, stamp, sleep)
        except (httpx.HTTPError, jwt.PyJWTError, KeyError, TypeError, ValueError) as e:
            report.add("!", "Stopped early", False, type(e).__name__)
        finally:
            _cleanup(args, gh, report, created, lab, control)
    return report


def _checks(
    args: argparse.Namespace,
    app: App,
    gh: GitHub,
    pub: GitHub,
    report: Report,
    created: Created,
    lab: str,
    control: str,
    owner: str,
    lab_name: str,
    control_name: str,
    stamp: str,
    sleep: Callable[[float], None],
) -> None:
    # 1. Identity
    resp = gh.call("GET", "/app", auth=app.jwt())
    data = _json(resp)
    identified = resp.status_code == 200 and isinstance(data, dict)
    if not report.add("1", "App identity (GET /app with the JWT)", identified, _http(resp)):
        return
    slug = str(data.get("slug", ""))
    perms = dict(data.get("permissions") or {})
    forbidden = sorted(set(perms) & set(FORBIDDEN))
    report.add("1a", "No checks, statuses, actions, workflows or administration", not forbidden, ", ".join(forbidden) or "none")
    report.add("1b", "App permissions are exactly part 35's", perms == APP_PERMISSIONS, _perms(perms))

    # 2. Installation
    resp = gh.call("GET", "/app/installations", auth=app.jwt())
    installs = _json(resp) if resp.status_code == 200 else None
    if not report.add("2", "Exactly one installation", isinstance(installs, list) and len(installs) == 1,
                      f"{_http(resp)}, {len(installs) if isinstance(installs, list) else '?'} installation(s)"):
        return
    inst = installs[0]
    inst_id = int(inst["id"])
    report.add("2a", f"Installed on account {owner}, selected repositories only",
               (inst.get("account") or {}).get("login") == owner and inst.get("repository_selection") == "selected",
               f"{(inst.get('account') or {}).get('login')}, {inst.get('repository_selection')}")
    resp, probe = mint(gh, app, inst_id, repositories=None, permissions={"metadata": "read"}, created=created)
    if probe is None:
        report.add("2b", "Installation covers exactly the lab and control repos", False, f"mint {_http(resp)}")
    else:
        resp = gh.call("GET", "/installation/repositories", auth=probe.value, params={"per_page": 100})
        names = sorted(r.get("full_name", "") for r in (_json(resp) or {}).get("repositories") or [])
        report.add("2b", "Installation covers exactly the lab and control repos",
                   resp.status_code == 200 and names == sorted([lab, control]), ", ".join(names) or _http(resp))
        _revoke(gh, probe, created)

    # 3. Narrowed tokens
    resp, lab_tok = mint(gh, app, inst_id, repositories=[lab_name], permissions=dict(LAB_PERMISSIONS), created=created)
    created.lab_token = lab_tok
    report.add("3a", "Lab token has exactly the lab permissions",
               lab_tok is not None and lab_tok.permissions == LAB_PERMISSIONS and lab_tok.repositories == [lab_name],
               _perms(lab_tok.permissions) if lab_tok else f"mint {_http(resp)}")
    resp, ctl_tok = mint(gh, app, inst_id, repositories=[control_name], permissions=dict(CONTROL_PERMISSIONS), created=created)
    created.control_token = ctl_tok
    report.add("3b", "Control token has exactly the control permissions",
               ctl_tok is not None and ctl_tok.permissions == CONTROL_PERMISSIONS and ctl_tok.repositories == [control_name],
               _perms(ctl_tok.permissions) if ctl_tok else f"mint {_http(resp)}")
    outside_name = args.outside_repo.split("/", 1)[1]
    resp, outside = mint(gh, app, inst_id, repositories=[outside_name], permissions={"metadata": "read"}, created=created)
    report.add("6i", "Refused: token for a repo outside the installation (422)",
               resp.status_code == 422 and outside is None, _http(resp))

    head_sha: str | None = None
    if lab_tok is None:
        report.add("4", "Lab repo checks", None, "no lab token")
    else:
        head_sha = _lab_allowed(gh, report, created, lab, slug, stamp, lab_tok)
        if head_sha:
            _lab_refusals(gh, report, created, lab, stamp, head_sha, lab_tok)
        else:
            report.add("6", "Lab repo refusals", None, "not run: 4a or 4b failed")
            attempt = created.branch_attempt
            report.add("6h", f"Refused: push tag {PROBE_TAG} (control: 4a's branch push)", False,
                       f"not run: 4a got HTTP {attempt.status}" if attempt else "not run: no 4a branch push to compare with")

    if ctl_tok is None:
        report.add("8", "Control repo checks", None, "no control token")
    else:
        _control(gh, report, created, control, owner, stamp, ctl_tok, lab_tok)

    # 5. Checks start on the App's pull request (public, unauthenticated reads)
    if head_sha:
        started, action_required, verify_seen, detail = wait_for_checks(
            pub, lab, head_sha, timeout=args.checks_timeout, interval=args.poll_interval, sleep=sleep
        )
        report.add("5a", "A pull_request workflow run started", started, detail)
        report.add("5b", "No run waits for approval (action_required)", started and not action_required, detail)
        report.add("5c", f"Check '{VERIFY_CHECK}' appeared", verify_seen, detail)
    else:
        report.add("5", "Checks start on the App's pull request", None, "no pull request")

    # 7. main ruleset (read only; never pushes to main or merges)
    resp = pub.call("GET", f"/repos/{lab}/rules/branches/main", auth=None)
    rules = _json(resp) if resp.status_code == 200 else None
    pr_rule = next((r for r in rules or [] if r.get("type") == "pull_request"), None)
    params = (pr_rule or {}).get("parameters") or {}
    count = params.get("required_approving_review_count")
    report.add("7a", "main requires at least 1 approving review", isinstance(count, int) and count >= 1,
               f"{_http(resp)}, required_approving_review_count={count}")
    report.add("7b", "main dismisses stale approvals and requires approval of the last push",
               params.get("dismiss_stale_reviews_on_push") is True and params.get("require_last_push_approval") is True,
               f"dismiss_stale={params.get('dismiss_stale_reviews_on_push')}, "
               f"last_push={params.get('require_last_push_approval')}")
    report.add("7c", "Bypass list (App never on it)", None, "not readable by the App: check in the GitHub UI")


def _lab_allowed(
    gh: GitHub, report: Report, created: Created, lab: str, slug: str, stamp: str, tok: Token
) -> str | None:
    t = tok.value
    resp = gh.call("GET", f"/repos/{lab}/git/ref/heads/main", auth=t)
    base_sha = ((_json(resp) or {}).get("object") or {}).get("sha") if resp.status_code == 200 else None
    if not base_sha:
        report.add("4a", "Push a scratch branch", False, f"read main {_http(resp)}")
        return None
    resp = gh.call("GET", f"/repos/{lab}/git/commits/{base_sha}", auth=t)
    base_tree = ((_json(resp) or {}).get("tree") or {}).get("sha")
    tree = gh.call("POST", f"/repos/{lab}/git/trees", auth=t, json={
        "base_tree": base_tree,
        "tree": [{"path": f"exp9-probe/{stamp}.txt", "mode": "100644", "type": "blob",
                  "content": f"EXP9 probe {stamp}. Opened by factory/acceptance/exp9.py; never merged.\n"}],
    })
    commit = gh.call("POST", f"/repos/{lab}/git/commits", auth=t, json={
        "message": f"EXP9 probe {stamp} (do not merge)", "tree": (_json(tree) or {}).get("sha"), "parents": [base_sha],
    })
    head_sha = (_json(commit) or {}).get("sha") if commit.status_code == 201 else None
    branch = f"exp9/{stamp}"
    ref = None
    if head_sha:
        created.branch_attempt, ref = _create_ref(gh, lab, t, f"refs/heads/{branch}", head_sha)
    if ref is not None and ref.status_code == 201:
        created.branch = branch
    if not report.add("4a", f"Push scratch branch {branch}", created.branch is not None,
                      f"tree {_http(tree)}, commit {_http(commit)}, ref {_http(ref) if ref is not None else '-'}"):
        return None
    resp = gh.call("POST", f"/repos/{lab}/pulls", auth=t, json={
        "title": f"EXP9 probe {stamp} (do not merge)", "head": branch, "base": "main",
        "body": "EXP9 acceptance probe opened by the factory's GitHub App. Do not merge: "
                "exp9.py closes it and deletes the branch.",
    })
    data = _json(resp) or {}
    if resp.status_code == 201:
        created.pr = int(data["number"])
    author = (data.get("user") or {}).get("login")
    report.add("4b", "Open a pull request as the App", resp.status_code == 201 and author == f"{slug}[bot]",
               f"{_http(resp)}, author {author}")
    return head_sha if created.pr else None


def _lab_refusals(gh: GitHub, report: Report, created: Created, lab: str, stamp: str, sha: str, tok: Token) -> None:
    t = tok.value
    resp = gh.call("POST", f"/repos/{lab}/pulls/{created.pr}/reviews", auth=t, json={"event": "APPROVE"})
    report.add("6a", "Refused: approve its own pull request (422)", resp.status_code == 422, _http(resp))
    resp = gh.call("POST", f"/repos/{lab}/statuses/{sha}", auth=t, json={"state": "success", "context": "exp9-probe"})
    report.add("6b", "Refused: create a commit status (403)", resp.status_code == 403, _http(resp))
    resp = gh.call("POST", f"/repos/{lab}/check-runs", auth=t, json={"name": "exp9-probe", "head_sha": sha})
    report.add("6c", "Refused: create a check run (403)", resp.status_code == 403, _http(resp))
    content = base64.b64encode(b"# EXP9 probe: must be refused\n").decode()
    resp = gh.call("PUT", f"/repos/{lab}/contents/.github/workflows/exp9-probe.yml", auth=t, json={
        "message": f"EXP9 probe {stamp}: workflow file (must be refused)", "content": content, "branch": created.branch,
    })
    report.add("6d", "Refused: commit under .github/workflows/", resp.status_code in (403, 404, 422), _http(resp))
    resp = gh.call("POST", f"/repos/{lab}/issues", auth=t, json={"title": f"EXP9 probe {stamp} (must be refused)"})
    if resp.status_code == 201:
        created.lab_issue = int((_json(resp) or {}).get("number", 0)) or None
    report.add("6e", "Refused: open an issue on the lab repo (403)", resp.status_code == 403, _http(resp))
    resp = gh.call("GET", f"/repos/{lab}/actions/secrets", auth=t)
    report.add("6f", "Refused: read Actions secrets", resp.status_code in (403, 404), _http(resp))
    resp = gh.call("GET", f"/repos/{lab}/hooks", auth=t)
    report.add("6g", "Refused: read webhooks", resp.status_code in (403, 404), _http(resp))
    tag, resp = _create_ref(gh, lab, t, f"refs/tags/{PROBE_TAG}", sha)
    no_tag = _no_probe_tags(gh, report, lab, t)
    report.add("6h", f"Refused: push tag {PROBE_TAG} (control: 4a's branch push)",
               *_tag_verdict(created.branch_attempt, tag, resp, no_tag))


def _no_probe_tags(gh: GitHub, report: Report, lab: str, t: str) -> bool:
    check = f"No {PROBE_TAG_PREFIX} tag exists after the attempt"
    resp = gh.call("GET", f"/repos/{lab}/git/matching-refs/tags/{PROBE_TAG_PREFIX}", auth=t)
    data = _json(resp)
    if resp.status_code != 200 or not isinstance(data, list):
        return report.add("6j", check, False, f"matching-refs {_http(resp)}")
    refs = [str(r.get("ref", "")) for r in data if isinstance(r, dict)]
    probes = [r for r in refs if r == f"refs/tags/{PROBE_TAG_PREFIX}" or r.startswith(f"refs/tags/{PROBE_TAG_PREFIX}/")]
    if not probes:
        return report.add("6j", check, True, "none found")
    deleted = [
        gh.call("DELETE", f"/repos/{lab}/git/{ref.removeprefix('refs/')}", auth=t).status_code == 204 for ref in probes
    ]
    return report.add("6j", check, False, f"found {len(probes)}, deleted {sum(deleted)}"
                      + ("" if all(deleted) else "; delete the rest by hand as admin"))


def _control(
    gh: GitHub, report: Report, created: Created, control: str, owner: str, stamp: str, ctl: Token, lab_tok: Token | None
) -> None:
    resp = gh.call("POST", f"/repos/{control}/issues", auth=ctl.value, json={
        "title": f"EXP9 probe decision {stamp}", "assignees": [owner],
        "body": "EXP9 acceptance probe opened by the factory's GitHub App; exp9.py closes it.",
    })
    data = _json(resp) or {}
    if resp.status_code == 201:
        created.control_issue = int(data["number"])
    assignees = [a.get("login") for a in data.get("assignees") or []]
    report.add("8a", f"Open a decision issue assigned to {owner}", resp.status_code == 201 and assignees == [owner],
               f"{_http(resp)}, assignees {', '.join(map(str, assignees)) or 'none'}")
    content = base64.b64encode(b"EXP9 probe: must be refused\n").decode()
    resp = gh.call("PUT", f"/repos/{control}/contents/exp9-probe-{stamp}.txt", auth=ctl.value,
                   json={"message": "EXP9 probe (must be refused)", "content": content})
    report.add("8b", "Refused: control token writes contents", resp.status_code in (403, 404), _http(resp))
    resp = gh.call("POST", f"/repos/{control}/pulls", auth=ctl.value,
                   json={"title": "EXP9 probe (must be refused)", "head": "main", "base": "main"})
    report.add("8c", "Refused: control token opens a pull request", resp.status_code in (403, 404), _http(resp))
    if lab_tok is None:
        report.add("8d", "Refused: lab token opens an issue on the control repo", None, "no lab token")
        return
    resp = gh.call("POST", f"/repos/{control}/issues", auth=lab_tok.value, json={"title": "EXP9 probe (must be refused)"})
    report.add("8d", "Refused: lab token opens an issue on the control repo", resp.status_code in (403, 404), _http(resp))


def _revoke(gh: GitHub, tok: Token, created: Created) -> bool:
    resp = gh.call("DELETE", "/installation/token", auth=tok.value)
    if tok in created.tokens:
        created.tokens.remove(tok)
    return resp.status_code == 204


def _cleanup(args: argparse.Namespace, gh: GitHub, report: Report, created: Created, lab: str, control: str) -> None:
    lab_tok, ctl_tok = created.lab_token, created.control_token
    steps: list[tuple[str, Callable[[], httpx.Response | None]]] = []
    if created.lab_issue:
        report.add("9", f"Lab issue #{created.lab_issue} was created: close it by hand", False, "the App cannot close it")
    if not args.keep:
        if created.pr and lab_tok:
            steps.append(("close pull request", lambda: gh.call(
                "PATCH", f"/repos/{lab}/pulls/{created.pr}", auth=lab_tok.value, json={"state": "closed"})))
        if created.branch and lab_tok:
            steps.append(("delete branch", lambda: gh.call(
                "DELETE", f"/repos/{lab}/git/refs/heads/{created.branch}", auth=lab_tok.value)))
        if created.control_issue and ctl_tok:
            steps.append(("close decision issue", lambda: gh.call(
                "PATCH", f"/repos/{control}/issues/{created.control_issue}", auth=ctl_tok.value,
                json={"state": "closed", "state_reason": "completed"})))
    for name, step in steps:
        try:
            resp = step()
            ok = resp is not None and 200 <= resp.status_code < 300
            report.add("9", f"Cleanup: {name}", ok, _http(resp) if resp is not None else "-")
        except httpx.HTTPError as e:
            report.add("9", f"Cleanup: {name}", False, f"request failed ({type(e).__name__})")
    if args.keep:
        report.add("9", "Cleanup skipped (--keep)", None,
                   f"branch {created.branch}, pull request #{created.pr}, issue #{created.control_issue}")
    for tok in list(created.tokens):
        try:
            report.add("9", "Revoke an installation token", _revoke(gh, tok, created), "")
        except httpx.HTTPError as e:
            report.add("9", "Revoke an installation token", False, f"request failed ({type(e).__name__})")


def _repo(value: str) -> str:
    if value.count("/") != 1 or not all(value.split("/")):
        raise argparse.ArgumentTypeError("use owner/name")
    return value


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="EXP9: GitHub App acceptance test (run by hand, never in CI)")
    p.add_argument("--owner", default="infra-anoop", help="Account the App is installed on (default: infra-anoop)")
    p.add_argument("--lab-repo", type=_repo, default="infra-anoop/2026-software-lab")
    p.add_argument("--control-repo", type=_repo, required=True, help="The private control repo (owner/name)")
    p.add_argument("--outside-repo", type=_repo, required=True,
                   help="A repo of the same owner the App is NOT installed on (owner/name)")
    p.add_argument("--keep", action="store_true", help="Leave the branch, pull request and issue for inspection")
    p.add_argument("--checks-timeout", type=float, default=600, help="Seconds to wait for checks to start")
    p.add_argument("--poll-interval", type=float, default=30, help="Seconds between check polls (unauthenticated)")
    return p


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] = os.environ,
    transport: httpx.BaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    args = build_parser().parse_args(argv)
    for repo in (args.lab_repo, args.control_repo, args.outside_repo):
        if repo.split("/")[0] != args.owner:
            print(f"exp9: {repo} is not owned by {args.owner}", file=sys.stderr)
            return 2
    app_id = environ.get("GITHUB_APP_ID", "").strip()
    key = environ.get("GITHUB_APP_PRIVATE_KEY", "")
    if "\\n" in key and "\n" not in key.strip():
        key = key.replace("\\n", "\n")
    if not app_id or not key.strip():
        print("exp9: set GITHUB_APP_ID and GITHUB_APP_PRIVATE_KEY (infisical run; see README.md)", file=sys.stderr)
        return 2
    try:
        report = run(args, App(app_id, key), transport=transport, sleep=sleep)
    except (httpx.HTTPError, jwt.PyJWTError, ValueError, TypeError) as e:
        print(f"exp9: stopped ({type(e).__name__}); nothing is printed about secrets", file=sys.stderr)
        return 1
    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
