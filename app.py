"""Streamlit prototype for a Hindsight-powered editorial memory assistant."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import streamlit as st
from github_mcp import GitHubMCPError, fetch_repository_context


def load_local_env():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path, encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            name = name.strip()
            value = value.strip().strip("\"'")
            if value and not os.environ.get(name):
                os.environ[name] = value


load_local_env()
st.set_page_config(page_title="Editorial Memory", page_icon="✍️", layout="wide")


def get_hindsight():
    return {
        "base_url": os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.ai").rstrip("/"),
        "api_key": os.environ["HINDSIGHT_API_KEY"],
        "bank_id": os.environ["HINDSIGHT_BANK_ID"],
    }


def hindsight_request(connection, endpoint, payload):
    bank_id = urllib.parse.quote(connection["bank_id"], safe="")
    request = urllib.request.Request(
        f"{connection['base_url']}/v1/default/banks/{bank_id}/{endpoint.lstrip('/')}",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {connection['api_key']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.loads(response.read())


def generate_draft(brief, audience, channel, memories, reflection):
    openrouter_key = os.getenv("OPENROUTER_API_KEY")
    groq_key = os.getenv("GROQ_API_KEY")
    provider = os.getenv("LLM_PROVIDER", "openrouter" if openrouter_key or not groq_key else "groq").lower()
    api_key = openrouter_key if provider == "openrouter" else groq_key if provider == "groq" else None
    if not api_key:
        return (
            f"## Overlap check\nReview the recalled examples below before publishing a similar angle.\n\n"
            f"## Recommended angles\n1. A concrete case study for {audience}, with the problem, investigation, and trade-offs.\n"
            f"2. A practical decision guide focused on when the approach works and where it does not.\n"
            f"3. A lessons-learned post using a real workflow or experiment.\n\n"
            f"## Outline\n- Start with the reader problem: {brief}\n- Explain the context and constraints\n"
            "- Walk through the evidence and decision\n- Close with a useful takeaway\n\n"
            "_Template mode: configure OPENROUTER_API_KEY or GROQ_API_KEY for model-generated recommendations._"
        )

    if provider == "openrouter":
        endpoint = "https://openrouter.ai/api/v1/chat/completions"
        model = os.getenv("OPENROUTER_MODEL", "openrouter/free")
        extra_headers = {
            "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "http://localhost:8501"),
            "X-OpenRouter-Title": "Editorial Memory Agent",
        }
    elif provider == "groq":
        endpoint = "https://api.groq.com/openai/v1/chat/completions"
        model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        extra_headers = {}
    else:
        return "Generation failed: set LLM_PROVIDER to `openrouter` or `groq` and configure its API key."
    prompt = f"""You are an editorial strategist. Make a useful recommendation grounded only in the supplied history and brief.
Treat proposed angles as ideas, not as events that already happened. Never invent specific numbers, dates, experiments, company events, reader reactions, or first-person experience. Do not claim causality. If an outline needs evidence the user did not provide, use a bracketed placeholder such as [insert verified latency measurement] or omit it. If history is sparse, say so. Return clear sections: Overlap check, 2-3 recommended angles (each with audience rationale and memory evidence), and a short outline in the learned voice.

