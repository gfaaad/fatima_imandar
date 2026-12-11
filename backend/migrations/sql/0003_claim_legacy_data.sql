-- =============================================================================
-- ARGUS 0003_claim_legacy_data  (run ONCE, after 0002_platform, after you sign up)
-- Run in: Supabase Dashboard → SQL Editor → New Query
-- =============================================================================
-- PURPOSE
--   Rows created before multi-user support have workspace_id = NULL and are not
--   visible to any signed-in user. This script assigns every unassigned company
--   (and, through the trigger from 0002, its plans) to the oldest workspace owned
--   by the account you name below: normally the personal workspace ARGUS creates
--   on your first sign-in. A workspace is created only if you own none.
--
-- TABLES AFFECTED
--   INSERT: only if you own no workspace: public.workspaces (1), public.workspace_members (1)
--   UPDATE: public.companies.workspace_id / created_by WHERE workspace_id IS NULL
--           (expansion_plans.workspace_id follows via trigger)
--   No row is deleted. Business data (names, budgets, plans, roles) is unchanged.
--
-- PRECONDITIONS
--   * 0002_platform applied (select version_num from public.alembic_version → '0002_platform').
--   * You have signed up AND signed in once in the ARGUS app (confirm the e-mail first).
--   * EDIT the e-mail on the marked line before running.
--
-- IDEMPOTENCY
--   Re-running is safe: it reuses your oldest owned workspace and only touches
--   companies whose workspace_id is still NULL.
-- =============================================================================

begin;

do $$
declare
  owner_email text := 'REPLACE_WITH_YOUR_SIGNUP_EMAIL';   -- <== EDIT THIS
  ws_name     text := 'My workspace';
  owner_id    uuid;
  ws_id       uuid;
  assigned    integer;
begin
  if owner_email = 'REPLACE_WITH_YOUR_SIGNUP_EMAIL' then
    raise exception 'Edit owner_email before running this script';
  end if;

  select id into owner_id from auth.users where lower(email) = lower(owner_email);
  if owner_id is null then
    raise exception 'No Supabase user with e-mail %; sign up in the app first', owner_email;
  end if;

  -- Prefer the personal workspace the app created on first sign-in (oldest one you own),
  -- so legacy data lands where you already work instead of in a second workspace.
  select w.id into ws_id
  from public.workspaces w
  join public.workspace_members m on m.workspace_id = w.id and m.user_id = owner_id and m.role = 'owner'
  order by w.created_at
  limit 1;

  if ws_id is null then
    insert into public.workspaces (name, created_by) values (ws_name, owner_id) returning id into ws_id;
    insert into public.workspace_members (workspace_id, user_id, role) values (ws_id, owner_id, 'owner');
  end if;

  update public.companies
     set workspace_id = ws_id,
         created_by   = coalesce(created_by, owner_id)
   where workspace_id is null;
  get diagnostics assigned = row_count;

  raise notice 'Workspace %: % legacy compan(y/ies) assigned to %', ws_id, assigned, owner_email;
end $$;

commit;

-- VERIFICATION
--   Expect 0 / 0:
--   select (select count(*) from public.companies where workspace_id is null) unassigned_companies,
--          (select count(*) from public.expansion_plans where workspace_id is null) unassigned_plans;
--
-- ROLLBACK (un-assigns; data itself is untouched). Use the workspace id from the NOTICE:
--   begin;
--   update public.companies set workspace_id = null where workspace_id = '<workspace-id-from-notice>';
--   commit;
