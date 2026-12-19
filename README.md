# Editorial Memory Agent

A content strategy assistant that uses Hindsight to remember published topics, audience responses, outcomes, and editorial feedback. It checks a new brief against that history, recommends differentiated angles, and stores the result so later recommendations can improve.

[Read the user guide](USER_GUIDE.md) for a sample campaign, verdict explanations and feedback instructions.

## The problem

Marketing teams often repeat topics, revisit angles that have already underperformed, and lose useful audience and editorial lessons across tools or staff changes. This prototype gives those lessons a persistent home and makes them visible when planning the next piece.

## Memory workflow

1. **Retain:** Store a concise, dated episode after a post is published or reviewed. Include its topic, angle, audience, channel, outcome, evidence, and editorial feedback.
2. **Recall:** Retrieve related coverage and audience responses for a new brief. The app should show the retrieved memories and their dates in a visible memory panel.
3. **Reflect:** Ask what patterns the history supports: which angles resonated, what appears saturated, and which voice edits recur. Treat weak or sparse evidence as uncertainty.
4. **Recommend:** Give an overlap check, two or three differentiated angles with audience rationale, and an outline in the remembered voice.
5. **Learn:** Save the selected angle and later performance/editorial feedback as a new episode.

Use a separate bank per organization or workspace, and tag/scoped memories by channel or campaign where appropriate. Do not mix unrelated teams in the same bank.

## Starter files

- `data/campaign_history.jsonl` — 40 synthetic episodes covering six audiences across blog posts, newsletters, and LinkedIn, plus a cross-channel voice review.
- `docs/memory-schema.md` — episode format, retrieval questions, and outcome loop.
- `docs/demo-and-submission.md` — recording walkthrough and submission checklist.
- `scripts/seed_memory.py` — sends each seed episode to Hindsight using the REST API and Python's standard library.
- `app.py` — Streamlit workflow for brief comparison, recall, revision and feedback retention.
- `editorial.py` and `editorial.css` — evidence views, illustrative comparisons and presentation.
- `github_mcp.py` — read-only client for GitHub's hosted MCP server.

## Quick start: seed Hindsight Cloud

Use Python 3.11 or newer. Create a bank in Hindsight Cloud and set its ID and API key in `.env`. The script defaults to `https://api.hindsight.ai` and accepts a custom base URL for a self-hosted instance.

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Fill in the Hindsight and model keys in .env
python scripts/seed_memory.py
streamlit run app.py
```

Copy `.env.example` to `.env` and fill in the keys (or configure them in your deployment's secrets manager). The app and seed script load `.env` automatically. The app works without keys in cold-start/template mode. Configure Hindsight for memory recall/reflection and feedback retention. For model-generated recommendations, OpenRouter is the default provider; `OPENROUTER_MODEL` defaults to `openrouter/free`, which routes to an available free model. You can instead set `LLM_PROVIDER=groq` and configure `GROQ_API_KEY` / `GROQ_MODEL`.

Keep API keys out of source control. Free model availability, rate limits, and behavior can vary by request and account. The app uses OpenRouter's OpenAI-compatible chat completions endpoint; see the [OpenRouter free models router](https://openrouter.ai/openrouter/free) and [API request guide](https://openrouter.ai/docs/api-reference/overview).

## GitHub MCP import

Set `GITHUB_PERSONAL_ACCESS_TOKEN` in `.env` to a GitHub token with read-only access to the repository you want to use. The app connects to GitHub's official hosted MCP endpoint (`https://api.githubcopilot.com/mcp/`), sends the `repos,issues` toolsets with read-only mode enabled, and offers README, latest release, and open issues as import sources. Select a repository and confirm the import in the app; selected content is then retained in the configured Hindsight bank for later recall. No GitHub write operations are exposed by this workflow.

