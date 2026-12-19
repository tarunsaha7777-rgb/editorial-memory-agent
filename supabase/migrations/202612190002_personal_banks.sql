create extension if not exists pg_cron;
create extension if not exists http with schema extensions;
create schema if not exists editorial_private;
revoke all on schema editorial_private from public, anon, authenticated;

create table editorial_private.bank_jobs (
 space_id uuid primary key references public.editorial_spaces on delete cascade,
 secret_id uuid, expires_at timestamptz, retry_at timestamptz default now(),
 attempts int default 0, last_error text
);
revoke all on editorial_private.bank_jobs from public, anon, authenticated;

-- Only the server with the owner's live JWT can retrieve a single-bank credential.
create function public.editorial_personal_key(space uuid, server_token text)
returns text language sql stable security definer set search_path='' as $$
 select v.decrypted_secret from public.editorial_spaces s
 join editorial_private.bank_jobs j on j.space_id=s.id
 join vault.decrypted_secrets v on v.id=j.secret_id
 where s.id=space and s.personal and s.owner_id=auth.uid()
 and j.expires_at>now() and exists (
 select 1 from vault.decrypted_secrets where name='editorial_server' and decrypted_secret=server_token)
$$;
revoke all on function public.editorial_personal_key(uuid,text) from public, anon;
grant execute on function public.editorial_personal_key(uuid,text) to authenticated;

-- Poll confirmed accounts outside Auth transactions. No outbound calls during signup.
create function editorial_private.provision_next() returns void
language plpgsql set search_path='' as $$
declare
 j editorial_private.bank_jobs;
 parent text;
 bank text;
 reply extensions.http_response;
 child jsonb;
 failure text := 'connection';
 sid uuid;
begin
 if not pg_try_advisory_xact_lock(719356148) then return; end if;
 insert into public.editorial_spaces(owner_id,personal,name)
 select u.id,true,'My space' from auth.users u where u.email_confirmed_at is not null
 and u.deleted_at is null and not exists (select 1 from public.editorial_spaces s where s.personal and s.owner_id=u.id)
 on conflict do nothing;
 insert into editorial_private.bank_jobs(space_id)
 select s.id from public.editorial_spaces s join auth.users u on s.owner_id=u.id
 where s.personal and u.email_confirmed_at is not null and u.deleted_at is null
 on conflict do nothing;
 select b.* into j from editorial_private.bank_jobs b
 join public.editorial_spaces s on s.id=b.space_id join auth.users u on u.id=s.owner_id
 where b.retry_at<=now() and s.personal and u.email_confirmed_at is not null and u.deleted_at is null
 order by b.retry_at limit 1 for update of b;
 if not found then return; end if;
 bank := 'editorial-' || replace(j.space_id::text,'-','');
 begin
  select decrypted_secret into strict parent from vault.decrypted_secrets where name='editorial_parent';
  perform extensions.http_set_curlopt('CURLOPT_TIMEOUT_MS','10000');
  if j.secret_id is null then
   reply := extensions.http(('PUT','https://api.hindsight.ai/v1/default/banks/'||bank,
    array[extensions.http_header('Authorization','Bearer '||parent)],'application/json','{}')::extensions.http_request);
   failure := 'bank '||reply.status;
   if reply.status not between 200 and 299 then raise exception 'bank'; end if;
  end if;
  failure := 'key request';
  reply := extensions.http(('POST','https://api.hindsight.ai/v1/api-keys/scoped',
   array[extensions.http_header('Authorization','Bearer '||parent)],'application/json',
   jsonb_build_object('name',bank,'allowed_bank_ids',jsonb_build_array(bank),'expires_in_days',30)::text)::extensions.http_request);
  failure := 'key '||reply.status;
  if reply.status not between 200 and 299 then raise exception 'key'; end if;
  child := reply.content::jsonb;
  failure := 'scope or expiry';
  if child->'allowed_bank_ids' is distinct from jsonb_build_array(bank)
    or coalesce(child->>'key','') not like 'hsk_%'
    or coalesce((child->>'expires_at')::timestamptz,now())<=now() then raise exception 'scope'; end if;
  failure := 'storage';
  sid := j.secret_id;
  if sid is null then
   sid := vault.create_secret(child->>'key',bank);
  else
   perform vault.update_secret(sid,child->>'key');
  end if;
  update editorial_private.bank_jobs set secret_id=sid,expires_at=(child->>'expires_at')::timestamptz,
   retry_at=(child->>'expires_at')::timestamptz-interval '1 day',attempts=0,last_error=null
   where space_id=j.space_id;
 exception when others then
  update editorial_private.bank_jobs set attempts=attempts+1,last_error=failure||' '||sqlstate,
   retry_at=now()+least(3600,15*power(2,least(attempts,8)))*interval '1 second' where space_id=j.space_id;
 end;
end $$;
revoke all on function editorial_private.provision_next() from public,anon,authenticated;
select cron.schedule('editorial-personal-banks','15 seconds','select editorial_private.provision_next()');
