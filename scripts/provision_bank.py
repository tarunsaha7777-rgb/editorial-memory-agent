"""Provision one dedicated bank for a verified Supabase workspace UUID."""
import argparse
import json
import os
import subprocess
import urllib.request
from urllib.parse import quote
from uuid import UUID

from scripts.seed_memory import ROOT, load_local_env


def request(key, path, method="GET", body=None):
    req = urllib.request.Request("https://api.hindsight.ai/v1/" + path,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method=method, data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read() or b"{}")


def provision(space, parent):
    if not parent or parent == os.getenv("HINDSIGHT_API_KEY"):
        raise ValueError("A separate HINDSIGHT_PROVISIONING_KEY is required.")
    bank = "editorial-" + space.hex
    name = "HINDSIGHT_SPACE_KEY_" + space.hex
    project = json.loads((ROOT / ".vercel/project.json").read_text())
    if project["projectId"] != "prj_CXrQAMtcBeYdwQPzM5T7EzSFjgOb":
        raise ValueError("Wrong Vercel project.")
    request(parent, "api-keys/scoped")
    request(parent, "default/banks/" + bank, "PUT", {})
    child = request(parent, "api-keys/scoped", "POST", {
        "name": bank, "allowed_bank_ids": [bank], "expires_in_days": 365})
    try:
        if child.get("allowed_bank_ids") != [bank] or not child.get("key"):
            raise ValueError("Unexpected child key scope.")
        visible = request(child["key"], "default/banks")
        if visible.get("total") != 1 or visible["banks"][0]["bank_id"] != bank:
            raise ValueError("Bank isolation check failed.")
        subprocess.run(["npx", "--yes", "vercel@69.5.0", "env", "add", name,
                        "production", "--sensitive"], cwd=ROOT, input=child["key"],
                       text=True, check=True)
    except Exception:
        request(parent, "api-keys/scoped/" + quote(child["id"], safe=""), "DELETE")
        raise
    print("Scoped key installed for", bank, "expires", child.get("expires_at"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=UUID)
    args = parser.parse_args()
    load_local_env()
    provision(args.workspace, os.getenv("HINDSIGHT_PROVISIONING_KEY"))
