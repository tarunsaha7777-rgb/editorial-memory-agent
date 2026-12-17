"""Presentation helpers and explicitly illustrative comparisons for the sample archive."""

import json
import re
from html import escape
from pathlib import Path

import streamlit as st

from scripts.seed_memory import DATA_PATH

ROOT = Path(__file__).parent
CAMPAIGNS = {row["id"]: row for row in map(json.loads, DATA_PATH.read_text(encoding="utf-8").splitlines())}

# Each pair compares the same audience, channel, metric and seven-day window.
EXAMPLES = {
    "API performance": {
        "scope": ("5 tips for faster APIs", "Backend engineers", "Blog"),
        "ids": ("api-tail-01", "api-tail-03"),
        "labels": ("Percentile glossary", "Checkout trace"),
        "cold": "List five optimizations, from caching to smaller payloads.",
        "reason": "The checkout trace drew more completed reads than the glossary. The team has already covered tracing a slow request.",
        "angle": "When does an extra trace span justify its cost?",
        "outline": ["Open with an ambiguous p99 spike.", "Compare two places to add instrumentation.", "Show the overhead and the decision it would change."],
    },
    "Renewal handoff": {
        "scope": ("What should we send when the renewal sponsor leaves?", "Sales leads", "Newsletter"),
        "ids": ("retention-05", "retention-04"),
        "labels": ("Handoff email", "Decision tree"),
        "cold": "Send a check-in email with a meeting link and a recap of the account.",
        "reason": "The decision tree drew more replies than the email. Readers asked for a version they could forward. Replies cannot establish renewals.",
        "angle": "A forwardable checklist for the next account owner",
        "outline": ["Name the person finding a new sponsor.", "Assign a follow-up for each possible reply.", "Close with one request for an introduction."],
    },
    "Trial onboarding": {
        "scope": ("How can we improve trial onboarding?", "Product managers", "LinkedIn"),
        "ids": ("trial-activation-01", "trial-activation-03"),
        "labels": ("Best practices", "Screen teardown"),
        "cold": "Share a list of ways to simplify signup and welcome new users.",
        "reason": "The teardown earned more saves than the tips list. That measures reader interest, not trial conversion.",
        "angle": "Where does a first project stall?",
        "outline": ["Define the activation event.", "Annotate one decision on the way to completion.", "Show which users count at each step."],
    },
}


def masthead(has_memory, provider, has_model, has_github):
    provider_name = {"openrouter": "OpenRouter", "groq": "Groq"}.get(provider)
    if not provider_name:
        mode = "Check setup"
    elif not has_model:
        mode = "Template mode"
    else:
        mode = "Memory configured" if has_memory else "Cold start"
    st.html(ROOT / "editorial.css")
    with st.container(horizontal=True, vertical_alignment="center", key="workspace"):
        st.html("""
        <div class="mast">
          <span class="mark" aria-hidden="true"></span>
          <h1>Editorial <em>Memory</em></h1>
        </div>
        """)
        with st.container(horizontal=True, vertical_alignment="center", width="content", key="tools"):
            tone = "ready" if has_memory and has_model else "limited"
            st.html(f'<span class="mode {tone}">{mode}</span>', width="content")
            with st.popover("Connections", icon=":material/tune:", key="connections"):
                st.markdown("### Workspace connections")
                st.caption("Configured means credentials are present. The app connects when you use a service.")
                services = [
                    ("database", "Hindsight", "Recall and save feedback", has_memory),
                    ("edit_note", provider_name or "Draft model", "Generate recommendations", has_model),
                    ("code", "GitHub MCP", "Import repository context", has_github),
                ]
                for icon, name, purpose, configured in services:
                    status = ":green-badge[Configured]" if configured else ":gray-badge[Not configured]"
                    st.markdown(f":material/{icon}: **{name}**  {status}  \n{purpose}")
                with st.expander("How to configure"):
                    st.caption("Set these variables in .env or deployment secrets, then restart the app. Keep keys out of briefs.")
                    st.code("HINDSIGHT_API_KEY\nHINDSIGHT_BANK_ID\n"
                            + ("GROQ_API_KEY" if provider == "groq" else "OPENROUTER_API_KEY")
                            + "\nGITHUB_PERSONAL_ACCESS_TOKEN", language=None)
    if not provider_name:
        st.error("Set LLM_PROVIDER to openrouter or groq.")


