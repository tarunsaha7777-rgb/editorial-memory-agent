# Editorial Memory Agent

A content strategy assistant that uses Hindsight to remember published topics, audience responses, outcomes, and editorial feedback. It checks a new brief against that history, recommends differentiated angles, and stores the result so later recommendations can improve.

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

- `data/campaign_history.jsonl` — synthetic seed history for the demo; clearly labeled as invented.
- `docs/memory-schema.md` — episode format, retrieval questions, and outcome loop.
- `docs/demo-and-submission.md` — 60-second demonstration and submission checklist.
- `scripts/seed_memory.py` — sends each seed episode to Hindsight using the REST API and Python's standard library.
- `app.py` — Streamlit prototype with a brief form, visible memory panel, recommendations, and feedback retention.
- `github_mcp.py` — read-only client for GitHub's hosted MCP server.

## Quick start: seed Hindsight Cloud

Python 3.9+ is recommended. Create a bank in Hindsight Cloud and set its ID and API key in `.env`. The script defaults to `https://api.hindsight.ai` and accepts a custom base URL for a self-hosted instance.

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

Seed entries carry stable source IDs in their context for traceability. Re-running the seed script can add duplicate memories; use a fresh bank for a clean demo seed. Never commit API keys. After seeding, try recalling “What happened with generic API tips for engineering readers?” and reflecting on “Which API content angles and voice choices have worked for engineering readers, and what evidence supports that?”.

The Streamlit UI includes the brief form, recommendations, a visible “Recalled & learned” panel, and a feedback form. Keep memory failures visible; if memory is unavailable, the app labels the result as cold-start rather than implying it used history.

## Demo scenario

Ask for a post about “5 tips for faster APIs.” Before seeding, show a generic cold-start response. Seed the synthetic history, repeat the brief, and show the agent flagging overlap with basic latency tips, avoiding a generic listicle that flopped, proposing a production bottleneck breakdown, and following the less-hype-heavy voice preference. Then record a new outcome and show it in the next recall.

## Notes

All bundled examples are synthetic, not real campaign analytics. Replace them with authorized, anonymized data before making claims about real audience behavior. The starter does not claim a measured lift in engagement.

Hindsight Cloud docs: [Retain](https://docs.hindsight.ai/cloud/retain/), [Recall](https://docs.hindsight.ai/cloud/recall/), and [Reflect](https://docs.hindsight.ai/cloud/reflect/).
