-- Only run in a disposable test database.
begin;
insert into auth.users(id) values ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002');
set local role authenticated;
set local "test.uid"='00000000-0000-0000-0000-000000000001';
set local "request.jwt.claim.sub"='00000000-0000-0000-0000-000000000001';
insert into public.editorial_spaces(owner_id,name,personal) values(auth.uid(),'Mine',true),(auth.uid(),'Team',false);
insert into public.editorial_briefs(space_id,brief,audience,channel) select id,name,'Editors','Blog' from public.editorial_spaces;
do $$
declare team uuid := (select id from public.editorial_spaces where not personal);
mine uuid := (select id from public.editorial_spaces where personal);
other uuid := '00000000-0000-0000-0000-000000000002';
me uuid := auth.uid();
begin
 begin
  perform public.editorial_membership(mine,other,true);
  raise exception 'Personal sharing allowed';
 exception when raise_exception then if sqlerrm <> 'Team owner required' then raise; end if; end;
 perform set_config('test.uid',other::text,true);
 perform set_config('request.jwt.claim.sub',other::text,true);
 assert (select count(*) from public.editorial_briefs)=0;
 begin
  insert into public.editorial_briefs(space_id,brief,audience,channel) values(mine,'x','x','Blog');
  raise exception 'Illegal write';
 exception when insufficient_privilege then null; end;
 begin
  perform public.editorial_membership(team,other,true);
  raise exception 'Self enrollment';
 exception when raise_exception then if sqlerrm <> 'Team owner required' then raise; end if; end;
 perform set_config('test.uid',me::text,true);
 perform set_config('request.jwt.claim.sub',me::text,true);
 perform public.editorial_membership(team,other,true);
 perform set_config('test.uid',other::text,true);
 perform set_config('request.jwt.claim.sub',other::text,true);
 assert (select count(*) from public.editorial_briefs)=1;
 insert into public.editorial_briefs(space_id,brief,audience,channel) values(team,'x','x','Blog');
 perform set_config('test.uid',me::text,true);
 perform set_config('request.jwt.claim.sub',me::text,true);
 perform public.editorial_membership(team,other,false);
 perform set_config('test.uid',other::text,true);
 perform set_config('request.jwt.claim.sub',other::text,true);
 assert (select count(*) from public.editorial_briefs)=0;
end $$;
rollback;