def spotlight(example):
    rows = [CAMPAIGNS[key] for key in example["ids"]]
    metrics = [re.search(r"days: (\d+) (.+?) vs ", row["evidence"]) for row in rows]
    if not all(metrics) or metrics[0][2] != metrics[1][2]:
        show_episode(rows[0])
        return
    high = max(int(m[1]) for m in metrics)
    bars = "".join(
        f'<div class="measure">{escape(label)}<b>{m[1]}</b></div>'
        f'<div class="track"><div style="width:{int(m[1]) / high:.1%}"></div></div>'
        for label, m in zip(example["labels"], metrics)
    )
    st.html(f"""
    <section class="spotlight">
      <div class="eyebrow">From the archive</div>
      <h2>{escape(rows[0]['topic'])}</h2>
      <div class="unit">{escape(metrics[0][2].capitalize())} · First 7 days</div>
      {bars}
      <div class="takeaway">{escape(rows[1]['feedback'])}</div>
      <div class="credit">Synthetic examples · {escape(rows[0]['audience'])} · {escape(rows[0]['channel'].title())}</div>
    </section>
    """)


def show_draft(text):
    # Keep basic Markdown, but prevent model or brief text from embedding remote images.
    st.markdown(escape(text, quote=False).replace("[", r"\["))


def show_verdict(state, example):
    """Only present an explicit verdict for a draft that used editorial context."""
    result = state["result"]
    if state["sample"]:
        st.caption("SAMPLE VERDICT")
        st.subheader("Reframe")
        st.write(example["reason"])
        for key in example["ids"]:
            row = CAMPAIGNS[key]
            st.write(f"**{row['recorded_at'][:10]}** · {row['angle']}")
            st.caption(row["evidence"].split(" vs ")[0])
        return result

    st.caption("EDITORIAL VERDICT")
    match = re.match(r"^Verdict: (Publish|Reframe|Avoid|Insufficient evidence) *\| *(.+)", result.strip(), re.I)
    if result.startswith(("Generation failed:", "Generation timed out.")):
        st.subheader("Draft unavailable")
        st.write("Retry the brief. You can still inspect any retrieved evidence.")
    elif not state["used_context"]:
        st.subheader("Cold start")
        st.write("No history informed this draft. Check for overlap before publishing.")
    elif match:
        st.subheader(match[1].capitalize())
        show_draft(match[2])
        result = result.strip()[match.end():].strip()
    else:
        st.subheader("Review needed")
        st.write("No explicit verdict returned. Check the available sources.")
    st.caption(f"Recalled facts · {len(state['memories'])} · See Memory Explorer")
    for fact in state["memories"][:2]:
        show_draft(fact[:190] + ("…" if len(fact) > 190 else ""))
    return result


def show_episode(row):
    status = row["outcome"] if row["status"] == "published" else row["status"]
    st.caption(f"{row['recorded_at'][:10]}  ·  {row['id']}  ·  {status.upper()}  ·  Synthetic")
    st.markdown(f"**{row['angle']}**")
    st.write(row["evidence"])
    st.write(row["feedback"])


def show_evidence(memories, reflection):
    if reflection:
        st.subheader("Hindsight reflection")
        show_draft(reflection)
    st.subheader("Recalled facts")
    if not memories:
        st.caption("No facts retrieved for this brief.")
    for fact in memories:
        with st.container(border=True):
            show_draft(fact)


def show_archive():
    st.subheader("Campaign archive")
    st.caption("Synthetic examples bundled with the app. Your Hindsight bank may contain different records.")
    search = st.text_input("Search examples", placeholder="Topic, audience, channel or source ID")
    matches = [row for row in reversed(CAMPAIGNS.values())
               if search.strip().casefold() in " ".join(str(v) for v in row.values()).casefold()]
    st.caption(f"{len(matches)} of {len(CAMPAIGNS)} episodes")
    if matches:
        chosen = st.selectbox("Campaign episode", [row["id"] for row in matches],
                              format_func=lambda key: CAMPAIGNS[key]["angle"] + " · " + key)
        row = CAMPAIGNS[chosen]
        with st.container(border=True):
            st.caption(f"{row['audience']} · {row['channel'].title()} · {row['status'].title()}")
            show_episode(row)
    else:
        st.write("Try a different search or clear the field to see all episodes.")
