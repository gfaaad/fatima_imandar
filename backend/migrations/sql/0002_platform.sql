-- =============================================================================
-- ARGUS migration 0002_platform
-- Run in: Supabase Dashboard → SQL Editor → New Query → paste → Run
-- =============================================================================
-- PURPOSE
--   Adds multi-user ownership (workspaces + roles), guided-workflow state and the
--   tables behind audit trail, notifications, market-data history, regulatory
--   change monitoring, document intelligence, simulations, risk and reports.
--   Adds Row Level Security policies for direct Supabase-client access.
--
-- TABLES AFFECTED
--   Altered (columns ADDED only, nothing dropped or rewritten):
--     public.companies, public.expansion_plans, public.workforce_requirements
--   Created:
--     public.workspaces, public.workspace_members, public.audit_events,
--     public.notifications, public.market_indicator_observations,
--     public.regulatory_sources, public.regulatory_document_versions,
--     public.regulatory_changes, public.uploaded_documents,
--     public.simulation_runs, public.risk_assessments, public.reports,
--     public.alembic_version (only if missing)
--
-- SAFETY / IDEMPOTENCY
--   * Single transaction: either everything applies or nothing does.
--   * CREATE ... IF NOT EXISTS / ADD COLUMN IF NOT EXISTS / CREATE OR REPLACE;
--     policies and triggers are dropped-if-exists then recreated. Re-running
--     the script is safe and changes nothing the second time.
--   * No existing row is updated or deleted. Existing companies/plans get
--     workspace_id = NULL ("legacy, unassigned"); run 0003_claim_legacy_data.sql
--     after you sign up to assign them to your workspace.
--
-- PRECONDITIONS
--   * Tables public.companies, public.expansion_plans, public.workforce_requirements
--     exist (baseline schema). Supabase Auth schema (auth.users, auth.uid()) exists.
--   * Run as the default "postgres" role in the SQL Editor.
--
-- EXPECTED RESULT
--   "Success. No rows returned". Then run the VERIFICATION block at the end.
-- =============================================================================

begin;
-- >>> ALEMBIC BODY START

-- -----------------------------------------------------------------------------
-- 0. Preconditions (abort with a clear message if the baseline is missing)
-- -----------------------------------------------------------------------------
do $$
begin
  if to_regclass('public.companies') is null
     or to_regclass('public.expansion_plans') is null
     or to_regclass('public.workforce_requirements') is null then
    raise exception 'ARGUS 0002: baseline tables are missing; aborting without changes';
  end if;
  if to_regclass('auth.users') is null then
    raise exception 'ARGUS 0002: auth.users not found (Supabase Auth schema required)';
  end if;
end $$;

-- -----------------------------------------------------------------------------
-- 1. Shared trigger function: maintain updated_at
-- -----------------------------------------------------------------------------
create or replace function public.argus_set_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at := now();
  return new;
end $$;

