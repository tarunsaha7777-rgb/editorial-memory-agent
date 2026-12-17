# Hindsight bank setup

The live Hindsight Cloud bank for this prototype is `business-expertise`.

## Bank guidance configured

- **Retain mission:** Preserve topic, angle, audience, channel, dates, outcome evidence, and editorial notes. Keep evidence separate from interpretation, retain unknowns as unknown, and avoid sensitive personal data.
- **Observation mission:** Synthesize recurring editorial patterns, coverage recency, audience/channel results, and style guidance. Include qualifiers and sample-size context; do not infer causality or invent metrics.
- **Reflect mission:** Identify overlap and supported patterns, cite memories and dates, disclose sparse evidence, and say when the bank lacks relevant history.
- **Recall:** Hindsight defaults remain enabled for keyword, temporal, graph, and reranked retrieval.

## Local connection

`.env` contains the bank-scoped API key and `HINDSIGHT_BANK_ID=business-expertise`. The key is named `editorial-memory-agent-local`, expires after 90 days, and is restricted to this bank. `.env` is ignored by Git; do not copy its contents into source control or chat.

The expanded demo contains 40 synthetic episodes. The original four used automatically assigned document IDs. For a bank seeded by the original script, use `python scripts/seed_memory.py --expansion-only` to add the other 36. For a fresh bank, omit the flag. The updated script assigns a stable document ID to each episode using the prefix `editorial-demo-`. Reusing an ID updates that demo document. See [Hindsight document updates](https://hindsight.vectorize.io/cookbook/recipes/per-user-memory).
