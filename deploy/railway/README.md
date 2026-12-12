# Deployment Configuration

Railway deploy and post-deploy smoke read **per-app** YAML files keyed by application id (same ids as `apps/registry.yaml`).

## What production runs

**The GHCR image digest is the production identity.** Tags (`v1.2.3`, `latest`, `sha-<git>`) exist so humans and CI can *find* an image. Railway is told to run `ghcr.io/<owner>/<name>@sha256:<digest>`, not a floating tag.

`.github/workflows/deploy.yml` does the mapping:

1. Read `deploy/railway/<environment>/<app_id>.yml`
2. Resolve `image.registry` / `image.repository` + the workflow `tag` input to a GHCR tag
3. Ask GHCR for that tag's **content digest** (`docker buildx imagetools inspect`)
4. Pin digest + start command on Railway via GraphQL, then `serviceInstanceDeploy` and wait until that deployment is terminal — fail-closed if the live schema cannot accept the pin (probe details live only in `deploy.yml`)

`workflow_dispatch` on `deploy.yml` is **human break-glass** (same GraphQL pin as the tag pipelines), for Anoop only; agents do not use it.

### Tag → digest (local)

```bash
# After docker login ghcr.io
docker buildx imagetools inspect ghcr.io/<owner>/<oci.image_name>:v1.0.0
# Digest: sha256:...
```

That `sha256:…` is what Railway should show as the service image after a successful deploy.

## Credentials (required)

| Secret | Where | Purpose |
|---|---|---|
| `RAILWAY_TOKEN` | Infisical `lab-deploy` / `prod` / `/` (`tooling` in `deploy/secrets/schema.yaml`), read after the GitHub OIDC login | GraphQL: resolve IDs, set image + start command, deploy, poll status; provision, sync and verify |
| `GITHUB_TOKEN` | Automatic in Actions | Read GHCR manifests (workflow `packages: read`). Also used by `ship-registry.yml` to **push**. |

The only Infisical login for workflows is GitHub OIDC with the machine identity in `vars.INFISICAL_MACHINE_IDENTITY_ID`; there is no repo-secret fallback for Infisical or Railway.

**Registry credential.** Target: every app image is a public GHCR package, so Railway pulls it without a registry credential. GHCR package visibility is set per package, separately from the repo's visibility, so the target holds only once each package is checked. A private app's registry credential would come from Infisical through the deploy workflow; never set one by hand in Railway. Open item (Factory Build Plan, Backlog): Railway still holds a stored registry credential; check each GHCR package's visibility and whether that credential is still valid, then make images public if needed, confirm a deploy, and remove the credential.

