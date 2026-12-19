import os
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
import workspaces

UID = "00000000-0000-0000-0000-000000000001"
TEAM = "00000000-0000-0000-0000-000000000002"


class WorkspaceTests(unittest.TestCase):
    def test_no_shared_bank(self):
        with patch.dict(os.environ, {"EDITORIAL_SPACE_BANKS":json.dumps({UID:"shared",TEAM:"shared"})}):
            with self.assertRaises(ValueError):
                workspaces.memory_config(UID)
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(workspaces.memory_config(TEAM), (None,None))

    def test_sign_in_and_switch(self):
        rows = [dict(id=UID, personal=True, owner_id=UID,name="Mine"),
                dict(id=TEAM, personal=False, owner_id=UID,name="Team")]
        def api(path, data=None, token=None):
            if path.startswith("auth/"):
                return dict(access_token="member",user=dict(id=UID),expires_in=3600)
            self.assertEqual(token, "member")
            return rows if "editorial_spaces" in path else []
        with patch.dict(os.environ,dict(SUPABASE_URL="https://test.invalid",SUPABASE_PUBLISHABLE_KEY="test")), patch("workspaces.api",side_effect=api):
            app = AppTest.from_string(Path("app.py").read_text()).run()
            app.button(key="header_login").click().run()
            next(b for b in app.button if b.label=="Sign in with email").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["_space"],UID)
            app.session_state["result_marker"]="private"
            app.selectbox(key="_space").set_value(TEAM).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["_space"],TEAM)
            self.assertNotIn("result_marker",app.session_state)

    def test_scoped_provisioning(self):
        from uuid import UUID
        from scripts import provision_bank
        uid = UUID(UID)
        bank = "editorial-" + uid.hex
        child = dict(id=TEAM, key="fake-child", allowed_bank_ids=[bank])
        for total in (1, 2):
            replies = [{}, {}, child, dict(total=total, banks=[dict(bank_id=bank)]), {}]
            with patch.object(provision_bank, "request", side_effect=replies) as req, \
                 patch.object(provision_bank.subprocess, "run") as run, \
                 patch.object(provision_bank, "ROOT") as root:
                root.__truediv__.return_value.read_text.return_value = '{"projectId":"prj_CXrQAMtcBeYdwQPzM5T7EzSFjgOb"}'
                if total == 2:
                    with self.assertRaises(ValueError):
                        provision_bank.provision(uid, "parent")
                    run.assert_not_called()
                    self.assertEqual(req.call_args.args[-1], "DELETE")
                else:
                    provision_bank.provision(uid, "parent")
                    self.assertEqual(run.call_args.kwargs["input"], "fake-child")
                    self.assertNotIn("fake-child", run.call_args.args[0])
                    with patch.dict(os.environ, {"HINDSIGHT_SPACE_KEY_"+uid.hex:"fake-child"}):
                        self.assertEqual(workspaces.memory_config(UID), (bank, "fake-child"))
                        self.assertEqual(workspaces.memory_config(TEAM), (None, None))

    @patch.dict(os.environ, {"EDITORIAL_SERVER_TOKEN":"server"}, clear=True)
    def test_personal_bank_owner_only(self):
        row = dict(id=UID, personal=True, owner_id=UID)
        with patch("workspaces.member_api", return_value="hsk_private") as rpc:
            with self.assertRaises(PermissionError):
                workspaces.workspace_memory(row, TEAM)
            self.assertEqual(workspaces.workspace_memory(dict(row, personal=False), UID), (None,None))
            rpc.assert_not_called()
            self.assertEqual(workspaces.workspace_memory(row, UID),
                             ("editorial-" + UID.replace("-", ""), "hsk_private"))
            rpc.assert_called_once_with("rpc/editorial_personal_key", {"space":UID,"server_token":"server"})

    @patch.dict(os.environ, {"EDITORIAL_SERVER_TOKEN":"server","HINDSIGHT_API_KEY":"owner"}, clear=True)
    def test_pending_never_uses_owner_key(self):
        row = dict(id=UID, personal=True, owner_id=UID)
        with patch("workspaces.member_api", side_effect=[None, OSError(), {}, "hsk_private"]):
            for _ in range(3):
                self.assertEqual(workspaces.workspace_memory(row, UID), (None,None))
            self.assertEqual(workspaces.workspace_memory(row, UID)[1], "hsk_private")

    def test_pending_memory_refreshes_only_when_ready(self):
        row = dict(id=UID, personal=True, owner_id=UID)
        state = dict(_sb_user=UID, _space=UID, _sb_expiry=float("inf"))
        with patch.object(workspaces, "st") as ui, patch("workspaces.workspace_memory") as lookup:
            ui.session_state = state
            ui.button.return_value = False
            lookup.side_effect = [(None, None), ("personal", "hsk_private")]
            poll = workspaces.pending_memory.__wrapped__
            poll(row, UID, workspaces.time.monotonic())
            lookup.assert_not_called()
            poll(row, UID, -10)
            ui.rerun.assert_not_called()
            poll(row, UID, -10)
            ui.rerun.assert_called_once()
            state["_space"] = TEAM
            poll(row, UID, -10)
            self.assertEqual(lookup.call_count, 2)
