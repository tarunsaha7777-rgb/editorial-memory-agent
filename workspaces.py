"""Supabase requests always use the member's JWT, never an admin credential."""
import json
import os
import time
import urllib.error
import urllib.request
from uuid import UUID

import streamlit as st


def enabled():
    return bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_PUBLISHABLE_KEY"))


def api(path, data=None, token=None):
    headers = {"apikey": os.environ["SUPABASE_PUBLISHABLE_KEY"], "Content-Type":"application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    url = os.environ["SUPABASE_URL"].rstrip("/") + "/" + path
    req = urllib.request.Request(url, None if data is None else json.dumps(data).encode(), headers)
    with urllib.request.urlopen(req, timeout=12) as response:
        return json.loads(response.read() or b"null")


def member_api(path, data=None):
    return api("rest/v1/" + path, data, st.session_state["_sb_token"])


def login():
    state = st.session_state
    with st.form("supabase_login", clear_on_submit=True):
        email = st.text_input("Email", max_chars=254)
        password = st.text_input("Workspace password", type="password", max_chars=256)
        sign_in = st.form_submit_button("Sign in with email")
        register = st.form_submit_button("Register with email")
    if not (sign_in or register):
        return
    if register and len(password) < 12:
        st.error("Choose a password of at least 12 characters.")
        return
    try:
        result = api("auth/v1/signup" if register else "auth/v1/token?grant_type=password",
                     {"email": email.strip(), "password": password})
        if register and not result.get("access_token"):
            st.info("Check your email for confirmation, then sign in.")
            return
        token = result["access_token"]
        uid = str(UUID(result["user"]["id"]))
        expires = time.time() + result["expires_in"]
    except Exception:
        st.error("Could not authenticate. Check your email, password and confirmation status.")
        return
    state.clear()
    state.update(_sb_token=token, _sb_user=uid, _sb_expiry=expires, _open_library=True)
    st.rerun()


def spaces():
    return member_api("editorial_spaces?select=id,name,personal,owner_id&order=personal.desc,id.asc")


def validate_space(space_id):
    if not any(row["id"] == space_id for row in spaces()):
        raise PermissionError("Workspace access expired.")


def memory_config(space_id, *, automatic=False):
    mapping = json.loads(os.getenv("EDITORIAL_SPACE_BANKS", "{}"))
    reserved = {r["bank"] for r in json.loads(os.getenv("EDITORIAL_ACCOUNTS", "{}")).values()}
    reserved.add(os.getenv("HINDSIGHT_BANK_ID"))
    if len(set(mapping.values())) != len(mapping) or reserved.intersection(mapping.values()):
        raise ValueError("Each workspace requires a dedicated bank.")
    key = os.getenv("HINDSIGHT_SPACE_KEY_" + UUID(space_id).hex)
    bank = mapping.get(space_id)
    if (key or automatic) and not bank:
        bank = "editorial-" + UUID(space_id).hex
        if bank in reserved or bank in mapping.values():
            raise ValueError("Bank already reserved.")
    return bank, key


def workspace_memory(row, uid):
    if not row["personal"] or not os.getenv("EDITORIAL_SERVER_TOKEN"):
        return memory_config(row["id"])
    if row["owner_id"] != uid:
        raise PermissionError("Personal workspace owner required.")
    bank, key = memory_config(row["id"], automatic=True)
    if key or bank != "editorial-" + UUID(row["id"]).hex:
        return bank, key
    try:
        key = member_api("rpc/editorial_personal_key", {
            "space": row["id"], "server_token": os.environ["EDITORIAL_SERVER_TOKEN"]
        })
    except (OSError, ValueError):
        key = None
    if not isinstance(key, str) or not key.startswith("hsk_"):
        return None, None
    return bank, key


@st.fragment(run_every=5)
def pending_memory(row, uid, started):
    """Poll only the sidebar until the app can reload with a scoped key."""
    state = st.session_state
    if state.get("_sb_user") != uid or state.get("_space") != row["id"]:
        return
    if time.time() >= state["_sb_expiry"]:
        state.clear()
        st.rerun()
    st.info("Setting up private memory. You can save briefs while we check automatically.")
    if st.button("Refresh memory status") or time.monotonic() - started >= 4:
        _, key = workspace_memory(row, uid)
        if key:
            st.rerun()


def switch_space():
    state = st.session_state
    keep = {k:state[k] for k in ("_sb_token","_sb_user","_sb_expiry","_space")}
    state.clear()
    state.update(keep, landing_tab="Memory Explorer")


def workspace():
    state = st.session_state
    if "_sb_token" not in state:
        return None
    if state.pop("_open_library", False):
        state["landing_tab"] = "Memory Explorer"
    st.sidebar.button("Sign out", on_click=state.clear)
    if time.time() >= state["_sb_expiry"]:
        state.clear()
        st.rerun()
    try:
        rows = spaces()
        if not any(r["personal"] for r in rows):
            try:
                member_api("editorial_spaces", dict(owner_id=state["_sb_user"], personal=True, name="My space"))
            except urllib.error.HTTPError as exc:
                if exc.code != 409:  # The registration worker may have won the race.
                    raise
            rows = spaces()
        choices = {r["id"]: r for r in rows}
        if state.get("_space") and state["_space"] not in choices:
            state.clear()
            st.rerun()
        sid = st.sidebar.selectbox("Workspace", list(choices), key="_space", on_change=switch_space,
            format_func=lambda k: choices[k]["name"] + ("" if choices[k]["personal"] else " · Team " + k[:6]))
        bank, key = workspace_memory(choices[sid], state["_sb_user"])
        if choices[sid]["personal"] and not key and os.getenv("EDITORIAL_SERVER_TOKEN"):
            with st.sidebar:
                pending_memory(choices[sid], state["_sb_user"], time.monotonic())
    except Exception:
        st.error("Workspace access could not be verified. Retry or sign out.")
        st.stop()
    return dict(space=choices[sid], bank=bank, space_key=key)


def library(space, brief, audience, channel):
    sid = space["id"]
    uid = st.session_state["_sb_user"]
    st.subheader(space["name"])
    st.caption("Private workspace" if space["personal"] else "All team members can see briefs saved here.")
    with st.expander("Manage workspaces"):
        st.write("Workspace ID")
        st.code(sid)
        st.write("Your member ID")
        st.code(uid)
        with st.form("new_team", clear_on_submit=True):
            name = st.text_input("New team name", max_chars=80).strip()
            if st.form_submit_button("Create team") and name:
                member_api("editorial_spaces", dict(owner_id=uid, name=name, personal=False))
                st.rerun()
        if not space["personal"] and space["owner_id"] == uid:
            with st.form("membership"):
                member = st.text_input("Registered member ID")
                add = st.form_submit_button("Add member")
                remove = st.form_submit_button("Remove member")
                if add or remove:
                    member_api("rpc/editorial_membership", dict(team=sid, member=str(UUID(member)), add_member=add))
                    st.success("Membership updated.")
    st.text(brief)
    if st.button("Save brief to this workspace", disabled=not (brief.strip() and audience.strip())):
        member_api("editorial_briefs", dict(space_id=sid, brief=brief, audience=audience, channel=channel))
        st.success("Saved.")
    for row in member_api(f"editorial_briefs?space_id=eq.{sid}&select=id,brief,audience,channel&order=created_at.desc&limit=30"):
        with st.container(border=True):
            st.text(row["brief"])
            st.button("Open in strategist", key=row["id"], on_click=st.session_state.update,
                      args=({k:row[k] for k in ("brief","audience","channel")} | {"landing_tab":"Editorial Strategist"},))
