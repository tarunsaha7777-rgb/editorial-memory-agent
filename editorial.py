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


def masthead(has_memory, provider, has_model, has_github, *, guest=False, registration=False):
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
        <div id="tool-0" class="mast">
          <span class="mark" aria-hidden="true"></span>
          <h1>Editorial Memory</h1>
        </div>
        """)
        if guest:
            with st.container(horizontal=True, vertical_alignment="center", width="content", key="account_actions"):
                if registration:
                    st.button("Register", type="primary", on_click=st.session_state.update,
                              args=({"landing_tab": "Memory Explorer", "signup": True},))
                st.button("Sign in", key="header_login", on_click=st.session_state.update,
                          args=({"landing_tab": "Memory Explorer", "signup": False},))
                connections = st.popover("Connections", icon=":material/tune:")
        else:
            with st.container(horizontal=True, vertical_alignment="center", width="content", key="tools"):
                tone = "ready" if has_memory and has_model else "limited"
                tip = ("Connected Hindsight and model credentials found." if tone == "ready"
                       else "Offline template mode — no live LLM or Hindsight call runs without credentials.")
                st.html(f'<span class="mode {tone}" title="{escape(tip)}">{mode}</span>', width="content")
                connections = st.popover("Connections", icon=":material/tune:")
        with connections:
            if guest:
                st.markdown("### Connections")
                st.markdown("**Hindsight** · Recall campaign history and save feedback.")
                st.markdown("**OpenRouter or Groq** · Generate recommendations from a brief.")
                with st.expander("GitHub MCP"):
                    st.write("Import a README, release notes or open issues into a connected team bank. Repository access is read-only.")
                    st.caption("Available to authorized workspaces with GitHub and Hindsight configured.")
                return None
            else:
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
                github_panel = st.expander("GitHub · Import repository context")
    if not provider_name:
        st.error("Set LLM_PROVIDER to openrouter or groq.")
    return github_panel


def spotlight(example):
    if not example:
        st.html("""
        <section class="spotlight spotlight-empty">
          <div class="eyebrow">Custom brief</div>
          <h2>No sample match yet</h2>
          <p class="unit">This brief isn’t one of the three bundled synthetic examples, so no archive metrics are shown here.</p>
          <div class="takeaway">Configure Hindsight and a model to check your own history, browse the Campaign archive, or load a sample brief below.</div>
        </section>
        """)
        return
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


def verdict_label(state, example):
    """Return (eyebrow, label, detail, body) without presenting guesses as verdicts."""
    result = state["result"]
    if state.get("sample"):
        reason = example["reason"] if example else "Illustrative sample comparison."
        return "Sample verdict", "Reframe", reason, result
    match = re.match(r"^Verdict: (Publish|Reframe|Avoid|Insufficient evidence) *\| *(.+)", result.strip(), re.I)
    if result.startswith(("Generation failed:", "Generation timed out.")):
        return "Editorial verdict", "Draft unavailable", "Retry the brief. You can still inspect any retrieved evidence.", result
    if not state.get("used_context"):
        return "Editorial verdict", "Cold start", "No history informed this draft. Check for overlap before publishing.", result
    if match:
        return "Editorial verdict", match[1].capitalize(), match[2], result.strip()[match.end():].strip()
    return "Editorial verdict", "Review needed", "No explicit verdict returned. Check the available sources.", result


def show_verdict(state, example):
    """Only present an explicit verdict for a draft that used editorial context."""
    eyebrow, label, detail, body = verdict_label(state, example)
    st.caption(eyebrow.upper())
    st.subheader(label)
    if state.get("sample"):
        st.write(detail)
        if example:
            for key in example["ids"]:
                row = CAMPAIGNS[key]
                st.write(f"**{row['recorded_at'][:10]}** · {row['angle']}")
                st.caption(row["evidence"].split(" vs ")[0])
        return body

    if label in ("Draft unavailable", "Cold start", "Review needed"):
        st.write(detail)
    else:
        show_draft(detail)
    st.caption(f"Recalled facts · {len(state['memories'])} · See Memory Explorer")
    for fact in state["memories"][:2]:
        show_draft(fact[:190] + ("…" if len(fact) > 190 else ""))
    return body


def show_episode(row):
    if row["status"] == "published":
        tone = {"strong": "ok", "low": "warn"}.get(row["outcome"], "neutral")
        badge = f"PUBLISHED · {row['outcome'].upper()}"
    elif row["status"] == "reviewed":
        tone = "neutral"
        badge = "REVIEWED · NO MEASURED RESULT"
    else:
        tone = "info"
        badge = "PLANNED · UNMEASURED"
    st.html(
        f'<div class="episode-meta">'
        f'<span>{escape(row["recorded_at"][:10])} · {escape(row["id"])}</span>'
        f'<span class="status-pill status-{tone}">{escape(badge)}</span>'
        f'<span>Synthetic</span>'
        f'</div>'
    )
    st.markdown(f"**{row['angle']}**")
    st.caption(f"Topic: {row['topic']}")
    st.write(row["evidence"])
    st.write(row["feedback"])


def show_evidence(memories, reflection):
    if reflection:
        st.html(
            '<div class="evidence-head">'
            '<h3>Hindsight reflection</h3>'
            '<span class="evidence-note">Synthesized interpretation · verify against dated records</span>'
            '</div>'
        )
        with st.container(key="reflection_box"):
            show_draft(reflection)
    st.html(
        '<div class="evidence-head">'
        '<h3>Recalled facts</h3>'
        '<span class="evidence-note">Raw records retrieved for this brief</span>'
        '</div>'
    )
    if not memories:
        st.caption("No facts retrieved for this brief.")
    for fact in memories:
        with st.container(border=True):
            show_draft(fact)


def clear_archive_filters():
    st.session_state["archive_search"] = ""
    st.session_state["archive_status"] = "All"
    st.session_state["archive_audience"] = "All"


def show_archive():
    st.caption("Separate from your Hindsight bank. Only published episodes carry measured synthetic outcomes.")
    audiences = ["All"] + sorted({row["audience"] for row in CAMPAIGNS.values()})
    statuses = ["All", "Published", "Reviewed", "Planned"]
    left, right = st.columns([1.05, 1.25], gap="medium")
    with left:
        search = st.text_input("Search episodes", key="archive_search", placeholder="Topic, audience, channel or source ID",
                               icon=":material/search:")
        status_col, audience_col = st.columns(2)
        status_filter = status_col.selectbox("Status", statuses, key="archive_status")
        audience_filter = audience_col.selectbox("Audience", audiences, key="archive_audience")
        query = search.strip().casefold()
        matches = [
            row for row in reversed(CAMPAIGNS.values())
            if (status_filter == "All" or row["status"] == status_filter.lower())
            and (audience_filter == "All" or row["audience"] == audience_filter)
            and query in " ".join(str(v) for v in row.values()).casefold()
        ]
        filtered = bool(query or status_filter != "All" or audience_filter != "All")
        with st.container(horizontal=True, vertical_alignment="center"):
            st.caption(f"{len(matches)} of {len(CAMPAIGNS)} episodes")
            if filtered:
                st.button("Clear filters", type="tertiary", key="archive_clear", on_click=clear_archive_filters)
        if matches:
            ids = [row["id"] for row in matches]
            if st.session_state.get("archive_episode") not in ids:
                st.session_state["archive_episode"] = ids[0]
            with st.container(height=280, border=True):
                chosen = st.radio(
                    "Campaign episode",
                    ids,
                    key="archive_episode",
                    label_visibility="collapsed",
                    format_func=lambda key: (
                        f"{CAMPAIGNS[key]['angle']} — {key} · "
                        f"{CAMPAIGNS[key]['recorded_at'][:10]} · {CAMPAIGNS[key]['status'].title()}"
                    ),
                )
    with right, st.container(key="episode"):
        if matches:
            row = CAMPAIGNS[chosen]
            st.caption(f"{row['audience']} · {row['channel'].title()}")
            show_episode(row)
        else:
            st.markdown("**No matching episodes**")
            st.write("Try a different search, loosen the status or audience filter, or clear filters to see all episodes.")


def open_strategy():
    st.session_state["landing_tab"] = "Editorial Strategist"
    st.session_state["lesson"] = 0


def open_sample(name):
    sample_scopes = {item["scope"] for item in EXAMPLES.values()}
    if "brief" in st.session_state:
        current = (
            st.session_state.get("brief", ""),
            st.session_state.get("audience", ""),
            st.session_state.get("channel", "Blog"),
        )
        normalized = (current[0].strip(), current[1].strip(), current[2])
        if (normalized[0] or normalized[1]) and normalized not in sample_scopes:
            st.session_state["saved_custom_brief"] = current
    st.session_state["brief"], st.session_state["audience"], st.session_state["channel"] = EXAMPLES[name]["scope"]
    open_strategy()


def restore_brief():
    saved = st.session_state.pop("saved_custom_brief", None)
    if saved:
        st.session_state["brief"], st.session_state["audience"], st.session_state["channel"] = saved


def home():
    step = st.session_state.get("lesson", 0)
    if not step:
        with st.container(key="cover"):
            st.html("""
            <div class="intro">
              <div class="kicker">Editorial strategy</div>
              <h2>What should we<br><em>publish next?</em></h2>
              <p>Turn past campaigns and reader feedback into a fresh angle for your next piece.</p>
            </div>""")
            with st.container(horizontal=True, key="actions"):
                st.button("Open strategist", type="primary", on_click=open_strategy,
                          icon=":material/arrow_forward:", icon_position="right")
                st.button("Take the tour", icon=":material/play_circle:", on_click=st.session_state.update,
                          args=({"lesson": 1},))
        with st.container(horizontal=True, vertical_alignment="center", key="sample_heading"):
            st.subheader("Try a sample brief", anchor=False)
            st.button("View archive", icon=":material/arrow_forward:", icon_position="right", type="tertiary",
                      on_click=st.session_state.update, args=({"landing_tab": "Campaign archive"},))
        with st.container(key="samples"):
            for index, (col, (name, item)) in enumerate(zip(st.columns(3), EXAMPLES.items())):
                _, audience, channel = item["scope"]
                col.button(f"**{name}**  \n{audience} · {channel}", key=f"sample_{index}",
                           on_click=open_sample, args=(name,), width="stretch",
                           icon=":material/arrow_forward:", icon_position="right")
        with st.expander("Help and tips", icon=":material/help:"):
            st.markdown((ROOT / "USER_GUIDE.md").read_text(encoding="utf-8"))
        return

    sample = EXAMPLES["Trial onboarding"]
    title, guide, example = [
        ("Start with a specific reader", "In Editorial Strategist, enter a question, audience and channel. Here’s a sample brief.",
         "How can we improve trial onboarding?\n\nProduct managers · LinkedIn"),
        ("Compare similar posts", "Choose Check history and recommend. With Hindsight connected, open Memory Explorer to check the sources behind the advice.",
         "In the first seven days, a tips list earned 3 saves per 1,000 impressions. An annotated walkthrough earned 19. Saves tell us about reader interest, not trial conversions."),
        ("Choose a fresh angle", "A Reframe verdict suggests changing the approach. Here, the team has already covered general advice, so the outline focuses on one decision.",
         "**" + sample["angle"] + "**\n\n" + "\n".join("- " + line for line in sample["outline"])),
        ("Give the next brief a head start", "In Feedback, select Edited tone, add a note and retain it in Hindsight. Run the brief again to review the revision.",
         "Example note — Lead with the screen where the reader gets stuck. Define activation before showing the chart."),
    ][step - 1]
    with st.container(key="tutorial"):
        st.caption(f"GUIDED TOUR  ·  {step} OF 4  ·  SYNTHETIC EXAMPLE")
        st.progress(step / 4)
        st.subheader(title)
        st.write(guide)
        with st.container(border=True):
            st.markdown(example)
        with st.container(horizontal=True):
            if step > 1:
                st.button("Back", on_click=st.session_state.update, args=({"lesson": step - 1},))
            if step < 4:
                st.button("Next", type="primary", on_click=st.session_state.update, args=({"lesson": step + 1},))
            else:
                st.button("Try this example", type="primary", on_click=open_sample, args=("Trial onboarding",))
                st.button("Open strategist", on_click=open_strategy)
            st.button("Exit tour", on_click=st.session_state.update, args=({"lesson": 0},))
