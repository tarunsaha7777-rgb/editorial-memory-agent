"""Offline checks for the demo data, seed requests and Streamlit workflow."""

import io
import json
import os
import re
import unittest
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from streamlit.testing.v1 import AppTest

from scripts import seed_memory as seed


ROWS = [json.loads(line) for line in seed.DATA_PATH.read_text(encoding="utf-8").splitlines()]
BY_ID = {row["id"]: row for row in ROWS}
CONFIG = {
    "USERPROFILE": str(Path.home()),
    "HINDSIGHT_API_KEY": "test-only", "HINDSIGHT_BANK_ID": "test/bank",
    "HINDSIGHT_BASE_URL": "https://memory.invalid", "LLM_PROVIDER": "openrouter",
    "OPENROUTER_API_KEY": "test-only", "OPENROUTER_MODEL": "test-model",
}


class CampaignHistory(unittest.TestCase):
    def test_schema_and_dates(self):
        self.assertEqual(len(ROWS), 40)
        self.assertEqual(len(BY_ID), len(ROWS))
        self.assertTrue(seed.ORIGINAL_IDS <= BY_ID.keys())
        for row in ROWS:
            with self.subTest(episode=row["id"]):
                for field in "id topic angle audience channel goal feedback evidence".split():
                    self.assertTrue(row[field].strip())
                self.assertIn("synthetic", row["evidence"].lower())
                self.assertIsInstance(row["tags"], list)
                self.assertTrue(row["tags"])
                self.assertIsNotNone(datetime.fromisoformat(
                    row["recorded_at"].replace("Z", "+00:00")).utcoffset())

    def test_only_published_pieces_have_results(self):
        self.assertEqual(Counter(r["status"] for r in ROWS),
                         {"published": 27, "reviewed": 7, "planned": 6})
        for row in ROWS:
            allowed = {"low", "average", "strong"} if row["status"] == "published" else {"unknown"}
            self.assertIn(row["outcome"], allowed, row["id"])

    def test_quantitative_examples(self):
        measured = [r for r in ROWS if r["status"] == "published" and r["id"] not in seed.ORIGINAL_IDS]
        self.assertEqual(len(measured), 24)
        for row in measured:
            with self.subTest(episode=row["id"]):
                match = re.fullmatch(
                    r"Synthetic first 7 days: (\d+) (.+) vs (\d+) median for the prior 5 pieces "
                    r"for this audience on (.+)\.", row["evidence"])
                self.assertIsNotNone(match)
                value, metric, median, channel = match.groups()
                self.assertEqual(row["goal"], "Increase " + metric)
                self.assertEqual(row["channel"], channel)
                ratio = int(value) / int(median)
                label = "strong" if ratio > 1.25 else "low" if ratio < 0.75 else "average"
                self.assertEqual(row["outcome"], label)

    def test_demo_comparisons(self):
        for group in ("api-tail", "cloud-spend", "trial-activation", "sales-discovery",
                      "pricing", "retention"):
            series = [BY_ID[f"{group}-{i:02}"] for i in range(1, 7)]
            self.assertEqual(series, sorted(series, key=lambda r: r["recorded_at"]))
            self.assertEqual(series[2]["angle"], series[3]["angle"])
            self.assertNotEqual(series[2]["audience"], series[3]["audience"])
            self.assertNotEqual(series[2]["channel"], series[3]["channel"])
            self.assertEqual(series[1]["status"], "reviewed")
            self.assertEqual(series[5]["status"], "planned")

    def seed_requests(self, *flags):
        with patch.dict(os.environ, CONFIG, clear=True), patch.object(seed, "load_local_env"), \
                patch("sys.argv", ["seed_memory.py", *flags]), redirect_stdout(io.StringIO()), \
                patch("urllib.request.urlopen") as send:
            seed.main()
            requests = [call.args[0] for call in send.call_args_list]
        for request in requests:
            self.assertEqual(request.full_url, "https://memory.invalid/v1/default/banks/test%2Fbank/memories")
        return [json.loads(request.data)["items"][0] for request in requests]

    def test_full_import(self):
        items = self.seed_requests()
        self.assertEqual(len(items), len(ROWS))
        for item, row in zip(items, ROWS):
            self.assertEqual(item["document_id"], "editorial-demo-" + row["id"])
            self.assertIn("source_id=" + row["id"], item["context"])
            self.assertEqual(item["timestamp"], row["recorded_at"].replace("Z", "+00:00"))
            for field in ("status", "audience", "angle", "channel", "outcome", "evidence", "feedback"):
                self.assertIn(row[field], item["content"])

    def test_expansion_skips_legacy_and_reuses_ids(self):
        items = self.seed_requests("--expansion-only")
        self.assertEqual(len(items), 36)
        self.assertEqual({item["document_id"] for item in items},
                         {"editorial-demo-" + key for key in BY_ID.keys() - seed.ORIGINAL_IDS})
        self.assertEqual(items, self.seed_requests("--expansion-only"))


