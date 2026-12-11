"""Baseline: the schema that existed in Supabase before Alembic was introduced.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-11

On the existing Supabase database this revision must NOT be run; it is recorded
by 0002_platform.sql (or `alembic stamp 0001_baseline`). On an empty database
(local, CI) it creates the three original tables exactly as they exist in
production. Every statement is IF NOT EXISTS, so it never alters existing data.
"""
from alembic import op

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    create table if not exists public.companies (
      id uuid primary key default gen_random_uuid(),
      name text not null,
      headquarters_country text not null,
      industry text not null,
      business_scale text,
      expansion_objective text,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now()
    );
    create table if not exists public.expansion_plans (
      id uuid primary key default gen_random_uuid(),
      company_id uuid not null references public.companies(id) on delete cascade,
      title text not null,
      target_country_code text,
      budget numeric,
      currency character(3) not null default 'INR',
      timeline text,
      factor_weights jsonb not null default '{}'::jsonb,
      profile_data jsonb not null default '{}'::jsonb,
      cost_overrides jsonb not null default '{}'::jsonb,
      completed_checklist jsonb not null default '[]'::jsonb,
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now()
    );
    create index if not exists idx_plans_company_id on public.expansion_plans(company_id);
    create table if not exists public.workforce_requirements (
      id uuid primary key default gen_random_uuid(),
      plan_id uuid not null references public.expansion_plans(id) on delete cascade,
      role_category text not null,
      headcount integer not null default 1 check (headcount > 0),
      experience_level text,
      hiring_preference text,
      work_mode text,
      expected_monthly_salary numeric,
      currency character(3) not null default 'INR',
      created_at timestamptz not null default now()
    );
    create index if not exists idx_workforce_plan_id on public.workforce_requirements(plan_id);
    alter table public.companies enable row level security;
    alter table public.expansion_plans enable row level security;
    alter table public.workforce_requirements enable row level security;
    """)


def downgrade() -> None:
    # Never drop the baseline tables: they hold business data.
    raise RuntimeError("Downgrading below the baseline is not supported.")
