# Hindsight bank setup

The live Hindsight Cloud bank for this prototype is `business-expertise`.

## Bank guidance configured

- **Retain mission:** Preserve topic, angle, audience, channel, dates, outcome evidence, and editorial notes. Keep evidence separate from interpretation, retain unknowns as unknown, and avoid sensitive personal data.
- **Observation mission:** Synthesize recurring editorial patterns, coverage recency, audience/channel results, and style guidance. Include qualifiers and sample-size context; do not infer causality or invent metrics.
- **Reflect mission:** Identify overlap and supported patterns, cite memories and dates, disclose sparse evidence, and say when the bank lacks relevant history.
- **Recall:** Hindsight defaults remain enabled for keyword, temporal, graph, and reranked retrieval.

## Local connection

`.env` contains the bank-scoped API key and `HINDSIGHT_BANK_ID=business-expertise`. The key is named `editorial-memory-agent-local`, expires after 90 days, and is restricted to this bank. `.env` is ignored by Git; do not copy its contents into source control or chat.

The seed set contains four synthetic episodes about API latency coverage, results, and editorial voice. Re-running the seed script adds another copy of each episode, so use a fresh bank if you need to reset the demo history.
