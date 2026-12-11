# Supabase schema (P6)

Versioned DDL for tables the Python apps already write. **Schema lives in git.**
Secrets live in Infisical (`lab-deploy` / `prod`, mapped in `deploy/secrets/schema.yaml`) and reach Railway through the sync ops tag; a local `.env` is for development only. Never commit them.

| File | Tables | Used by |
|------|--------|---------|
| `runs_turns.sql` | `public.runs`, `public.turns` | smart-writer + research-auditor (`SupabaseRepo`) |
| `research_audits.sql` | `public.research_audits` | research-auditor CLI (`save_to_supabase`) only |

Python source of truth (do not invent columns beyond these):

- `modules/lab_shared/src/lab_shared/db/supabase_repo.py` (shared `SupabaseRepo`)
- `apps/research-auditor/app/main.py` → `save_to_supabase`

## How to apply (operator step)

Use the CLI (dry-run lists ordered files; apply needs a Postgres URL):

```bash
uv run scripts/apply_supabase_ddl.py --app smart-writer --dry-run
uv run scripts/apply_supabase_ddl.py --app research-auditor --database-url "$DATABASE_URL"
```

Scripts are **idempotent** (`CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`). **Greenfield assumption:** existing tables with different columns are not altered.

## Environment

| Variable | Role |
|----------|------|
| `SUPABASE_URL` | Project URL |
| `SUPABASE_SECRET_KEY` | Service-role / secret key for **server-side** inserts |

Both are **optional**. If unset:

- `get_supabase_client()` returns `None`
- Orchestrator uses `NullRepo` (no `runs`/`turns` writes)
- Research Auditor `save_to_supabase` is a no-op
- Apps still run (CLI / HTTP)

`GET /ready` stays **OpenAI-only** — it does **not** require Supabase. Do not change that.

## One shared lab project (backlog A31 — supersedes the earlier one-project-per-app recommendation)

All lab apps use the Supabase project **`2026-software-lab`**. smart-writer (V1) and research-auditor share `public.runs` / `public.turns` (mixed `agent` / `topic` values) plus `public.research_audits`, via the shared vault keys `SUPABASE_URL` / `SUPABASE_SECRET_KEY`. New durable apps (Smart Writer V2 first) get their **own schemas, login and bucket** in the same project — see `apps/smart-writer-v2/db/` — and never use `public`.

The factory has its own login and schema `factory` in the same project; see `factory/db/bootstrap/`.

For V1 / RA: accept the shared trace store. Do **not** rename tables in Python without a deliberate product change. An `app` discriminator column is out of scope for P6 (would require updating both `SupabaseRepo` classes and tests).

## Table notes

- **PK:** `uuid` with `DEFAULT gen_random_uuid()` (Supabase default; no `uuid-ossp` needed).
- **JSON:** `jsonb` (`final_output`, `input`/`output`, `findings`, `critique`).
- **Timestamps:** `timestamptz` (Python sends ISO strings; Postgres coerces).
- **`runs.status`:** `CHECK (status IN ('running', 'completed', 'failed'))`.
- **`turns.run_id`:** FK → `runs.id` with **`ON DELETE CASCADE`** (deleting a run removes its turns).
- **`research_audits`:** **unlinked** from `runs` — Python does not write a FK. Extra `created_at DEFAULT now()` is for operators (Python omit is fine).
- **RLS:** tables are for the **service role**. Enable RLS later if you expose them to anon/browser clients; not configured here.

## Layout why (Option A)

Shared DDL at monorepo root avoids per-app SQL drift. App-specific `research_audits` stays in its own file beside the shared script.
