"""Presentation helpers and explicitly illustrative comparisons for the sample archive."""

from base64 import b64encode
import inspect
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
        <div class="mast">
          <span class="mark" aria-hidden="true"></span>
          <h1>Editorial <em>Memory</em></h1>
        </div>
        """)
        if guest:
            with st.container(horizontal=True, vertical_alignment="center", width=405, key="account_actions"):
                if registration:
                    st.button("Register", type="primary", on_click=st.session_state.update,
                              args=({"landing_tab": "Memory Explorer", "signup": True},))
                st.button("Sign in", key="header_login", on_click=st.session_state.update,
                          args=({"landing_tab": "Memory Explorer", "signup": False},))
                connections = st.popover("Connections", icon=":material/hub:")
        else:
            with st.container(horizontal=True, vertical_alignment="center", width=345, key="tools"):
                tone = "ready" if has_memory and has_model else "limited"
                st.html(f'<span class="mode {tone}">{mode}</span>', width=155)
                connections = st.popover("Connections", icon=":material/hub:")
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


def open_strategy():
    st.session_state["landing_tab"] = "Editorial Strategist"
    st.session_state["lesson"] = 0


# Original single-stroke capitals on an equal-width specimen grid.
GLYPHS = {
    "E": "M48 22H12V78H48 M12 49H43",
    "D": "M12 22H26Q48 22 48 46V54Q48 78 26 78H12Z",
    "I": "M12 22H48M30 22V78M12 78H48",
    "T": "M10 22H50M30 22V78",
    "O": "M12 42Q12 21 30 21T48 42V58Q48 79 30 79T12 58Z",
    "R": "M12 78V22H32Q48 22 48 38T32 54H12M33 54L48 78",
    "A": "M10 78L26 22H34L50 78M17 60H43",
    "L": "M13 22V78H48",
    "M": "M10 78V22H13L30 54L47 22H50V78",
    "Y": "M10 22L30 53L50 22M30 53V78",
    "*": "M30 20V50M15 35H45M19 24L41 46M19 46L41 24",
}


def display_letters(word):
    width = len(word) * 60
    cells = []
    for i, ch in enumerate(word):
        face, edge, weight = ("coral", "#8f281b", 6) if ch == "*" else ("ivory", "#737974", 10)
        path = f'd="{GLYPHS[ch]}" stroke-width="{weight}"'
        cells.append(f'<g transform="translate({i * 60} -2)">')
        for depth in range(4, 0, -1):
            cells.append(f'<path {path} transform="translate({-depth / 2} {depth})" stroke="{edge}"/>')
        cells.append(f'<path {path} stroke="url(#{face})"/></g>')
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 100"
        fill="none" stroke-linecap="square">
        <defs>
          <linearGradient id="ivory" x2="0" y2="1" gradientUnits="userSpaceOnUse" gradientTransform="scale(100)">
            <stop stop-color="#fff"/><stop offset="1" stop-color="#deded6"/>
          </linearGradient>
          <linearGradient id="coral" x2="0" y2="1" gradientUnits="userSpaceOnUse" gradientTransform="scale(60)">
            <stop stop-color="#ff9478"/><stop offset="1" stop-color="#ff4935"/>
          </linearGradient>
        </defs>{"".join(cells)}</svg>"""
    # Streamlit strips inline SVG from st.html.
    encoded = b64encode(svg.encode()).decode()
    return f'<img alt="" src="data:image/svg+xml;base64,{encoded}">'


def home():
    step = st.session_state.get("lesson", 0)
    if not step:
        invited = not st.session_state.get("tour_seen")
        with st.container(key="main_board"):
            st.html(f"""
            <div class="window-bar" aria-hidden="true"><span></span></div>
            <div class="specimen">
              <div class="wordmark" role="img" aria-label="Editorial Memory">
                {display_letters("EDITORIAL")}{display_letters("*MEMORY")}
              </div>
              <div class="memory-stack" aria-hidden="true">
                <div class="plates"><i></i><i></i><i></i><i><span class="mark"></span></i></div>
              </div>
              <p>Check past campaigns for <mark>overlap</mark>, find a fresh angle and save what you learn.</p>
            </div>""")
            with st.container(horizontal=True, key="actions"):
                st.button("Open strategist", type="primary", on_click=open_strategy)
                st.button("Take the tour", icon=":material/play_circle:", on_click=st.session_state.update,
                          args=({"lesson": 1, "tour_seen": True},))
                if invited:
                    st.button("Skip for now", on_click=st.session_state.update,
                              args=({"tour_seen": True},))
        with st.expander("Help and tips"):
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
            if step < 4:
                st.button("Next", type="primary", on_click=st.session_state.update, args=({"lesson": step + 1},))
            else:
                st.button("Open strategist", type="primary", on_click=open_strategy)
            if step > 1:
                st.button("Back", on_click=st.session_state.update, args=({"lesson": step - 1},))
            st.button("Exit tour", on_click=st.session_state.update, args=({"lesson": 0},))


def page_navigation(sections, active):
    with st.container(horizontal=True, key="page_links"):
        for direction, arrow in ((-1, "↑"), (1, "↓")):
            target = active + direction
            if 0 <= target < len(sections):
                name = sections[target]
                st.button(f"{arrow} {name}", key=f"page_{active}_{target}",
                          on_click=st.session_state.update, args=({"landing_tab": name},))
    # Only a local script and the numeric selection enter the script context.
    script = (ROOT / "navigation.js").read_text(encoding="utf-8").replace("PAGE_INDEX", str(active))
    markup = f"<script>{script}</script>"
    if "unsafe_allow_javascript" in inspect.signature(st.html).parameters:
        st.html(markup, unsafe_allow_javascript=True)
    else:
        import streamlit.components.v1 as components
        components.html(markup, height=0)