class HistoryWorkflow(unittest.TestCase):
    def run_brief(self, recall, reflect, draft="Draft"):
        calls = []

        def send(request, **kwargs):
            calls.append((request.full_url, json.loads(request.data)))
            model = draft if isinstance(draft, Exception) else {"choices": [{"message": {"content": draft}}]}
            response = [recall, reflect, model][len(calls)-1]
            if isinstance(response, Exception):
                raise response
            return io.BytesIO(json.dumps(response).encode())

        with patch.dict(os.environ, CONFIG, clear=True), patch("urllib.request.urlopen", side_effect=send):
            app = AppTest.from_string((seed.ROOT / "app.py").read_text(encoding="utf-8")).run()
            app.text_area[0].set_value("How to improve customer retention")
            app.text_input(key="audience").set_value("Sales leads")
            app.selectbox[0].select("Newsletter")
            next(b for b in app.button if b.label == "Check history and recommend").click().run()
            self.assertFalse(app.exception)
        return app.session_state, calls

    def test_retention_evidence_reaches_draft(self):
        results = [{"text": seed.render_episode(BY_ID[key])}
                   for key in ("retention-04", "retention-05", "retention-06")]
        state, calls = self.run_brief({"results": results}, {"text": "Compare replies"})
        self.assertEqual(len(calls), 3)
        self.assertTrue(calls[0][0].endswith("/memories/recall"))
        self.assertTrue(calls[1][0].endswith("/reflect"))
        self.assertEqual(calls[2][0], "https://openrouter.ai/api/v1/chat/completions")
        for term in ("customer retention", "Sales leads", "Newsletter"):
            self.assertIn(term, calls[0][1]["query"])
            self.assertIn(term, str(calls[1][1]))
        prompt = calls[2][1]["messages"][-1]["content"]
        for term in ("12 replies", "3 replies", "Status: planned", "Outcome: unknown", "Compare replies"):
            self.assertIn(term, prompt)
        self.assertEqual(state["result"], "Draft")

    def test_empty_history(self):
        state, _ = self.run_brief({"results": []}, {"text": ""})
        self.assertEqual(state["memories"], [])
        self.assertEqual(state["reflection"], "")
        self.assertIn("cold-start", state["memory_status"])

    def test_duplicate_and_blank_facts_do_not_crowd_out_evidence(self):
        facts = [{"text": "  Fact 0 "}, {"text": ""}, {"text": "FACT 0"}]
        facts.extend({"text": f"Fact {i}"} for i in range(1, 130))
        state, calls = self.run_brief({"results": facts}, {"text": "Summary"})
        self.assertEqual(state["memories"], [f"Fact {i}" for i in range(16)])
        self.assertNotIn("Fact 16", str(calls[-1][1]))

    def test_timeout_preserves_history(self):
        state, _ = self.run_brief({"results": [{"text": "Saved episode"}]}, TimeoutError())
        self.assertIn("reflection failed", state["memory_status"])
        self.assertEqual(state["memories"], ["Saved episode"])

    def test_fresh_session_keeps_split_feedback_instructions(self):
        doc = "editorial-feedback-example"
        facts = [{"text": f"Adjacent example {i}"} for i in range(25)]
        facts[8] = {"text": "Review of the renewal decision tree", "document_id": doc}
        facts.append({"text": "Use Find, Confirm, Escalate", "document_id": doc})
        facts.append({"text": "Unrelated note", "document_id": "editorial-feedback-other"})
        state, calls = self.run_brief({"results": facts}, {"text": "Summary"})
        self.assertEqual(len(state["memories"]), 16)
        prompt = calls[-1][1]["messages"][-1]["content"]
        self.assertIn("Use Find, Confirm, Escalate", prompt)
        self.assertNotIn("Unrelated note", prompt)

    def test_campaign_metrics_keep_their_document_ids(self):
        facts = [{"document_id": "editorial-demo-trial-activation-03", "text": "19 saves per 1k"},
                 {"document_id": "editorial-demo-trial-activation-01", "text": "3 saves per 1k"},
                 {"document_id": "other-private-id", "text": "Editorial review"}]
        _, calls = self.run_brief({"results": facts}, {"text": "Summary"})
        prompt = calls[-1][1]["messages"][-1]["content"]
        self.assertIn("Source trial-activation-03 (synthetic): 19 saves", prompt)
        self.assertIn("Source trial-activation-01 (synthetic): 3 saves", prompt)
        self.assertNotIn("other-private-id", prompt)

    def test_model_timeout_preserves_history_and_reflection(self):
        state, _ = self.run_brief({"results": [{"text": "Saved episode"}]},
                                  {"text": "Summary"}, TimeoutError())
        self.assertIn("timed out", state["result"])
        self.assertEqual(state["memories"], ["Saved episode"])
        self.assertEqual(state["reflection"], "Summary")

    def test_empty_model_output_is_visible(self):
        state, _ = self.run_brief({"results": []}, {"text": ""}, None)
        self.assertIn("empty model response", state["result"])

    def test_partial_failure(self):
        state, calls = self.run_brief({"results": [{"text": "Saved episode"}]}, URLError("offline"))
        self.assertEqual(state["memories"], ["Saved episode"])
        self.assertIn("Saved episode", str(calls[-1][1]))
        self.assertNotIn("cold-start", state["memory_status"].lower())


if __name__ == "__main__":
    unittest.main()
