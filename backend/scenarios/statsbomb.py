"""Download StatsBomb open data once, then read it from backend/scenarios/cache/."""
import json
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
CACHE = Path(__file__).parent / "cache"
WORLD_CUP_2022 = "matches/43/106"


def fetch(path):
    """fetch("events/3869685") -> parsed JSON."""
    local = CACHE / f"{path}.json"
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"{BASE_URL}/{path}.json", timeout=60) as response:
            body = response.read()
        json.loads(body)  # never cache a broken download
        local.write_bytes(body)
    return json.loads(local.read_text(encoding="utf-8"))


def load_match(match_id):
    """-> (events, {event id: list of visible players})"""
    events = fetch(f"events/{match_id}")
    try:
        frames = fetch(f"three-sixty/{match_id}")
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        frames = []  # not every match has 360 data
    return events, {f["event_uuid"]: f["freeze_frame"] for f in frames}


def match_title(match_id):
    for m in fetch(WORLD_CUP_2022):
        if m["match_id"] == match_id:
            return (f'{m["home_team"]["home_team_name"]} {m["home_score"]}-{m["away_score"]} '
                    f'{m["away_team"]["away_team_name"]}, 2022 World Cup {m["competition_stage"]["name"]}')
    return f"StatsBomb match {match_id}"


def seconds(event):
    """Event time in seconds since the start of its half."""
    h, m, s = event["timestamp"].split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)
