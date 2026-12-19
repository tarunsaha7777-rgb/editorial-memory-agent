// Run with @electric-sql/pglite installed in a disposable Node environment.
import { PGlite } from '@electric-sql/pglite'
import { readFileSync } from 'node:fs'

const db = new PGlite()
const read = path => readFileSync('supabase/' + path, 'utf8')
try {
  await db.exec(`create role anon; create role authenticated; create schema auth;
    create table auth.users(id uuid primary key);
    create function auth.uid() returns uuid language sql as $$
    select current_setting('test.uid')::uuid $$;`)
  await db.exec(read('migrations/202612190001_workspaces.sql'))
  const worker = read('migrations/202612190002_personal_banks.sql')
    .replace(/^create extension.*|^select cron.schedule.*/gm, '')
  await db.exec(read('test_personal_banks.sql').replace('-- INSERT WORKER MIGRATION', () => worker))
  console.log('Provisioning checks passed')
} finally {
  await db.close()
}
