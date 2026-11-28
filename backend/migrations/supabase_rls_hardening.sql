-- Supabase PostgREST Row-Level Security (RLS) hardening script.
-- Apply in Supabase SQL Editor when running with Supabase Postgres so direct
-- PostgREST anon/authenticated client tokens cannot read or mutate user rows,
-- while FastAPI backend connections (postgres / service_role) continue working.

ALTER TABLE IF EXISTS public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.households ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.household_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.saved_places ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.home_devices ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.mobility_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.plan_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.user_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.alert_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.community_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.guidance_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.guidance_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.impact_parameters ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.monitoring_stations ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.air_readings ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.action_catalog ENABLE ROW LEVEL SECURITY;

-- Public read-only reference/monitoring datasets if queried cleanly; user tables
-- stay locked down with zero anon policies (backend enforces ownership via JWT).
DROP POLICY IF EXISTS "Deny anon access on users" ON public.users;
CREATE POLICY "Deny anon access on users" ON public.users FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on households" ON public.households;
CREATE POLICY "Deny anon access on households" ON public.households FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on household_members" ON public.household_members;
CREATE POLICY "Deny anon access on household_members" ON public.household_members FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on saved_places" ON public.saved_places;
CREATE POLICY "Deny anon access on saved_places" ON public.saved_places FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on home_devices" ON public.home_devices;
CREATE POLICY "Deny anon access on home_devices" ON public.home_devices FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on mobility_profiles" ON public.mobility_profiles;
CREATE POLICY "Deny anon access on mobility_profiles" ON public.mobility_profiles FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on plans" ON public.plans;
CREATE POLICY "Deny anon access on plans" ON public.plans FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on plan_items" ON public.plan_items;
CREATE POLICY "Deny anon access on plan_items" ON public.plan_items FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on user_questions" ON public.user_questions;
CREATE POLICY "Deny anon access on user_questions" ON public.user_questions FOR ALL TO anon USING (false);

DROP POLICY IF EXISTS "Deny anon access on alert_subscriptions" ON public.alert_subscriptions;
CREATE POLICY "Deny anon access on alert_subscriptions" ON public.alert_subscriptions FOR ALL TO anon USING (false);