GraphQL endpoint used by **deploy and smoke**: `https://backboard.railway.com/graphql/v2` (Railway's API gateway).

## railway.toml is not a builder

`apps/*/railway.toml` is a **comment stub only**. It must not contain `[build]` / `builder = "RAILPACK"`.

Nix + GHCR is the only production factory. Railway is a runtime. If a service is git-connected, Railway can still Railpack-build from the repo — that is a **misconfiguration**. Production services must be image-sourced; CI overwrites the image to the digest on every deploy.

## Layout

```
deploy/railway/
├── production/
│   ├── research-auditor.yml   # production service + GHCR image mapping
│   ├── smart-writer.yml
│   └── smart-writer-v2.yml      # FastAPI + served UI (D5 one-service; Nix / registry)
# smart-writer-v2-ui.yml — removed (D5); do not recreate (see README § superseded)
├── staging/
│   └── research-auditor.yml   # declared, not provisioned (see below)
└── README.md
```

- **Path pattern:** `deploy/railway/<environment>/<app_id>.yml`
- **CI** (`.github/workflows/deploy.yml`, `smoke-test.yml`): `environment` is the folder name (`production` or `staging`).
- **Registry:** `deploy.railway.service_name` in `apps/registry.yaml` must match the Railway service name; `image.repository` must match how images are pushed from `ship-registry.yml` (typically `ghcr.io/<owner>/<oci.image_name>`).

## Staging / preview

**No app has a provisioned staging service.** `research-auditor` staging is declared (`deploy/railway/staging/research-auditor.yml` and its staging rows in `deploy/secrets/schema.yaml`) but not provisioned, and stays unprovisioned until research-auditor has per-stage database logins: its staging rows read the production secrets. There is no `deploy/railway/staging/smart-writer.yml` or `smart-writer-v2.yml`.

| App | Production | Staging |
|---|---|---|
| `research-auditor` | ✅ | declared, not provisioned |
| `smart-writer` | ✅ | ❌ not configured |
| `smart-writer-v2` | ✅ YAML in git; one-service UI+API (**D5**); bootstrap packet for footprint | ❌ not configured |
| `smart-writer-v2-ui` | ❌ **superseded** (do not ship) | ❌ |

A `ship/<app_id>/staging` tag (or UI dispatch) with `app_id=smart-writer` or `smart-writer-v2` will fail at config lookup (`Missing config: deploy/railway/staging/<app_id>.yml`). Use `environment=production` until a preview Railway service exists.

**One-app ship:** do not `git tag v*` to publish one app — a `v*` tag ships every `publish_container` app. Use a `ship/<app_id>/<environment>` tag instead. Tag pushes are admin-only (`tags-admin-only` ruleset): an agent may prepare the command and dry-run it; Anoop pushes the tag.

```bash
# Agent or Anoop: check what would be tagged
nix develop -c uv run scripts/ops_runtime_tag.py ship \
  --app-id smart-writer-v2 --environment production --dry-run

# Anoop only: push the tag
nix develop -c uv run scripts/ops_runtime_tag.py ship \
  --app-id smart-writer-v2 --environment production --push
```

That runs verify → GHCR push → Railway digest pin → smoke for **that app only** (`ship-one.yml`).

Automated tag releases (`v*`) deploy **production only** for all apps with `deploy.enabled`. Future *preview* deployment is tracked separately (see comment block in `.github/workflows/ci-cd-pipeline.yml` and `notes/todo.md`).

Archived deploy history (old workflows, comparison notes) lives in `docs/archive/deploy/`.

## Flow

1. **Build:** `nix build .#container-<app_id>` (see `flake.nix`). Runtime deps are baked into the image at build; start is uvicorn only (no `uv sync` at boot).
2. **Push:** GitHub Actions pushes `ghcr.io/<owner>/<oci.image_name>:<tag>` (and `sha-<git>`, `latest`)
3. **Deploy:** For each app with `deploy.enabled`, the pipeline loads `deploy/railway/production/<app_id>.yml`, pins the tag's **digest** on the Railway service, applies `runtime.start_command`, deploys, and waits.

## Production release (tag)

```bash
git tag v1.0.0
git push origin v1.0.0
```

Pushes images for every app with `ship.publish_container`, then deploys every app with `deploy.enabled`, then smoke-tests each.

## Ops tags (secrets sync / bootstrap — not code deploy)

Conscious Infisical→Railway ops use **annotated tags**, not `v*` or `ship/…`. Tag pushes are admin-only (`tags-admin-only` ruleset): an agent may prepare a command and run it with `--dry-run`; Anoop runs it with `--push`.

| Intent | Tag | Workflow |
|--------|-----|----------|
| Secrets rotate (A23) | `sync/<app_id>/<environment>` | `ops-runtime.yml` → sync apply |
| First-time footprint (A26→A23→A24) | `bootstrap/<app_id>/<environment>` | provision → sync → verify (live) |
| One-app ship / image pin | `ship/<app_id>/<environment>` | `ship-one.yml` (verify → ship → deploy → smoke) |
| Lab-wide code ship / image pin | `v*` | `ci-cd-pipeline.yml` — **never** runs A23 sync |

```bash
# Agent or Anoop: dry run
nix develop -c uv run scripts/ops_runtime_tag.py ship \
  --app-id smart-writer-v2 --environment production --dry-run

# Anoop only: push the tag
nix develop -c uv run scripts/ops_runtime_tag.py ship \
  --app-id smart-writer-v2 --environment production --push

nix develop -c uv run scripts/ops_runtime_tag.py sync \
  --app-id smart-writer-v2 --environment production --push

nix develop -c uv run scripts/ops_runtime_tag.py bootstrap \
  --app-id smart-writer-v2 --environment production --push
```

Break-glass: Actions UI `workflow_dispatch` on the leaf workflows. Playbook: `notes/codespace-a23-dispatch.md`.

## Break-glass deploy (human UI)

Anoop, from the Actions UI (“Run workflow”): `deploy.yml` pins the digest, applies the start command, deploys and waits; `smoke-test.yml` only probes the deployed service (`/health`) and changes nothing. Agents do not deploy; they prepare a ship command and dry-run it for Anoop (above).

## Adding a new app

1. Add the app to `apps/registry.yaml` and run `uv run scripts/validate_app_registry.py --write-json`.
2. Add `deploy/railway/production/<app_id>.yml` (and Railway service + **public service domain** + GHCR wiring). `provision-runtime.yml` apply is idempotent: project → env → service → `serviceDomainCreate` if smoke would see empty domains.
3. Ensure `flake.nix` already builds `container-<app_id>` for that id.
4. Do **not** add a Railpack `[build]` to `apps/<id>/railway.toml`.

Optional staging/preview: add `deploy/railway/staging/<app_id>.yml` only after the Railway preview service exists.

## Runtime env (names in git, values in Railway)

Secrets are **not** stored in GitHub Actions or in this repo. They live in Infisical `lab-deploy` / `prod` (`deploy/secrets/schema.yaml`); the ops tags sync application secrets (`OPENAI_API_KEY`, optional Supabase/Logfire/Tavily) into each Railway service's **Variables**. Infisical is the only place a person puts a secret: Railway's copies are written by the sync, never by hand. A sync does not restart the service, so a redeploy is needed to apply it; the Factory Build Plan backlog adds that step after sync.

`deploy/railway/<environment>/<app_id>.yml` lists **names** only:

- `env.required` — must be set for `GET /ready` to return 200. Today: `OPENAI_API_KEY`.
- `env.optional` — optional knobs (observability, persistence, model id, audit HTTP secret). Secret ones come only from Infisical through the sync; non-secret ones are plain Railway config. Code defaults apply if unset. This list is a subset of each app’s Settings catalog; the full name list is `apps/<id>/.env.example`.

`PORT` is injected by Railway; do not put it on the checklist.

### `/health` vs `/ready`

| Probe | Meaning | Secret check | CI |
| --- | --- | --- | --- |
| `GET /health` | Process is up | No | Nix offline smoke and GitHub smoke stay on `/health` (runners typically lack `OPENAI_API_KEY`) |
| `GET /ready` | Config present | `OPENAI_API_KEY` non-empty. **Does not** instantiate an OpenAI client, **does not** call api.openai.com, **does not** run the graph | Use on Railway after variables are injected |

`POST /audit` still returns 503 if the key is missing (independent of `/ready`).

### Preview gate (`POST /audit` / `GET /jobs`)

This is **not** a user login. Anyone with the shared secret can enqueue jobs and read outputs (drafts/verdicts). The HTML form stores the value in `sessionStorage` and sends it from JavaScript — convenience, not confidentiality against someone who loaded the page.

| | Research Auditor | Smart Writer (V1) | Smart Writer V2 |
|---|---|---|---|
| Header | `X-Audit-Secret` | `X-Audit-Secret` | `X-Audit-Secret` |
| Env (Infisical, synced to Railway Variables; never git) | `RESEARCH_AUDITOR_AUDIT_SECRET` | `SMART_WRITER_AUDIT_SECRET` | `SMART_WRITER_V2_AUDIT_SECRET` |
| Unset / blank | POST `/audit` and GET `/jobs` → **503** | same | mutating `/v1/*` and jobs → **503** |
| Wrong / missing header | **401** | **401** | **401** |
| Browser | HTML + `sessionStorage` | HTML + `sessionStorage` | Same-origin Next UI + `sessionStorage` (**D5** V1-style; BFF path superseded) |

`GET /`, `/health`, `/ready`, `/docs` stay unauthenticated. CLI is **not** the public cost control (Research Auditor CLI hardcodes 8; Smart Writer `--max-iterations` is flag-driven).

Set the secret in Infisical, then sync it (`sync/<app>/<env>` ops tag / `ops-runtime.yml`; break-glass: A23 `sync-runtime-secrets.yml`) and redeploy so the service picks it up. Never set it in the Railway Variables UI. Listing the name under `env.optional` does not inject a value.

```bash
# Enqueue (202 + job_id). Poll GET /jobs/{id} with the same header.
curl -sS -X POST "$RAILWAY_URL/audit" \
  -H "Content-Type: application/json" \
  -H "X-Audit-Secret: $AUDIT_SECRET" \
  -d '{"raw_input":"One sentence to audit.","max_iterations":1}'

curl -sS "$RAILWAY_URL/jobs/JOB_ID" \
  -H "X-Audit-Secret: $AUDIT_SECRET"
```

Application secrets live in Infisical Cloud, project `lab-deploy`, environment `prod` (schema in `deploy/secrets/schema.yaml`); A23 syncs names into Railway env. The workflows read `RAILWAY_TOKEN` from the same place; GitHub Actions holds no secrets. CI (`scripts/validate_deploy_env.py`) fails if a `deploy.enabled` app has an empty `env.required` or if YAML names are not in that app’s Settings catalog.

## Smart Writer V2 UI — **superseded** (D5 re-lock 2026-09-21)

**Do not ship** a second Railway service `smart-writer-v2-ui` or BFF-held silent audit secret.

**Current lock:** one service `smart-writer-v2` serves FastAPI + v0 Next UI same-origin; **V1-style** typed preview secret. See `notes/packets/2026-09-21-swv2-d5-one-service-ui.md` and `specs/smart-writer-v2/spec.md` **D5**.

Historical Docker first-ship notes for `-ui` are obsolete; `deploy/railway/production/smart-writer-v2-ui.yml` was **removed** (T069). Do not recreate that service or push `ghcr.io/.../smart-writer-v2-ui`.

Do **not** use Codespaces as the production product URL. Do **not** provision a Vercel project for this ship.

**Ship UI with the worker image:** run `apps/smart-writer-v2/web` `npm run build:fastapi` so `app/static/ui/` is present in git, then `nix build .#container-smart-writer-v2` / `ship-registry.yml` for `smart-writer-v2` only.

