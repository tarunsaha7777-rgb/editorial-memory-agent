"""Exercise Streamlit controls with fake credentials and in-memory HTTP responses."""

import io
import json
import os
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from streamlit.testing.v1 import AppTest

APP = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
BANK = {"HINDSIGHT_API_KEY": "fake-bank-key", "HINDSIGHT_BANK_ID": "demo",
        "HINDSIGHT_BASE_URL": "https://memory.invalid"}
MODEL = {"OPENROUTER_API_KEY": "fake-router-key", "LLM_PROVIDER": "openrouter"}
GITHUB = {"GITHUB_PERSONAL_ACCESS_TOKEN": "fake-github-key"}


def response(payload):
    return io.BytesIO(json.dumps(payload).encode())


def draft(text):
    return response({"choices": [{"message": {"content": text}}]})


class AppWorkflow(unittest.TestCase):
    def setUp(self):
        # Streamlit resolves Path.home() even in isolated AppTest runs on Windows.
        env = patch.dict(os.environ, {"USERPROFILE": str(Path.home())}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        network = patch("urllib.request.urlopen", side_effect=AssertionError("Unexpected request"))
        self.send = network.start()
        self.addCleanup(network.stop)

    def start(self, *configs):
        for config in configs:
            os.environ.update(config)
        # Streamlit puts this script in a temporary directory away from the real .env.
        self.app = AppTest.from_string(APP).run()
        self.assertFalse(self.app.exception)

    def click(self, label):
        button = next(b for b in self.app.button if b.label == label)
        button.click().run()
        self.assertFalse(self.app.exception)

    def test_board_focus_and_return(self):
        self.start()
        self.assertEqual(len([b for b in self.app.button if b.label.endswith(" only")]), 4)
        self.app.text_area(key="brief").set_value("New campaign").run()
        self.click("Open Campaign archive only")
        self.assertEqual(self.app.radio[0].value, "Campaign archive")
        self.app.radio[0].set_value("Home").run()
        self.assertEqual(self.app.text_area(key="brief").value, "New campaign")
        self.send.assert_not_called()

    def test_user_guide(self):
        self.start(BANK, MODEL)
        self.assertNotIn("User guide", self.app.radio[0].options)
        self.assertIn("Open strategist", [b.label for b in self.app.button])
        self.assertNotIn("Skip for now", [b.label for b in self.app.button])
        self.assertIn("Help and tips", [e.label for e in self.app.expander])
        self.click("Take the tour")
        self.click("Exit tour")
        self.assertNotIn("Skip for now", [b.label for b in self.app.button])
        self.click("Take the tour")
        self.assertEqual(self.app.radio[0].value, "Home")
        self.assertEqual(self.app.session_state["lesson"], 1)
        self.send.assert_not_called()

    def test_home_sample_opens_strategist_without_generation(self):
        self.start(BANK, MODEL)
        self.app.button(key="sample_2").click().run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.radio[0].value, "Editorial Strategist")
        self.assertEqual(self.app.text_input(key="audience").value, "Product managers")
        self.assertEqual(self.app.selectbox(key="channel").value, "LinkedIn")
        self.assertIn("trial onboarding", self.app.text_area(key="brief").value)
        self.assertNotIn("result", self.app.session_state)
        self.send.assert_not_called()

    def test_guided_home(self):
        self.start(BANK, MODEL)
        self.assertEqual(self.app.radio[0].value, "Home")
        for label in ("Take the tour", "Next", "Back", "Next", "Next", "Next", "Open strategist"):
            self.click(label)
        self.assertEqual(self.app.radio[0].value, "Editorial Strategist")
        self.assertEqual(self.app.session_state["lesson"], 0)
        self.send.assert_not_called()

    def test_tour_can_carry_trial_onboarding_example(self):
        self.start(BANK, MODEL)
        for label in ("Take the tour", "Next", "Next", "Next", "Try this example"):
            self.click(label)
        self.assertEqual(self.app.radio[0].value, "Editorial Strategist")
        self.assertEqual(self.app.text_input(key="audience").value, "Product managers")
        self.assertEqual(self.app.selectbox(key="channel").value, "LinkedIn")
        self.assertIn("trial onboarding", self.app.text_area(key="brief").value)
        self.send.assert_not_called()

    def test_custom_brief_is_neutral_and_preserved_across_sample_switch(self):
        self.start()
        custom = "Quarterly engineering incident digest"
        self.app.text_area(key="brief").set_value(custom).run()
        self.assertFalse(self.app.exception)
        html_blocks = " ".join(str(el.value) for el in self.app.get("html"))
        self.assertIn("No sample match yet", html_blocks)
        self.assertNotIn("Percentile glossary", html_blocks)
        self.click("Trial onboarding")
        self.assertIn("trial onboarding", self.app.text_area(key="brief").value)
        self.assertIn("Restore previous brief", [b.label for b in self.app.button])
        self.click("Restore previous brief")
        self.assertEqual(self.app.text_area(key="brief").value, custom)
        self.assertNotIn("saved_custom_brief", self.app.session_state)
        self.send.assert_not_called()

    def test_archive_filters_zero_match_and_clear(self):
        self.start()
        self.app.radio[0].set_value("Campaign archive").run()
        self.app.selectbox(key="archive_status").set_value("Reviewed").run()
        self.assertTrue(any(c.value == "7 of 40 episodes" for c in self.app.caption))
        self.assertIn("REVIEWED · NO MEASURED RESULT", " ".join(str(el.value) for el in self.app.get("html")))
        self.app.text_input(key="archive_search").set_value("xyznonexistent").run()
        self.assertTrue(any(c.value == "0 of 40 episodes" for c in self.app.caption))
        self.click("Clear filters")
        self.assertTrue(any(c.value == "40 of 40 episodes" for c in self.app.caption))
        self.send.assert_not_called()

    def test_pending_save_retry_id_is_visible_in_feedback(self):
        self.start(BANK)
        self.app.text_area[1].set_value("Keep concrete examples")
        self.send.side_effect = [URLError("offline")]
        self.save()
        pending_id = self.app.session_state["pending_save"]["item"]["document_id"]
        self.assertTrue(any(pending_id in info.value for info in self.app.info))

    def recommend(self):
        self.click("Check history and recommend")

    def save(self):
        self.click("Retain feedback in Hindsight")

    def submit_import(self):
        self.click("Connect and import selected context")

    def test_no_keys_uses_template_without_requests(self):
        self.start()
        self.recommend()
        self.assertIn("Template mode", self.app.session_state["result"])
        self.assertEqual(self.app.session_state["memories"], [])
        self.send.assert_not_called()

    def test_sample_switch_is_local_and_clears_old_results(self):
        self.start()
        self.click("Renewal handoff")
        self.assertEqual(self.app.text_input(key="audience").value, "Sales leads")
        self.assertEqual(self.app.selectbox(key="channel").value, "Newsletter")
        self.click("Preview sample comparison")
        self.assertTrue(self.app.session_state["sample"])
        self.assertIn("forwardable", self.app.session_state["result"])
        self.assertEqual(self.app.session_state["memories"], [])
        self.click("Trial onboarding")
        self.assertNotIn("baseline", self.app.session_state)
        self.assertNotIn("result", self.app.session_state)
        self.send.assert_not_called()

    def test_comparison_keeps_feedback_and_evidence_out_of_baseline(self):
        self.record_edit()
        self.send.side_effect = [response({"results": [{"text": "Specific past fact"}]}),
                                 response({"text": "Distinct reflection"}), draft("Brief only"),
                                 draft("Verdict: Reframe | Existing coverage\n\nNew recommendation")]
        self.click("Compare with and without memory")
        cold, warm = [json.loads(call.args[0].data) for call in self.send.call_args_list[-2:]]
        self.assertEqual(cold["model"], warm["model"])
        for detail in ("5 tips for faster APIs", "Backend engineers", "Blog"):
            self.assertIn(detail, str(cold))
            self.assertIn(detail, str(warm))
        for detail in ("Specific past fact", "Distinct reflection", "Lead with a rollback decision",
                       "Original recommendation"):
            self.assertNotIn(detail, str(cold))
            self.assertIn(detail, str(warm))
        self.assertEqual(self.app.session_state["baseline"], "Brief only")
        self.assertIn("Reframe", [el.value for el in self.app.subheader])

    def test_no_comparison_when_recall_fails(self):
        self.start(BANK, MODEL)
        self.send.side_effect = [URLError("offline"), draft("Cold start")]
        self.click("Compare with and without memory")
        self.assertNotIn("baseline", self.app.session_state)
        self.assertIn("No Hindsight context", self.app.warning[0].value)
        self.assertEqual(self.send.call_count, 2)

    def test_different_routed_models_are_disclosed(self):
        self.start(BANK, MODEL)
        self.send.side_effect = [
            response({"results": [{"text": "History"}]}), response({"text": ""}),
            response({"model": "one", "choices": [{"message": {"content": "First"}}]}),
            response({"model": "two", "choices": [{"message": {"content": "Second"}}]}),
        ]
        self.click("Compare with and without memory")
        self.assertIn("different models", self.app.warning[0].value)
        self.assertIn("Review needed", [el.value for el in self.app.subheader])

    def test_empty_bank_does_not_turn_model_text_into_a_verdict(self):
        self.start(BANK, MODEL)
        self.send.side_effect = [response({"results": []}), response({"text": ""}),
                                 draft("Verdict: Publish | No evidence")]
        self.click("Compare with and without memory")
        self.assertEqual(self.send.call_count, 3)
        self.assertNotIn("baseline", self.app.session_state)
        self.assertIn("Cold start", [el.value for el in self.app.subheader])

    def test_failed_baseline_keeps_the_supported_result(self):
        self.start(BANK, MODEL)
        self.send.side_effect = [response({"results": [{"text": "Supported fact"}]}),
                                 TimeoutError(), TimeoutError(), draft("Verdict: Avoid | Repeat\n\nAlternative")]
        self.click("Compare with and without memory")
        self.assertIn("timed out", self.app.session_state["baseline"])
        self.assertIn("reflection failed", self.app.session_state["memory_status"])
        self.assertIn("Alternative", [el.value for el in self.app.markdown])
        self.assertIn("Avoid", [el.value for el in self.app.subheader])

    def test_unconfirmed_github_import_is_not_counted(self):
        self.start(BANK, GITHUB)
        self.app.checkbox[0].check()
        self.app.text_input(key="repository").set_value("example/repo")
        self.send.side_effect = [response({"success": False})]
        with patch("github_mcp.fetch_repository_context", return_value=(
                [{"source": "README.md", "content": "Hello"}], [])):
            self.submit_import()
        self.assertFalse(self.app.success)
        self.assertIn("did not confirm", self.app.error[0].value)

    def test_groq_uses_selected_key_and_model(self):
        self.start(MODEL, {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "fake-groq", "GROQ_MODEL": "demo"})
        self.send.side_effect = [draft("Groq draft")]
        self.recommend()
        request = self.send.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer fake-groq")
        self.assertEqual(json.loads(request.data)["model"], "demo")
        self.assertEqual(self.app.session_state["result"], "Groq draft")

    def test_selected_provider_requires_its_own_key(self):
        self.start(MODEL, {"LLM_PROVIDER": "groq"})
        self.recommend()
        self.assertTrue(any("Groq" in el.value and "Not configured" in el.value
                            for el in self.app.markdown))
        self.assertIn("Template mode", self.app.session_state["result"])
        self.send.assert_not_called()

    def test_connections_show_configuration_without_credentials_or_requests(self):
        self.start(BANK, MODEL, GITHUB)
        self.assertFalse(self.app.sidebar.markdown)
        self.assertNotIn("GitHub", self.app.radio[0].options)
        panel, = self.app.get("popover")
        self.assertIn("GitHub repository", [i.label for i in panel.text_input])
        content = " ".join(el.value for el in [*panel.markdown, *panel.caption, *panel.code])
        self.assertIn("Workspace connections", content)
        for name in ("Hindsight", "OpenRouter", "GitHub MCP"):
            self.assertIn(f"**{name}**  :green-badge[Configured]", content)
        for secret in ("fake-router-key", "fake-bank-key", "fake-github-key"):
            self.assertNotIn(secret, content)
        self.send.assert_not_called()

    def test_invalid_provider_is_reported(self):
        self.start(MODEL, {"LLM_PROVIDER": "typo"})
        self.recommend()
        self.assertIn("LLM_PROVIDER", self.app.session_state["result"])
        self.send.assert_not_called()

    def test_malformed_model_result(self):
        self.start(MODEL)
        self.send.side_effect = [response({"choices": None})]
        self.recommend()
        self.assertIn("Generation failed", self.app.session_state["result"])

    def test_recall_error_does_not_reuse_previous_history(self):
        self.start(BANK, MODEL)
        self.send.side_effect = [response({"results": [{"text": "Old fact"}]}),
                                 response({"text": "Old summary"}), draft("First"),
                                 URLError("unavailable"), draft("Second")]
        self.recommend()
        self.app.text_area[0].set_value("New topic")
        self.recommend()
        self.assertIn("unavailable", self.app.session_state["memory_status"])
        self.assertEqual(self.app.session_state["memories"], [])
        self.assertEqual(self.app.session_state["reflection"], "")
        self.assertNotIn(b"Old fact", self.send.call_args.args[0].data)
        self.assertNotIn(b"Old summary", self.send.call_args.args[0].data)

    def test_blank_note_is_rejected(self):
        self.start(BANK)
        self.app.text_area[1].set_value("   ")
        self.save()
        self.assertIn("evidence", self.app.error[0].value)
        self.send.assert_not_called()

    def test_feedback_requires_bank(self):
        self.start()
        self.app.text_area[1].set_value("Keep one example")
        self.save()
        self.assertIn("HINDSIGHT_BANK_ID", self.app.error[0].value)
        self.send.assert_not_called()

    def test_failed_save_does_not_show_success(self):
        self.start(BANK)
        self.app.text_area[1].set_value("Prefer a worked example")
        self.send.side_effect = URLError("offline")
        self.save()
        self.assertFalse(self.app.success)
        self.assertIn("offline", self.app.error[0].value)

    def test_retained_feedback_can_inform_next_draft(self):
        self.start(BANK, MODEL)
        self.app.text_area[0].set_value("Renewal planning")
        self.app.text_input(key="audience").set_value("Sales leads")
        self.app.selectbox[0].select("Newsletter")
        self.app.run()
        self.app.text_input(key=self.app.session_state["form_id"] + "_angle").set_value("Renewal handoff")
        self.app.selectbox(key=self.app.session_state["form_id"] + "_decision").select("Edited tone")
        self.app.text_area[1].set_value("Replace hype with a named owner")
        self.send.side_effect = [response({"success": True})]
        self.save()
        self.assertTrue(self.app.success)
        self.send.assert_called_once()
        request = self.send.call_args.args[0]
        self.assertEqual(request.full_url, "https://memory.invalid/v1/default/banks/demo/memories")
        item, = json.loads(request.data)["items"]
        self.assertIsNotNone(datetime.fromisoformat(item["timestamp"]).tzinfo)
        for term in ["Renewal handoff", "Sales leads", "Newsletter", "Edited tone",
                     "Replace hype with a named owner"]:
            self.assertIn(term, item["content"])
        self.send.side_effect = [response({"results": [{"text": item["content"]}]}),
                                 response({"text": "Use specific ownership"}), draft("Revised")]
        self.recommend()
        prompt = json.loads(self.send.call_args.args[0].data)["messages"][-1]["content"]
        self.assertIn("Replace hype with a named owner", prompt)
        self.assertIn("Use specific ownership", prompt)
        self.assertEqual(self.send.call_count, 4)

    def test_import_requires_confirmation(self):
        self.start(BANK, GITHUB)
        self.app.text_input(key="repository").set_value("example/repo")
        self.submit_import()
        self.assertIn("Confirm", self.app.error[0].value)
        self.send.assert_not_called()

    def record_edit(self):
        self.start(BANK, MODEL)
        self.send.side_effect = [response({"results": []}), response({"text": ""}),
                                 draft("Original recommendation"), response({"success": True})]
        self.recommend()
        self.app.selectbox(key=self.app.session_state["form_id"] + "_decision").select("Edited tone")
        self.app.text_area[1].set_value("Lead with a rollback decision")
        self.save()
        self.assertTrue(self.app.success)
        return json.loads(self.send.call_args.args[0].data)["items"][0]

    def revise(self, results, output="Updated recommendation"):
        self.send.side_effect = [response({"results": results}), response({"text": "Summary"}),
                                 draft(output)]
        self.click("Revise with feedback")
        return json.loads(self.send.call_args.args[0].data)["messages"][-1]["content"]

    def test_feedback_match_beyond_cutoff_and_comparison(self):
        item = self.record_edit()
        self.assertIn("Performance outcome: unknown", item["content"])
        results = [{"text": f"Adjacent fact {i}"} for i in range(30)]
        results.append({"text": "Start with rollback", "document_id": item["document_id"]})
        prompt = self.revise(results)
        self.assertIn("Original recommendation", prompt)
        self.assertIn("Start with rollback", prompt)
        self.assertIn("Lead with a rollback decision", prompt)
        self.assertEqual(len(self.app.session_state["memories"]), 16)
        self.assertIn("Hindsight recalled", self.app.success[0].value)
        visible = [e.value for e in self.app.markdown]
        self.assertIn("Original recommendation", visible)
        self.assertIn("Updated recommendation", visible)
        self.assertEqual(self.send.call_count, 7)

    def test_similar_text_does_not_prove_recall(self):
        self.record_edit()
        prompt = self.revise([{"text": "Lead with a rollback decision", "document_id": "other"}])
        self.assertIn("Lead with a rollback decision", prompt)
        self.assertIn("from this session", self.app.info[0].value)
        self.assertFalse(self.app.success)

    def test_other_audience_does_not_get_session_notes(self):
        self.record_edit()
        self.app.text_input(key="audience").set_value("Engineering managers")
        self.app.run()
        self.assertNotIn("result", self.app.session_state)
        self.assertNotIn("Revise with feedback", [b.label for b in self.app.button])
        self.assertEqual(self.app.text_area[1].value, "")
        self.send.side_effect = [response({"results": []}), response({"text": ""}), draft("New")]
        self.recommend()
        self.assertNotIn(b"rollback decision", self.send.call_args.args[0].data)

    def test_retry_preserves_event_id_and_saves_once(self):
        self.start(BANK)
        self.app.text_area[1].set_value("Keep the worked example")
        self.send.side_effect = [response({"success": False}), response({"success": True})]
        self.save()
        self.assertFalse(self.app.success)
        self.assertFalse(self.app.session_state["feedback_history"])
        self.save()
        self.assertEqual(self.send.call_args_list[0].args[0].data, self.send.call_args_list[1].args[0].data)
        self.assertEqual(len(next(iter(self.app.session_state["feedback_history"].values()))), 1)

    def test_new_outcome_keeps_previous_decision_and_latest_draft(self):
        edit = self.record_edit()
        self.revise([])
        self.app.selectbox(key=self.app.session_state["form_id"] + "_decision").select("Published — low")
        self.app.text_area[1].set_value("Two replies in seven days")
        self.send.side_effect = [response({"success": True})]
        self.save()
        outcome = json.loads(self.send.call_args.args[0].data)["items"][0]
        self.assertNotEqual(edit["document_id"], outcome["document_id"])
        self.assertIn("Performance outcome: low", outcome["content"])
        prompt = self.revise([], "Third draft")
        self.assertIn("Updated recommendation", prompt)
        self.assertIn("Two replies in seven days", prompt)
        self.assertIn("Lead with a rollback decision", prompt)
        self.assertNotIn("Original recommendation", prompt)

    def test_import_rejects_invalid_slug(self):
        self.start(BANK, GITHUB)
        self.app.checkbox[0].check()
        self.app.text_input(key="repository").set_value("owner/repo/extra")
        self.submit_import()
        self.assertIn("owner/name", self.app.error[0].value)
        self.send.assert_not_called()

    @patch("github_mcp.fetch_repository_context")
    def test_import_sends_only_selected_content(self, fetch):
        fetch.return_value = ([{"source": "README.md", "content": "Release guide"}], [])
        self.start(BANK, GITHUB)
        self.app.checkbox[0].check()
        self.app.text_input(key="repository").set_value("example/repo")
        self.app.multiselect[0].set_value(["README"])
        self.send.side_effect = [response({"success": True})]
        self.submit_import()
        self.assertEqual(fetch.call_args.args, ("fake-github-key", "example", "repo", ["README"]))
        self.send.assert_called_once()
        request = self.send.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer fake-bank-key")
        self.assertNotIn(b"fake-github-key", request.data)
        self.assertIn(b"Release guide", request.data)
        self.assertIn("Imported 1", self.app.success[0].value)
