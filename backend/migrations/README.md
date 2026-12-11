# Database migrations

Production (Supabase) schema changes are applied **manually** in
Supabase Dashboard → SQL Editor → New Query, using the scripts in `sql/`, in order:

| Script | When | What it does |
|---|---|---|
| `sql/0002_platform.sql` | once | Additive schema for workspaces/roles, workflow, audit, notifications, market data, regulatory monitor, documents, simulations, risk, reports + RLS. Stamps `alembic_version = 0002_platform`. |
| `sql/0003_claim_legacy_data.sql` | once, after signing up | Creates your workspace (you as Owner) and assigns pre-existing companies/plans to it. Edit the e-mail first. |

Each script lists purpose, affected tables, preconditions, verification queries and
a rollback block. All are transactional and safe to re-run.

Alembic mirrors the same history for local/CI databases:

```
cd backend
./venv/Scripts/python -m alembic upgrade head      # empty local DB
./venv/Scripts/python -m alembic current           # show recorded version
```

Never run `alembic upgrade` against Supabase unless you intend to apply the
migration there; the SQL Editor scripts are the supported path.
