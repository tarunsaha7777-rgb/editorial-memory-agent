# Personal and team workspaces

Apply both migrations in order in supabase/migrations to a dedicated Supabase project before enabling email login. Keep email confirmation enabled and set the Auth site URL to https://editorial-memory-agent.vercel.app. Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY together in Vercel production and redeploy. Never use a service-role key. Sessions end at the Supabase access token expiry. Sign out clears local session state.

Email confirmation queues a private space and a dedicated Hindsight bank. Configure Vault and the server token as described in the README. The sidebar checks every five seconds until the key is ready. In Memory Explorer, open Manage workspaces to create a team or copy your member ID. Only the team owner can add or remove members by ID. Select a space in the sidebar. Switching clears unsaved work. The latest 30 saved briefs are shown. Removing a member revokes database access but leaves previously shared briefs with the team.

Existing username logins and Blob briefs remain separate. No automatic account linking or copying takes place. To roll back, remove the two Supabase variables and redeploy. Leave stored records intact.

For each team workspace requiring live memory, provision a separate bank with a bank-restricted key. Set EDITORIAL_SPACE_BANKS to a JSON object mapping canonical workspace UUIDs to unique bank IDs. Set HINDSIGHT_SPACE_KEY_<uuid without hyphens> for each key. Keep the owner bank reserved. Redeploy after provisioning. Until then, users can save briefs and use templates. Personal spaces receive live memory automatically. Team memory is shared with all current members. GitHub imports remain restricted to legacy team accounts.

Run supabase/test_isolation.sql only against a disposable test database. It uses synthetic auth rows and rolls back its changes.

## Manually provision a team workspace on Hindsight Cloud

Verify the workspace UUID and owner against the production editorial_spaces table. Use a separate local HINDSIGHT_PROVISIONING_KEY with bank creation and create_scoped_keys permissions. Never upload that parent credential to Vercel. For a new workspace without a manual bank mapping, run `python -m scripts.provision_bank WORKSPACE_UUID` from the linked project. The helper creates a deterministic bank, issues a 365-day single-bank child key, checks its visible bank list and adds only the child secret to Vercel production. Redeploy after provisioning. Record the expiry for renewal. If verification or installation fails, the helper attempts to revoke the child and leaves the bank intact. Existing mapped banks should continue using their original keys.
