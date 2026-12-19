-- Disposable local Postgres only, after the workspace migration. Mock Vault and HTTP.
alter table auth.users add column email_confirmed_at timestamptz, add column deleted_at timestamptz;
create schema vault;
create table vault.decrypted_secrets(id uuid default gen_random_uuid(),decrypted_secret text,name text);
create function vault.create_secret(text,text) returns uuid language sql as $$
 insert into vault.decrypted_secrets(decrypted_secret,name) values($1,$2) returning id $$;
create function vault.update_secret(uuid,text) returns void language sql as $$
 update vault.decrypted_secrets set decrypted_secret=$2 where id=$1 $$;
select vault.create_secret('parent','editorial_parent'),vault.create_secret('token','editorial_server');
create schema extensions;
create type extensions.http_header as (field text,value text);
create function extensions.http_header(text,text) returns extensions.http_header language sql as $$select $1,$2$$;
create type extensions.http_request as (method text,uri text,headers extensions.http_header[],content_type text,content text);
create type extensions.http_response as (status int,content text);
create function extensions.http_set_curlopt(text,text) returns bool language sql as $$select true$$;
create function extensions.http(r extensions.http_request) returns extensions.http_response language sql as $$
 select 200,jsonb_build_object('allowed_bank_ids',r.content::jsonb->'allowed_bank_ids',
 'key','hsk_'||(r.content::jsonb->>'name'),'expires_at',now()+interval '30 days')::text $$;
-- INSERT WORKER MIGRATION
insert into auth.users values(gen_random_uuid(),now(),null),(gen_random_uuid(),now(),null),(gen_random_uuid(),null,null);
select editorial_private.provision_next();
select editorial_private.provision_next();
select editorial_private.provision_next();
do $$
declare a public.editorial_spaces; b uuid;
begin
 assert (select count(*) from public.editorial_spaces)=2;
 assert (select count(distinct secret_id) from editorial_private.bank_jobs)=2;
 select * into a from public.editorial_spaces limit 1;
 select id into b from public.editorial_spaces where id<>a.id;
 perform set_config('test.uid',a.owner_id::text,true);
 assert public.editorial_personal_key(a.id,'token') is not distinct from 'hsk_editorial-'||replace(a.id::text,'-','');
 assert public.editorial_personal_key(b,'token') is null;
 assert public.editorial_personal_key(a.id,'wrong') is null;
 update editorial_private.bank_jobs set retry_at=now() where space_id=a.id;
 perform editorial_private.provision_next();
 assert (select count(*) from vault.decrypted_secrets)=4;
 assert (select last_error is null and retry_at>now() from editorial_private.bank_jobs where space_id=a.id);
end $$;
create or replace function extensions.http(r extensions.http_request) returns extensions.http_response language sql as $$
 select 503,'unavailable'::text $$;
update auth.users set email_confirmed_at=now() where email_confirmed_at is null;
select editorial_private.provision_next();
do $$begin
 assert (select count(*) from editorial_private.bank_jobs where attempts=1 and retry_at>now() and secret_id is null)=1;
end$$;
