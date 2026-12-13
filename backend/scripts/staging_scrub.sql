-- Runs on staging's copy of production before anything uses it (make staging-refresh,
-- learnfromdata shared/deploy/README.md "Staging"): nothing in staging may reach a real user
-- or act on a real account. Fails the refresh if a statement fails.
begin;
-- Production's queued and running jobs don't run a second time (OpenAI costs, duplicate writes).
delete from lfd_jobs;
-- The scheduled job that queues OpenAI generation stays off: the next refresh brings production's
-- data anyway, so staging would pay for the same work twice. Switch it on in staging's admin (Ops)
-- to test it; a refresh switches it off again.
-- A row is the admin's setting for a job (lfd_cron_settings); production's schedule and params are kept.
insert into lfd_cron_settings (job_id, enabled, schedule, params, updated_at) values
  ('ranking_daily', false, '0 6 * * *', '{}', now())
on conflict (job_id) do update set enabled = false, updated_at = now();
commit;
