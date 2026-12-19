import json
import os
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from access import digest, account_table


class Access(unittest.TestCase):
    def test_locked_and_isolated(self):
        rows = {name:dict(token=name, digest=digest(name, name), bank=name,
                          key_env="HINDSIGHT_API_KEY_"+name) for name in ("alice","bob")}
        with patch.dict(os.environ, {"EDITORIAL_REQUIRE_LOGIN":"1"}, clear=True):
            app = AppTest.from_string("from access import current_account, explorer_login\nimport streamlit as st\na=current_account()\nif a: st.write(a['bank'])\nelse: explorer_login()").run()
            self.assertTrue(app.error)
            os.environ["EDITORIAL_ACCOUNTS"] = json.dumps(rows)
            app.run()
            app.text_input[0].set_value("alice")
            app.text_input[1].set_value("bob")
            app.button[0].click().run()
            self.assertTrue(app.error)
            for name in rows:
                app.text_input[0].set_value(name)
                app.text_input[1].set_value(name)
                app.button[0].click().run()
                self.assertEqual(app.markdown[0].value, name)
                app.session_state["private_note"] = name
                app.sidebar.button[0].click().run()
                self.assertNotIn("private_note", app.session_state)
        rows["bob"]["bank"] = "alice"
        with self.assertRaises(ValueError):
            account_table(json.dumps(rows))


    def test_public_home_private_explorer(self):
        from pathlib import Path
        row = dict(token="alice", digest=digest("pass", "alice"), bank="alice",
                   key_env="HINDSIGHT_API_KEY")
        env = dict(EDITORIAL_ACCOUNTS=json.dumps({"alice":row}), HINDSIGHT_API_KEY="fake",
                   HINDSIGHT_BANK_ID="private", OPENROUTER_API_KEY="fake")
        with patch.dict(os.environ, env), patch("urllib.request.urlopen") as send:
            app = AppTest.from_string(Path("app.py").read_text()).run()
            self.assertFalse(app.exception)
            self.assertNotIn("Password", [i.label for i in app.text_input])
            self.assertNotIn("GitHub", app.radio[0].options)
            self.assertIn("GitHub MCP", [e.label for e in app.get("popover")[0].expander])
            self.assertNotIn("GitHub repository", [i.label for i in app.text_input])
            next(b for b in app.button if b.label=="Check history and recommend").click().run()
            send.assert_not_called()
            app.radio[0].set_value("Memory Explorer").run()
            self.assertIn("Password", [i.label for i in app.text_input])
            app.text_input(key="_username").set_value("alice")
            app.text_input(key="_password").set_value("pass")
            next(b for b in app.button if b.label=="Sign in" and b.key!="header_login").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["active_scope"][1], "alice")
            self.assertEqual(app.radio[0].value, "Memory Explorer")
            app.sidebar.button[0].click().run()
            self.assertIsNone(app.session_state["active_scope"][1])

    def test_guest_to_private_space(self):
        from pathlib import Path
        from types import SimpleNamespace
        import sys
        store = {}
        def get(path, access):
            if path not in store:
                raise FileNotFoundError
            return SimpleNamespace(body=store[path])
        def put(path, data, access, **kwargs):
            self.assertEqual(access, "private")
            self.assertNotIn(path, store)
            store[path] = data
        sdk = SimpleNamespace(get_blob=get, put_blob=put, BlobNotFoundError=FileNotFoundError,
            query_blobs=lambda prefix, page_size: [SimpleNamespace(pathname=p) for p in store if p.startswith(prefix)])
        admin = dict(token="admin", digest="fake", bank="private", key_env="HINDSIGHT_API_KEY")
        env = dict(EDITORIAL_ACCOUNTS=json.dumps({"owner":admin}), BLOB_READ_WRITE_TOKEN="test")
        with patch.dict(os.environ, env), patch.dict(sys.modules, {"vercel.blob.sync":sdk}):
            def click(label):
                next(b for b in app.button if b.label == label and b.key!="header_login").click().run()
                self.assertFalse(app.exception)
            for name in ("first", "second"):
                app = AppTest.from_string(Path("app.py").read_text()).run()
                self.assertEqual(app.radio[0].value, "Home")
                self.assertNotIn("Explore as guest", [b.label for b in app.button])
                self.assertTrue(app.text_area(key="brief").value)
                click("Register")
                app.text_input(key="_username").set_value(name)
                for key in ("_password","_confirm"):
                    app.text_input(key=key).set_value("test password 123")
                click("Create account")
                self.assertIsNone(app.session_state["active_scope"][1])
                self.assertFalse(any(b.label=="Open in strategist" for b in app.button))
                click("Save current brief")
                self.assertEqual(sum(b.label=="Open in strategist" for b in app.button), 1)
                app.sidebar.button[0].click().run()
                app.button(key="header_login").click().run()
                app.text_input(key="_username").set_value(name)
                app.text_input(key="_password").set_value("test password 123")
                click("Sign in")
                click("Open in strategist")