GitHub MCP documentation: [official GitHub MCP server](https://github.com/github/github-mcp-server) and [remote server authentication](https://github.com/github/github-mcp-server/blob/main/docs/host-integration.md).

## Campaign history

Use the full seed command above for an empty bank. If your bank already contains the original four records, run `python scripts/seed_memory.py --expansion-only` instead. The original loader did not assign document IDs. The updated loader uses stable IDs prefixed with `editorial-demo-` so repeat imports target the same demo documents. Keep the expansion flag for banks with the original four.

The sample covers September through December 2026. It includes 27 published pieces, seven reviews and six proposals. Reviews and proposals carry an unknown outcome. Each of the 24 new published examples compares an invented seven-day rate against an invented median for five earlier pieces in the same audience and channel. Those baselines are supplied examples, not calculated from this file.

| Try this brief | Audience and channel | What to look for |
| --- | --- | --- |
| How to investigate slow checkout requests | Backend engineers · Blog | The trace has already been covered. Look for a new angle beyond the existing p99 investigation. |
| How to investigate slow checkout requests | Engineering managers · LinkedIn | The trace got few saves here. The engineering time decision did better. |
| How do we choose a pricing model? | B2B founders · Blog | The comparison performed near the median. Avoid claiming a big win. |
| How do we hand off a renewal? | Sales leads · Newsletter | The decision tree earned more replies than the later email template. |
| Should we test guided onboarding? | Product managers · LinkedIn | The proposed experiment has no measured result. |

Changing both audience and channel makes these examples useful for planning, but cannot isolate which factor affected the outcome.

## Working in the app

1. **Editorial Strategist** accepts a custom brief or one of three examples. Choose **Check history and recommend** for one response. With a bank and model configured, **Compare with and without memory** requests two drafts using the same brief, audience, channel and model setting. The baseline omits recall, reflection, session notes and prior drafts. If Hindsight supplies no context, the app skips the extra call. Select a fixed model when recording because a free router may choose different models.
2. **Memory Explorer** separates the returned facts from Hindsight's interpretation. The searchable campaign archive always shows the bundled synthetic file. Dates and statuses labeled “Seed record” come from that file, matched by demo document ID.
3. **Feedback** records decisions. **Connections → GitHub** imports selected repository context. Keep this app in a trusted environment. Guest and personal accounts cannot use the owner’s GitHub credentials.

For a rehearsal without credentials, install the requirements and run `streamlit run app.py` from the repository root. Choose a sample brief and **Preview sample comparison**. These examples are written illustrations. They make no model or Hindsight calls and cannot demonstrate live retention.

## Revise a recommendation

Generate a draft, then use **Record feedback** to identify the reviewed angle and save a decision or outcome. Select **Revise with feedback** to compare the original and revised recommendations side by side. A configured model is needed to generate revisions. You can also record feedback before generating your first draft.

Each successful save creates a dated Hindsight document. A retry of the same failed submission reuses its document ID within the current form. Approvals, rejected angles and tone edits carry an unknown performance outcome. For published work include the metric, measurement period and baseline.

The app sends the last five saved notes for the same bank, brief, audience and channel directly to the model during the session. It prioritizes retrieved facts with matching document IDs and reports whether the latest note matched. A missing match can reflect indexing delay or retrieval ranking. A new session starts without local notes or draft comparisons. Hindsight retains the saved documents for future retrieval.

See the [sales newsletter walkthrough](docs/demo-and-submission.md#demonstrate-the-feedback-loop).

## Automated tests

With the virtual environment active and dependencies installed, run the suite from the project root.

```sh
python -m unittest discover -s tests -v
```

The suite uses Python's unittest and Streamlit AppTest. Network responses are simulated. No API keys, live bank or running Streamlit server are needed.

- `test_campaign_history.py` checks the 40 examples, full and incremental seed requests, recall selection and partial failures.
- `test_app.py` exercises feedback submission and reuse, model configuration, error handling and GitHub import confirmation.
- `test_github_mcp.py` checks read-only requests, session handling, response parsing and errors.

The GitHub Actions workflow in `.github/workflows/tests.yml` runs the same command on Python 3.11 for pushes, pull requests and manual runs. Live provider availability and recommendation quality require separate checks.

The 24 numerical examples use a demo convention. Rates below 75% of the supplied median are low, rates above 125% are strong, and the rest are average. The three original published pieces have qualitative outcomes. These cutoffs only describe this fixture.

For each brief the app passes up to 16 distinct nonblank facts to the model alongside the separate reflection. Matching feedback comes first, followed by the remaining facts in recall order. Several facts can describe the same episode. Review the selected evidence before using a draft.

## Demo scenario

Select **Renewal handoff** in a seeded bank. Compare the drafts, verify the evidence against the two newsletter examples and save a concrete edit. Use the [recording walkthrough](docs/demo-and-submission.md) to distinguish session feedback from fresh retrieval.

## Notes

All bundled examples are synthetic, not real campaign analytics. Replace them with authorized, anonymized data before making claims about real audience behavior. The starter does not claim a measured lift in engagement.

Hindsight Cloud docs: [Retain](https://docs.hindsight.ai/cloud/retain/), [Recall](https://docs.hindsight.ai/cloud/recall/), and [Reflect](https://docs.hindsight.ai/cloud/reflect/).

### Personal memory provisioning

Apply the Supabase migrations in order. Store the Hindsight key with scoped-key creation permission as `editorial_parent` in Supabase Vault. Store an independent random 32-byte server token as `editorial_server` in Vault and `EDITORIAL_SERVER_TOKEN` in the Streamlit server environment. Keep the parent off Vercel.

Every 15 seconds the worker checks for confirmed email accounts and handles one pending bank. Each personal workspace gets an `editorial-<workspace UUID without hyphens>` bank. Teams retain manual setup. The app needs both the owner's Supabase session and the server token to retrieve a scoped key. Users can save briefs during setup. The sidebar checks every five seconds and activates memory automatically.

Inspect `editorial_private.bank_jobs` for retry times and errors. Failures back off up to one hour. Scoped keys renew one day before their 30-day expiry. Rotate the parent before expiry and refresh child keys before revoking the previous parent, since revocation cascades. Account deletion removes workspace access. Bank and Vault secret deletion require separate administrative cleanup.
