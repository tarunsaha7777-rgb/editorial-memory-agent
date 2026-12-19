# Editorial Memory · frontend checkpoint and continuation plan

## Start here

The branch is `codex/editorial-redesign`. It starts from `de9b985` on the team's main branch, which includes the merged initial frontend and the newer account, Supabase and private Hindsight bank work. Continue from this branch. The old `codex/editorial-workspace` branch predates the account changes. The target repository is [the team repository](https://github.com/tarunsaha7777-rgb/editorial-memory-agent).

The goal is for a judge to see a concrete editorial decision, check the evidence and watch a later draft incorporate feedback. Keep the functioning Streamlit app, synthetic data labels, account boundaries and explicit user confirmation before external writes. The redesign is a review checkpoint. Merge and deployment are separate decisions.

### Run from the repository root

In a fresh clone, fetch the redesign branch and switch to it. In an existing clone check `git status -sb` first and preserve any local edits. Use Python 3.11 or later. On Windows in PowerShell, skip creation if the environment already exists.

```powershell
git fetch origin
git switch codex/editorial-redesign
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONUTF8 = "1"
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8505
```

Restart the process after changing Streamlit config or static assets. Use a fresh browser session if an older build is cached. The local preview uses port 8505. The repo contains everything needed to start the demo without keys. For real requests use the environment variables documented in README and the private workspace guide. Never commit .env files, keys, real user data or local QA logs.

## What changed

- **Home and navigation** in `editorial.py` and `app.py`. A direct Open strategist action and optional four-step tour replace the mandatory first-visit prompt. Three illustrated shortcuts open the right example with the audience and channel populated. Loading a sample makes no provider request. It replaces the current brief. The full scrollable board and focused sections share widgets, so edits survive normal navigation. Forced scroll snapping was removed.
- **Visual system** in `editorial.css` and `.streamlit/config.toml`. Warm chalk paper (`#faf9f7`), crisp white cards (`#ffffff`), press ink (`#1a1613`), and burnt signal orange (`#b53808` / `#e04f0a`) reserved for primary actions, active nav, verdicts, and memory deltas. DM Sans for UI, Instrument Serif Italic for sparing emphasis. The orange book mark, newspaper and sample art are original SVGs in `static/`. The two fonts and their OFL licenses come from the [DM Sans](https://github.com/google/fonts/tree/main/ofl/dmsans) and [Instrument Serif](https://github.com/google/fonts/tree/main/ofl/instrumentserif) directories. The Dockerfile copies static assets. This directory is public. Only place intentional public assets here.
- **Evidence and archive**. Sample evidence is visible even to guests as two labeled synthetic episodes. Private content still goes through the existing account paths. The archive places search and episode detail side by side, with a no-results state. The strategy view retains live comparison, verdicts, feedback revisions and explicit cold-start and failure messages.
- **Tests** in `tests/test_app.py` cover direct entry and no-network sample navigation. The unchanged access and workspace suites exercise isolation, provisioning and switching. No authentication code or migrations were changed.

## Next implementation passes, in order

### 1. Finish the judging flow

- Use **Home → Trial onboarding → Preview sample comparison** on a clean local session. Confirm the brief, Product managers, LinkedIn, the Reframe verdict and both recommendations. Inspect **Memory Explorer** for the 3 versus 19 saves per 1,000 impressions from `trial-activation-01` and `trial-activation-03`. These are synthetic engagement figures. Do not infer trial conversions.
- In `app.py` review `display_result`, `run_recommendation` and the strategy and explorer containers. In `editorial.py` review `spotlight`, `show_verdict`, `show_evidence`. Make long drafts easy to compare without losing the verdict. For a custom topic the initial spotlight still defaults to the API sample. Consider a neutral empty state or an explicitly labeled example unrelated to that brief. Keep the fallback honest.
- Give users with an edited brief a clear way to preserve it before loading a sample. Keep the current no-network behavior and scope invalidation. Test switching away and back, blank topics, failed model output, and a reflection timeout with usable recall.
- Check the four tour steps on phone and desktop. The final action opens the existing strategist brief. Consider an explicit option to carry the onboarding example into the strategist while retaining the user's original work.

### 2. Refine secondary views

- In the archive, consider status and audience filters and a compact list of matching episodes. Use source IDs for selection and keyboard navigation. Keep results and reviews distinct and restore the complete list on clearing search. Test zero, one and multiple matches.
- In Feedback, make the active brief and its audience clear even with long text. Keep pending-save retry IDs, confirmed retention, the revision comparison and the distinction between a matched document ID and a session note.
- Review the guest, registration, signed-in sidebar, pending-bank, personal and shared workspace screens. Use `access.py` and `workspaces.py` as the boundary for permissions and state cleanup. Keep sign-out reachable, never expose GitHub import to guests and verify workspace switching clears old results. Use test accounts and mocked services until an authorized testing environment is available.

### 3. Verify before review

```powershell
$env:PYTHONUTF8 = "1"
.venv\Scripts\python.exe -m unittest discover -s tests -p test_app.py -q
.venv\Scripts\python.exe -m unittest discover -s tests -q
.venv\Scripts\python.exe -m py_compile app.py editorial.py
git diff --check
```

- Run the browser at 375×812, 768×1024 and 1440×940. Check active navigation, artwork, font loading, visible focus, reduced motion, long unbroken text and wrapped buttons. Use native radio labels for navigation. Some Streamlit selector details are version-sensitive. The local version was 1.68.0. The full board mounts hidden sections and help text, so scope browser locators to visible controls.
- Run the actual container if available. Confirm the static files and local fonts work from the deployment URL and the guest experience with login required. Validate live recall, reflection, model routing, saved feedback and fresh-session retrieval using the team's seeded demo bank. Avoid reseeding it blindly. The [recording walkthrough](demo-and-submission.md) and [workspace guide](hybrid-workspaces.md) cover setup and evidence.
- Review the branch diff and CI before merging. If main has moved, reconcile the latest workspace and security changes. No push to main, deployment, publishing or team notifications are part of this checkpoint.

## Checkpoint verification and open items

- The original main branch passed 60 offline tests. The redesign passed 61 after adding coverage for the Home shortcut. Python compilation and Git whitespace checks passed.
- Chrome loaded both local fonts. Home was reviewed at 1440×940, 768×1024 and 375×812. The desktop browser run selected Trial onboarding, opened the sample comparison and visited Memory Explorer, Campaign archive and Feedback. The tablet layout can wrap a longer audience label onto another line, making one sample card taller. Equalize these and check the mobile sample card text in the next polish pass.
- No live provider, authenticated external import, production database, deployed container or full assistive-technology audit was exercised in this pass. The sample content is illustrative. Keep the existing synthetic labels in any recording or screenshot.
- The screenshot below is an offline reference for this branch. Keep it as a visual baseline when checking font and asset changes.

![Desktop home screen with the three sample briefs](frontend-preview.png)
