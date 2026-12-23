create table public.brainlattice_video_jobs (
  id text primary key check (id ~ '^[A-Za-z0-9_-]{8,80}$'),
  title text not null default 'Pip episode',
  plan jsonb not null,
  status text not null default 'queued'
    check (status in ('queued','rendering','uploading','complete','failed')),
  progress smallint not null default 0 check (progress between 0 and 100),
  message text not null default '',
  attempt integer not null default 0 check (attempt >= 0),
  lease_owner uuid,
  lease_expires_at timestamptz,
  error text,
  duration numeric,
  width integer,
  height integer,
  fps integer,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  updated_at timestamptz not null default now(),
  finished_at timestamptz
);

create index brainlattice_video_jobs_claim_idx
  on public.brainlattice_video_jobs (status, created_at)
  where status in ('queued','rendering');

alter table public.brainlattice_video_jobs enable row level security;
revoke all on table public.brainlattice_video_jobs from public, anon, authenticated;
grant select, insert, update, delete on table public.brainlattice_video_jobs to service_role;

create or replace function public.claim_brainlattice_video_job(
  p_worker_id uuid,
  p_lease_seconds integer default 21600
)
returns setof public.brainlattice_video_jobs
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_job public.brainlattice_video_jobs;
begin
  select j.*
    into v_job
    from public.brainlattice_video_jobs as j
   where j.status = 'queued'
      or (j.status = 'rendering' and j.lease_expires_at < clock_timestamp())
   order by j.created_at asc
   for update skip locked
   limit 1;

  if not found then
    return;
  end if;

  update public.brainlattice_video_jobs as j
     set status = 'rendering',
         progress = greatest(j.progress, 3),
         message = 'Free Blender worker claimed the script.',
         attempt = j.attempt + 1,
         lease_owner = p_worker_id,
         lease_expires_at = clock_timestamp() + make_interval(secs => greatest(60, least(p_lease_seconds, 28800))),
         started_at = coalesce(j.started_at, clock_timestamp()),
         updated_at = clock_timestamp()
   where j.id = v_job.id
  returning j.* into v_job;

  return next v_job;
end;
$$;

revoke all on function public.claim_brainlattice_video_job(uuid, integer) from public, anon, authenticated;
grant execute on function public.claim_brainlattice_video_job(uuid, integer) to service_role;
