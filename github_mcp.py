"""Small read-only client for GitHub's hosted Streamable HTTP MCP server."""

import json
import urllib.error
import urllib.request


class GitHubMCPError(RuntimeError):
    pass


def _post(url, token, payload, session_id=None, protocol_version=None):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "X-MCP-Toolsets": "repos,issues",
        "X-MCP-Readonly": "true",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    if protocol_version:
        headers["MCP-Protocol-Version"] = protocol_version

    request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            body = response.read().decode("utf-8", errors="replace")
            new_session_id = response.headers.get("Mcp-Session-Id") or session_id
    except urllib.error.HTTPError as exc:
        # A proxy or server can echo request credentials in its error body.
        exc.close()
        raise GitHubMCPError(f"GitHub MCP returned HTTP {exc.code}.") from None
    except TimeoutError:
        raise GitHubMCPError("GitHub MCP timed out. Retry the import.") from None
    except urllib.error.URLError as exc:
        raise GitHubMCPError(f"Could not reach GitHub MCP: {exc.reason}") from None

    if not body.strip():
        return {}, new_session_id
    if "text/event-stream" in response.headers.get("Content-Type", ""):
        data_lines = [line[5:].strip() for line in body.splitlines() if line.startswith("data:")]
        body = "\n".join(data_lines)
    try:
        return json.loads(body), new_session_id
    except json.JSONDecodeError as exc:
        raise GitHubMCPError("GitHub MCP returned an unreadable response.") from exc


def _result_text(result):
    if result.get("isError"):
        messages = [item.get("text", "") for item in result.get("content", []) if item.get("type") == "text"]
        raise GitHubMCPError("GitHub MCP tool failed: " + (" ".join(messages) or "unknown tool error"))

    parts = []
    for item in result.get("content", []):
        if item.get("type") == "text" and item.get("text"):
            parts.append(item["text"])
        elif item.get("type") == "resource":
            resource = item.get("resource", {})
            if resource.get("text"):
                parts.append(resource["text"])
    structured = result.get("structuredContent")
    if structured:
        parts.append(json.dumps(structured, ensure_ascii=False))
    return "\n\n".join(parts).strip()


def fetch_repository_context(token, owner, repo, sources, server_url="https://api.githubcopilot.com/mcp/"):
    """Fetch selected read-only repository context through GitHub's official MCP server."""
    if not token:
        raise GitHubMCPError("Set GITHUB_PERSONAL_ACCESS_TOKEN to connect GitHub MCP.")

    protocol_version = "2025-06-18"
    initialize, session_id = _post(server_url, token, {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": protocol_version,
            "capabilities": {},
            "clientInfo": {"name": "editorial-memory", "version": "0.1.0"},
        },
    })
    if initialize.get("error"):
        raise GitHubMCPError(f"GitHub MCP initialization failed: {initialize['error'].get('message', 'unknown error')}")

    _post(server_url, token, {"jsonrpc": "2.0", "method": "notifications/initialized"}, session_id, protocol_version)
    listing, session_id = _post(server_url, token, {
        "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {},
    }, session_id, protocol_version)
    if listing.get("error"):
        raise GitHubMCPError(f"Could not list GitHub MCP tools: {listing['error'].get('message', 'unknown error')}")

    available = {tool["name"] for tool in listing.get("result", {}).get("tools", [])}
    calls = []
    if "README" in sources:
        calls.append(("README.md", "get_file_contents", {"owner": owner, "repo": repo, "path": "README.md"}))
    if "Latest release" in sources:
        calls.append(("Latest release", "get_latest_release", {"owner": owner, "repo": repo}))
    if "Open issues" in sources:
        calls.append(("Open issues", "list_issues", {"owner": owner, "repo": repo, "state": "OPEN", "perPage": 10}))

    fetched = []
    errors = []
    request_id = 3
    for label, tool_name, arguments in calls:
        if tool_name not in available:
            errors.append(f"{label}: this GitHub MCP server did not advertise `{tool_name}`.")
            continue
        response, session_id = _post(server_url, token, {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }, session_id, protocol_version)
        request_id += 1
        if response.get("error"):
            errors.append(f"{label}: {response['error'].get('message', 'MCP call failed')}.")
            continue
        try:
            text = _result_text(response.get("result", {}))
            if text:
                fetched.append({"source": label, "content": text})
            else:
                errors.append(f"{label}: no content returned.")
        except GitHubMCPError as exc:
            errors.append(f"{label}: {exc}")

    return fetched, errors
