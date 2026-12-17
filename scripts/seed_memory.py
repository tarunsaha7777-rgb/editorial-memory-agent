"""Seed synthetic editorial episodes into a Hindsight memory bank."""

import argparse
import json
import os
from pathlib import Path
from datetime import datetime
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "campaign_history.jsonl"
ENV_PATH = ROOT / ".env"
ORIGINAL_IDS = {
    "api-latency-basics-01", "api-latency-basics-02",
    "api-production-postmortem-01", "voice-review-01",
}


def load_local_env() -> None:
    if not ENV_PATH.exists():
        return
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        value = value.strip().strip("\"'")
        if value and not os.environ.get(name):
            os.environ[name] = value


def render_episode(episode: dict) -> str:
    tags = ", ".join(episode.get("tags", [])) or "none"
    return (
        f"Editorial episode {episode['id']}, recorded {episode['recorded_at']}. "
        f"Status: {episode['status']}. For {episode['audience']} on "
        f"{episode['channel']}, the topic was {episode['topic']}, framed as "
        f"{episode['angle']}. Goal: {episode.get('goal', 'not recorded')}. "
        f"Outcome: {episode.get('outcome', 'unknown')}. Evidence: "
        f"{episode.get('evidence', 'not recorded')}. Editorial feedback: "
        f"{episode.get('feedback', 'none recorded')}. Tags: {tags}."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expansion-only", action="store_true",
                        help="Skip the four episodes already loaded by the original demo.")
    args = parser.parse_args()
    load_local_env()
    api_key = os.environ.get("HINDSIGHT_API_KEY")
    bank_id = os.environ.get("HINDSIGHT_BANK_ID")
    if not api_key or not bank_id:
        raise SystemExit("Set HINDSIGHT_API_KEY and HINDSIGHT_BANK_ID first.")

    base_url = os.environ.get("HINDSIGHT_BASE_URL", "https://api.hindsight.ai").rstrip("/")
    with DATA_PATH.open(encoding="utf-8") as source:
        episodes = [json.loads(line) for line in source if line.strip()]

    if args.expansion_only:
        episodes = [episode for episode in episodes if episode["id"] not in ORIGINAL_IDS]
    for episode in episodes:
        encoded_bank = urllib.parse.quote(bank_id, safe="")
        payload = {"items": [{
            "document_id": f"editorial-demo-{episode['id']}",
            "content": render_episode(episode),
            "timestamp": datetime.fromisoformat(episode["recorded_at"].replace("Z", "+00:00")).isoformat(),
            "context": (f"Synthetic demo data; source_id={episode['id']}; channel={episode['channel']}; "
                        f"tags={','.join(episode.get('tags', []))}"),
        }]}
        request = urllib.request.Request(
            f"{base_url}/v1/default/banks/{encoded_bank}/memories",
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=45):
            pass
        print(f"Retained {episode['id']}")


if __name__ == "__main__":
    main()
