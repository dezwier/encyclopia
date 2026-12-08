-- Runs on staging's copy of production before anything uses it (make staging-refresh,
-- learnfromdata shared/deploy/README.md "Staging"): nothing in staging may reach a real user
-- or act on a real account. Fails the refresh if a statement fails.
begin;
-- Production's queued and running jobs don't run a second time (OpenAI costs, duplicate writes).
delete from lfd_jobs;
commit;
