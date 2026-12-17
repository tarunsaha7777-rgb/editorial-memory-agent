# Editorial memory schema

Hindsight accepts natural-language content and extracts searchable memories. Keep a structured record in the app or source file, then render each record into a self-contained episode for `retain`.

## Episode fields

| Field | Required | Example | Purpose |
| --- | --- | --- | --- |
| `id` | yes | `api-latency-basics-01` | Stable source/document identifier for safe re-seeding |
| `recorded_at` | yes | `2026-10-01T09:00:00Z` | Temporal retrieval and ordering |
| `status` | yes | `published` | Distinguishes planned, published, and reviewed content |
| `topic` | yes | `API performance` | Subject coverage and overlap |
| `angle` | yes | `Basic latency tips` | Editorial framing and fatigue checks |
| `audience` | yes | `Backend engineers` | Audience-specific learning |
| `channel` | yes | `blog` | Channel-specific memory scope |
| `goal` | no | `Qualified product interest` | Interpret outcomes against intent |
| `outcome` | no | `low` | Strong, average, low, or unknown; keep evidence too |
| `evidence` | no | `Below median saves in a synthetic demo` | Prevent unsupported conclusions |
| `feedback` | no | `Remove hype-heavy claims` | Store editorial revisions/preferences |
| `tags` | no | `engineering`, `api-performance` | Application-side filters or Hindsight tags where supported |

Use ISO 8601 timestamps and keep the original evidence distinct from interpretations. Mark unknown values as unknown; do not manufacture performance numbers.

## Retain template

```text
Editorial episode {id}, recorded {recorded_at}. Status: {status}.
For {audience} on {channel}, the topic was {topic}, framed as {angle}.
Goal: {goal}. Outcome: {outcome}. Evidence: {evidence}.
Editorial feedback: {feedback}. Tags: {tags}.
```

## Retrieval and reflection prompts

- **Recall:** “Find recent posts and reviews about {topic} for {audience}, including angles, outcomes, and editorial feedback. Include dates and source identifiers when available.”
- **Reflect:** “Across the stored history for {audience} and {channel}, which angles appear to resonate or fatigue, and what voice guidance recurs? Cite the supporting episodes and state when evidence is limited.”

Keep raw recalled memories available in the UI, separately from synthesized reflection. A reflection is a hypothesis based on stored evidence, not a causal performance analysis.

## Feedback loop

After review, retain a new episode for the chosen angle and its status. After publication, retain the outcome with the metric, comparison window, and source. Retain editorial changes as explicit feedback. Avoid overwriting an earlier episode: a new, dated observation preserves the learning history.
