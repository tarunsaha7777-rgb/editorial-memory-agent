# Live verification · 17 December 2026

The local Streamlit server returned a healthy response. The checks below ran the project’s app.py through Streamlit AppTest with real Hindsight and OpenRouter requests. No browser session or visual layout was tested. All campaign outcomes were synthetic.

## Renewal newsletter

The brief asked what Sales leads should send when a renewal sponsor leaves. The original draft compared the decision tree (12 replies per 1,000 deliveries) with the handoff email (3 per 1,000). The requested branch labels were absent.

One **Edited tone** event was saved for that brief. It asked for Find, Confirm and Escalate, a responsible role for each branch and the closing question “Who owns the next introduction?” The note identified itself as a synthetic demo with no new outcome.

| Check | Observation |
| --- | --- |
| Retain | The bank grew from 40 to 41 documents. One document matched the new ID, with four extracted facts. |
| Recall | An independent query returned those facts at ranks 9, 10, 23 and 57. The branch names ranked 23rd, beyond the original 16-fact cutoff. |
| Reflect | The app received nonempty reflections before and after saving the edit. |
| Revision | The app matched the saved document ID, preserved the original draft and displayed a changed draft alongside it. It included the three labels and roles but mentioned the required question only in its explanation. |
| New session | With no session notes, the app retrieved the labels and closing instruction. One fresh outline used all three branches and the requested question in its closing section. Other runs varied. |

The same-session revision included the saved note directly. The fresh-session check provides separate evidence of retrieval from persistent memory. Neither proves that the language model changed its weights.

## Other live checks

- The engineering manager brief on LinkedIn returned 4 versus 16 saves per 1,000 impressions for the trace and engineering-time decision. Two earlier requests returned empty outputs.
- The product manager brief on LinkedIn returned 3 versus 19 saves per 1,000 impressions. One draft counted a review as published. Another assigned the teardown to the wrong ID. The source is trial-activation-03. The proposed guided setup experiment belongs to B2B founders on Newsletter.
- The free OpenRouter route timed out on some attempts. A separate free model probe returned HTTP 429. Successful retries were manual test runs.
- The hosted GitHub MCP endpoint returned HTTP 401 without a token. No authenticated import was performed. Groq had no configured key.

## Changes and limits

The app now keeps related facts from highly ranked feedback documents together, attaches synthetic source IDs to campaign facts, and asks the free router for less reasoning overhead. It also asks for reviews and plans to be separated from published work. A later live draft still grouped a review under published examples. Verify citations, status, metrics and requested wording before publication.

The offline suite passed 40 tests. It checks data handling and prompt construction independently of live model behavior.