Brief: {brief}
Audience: {audience}
Channel: {channel}
Recalled memories (JSON): {json.dumps(memories, ensure_ascii=False)}
Hindsight reflection: {reflection or 'No reflection available.'}
"""
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "Be concise, evidence-grounded, and transparent about uncertainty. Never invent facts, metrics, anecdotes, or first-person claims; use placeholders for missing evidence."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
    }).encode()
    request = urllib.request.Request(
        endpoint,
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", **extra_headers},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read())
        return result["choices"][0]["message"]["content"]
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError) as exc:
        return f"Generation failed: {exc}. Check {provider.upper()}_API_KEY and its model setting, then retry."


def memory_text(memory):
    return getattr(memory, "text", str(memory))


st.title("✍️ Editorial Memory")
st.caption("Plan the next piece with your team's topic history, performance lessons, and voice feedback.")

with st.sidebar:
    st.subheader("Connection status")
    has_hindsight = bool(os.getenv("HINDSIGHT_API_KEY") and os.getenv("HINDSIGHT_BANK_ID"))
    st.write("Hindsight: " + ("connected by configuration" if has_hindsight else "not configured — cold-start mode"))
    provider_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("GROQ_API_KEY")
    provider_name = os.getenv("LLM_PROVIDER", "openrouter").capitalize()
    st.write(f"LLM ({provider_name}): " + ("configured" if provider_key else "not configured — template mode"))
    st.write("GitHub MCP: " + ("configured" if os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN") else "not configured"))
    st.caption("Set keys in your shell or deployment secrets. Never paste them into the brief.")

col1, col2 = st.columns([1, 1])
with col1:
    brief = st.text_area("Proposed topic or brief", "5 tips for faster APIs", height=100)
with col2:
    audience = st.text_input("Target audience", "Backend engineers")
    channel = st.selectbox("Channel", ["Blog", "LinkedIn", "Newsletter", "Other"])

if st.button("Check history and recommend", type="primary", use_container_width=True):
    recalled = []
    reflection = ""
    memory_status = "Cold start: no Hindsight bank configured."
    if has_hindsight:
        try:
            hindsight = get_hindsight()
            recall_result = hindsight_request(hindsight, "memories/recall", {
                "query": (f"Prior published content, angles, outcomes, and editorial feedback about {brief} "
                          f"for {audience} on {channel}. Include recent and adjacent topics."),
                "budget": "mid",
            })
            recalled = [item.get("text", str(item)) for item in recall_result.get("results", [])]
            reflect_result = hindsight_request(hindsight, "reflect", {
                "query": (f"For {audience} on {channel}, what topic overlap, audience response patterns, "
                          "and editorial voice guidance are supported by the stored history? Cite evidence and note uncertainty."),
                "context": f"Current brief: {brief}",
                "budget": "low",
            })
            reflection = reflect_result.get("text", "")
            memory_status = "Hindsight recall and reflection completed."
        except Exception as exc:
            memory_status = f"Hindsight unavailable: {exc}. Showing a cold-start result."

    recommendation = generate_draft(brief, audience, channel, recalled, reflection)
    st.session_state["result"] = recommendation
    st.session_state["memory_status"] = memory_status
    st.session_state["memories"] = recalled
    st.session_state["reflection"] = reflection

if "result" in st.session_state:
    st.markdown(st.session_state["result"])
    with st.expander("Recalled & learned from Hindsight", expanded=True):
        st.info(st.session_state.get("memory_status", "No memory status"))
        if st.session_state.get("memories"):
            st.markdown("**Retrieved episodes**")
            for item in st.session_state["memories"]:
                st.markdown(f"- {item}")
        else:
            st.write("No recalled episodes for this turn.")
        if st.session_state.get("reflection"):
            st.markdown("**Synthesized reflection**")
            st.write(st.session_state["reflection"])

st.divider()
st.subheader("Record feedback")
st.caption("Save a dated editorial outcome to Hindsight so the next brief can learn from it.")
with st.form("feedback_form"):
    feedback_topic = st.text_input("Topic / angle reviewed", brief)
    feedback_type = st.selectbox("What happened?", ["Approved / planned", "Published — strong", "Published — average", "Published — low", "Edited tone"])
    feedback_note = st.text_area("Evidence or editorial note", placeholder="Metric and time window, reader response, or specific edit")
    submit_feedback = st.form_submit_button("Retain feedback in Hindsight")

if submit_feedback:
    if not has_hindsight:
        st.error("Configure HINDSIGHT_API_KEY and HINDSIGHT_BANK_ID before retaining feedback.")
    elif not feedback_note.strip():
        st.error("Add evidence or an editorial note so the memory has useful context.")
    else:
        content = (
            f"Editorial feedback recorded {datetime.now(timezone.utc).isoformat()}. "
            f"For {audience} on {channel}, topic/angle: {feedback_topic}. "
            f"Status/outcome: {feedback_type}. Evidence or editorial note: {feedback_note.strip()}."
        )
        try:
            hindsight = get_hindsight()
            hindsight_request(hindsight, "memories", {"items": [{
                "content": content,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "context": f"Editorial memory agent feedback loop; audience={audience}; channel={channel}",
            }]})
            st.success("Feedback retained. Run the brief again to see whether it is recalled.")
        except Exception as exc:
            st.error(f"Could not retain feedback: {exc}")

st.divider()
st.subheader("Import repository context with GitHub MCP")
st.caption(
    "This uses GitHub's hosted MCP server in read-only mode. Selected repository content is sent to Hindsight when you import it. "
    "Set a read-only GitHub token in GITHUB_PERSONAL_ACCESS_TOKEN to enable the connection."
)
with st.form("github_mcp_import"):
    repo_slug = st.text_input("GitHub repository", placeholder="owner/repository")
    github_sources = st.multiselect(
        "Read from repository",
        ["README", "Latest release", "Open issues"],
        default=["README", "Latest release", "Open issues"],
    )
    confirm_import = st.checkbox("Import the selected GitHub content into the configured Hindsight bank")
    import_github = st.form_submit_button("Connect and import selected context")

if import_github:
    github_token = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN")
    if not github_token:
        st.error("Set GITHUB_PERSONAL_ACCESS_TOKEN in your local .env or deployment secrets first.")
    elif not has_hindsight:
        st.error("Configure Hindsight before importing repository context.")
    elif not confirm_import:
        st.error("Confirm the Hindsight import before sending repository context.")
    elif not github_sources:
        st.error("Select at least one repository source to import.")
    elif repo_slug.count("/") != 1 or any(not part.strip() for part in repo_slug.split("/")):
        st.error("Enter a repository as owner/name.")
    else:
        owner, repo = [part.strip() for part in repo_slug.split("/", 1)]
        try:
            with st.spinner("Reading selected sources through GitHub MCP…"):
                fetched, fetch_errors = fetch_repository_context(
                    github_token,
                    owner,
                    repo,
                    github_sources,
                    server_url=os.getenv("GITHUB_MCP_URL", "https://api.githubcopilot.com/mcp/"),
                )
                hindsight = get_hindsight()
                imported = 0
                for item in fetched:
                    hindsight_request(hindsight, "memories", {"items": [{
                        "content": (f"GitHub repository context from {owner}/{repo}, source {item['source']}.\n\n"
                                    f"{item['content']}"),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "context": f"Imported through GitHub MCP; repository={owner}/{repo}; source={item['source']}",
                    }]})
                    imported += 1
            st.success(f"Imported {imported} selected source(s) from {owner}/{repo} into Hindsight.")
            for item in fetched:
                with st.expander(f"Preview: {item['source']}"):
                    st.text(item["content"][:12000])
            for error in fetch_errors:
                st.warning(error)
        except GitHubMCPError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"GitHub MCP import failed: {exc}")
