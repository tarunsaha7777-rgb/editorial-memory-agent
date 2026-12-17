"""Offline checks of the GitHub MCP transport and selected read-only tools."""

import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from github_mcp import GitHubMCPError, fetch_repository_context


def reply(payload=None, session=None, event=False):
    body = json.dumps(payload) if payload is not None else ""
    if event:
        body = f"event: message\ndata: {body}\n\n"
    stream = io.BytesIO(body.encode())
    stream.headers = {"Content-Type": "text/event-stream" if event else "application/json"}
    if session:
        stream.headers["Mcp-Session-Id"] = session
    return stream


def handshake(*tools):
    return [reply({"result": {}}, session="session-1"), reply(),
            reply({"result": {"tools": [{"name": name} for name in tools]}})]


class GitHubImport(unittest.TestCase):
    def setUp(self):
        network = patch("urllib.request.urlopen")
        self.send = network.start()
        self.addCleanup(network.stop)

    def fetch(self, sources, token="fake-token"):
        return fetch_repository_context(token, "org", "repo", sources)

    def test_missing_token_prevents_requests(self):
        with self.assertRaises(GitHubMCPError):
            self.fetch(["README"], token="")
        self.send.assert_not_called()

    def test_read_only_handshake_and_selected_tool(self):
        self.send.side_effect = handshake("list_issues", "get_file_contents") + [
            reply({"result": {"content": [{"type": "text", "text": "Issue title"}]}}, event=True)]
        fetched, errors = self.fetch(["Open issues"])
        self.assertEqual(fetched, [{"source": "Open issues", "content": "Issue title"}])
        self.assertFalse(errors)
        requests = [c.args[0] for c in self.send.call_args_list]
        bodies = [json.loads(req.data) for req in requests]
        self.assertEqual([b["method"] for b in bodies],
                         ["initialize", "notifications/initialized", "tools/list", "tools/call"])
        self.assertEqual(bodies[-1]["params"], {"name": "list_issues", "arguments": {
            "owner": "org", "repo": "repo", "state": "OPEN", "perPage": 10}})
        for i, request in enumerate(requests):
            headers = {name.lower(): value for name, value in request.header_items()}
            self.assertEqual(headers["x-mcp-readonly"], "true")
            self.assertEqual(headers["x-mcp-toolsets"], "repos,issues")
            self.assertEqual(headers["authorization"], "Bearer fake-token")
            if i:
                self.assertEqual(headers["mcp-session-id"], "session-1")
                self.assertEqual(headers["mcp-protocol-version"], bodies[0]["params"]["protocolVersion"])

    def test_unavailable_tool_does_not_discard_readme(self):
        self.send.side_effect = handshake("get_file_contents") + [
            reply({"result": {"content": [{"type": "resource", "resource": {"text": "Guide"}}]}})]
        fetched, errors = self.fetch(["README", "Latest release"])
        self.assertEqual(fetched, [{"source": "README.md", "content": "Guide"}])
        self.assertIn("get_latest_release", errors[0])
        self.assertEqual(self.send.call_count, 4)

    def test_tool_failure_is_not_imported_as_content(self):
        self.send.side_effect = handshake("get_latest_release", "list_issues") + [
            reply({"result": {"isError": True, "content": [{"type": "text", "text": "No releases"}]}}),
            reply({"result": {"structuredContent": {"title": "Sample issue"}}})]
        fetched, errors = self.fetch(["Latest release", "Open issues"])
        self.assertEqual(len(fetched), 1)
        self.assertEqual(json.loads(fetched[0]["content"]), {"title": "Sample issue"})
        self.assertIn("No releases", errors[0])

    def test_timeout_is_reported_as_import_error(self):
        self.send.side_effect = TimeoutError()
        with self.assertRaisesRegex(GitHubMCPError, "timed out"):
            self.fetch(["README"])

    def test_error_page_cannot_echo_credentials(self):
        self.send.side_effect = HTTPError("https://example.invalid", 401, "Unauthorized", {},
                                          io.BytesIO(b"Rejected Bearer fake-token"))
        with self.assertRaisesRegex(GitHubMCPError, "401") as caught:
            self.fetch(["README"])
        self.assertNotIn("fake-token", str(caught.exception))

    def test_invalid_json_is_reported(self):
        stream = reply()
        stream.write(b"invalid")
        stream.seek(0)
        self.send.return_value = stream
        with self.assertRaisesRegex(GitHubMCPError, "unreadable"):
            self.fetch(["README"])
