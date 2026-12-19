begin;
create table public.editorial_spaces (
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null references auth.users on delete cascade,
 name text not null check(length(trim(name)) between 1 and 80),
 personal boolean not null default false,
 unique(id,personal)
);
create unique index one_personal_space on public.editorial_spaces(owner_id) where personal;
create table public.editorial_members (
 space_id uuid not null,
 personal boolean not null default false check (not personal),
 user_id uuid not null references auth.users on delete cascade,
 foreign key(space_id,personal) references public.editorial_spaces(id,personal) on delete cascade,
 primary key(space_id,user_id)
);
create table public.editorial_briefs (
 id uuid primary key default gen_random_uuid(),
 space_id uuid not null references public.editorial_spaces on delete cascade,
 author_id uuid default auth.uid() references auth.users on delete set null,
 brief text not null check(length(trim(brief)) between 1 and 4000),
 audience text not null check(length(trim(audience)) between 1 and 200),
 channel text not null check(channel in ('Blog','LinkedIn','Newsletter','Other')),
 created_at timestamptz not null default now()
);
create index editorial_briefs_recent on public.editorial_briefs(space_id,created_at desc);
alter table public.editorial_spaces enable row level security;
alter table public.editorial_members enable row level security;
alter table public.editorial_briefs enable row level security;
revoke all on public.editorial_spaces, public.editorial_members, public.editorial_briefs from anon, authenticated, public;
grant select on public.editorial_spaces, public.editorial_members, public.editorial_briefs to authenticated;
grant insert(owner_id,name,personal) on public.editorial_spaces to authenticated;
grant insert(space_id,brief,audience,channel) on public.editorial_briefs to authenticated;
create policy own_memberships on public.editorial_members for select to authenticated using(user_id=auth.uid());
create policy accessible_spaces on public.editorial_spaces for select to authenticated using(
 owner_id=auth.uid() or exists(select 1 from public.editorial_members m where m.space_id=id and m.user_id=auth.uid()));
create policy create_space on public.editorial_spaces for insert to authenticated with check(owner_id=auth.uid());
create policy read_briefs on public.editorial_briefs for select to authenticated using(
 exists(select 1 from public.editorial_spaces s where s.id=space_id));
create policy save_briefs on public.editorial_briefs for insert to authenticated with check(
 author_id=auth.uid() and exists(select 1 from public.editorial_spaces s where s.id=space_id));
create function public.editorial_membership(team uuid, member uuid, add_member boolean)
returns void language plpgsql security definer set search_path='' as $$
begin
 if not exists(select 1 from public.editorial_spaces where id=team and owner_id=auth.uid() and not personal)
 then raise exception 'Team owner required'; end if;
 if add_member then
  insert into public.editorial_members(space_id,user_id) values(team,member) on conflict do nothing;
 else
  delete from public.editorial_members where space_id=team and user_id=member;
 end if;
end $$;
revoke all on function public.editorial_membership(uuid,uuid,boolean) from public, anon;
grant execute on function public.editorial_membership(uuid,uuid,boolean) to authenticated;
commit;