-- -----------------------------------------------------------------------------
-- 2. Workspaces and membership (roles: owner > admin > analyst > viewer)
-- -----------------------------------------------------------------------------
create table if not exists public.workspaces (
  id          uuid primary key default gen_random_uuid(),
  name        text not null check (length(btrim(name)) between 1 and 120),
  created_by  uuid references auth.users(id) on delete set null,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table if not exists public.workspace_members (
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id      uuid not null references auth.users(id) on delete cascade,
  role         text not null check (role in ('owner', 'admin', 'analyst', 'viewer')),
  invited_by   uuid references auth.users(id) on delete set null,
  created_at   timestamptz not null default now(),
  primary key (workspace_id, user_id)
);
create index if not exists idx_workspace_members_user on public.workspace_members(user_id);

-- Role check used by RLS. SECURITY DEFINER so policies on workspace_members do
-- not recurse; search_path pinned to prevent hijacking.
create or replace function public.argus_has_role(ws uuid, min_role text)
returns boolean
language sql stable security definer
set search_path = public, pg_temp
as $$
  select exists (
    select 1
    from public.workspace_members m
    where m.workspace_id = ws
      and m.user_id = auth.uid()
      and array_position(array['viewer','analyst','admin','owner'], m.role)
          >= array_position(array['viewer','analyst','admin','owner'], min_role)
  );
$$;
revoke all on function public.argus_has_role(uuid, text) from public, anon;
grant execute on function public.argus_has_role(uuid, text) to authenticated, service_role;

-- -----------------------------------------------------------------------------
-- 3. Existing tables: additive columns only
-- -----------------------------------------------------------------------------
alter table public.companies
  add column if not exists workspace_id       uuid references public.workspaces(id) on delete cascade,
  add column if not exists created_by         uuid references auth.users(id) on delete set null,
  add column if not exists business_model     text,
  add column if not exists annual_revenue_usd numeric(16,2) check (annual_revenue_usd is null or annual_revenue_usd >= 0),
  add column if not exists employee_count     integer check (employee_count is null or employee_count >= 0),
  add column if not exists website            text;
create index if not exists idx_companies_workspace on public.companies(workspace_id);

alter table public.expansion_plans
  add column if not exists workspace_id   uuid references public.workspaces(id) on delete cascade,
  add column if not exists created_by     uuid references auth.users(id) on delete set null,
  add column if not exists status         text not null default 'draft',
  add column if not exists current_step   smallint not null default 1,
  add column if not exists workflow_state jsonb not null default '{}'::jsonb,
  add column if not exists schema_version smallint not null default 2;
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'expansion_plans_status_check') then
    alter table public.expansion_plans
      add constraint expansion_plans_status_check
      check (status in ('draft', 'in_review', 'approved', 'archived'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'expansion_plans_current_step_check') then
    alter table public.expansion_plans
      add constraint expansion_plans_current_step_check check (current_step between 1 and 11);
  end if;
end $$;
create index if not exists idx_plans_workspace on public.expansion_plans(workspace_id);

alter table public.workforce_requirements
  add column if not exists details jsonb not null default '{}'::jsonb;

-- Keep expansion_plans.workspace_id equal to its company's workspace.
create or replace function public.argus_sync_plan_workspace()
returns trigger language plpgsql as $$
begin
  select c.workspace_id into new.workspace_id from public.companies c where c.id = new.company_id;
  return new;
end $$;
drop trigger if exists trg_plans_sync_workspace on public.expansion_plans;
create trigger trg_plans_sync_workspace
  before insert or update of company_id on public.expansion_plans
  for each row execute function public.argus_sync_plan_workspace();

-- Propagate a company's workspace change to its plans.
create or replace function public.argus_cascade_company_workspace()
returns trigger language plpgsql as $$
begin
  if new.workspace_id is distinct from old.workspace_id then
    update public.expansion_plans set workspace_id = new.workspace_id where company_id = new.id;
  end if;
  return new;
end $$;
drop trigger if exists trg_companies_cascade_workspace on public.companies;
create trigger trg_companies_cascade_workspace
  after update of workspace_id on public.companies
  for each row execute function public.argus_cascade_company_workspace();

drop trigger if exists trg_companies_updated_at on public.companies;
create trigger trg_companies_updated_at before update on public.companies
  for each row execute function public.argus_set_updated_at();
drop trigger if exists trg_plans_updated_at on public.expansion_plans;
create trigger trg_plans_updated_at before update on public.expansion_plans
  for each row execute function public.argus_set_updated_at();
drop trigger if exists trg_workspaces_updated_at on public.workspaces;
create trigger trg_workspaces_updated_at before update on public.workspaces
  for each row execute function public.argus_set_updated_at();

-- -----------------------------------------------------------------------------
-- 4. Audit trail (append-only)
-- -----------------------------------------------------------------------------
create table if not exists public.audit_events (
  id           bigint generated always as identity primary key,
  workspace_id uuid references public.workspaces(id) on delete cascade,
  actor_id     uuid references auth.users(id) on delete set null,
  action       text not null,                -- e.g. plan.created, plan.updated, document.applied
  entity_type  text not null,
  entity_id    text,
  changes      jsonb not null default '{}'::jsonb,  -- {"field": {"from": .., "to": ..}}
  request_id   text,
  created_at   timestamptz not null default now()
);
create index if not exists idx_audit_workspace_time on public.audit_events(workspace_id, created_at desc);
create index if not exists idx_audit_entity on public.audit_events(entity_type, entity_id);

-- -----------------------------------------------------------------------------
-- 5. Notifications (one row per recipient)
-- -----------------------------------------------------------------------------
create table if not exists public.notifications (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null references auth.users(id) on delete cascade,
  workspace_id uuid references public.workspaces(id) on delete cascade,
  category     text not null,                -- regulatory_change, plan, document, system
  severity     text not null default 'info' check (severity in ('info', 'warning', 'critical')),
  title        text not null,
  message      text not null,
  link         text,
  entity_type  text,
  entity_id    text,
  dedupe_key   text,
  created_at   timestamptz not null default now(),
  read_at      timestamptz
);
create index if not exists idx_notifications_user_time on public.notifications(user_id, created_at desc);
create unique index if not exists uq_notifications_dedupe on public.notifications(user_id, dedupe_key)
  where dedupe_key is not null;

-- -----------------------------------------------------------------------------
-- 6. Market data history (global reference data, written by the backend)
-- -----------------------------------------------------------------------------
create table if not exists public.market_indicator_observations (
  id                  bigint generated always as identity primary key,
  country_code        char(2) not null,
  indicator_key       text not null,
  source              text not null,         -- e.g. world_bank_wdi, world_bank_wgi, imf_weo
  source_indicator_id text not null,
  period              text not null,         -- '2025', '2025-Q3', '2025-09'
  value               numeric,
  unit                text,
  data_status         text not null check (data_status in ('actual', 'estimate', 'forecast', 'unavailable')),
  source_last_updated date,
  retrieved_at        timestamptz not null default now(),
  unique (country_code, indicator_key, source, period)
);
create index if not exists idx_market_obs_lookup on public.market_indicator_observations(country_code, indicator_key);

-- -----------------------------------------------------------------------------
-- 7. Regulatory change monitoring (global reference data)
-- -----------------------------------------------------------------------------
create table if not exists public.regulatory_sources (
  id                   uuid primary key default gen_random_uuid(),
  country_code         char(2) not null,
  authority            text not null,
  title                text not null,
  url                  text not null unique check (url ~ '^https://'),
  category             text not null,        -- tax, immigration, company_law, data_protection, labour
  active               boolean not null default true,
  check_interval_hours integer not null default 24 check (check_interval_hours between 1 and 720),
  last_checked_at      timestamptz,
  last_status          text,                 -- unchanged, changed, error:<reason>
  last_content_hash    text,
  created_at           timestamptz not null default now()
);

create table if not exists public.regulatory_document_versions (
  id            uuid primary key default gen_random_uuid(),
  source_id     uuid not null references public.regulatory_sources(id) on delete cascade,
  content_hash  text not null,               -- sha256 of normalised text
  content_text  text not null,
  http_status   integer,
  byte_size     integer,
  fetched_at    timestamptz not null default now(),
  unique (source_id, content_hash)
);
create index if not exists idx_reg_versions_source_time on public.regulatory_document_versions(source_id, fetched_at desc);

create table if not exists public.regulatory_changes (
  id                  uuid primary key default gen_random_uuid(),
  source_id           uuid not null references public.regulatory_sources(id) on delete cascade,
  previous_version_id uuid references public.regulatory_document_versions(id) on delete set null,
  new_version_id      uuid not null references public.regulatory_document_versions(id) on delete cascade,
  detected_at         timestamptz not null default now(),
  added_lines         integer not null default 0,
  removed_lines       integer not null default 0,
  diff_excerpt        text,
  ai_summary          text,
  ai_model            text,
  review_status       text not null default 'unreviewed'
                      check (review_status in ('unreviewed', 'confirmed', 'dismissed')),
  reviewed_by         uuid references auth.users(id) on delete set null,
  reviewed_at         timestamptz
);
create index if not exists idx_reg_changes_time on public.regulatory_changes(detected_at desc);

-- -----------------------------------------------------------------------------
-- 8. Document intelligence
-- -----------------------------------------------------------------------------
create table if not exists public.uploaded_documents (
  id                uuid primary key default gen_random_uuid(),
  workspace_id      uuid not null references public.workspaces(id) on delete cascade,
  plan_id           uuid references public.expansion_plans(id) on delete set null,
  uploaded_by       uuid references auth.users(id) on delete set null,
  filename          text not null,
  content_type      text not null,
  byte_size         integer not null check (byte_size > 0),
  sha256            text not null,
  storage_path      text not null,
  status            text not null default 'uploaded'
                    check (status in ('uploaded', 'extracted', 'failed', 'applied', 'rejected')),
  extraction_method text,                    -- pdf_text, docx, ocr
  page_count        integer,
  extracted_text    text,
  extraction        jsonb not null default '{}'::jsonb,  -- proposed field values + evidence
  error             text,
  reviewed_by       uuid references auth.users(id) on delete set null,
  reviewed_at       timestamptz,
  created_at        timestamptz not null default now()
);
create index if not exists idx_documents_workspace on public.uploaded_documents(workspace_id, created_at desc);

-- -----------------------------------------------------------------------------
-- 9. Simulations, risk assessments, reports (per plan)
-- -----------------------------------------------------------------------------
create table if not exists public.simulation_runs (
  id           uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  plan_id      uuid not null references public.expansion_plans(id) on delete cascade,
  created_by   uuid references auth.users(id) on delete set null,
  country_code char(2) not null,
  seed         bigint not null,
  iterations   integer not null check (iterations between 100 and 100000),
  assumptions  jsonb not null,
  results      jsonb not null,
  created_at   timestamptz not null default now()
);
create index if not exists idx_simulations_plan on public.simulation_runs(plan_id, created_at desc);

create table if not exists public.risk_assessments (
  id             uuid primary key default gen_random_uuid(),
  workspace_id   uuid not null references public.workspaces(id) on delete cascade,
  plan_id        uuid not null references public.expansion_plans(id) on delete cascade,
  created_by     uuid references auth.users(id) on delete set null,
  country_code   char(2) not null,
  method_version text not null,
  results        jsonb not null,
  created_at     timestamptz not null default now()
);
create index if not exists idx_risk_plan on public.risk_assessments(plan_id, created_at desc);

create table if not exists public.reports (
  id           uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  plan_id      uuid not null references public.expansion_plans(id) on delete cascade,
  created_by   uuid references auth.users(id) on delete set null,
  format       text not null check (format in ('pdf', 'csv')),
  filename     text not null,
  byte_size    integer not null,
  sha256       text not null,
  storage_path text not null,
  parameters   jsonb not null default '{}'::jsonb,
  created_at   timestamptz not null default now()
);
create index if not exists idx_reports_plan on public.reports(plan_id, created_at desc);

-- -----------------------------------------------------------------------------
-- 10. Row Level Security
--     The FastAPI backend connects as a privileged role and enforces the same
--     rules in code; these policies protect any direct Supabase-client access.
-- -----------------------------------------------------------------------------
alter table public.workspaces                    enable row level security;
alter table public.workspace_members             enable row level security;
alter table public.companies                     enable row level security;
alter table public.expansion_plans               enable row level security;
alter table public.workforce_requirements        enable row level security;
alter table public.audit_events                  enable row level security;
alter table public.notifications                 enable row level security;
alter table public.market_indicator_observations enable row level security;
alter table public.regulatory_sources            enable row level security;
alter table public.regulatory_document_versions  enable row level security;
alter table public.regulatory_changes            enable row level security;
alter table public.uploaded_documents            enable row level security;
alter table public.simulation_runs               enable row level security;
alter table public.risk_assessments              enable row level security;
alter table public.reports                       enable row level security;

-- workspaces
drop policy if exists ws_select on public.workspaces;
create policy ws_select on public.workspaces for select to authenticated
  using (public.argus_has_role(id, 'viewer'));
drop policy if exists ws_update on public.workspaces;
create policy ws_update on public.workspaces for update to authenticated
  using (public.argus_has_role(id, 'admin')) with check (public.argus_has_role(id, 'admin'));

-- workspace_members: members see their workspace roster; admins manage it.
drop policy if exists wm_select on public.workspace_members;
create policy wm_select on public.workspace_members for select to authenticated
  using (public.argus_has_role(workspace_id, 'viewer'));
drop policy if exists wm_write on public.workspace_members;
create policy wm_write on public.workspace_members for all to authenticated
  using (public.argus_has_role(workspace_id, 'admin'))
  with check (public.argus_has_role(workspace_id, 'admin') and role <> 'owner');

-- Workspace-scoped business tables: viewer reads, analyst writes, admin deletes.
do $$
declare t text;
begin
  foreach t in array array['companies', 'expansion_plans', 'uploaded_documents',
                           'simulation_runs', 'risk_assessments', 'reports']
  loop
    execute format('drop policy if exists %I_select on public.%I', t, t);
    execute format('create policy %I_select on public.%I for select to authenticated
                    using (public.argus_has_role(workspace_id, ''viewer''))', t, t);
    execute format('drop policy if exists %I_insert on public.%I', t, t);
    execute format('create policy %I_insert on public.%I for insert to authenticated
                    with check (public.argus_has_role(workspace_id, ''analyst''))', t, t);
    execute format('drop policy if exists %I_update on public.%I', t, t);
    execute format('create policy %I_update on public.%I for update to authenticated
                    using (public.argus_has_role(workspace_id, ''analyst''))
                    with check (public.argus_has_role(workspace_id, ''analyst''))', t, t);
    execute format('drop policy if exists %I_delete on public.%I', t, t);
    execute format('create policy %I_delete on public.%I for delete to authenticated
                    using (public.argus_has_role(workspace_id, ''admin''))', t, t);
  end loop;
end $$;

-- workforce_requirements inherit access from their plan.
drop policy if exists workforce_select on public.workforce_requirements;
create policy workforce_select on public.workforce_requirements for select to authenticated
  using (exists (select 1 from public.expansion_plans p
                 where p.id = plan_id and public.argus_has_role(p.workspace_id, 'viewer')));
drop policy if exists workforce_write on public.workforce_requirements;
create policy workforce_write on public.workforce_requirements for all to authenticated
  using (exists (select 1 from public.expansion_plans p
                 where p.id = plan_id and public.argus_has_role(p.workspace_id, 'analyst')))
  with check (exists (select 1 from public.expansion_plans p
                      where p.id = plan_id and public.argus_has_role(p.workspace_id, 'analyst')));

-- audit_events: read-only for admins; written by the backend only.
drop policy if exists audit_select on public.audit_events;
create policy audit_select on public.audit_events for select to authenticated
  using (public.argus_has_role(workspace_id, 'admin'));

-- notifications: each user sees and marks only their own.
drop policy if exists notifications_select on public.notifications;
create policy notifications_select on public.notifications for select to authenticated
  using (user_id = auth.uid());
drop policy if exists notifications_update on public.notifications;
create policy notifications_update on public.notifications for update to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());

-- Global reference data: readable by any signed-in user; written by the backend only.
drop policy if exists market_obs_select on public.market_indicator_observations;
create policy market_obs_select on public.market_indicator_observations for select to authenticated using (true);
drop policy if exists reg_sources_select on public.regulatory_sources;
create policy reg_sources_select on public.regulatory_sources for select to authenticated using (true);
drop policy if exists reg_versions_select on public.regulatory_document_versions;
create policy reg_versions_select on public.regulatory_document_versions for select to authenticated using (true);
drop policy if exists reg_changes_select on public.regulatory_changes;
create policy reg_changes_select on public.regulatory_changes for select to authenticated using (true);

-- >>> ALEMBIC BODY END

-- -----------------------------------------------------------------------------
-- 11. Alembic bookkeeping (keeps backend migration history in sync)
-- -----------------------------------------------------------------------------
create table if not exists public.alembic_version (
  version_num varchar(32) not null primary key
);
alter table public.alembic_version enable row level security;  -- no policies: backend only
delete from public.alembic_version;
insert into public.alembic_version (version_num) values ('0002_platform');

commit;

-- =============================================================================
-- VERIFICATION (run after the script; each query should return the shown result)
-- =============================================================================
-- 1) Migration recorded → '0002_platform'
--    select version_num from public.alembic_version;
--
-- 2) All 12 new tables exist → 12
--    select count(*) from information_schema.tables
--    where table_schema = 'public' and table_name in (
--      'workspaces','workspace_members','audit_events','notifications',
--      'market_indicator_observations','regulatory_sources','regulatory_document_versions',
--      'regulatory_changes','uploaded_documents','simulation_runs','risk_assessments','reports');
--
-- 3) Existing data untouched → same counts as before (2 companies, 2 plans, 4 roles at time of writing)
--    select (select count(*) from public.companies) companies,
--           (select count(*) from public.expansion_plans) plans,
--           (select count(*) from public.workforce_requirements) roles;
--
-- 4) RLS enabled on every ARGUS table → no rows
--    select relname from pg_class
--    where relnamespace = 'public'::regnamespace and relkind = 'r' and not relrowsecurity;
--
-- 5) Policies created → 30 or more
--    select count(*) from pg_policies where schemaname = 'public';
--
-- =============================================================================
-- ROLLBACK (destructive for data created AFTER this migration only)
-- Use only if you must return to the pre-0002 schema. Existing companies, plans
-- and roles keep their original columns and data.
-- =============================================================================
-- begin;
-- drop table if exists public.reports, public.risk_assessments, public.simulation_runs,
--   public.uploaded_documents, public.regulatory_changes, public.regulatory_document_versions,
--   public.regulatory_sources, public.market_indicator_observations, public.notifications,
--   public.audit_events cascade;
-- drop trigger if exists trg_plans_sync_workspace on public.expansion_plans;
-- drop trigger if exists trg_companies_cascade_workspace on public.companies;
-- drop trigger if exists trg_companies_updated_at on public.companies;
-- drop trigger if exists trg_plans_updated_at on public.expansion_plans;
-- drop policy if exists companies_select on public.companies;
-- drop policy if exists companies_insert on public.companies;
-- drop policy if exists companies_update on public.companies;
-- drop policy if exists companies_delete on public.companies;
-- drop policy if exists expansion_plans_select on public.expansion_plans;
-- drop policy if exists expansion_plans_insert on public.expansion_plans;
-- drop policy if exists expansion_plans_update on public.expansion_plans;
-- drop policy if exists expansion_plans_delete on public.expansion_plans;
-- drop policy if exists workforce_select on public.workforce_requirements;
-- drop policy if exists workforce_write on public.workforce_requirements;
-- alter table public.workforce_requirements drop column if exists details;
-- alter table public.expansion_plans drop constraint if exists expansion_plans_status_check,
--   drop constraint if exists expansion_plans_current_step_check,
--   drop column if exists workspace_id, drop column if exists created_by, drop column if exists status,
--   drop column if exists current_step, drop column if exists workflow_state, drop column if exists schema_version;
-- alter table public.companies drop column if exists workspace_id, drop column if exists created_by,
--   drop column if exists business_model, drop column if exists annual_revenue_usd,
--   drop column if exists employee_count, drop column if exists website;
-- drop table if exists public.workspace_members, public.workspaces cascade;
-- drop function if exists public.argus_has_role(uuid, text);
-- drop function if exists public.argus_sync_plan_workspace();
-- drop function if exists public.argus_cascade_company_workspace();
-- drop function if exists public.argus_set_updated_at();
-- delete from public.alembic_version;
-- insert into public.alembic_version values ('0001_baseline');
-- commit;
