"""Invited bank accounts and self-service private workspaces."""
import hashlib
import hmac
import json
import os
import secrets
import re
import time

import streamlit as st


def account_table(raw):
    users = json.loads(raw)
    if not isinstance(users, dict) or not users:
        raise ValueError
    for field in ("bank", "token", "key_env", "digest"):
        values = [row[field] for row in users.values()]
        if not all(isinstance(v, str) and v.strip() for v in values) or len(set(values)) != len(values):
            raise ValueError
    for row in users.values():
        if not row["key_env"].startswith("HINDSIGHT_API_KEY") or not row["bank"].replace("-", "").isalnum():
            raise ValueError
    return users


def digest(password, token):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), token.encode(), 600000).hex()


def current_account():
    raw = os.getenv("EDITORIAL_ACCOUNTS")
    if raw is None and not os.getenv("EDITORIAL_REQUIRE_LOGIN"):
        return None
    try:
        users = account_table(raw)
    except (TypeError, KeyError, ValueError, AttributeError):
        users = {}
    state = st.session_state
    name = state.get("_signed_in")
    account = users.get(name)
    if name and state.get("_version", {}).get("personal") and not account:
        account = state["_version"]
    if account and state.get("_version") == account and time.time() < state["_expires"]:
        st.sidebar.button("Sign out", on_click=state.clear)
        st.sidebar.caption(f"Signed in as {name}")
        return account
    if name:
        state.clear()
        st.rerun()
    return None


def explorer_login(allow_registration=True):
    try:
        users = account_table(os.getenv("EDITORIAL_ACCOUNTS"))
    except (TypeError, KeyError, ValueError, AttributeError):
        st.error("Memory Explorer is locked. Contact the workspace administrator.")
        return
    state = st.session_state
    signup = allow_registration and state.get("signup", False) and bool(os.getenv("BLOB_READ_WRITE_TOKEN"))
    st.subheader("Create your private space" if signup else "Sign in")
    if signup:
        st.caption("Choose a username and a password of 12 or more characters. Keep both safe. Password recovery is unavailable.")

    def sign_in():
        username = state.pop("_username").strip().lower()
        password = state.pop("_password")
        row = users.get(username)
        if signup:
            confirm = state.pop("_confirm")
            if not re.fullmatch("[a-z0-9_-]{3,40}", username):
                state["_message"] = "Use 3–40 letters, numbers, underscores or hyphens."
                return
            if len(password.strip()) < 12 or password != confirm:
                state["_message"] = "Enter matching passwords with at least 12 characters."
                return
            try:
                if row or read_profile(username):
                    state["_message"] = "Choose a different username."
                    return
                row = register(username, password)
            except Exception:
                state["_message"] = "Could not create this account. Try signing in or retry later."
                return
        elif not row and os.getenv("BLOB_READ_WRITE_TOKEN"):
            try:
                row = read_profile(username)
            except Exception:
                state["_message"] = "Private storage is unavailable. Try again later."
                return
        candidate = digest(password, row["token"] if row else secrets.token_hex(16))
        if row and password and hmac.compare_digest(candidate, row["digest"]):
            state.update(signup=False, _signed_in=username, _version=row, _expires=time.time()+28800)
        else:
            time.sleep(1)
            state["_failed"] = True

    with st.form("login", clear_on_submit=True):
        st.text_input("Username", max_chars=80, key="_username")
        st.text_input("Password", type="password", max_chars=256, key="_password")
        if signup:
            st.text_input("Confirm password", type="password", key="_confirm", max_chars=256)
        st.form_submit_button("Create account" if signup else "Sign in", type="primary", on_click=sign_in)
    if allow_registration and os.getenv("BLOB_READ_WRITE_TOKEN"):
        st.button("Already registered? Sign in" if signup else "Create an account",
                  on_click=state.update, args=({"signup": not signup},))
    if "_message" in state:
        st.error(state.pop("_message"))
    if state.pop("_failed", False):
        st.error("Invalid username or password.")



def profile_path(name):
    return "accounts/" + hashlib.sha256(name.encode()).hexdigest() + ".json"


def read_profile(name):
    from vercel.blob.sync import get_blob, BlobNotFoundError
    try:
        record = json.loads(get_blob(profile_path(name), access="private").body)
        return {"personal": True, "token": record["token"], "digest": record["digest"]}
    except BlobNotFoundError:
        return None


def register(name, password):
    from vercel.blob.sync import put_blob
    token = secrets.token_hex(24)
    record = {"token": token, "digest": digest(password, token)}
    put_blob(profile_path(name), json.dumps(record).encode(), access="private",
             allow_overwrite=False, add_random_suffix=False)
    return dict(record, personal=True)


def private_briefs(account, brief, audience, channel):
    from vercel.blob.sync import get_blob, put_blob, query_blobs
    from itertools import islice
    prefix = "briefs/" + account["token"] + "/"
    st.subheader("My saved briefs")
    st.caption("Only briefs you choose to save are stored. Edit your current brief in Editorial Strategist.")
    st.text(brief)
    try:
        if st.button("Save current brief", disabled=not (brief.strip() and audience.strip())):
            data = dict(brief=brief, audience=audience, channel=channel)
            path = prefix + str(10**20 - time.time_ns()) + ".json"
            put_blob(path, json.dumps(data).encode(), access="private")
            st.success("Brief saved.")
        page = st.session_state.get("brief_page", 0)
        rows = list(islice(query_blobs(prefix=prefix, page_size=11), page*10, page*10+11))
        if not rows:
            st.info("Save your first brief to find it here next time.")
        for row in rows[:10]:
            if not row.pathname.startswith(prefix):
                continue
            item = json.loads(get_blob(row.pathname, access="private").body)
            with st.container(border=True):
                st.text(item["brief"])
                st.text(item["audience"] + " · " + item["channel"])
                st.button("Open in strategist", key=row.pathname, on_click=st.session_state.update,
                          args=({**item, "landing_tab": "Editorial Strategist"},))
        if page:
            st.button("Newer briefs", on_click=st.session_state.update, args=({"brief_page":page-1},))
        if len(rows)>10:
            st.button("Older briefs", on_click=st.session_state.update, args=({"brief_page":page+1},))
    except Exception:
        st.error("Private storage is unavailable. Please retry shortly.")
