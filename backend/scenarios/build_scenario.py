"""Turn a StatsBomb event into a scenario JSON (shared contract, section 3).

python -m backend.scenarios.build_scenario --moment messi_gvardiol
python -m backend.scenarios.build_scenario --match-id 3869685 --list-goals
python -m backend.scenarios.build_scenario --match-id 3869685 --event-id <id or index>
"""
import argparse
import json
from pathlib import Path

import numpy as np

from backend.scenarios.moments import MOMENTS
from backend.scenarios.statsbomb import load_match, match_title, seconds

DATA = Path(__file__).parent / "data"
LENGTH, WIDTH, FPS = 120, 80, 10
LEAD_IN = 8.0    # seconds shown before the event, for any event without its own settings
POST_ROLL = 2.0  # keep listening after the pro finishes, so a late player still scores
MAX_SPEED = 10.0  # yards per second, about the fastest a player can sprint
# Players the camera can't see follow the play at a fraction of the ball's movement.
DRIFT = np.array([0.5, 0.3])


def flip(point):
    return LENGTH - point[0], WIDTH - point[1]


class Track:
    """One player's known positions over time."""

    def __init__(self, team):
        self.team, self.name, self.keeper, self.points = team, None, False, {}

    def gap(self, t, xy):
        """How far the player must have moved beyond what sprinting allows (<= 0 is possible)."""
        last = max(self.points)
        distance = np.hypot(*np.subtract(self.points[last], xy))
        return distance, distance - 3 - MAX_SPEED * abs(t - last)


def observations(events, frames, attack, anchors, target):
    """Every known player position, as (time, [(team, xy, name, keeper), ...])."""
    out = [(t, [("attack", (x, y), target, False)]) for t, x, y in anchors]
    for e in events:
        if "location" not in e or "player" not in e:
            continue
        t, name = seconds(e), e["player"]["name"]
        mine = e["team"]["name"] == attack
        team, other = ("attack", "defend") if mine else ("defend", "attack")
        turn = (lambda p: tuple(p[:2])) if mine else flip
        keeper = e.get("position", {}).get("name") == "Goalkeeper"
        people = [(team, turn(e["location"]), name, keeper)]
        seen = frames.get(e["id"], [])
        # For duels the snapshot can be stored from the opponent's side. Use it only
        # when its main player ("actor") stands where the event says.
        if any(p["actor"] and np.hypot(*np.subtract(p["location"], e["location"][:2])) < 1 for p in seen):
            people += [(team if p["teammate"] else other, turn(p["location"]), None, p["keeper"])
                       for p in seen if not p["actor"]]
        out.append((t, people))
        if e["type"]["name"] == "Carry":
            out.append((t + e["duration"], [(team, turn(e["carry"]["end_location"]), name, keeper)]))
    return sorted(out, key=lambda o: o[0])


def track_players(observed):
    """Snapshots don't say who is who, so link each dot to the nearest possible player."""
    tracks = []
    for t, people in observed:
        free, todo = list(tracks), []

        def assign(track, person):
            _, xy, name, keeper = person
            track.points[t] = xy
            track.name, track.keeper = track.name or name, track.keeper or keeper
            free.remove(track)

        for person in people:  # people we can already identify go first
            known = [k for k in free if k.team == person[0] and
                     ((person[2] and k.name == person[2]) or (person[3] and k.keeper))]
            if known:
                assign(known[0], person)
            else:
                todo.append(person)
        pairs = []
        for i, person in enumerate(todo):
            for track in free:
                if track.team != person[0] or track.keeper != person[3] or (track.name and person[2]):
                    continue
                distance, excess = track.gap(t, person[1])
                if excess <= 0:
                    pairs.append((distance, i, track))
        done = set()
        for _, i, track in sorted(pairs, key=lambda p: p[:2]):  # closest pairs first
            if i not in done and track in free:
                assign(track, todo[i])
                done.add(i)
        for i, person in enumerate(todo):
            if i not in done and sum(k.team == person[0] for k in tracks) < 11:
                track = Track(person[0])
                tracks.append(track)
                free.append(track)
                assign(track, person)
    return tracks


def ball_path(events, attack, anchors):
    points = {t: (x, y) for t, x, y in anchors}
    for e in events:
        kind = e["type"]["name"]
        if kind not in ("Pass", "Carry", "Shot"):
            continue
        turn = (lambda p: tuple(p[:2])) if e["team"]["name"] == attack else flip
        points[seconds(e)] = turn(e["location"])
        points[seconds(e) + e["duration"]] = turn(e[kind.lower()]["end_location"])
    return points


def at_times(points, times):
    """Straight-line interpolation between known positions -> array (n, 2)."""
    known = sorted(points)
    xy = np.array([points[k] for k in known], float)
    return np.column_stack([np.interp(times, known, xy[:, i]) for i in (0, 1)])


def player_path(track, times, ball, is_target):
    # Snapshots 0.1 s apart can disagree by 2 yards (camera noise), so average over 0.8 s.
    path = np.mean([at_times(track.points, times + d) for d in np.linspace(-0.4, 0.4, 9)], axis=0)
    if is_target or track.keeper:
        return path
    # Outside the time we saw this player, drift with the (smoothed) ball.
    def smooth(ts):
        return np.mean([at_times(ball, np.asarray(ts) + d) for d in np.linspace(-1.5, 1.5, 13)], axis=0)
    seen = np.clip(times, min(track.points), max(track.points))
    path = path + DRIFT * (smooth(times) - smooth(seen))
    return np.clip(path, 0, [LENGTH, WIDTH])


def auto_pro_actions(events, target):
    """Best guess for events without hand-written actions."""
    out = []
    for e in events:
        kind = e["type"]["name"]
        if e.get("player", {}).get("name") != target:
            continue
        detail = e.get(kind.lower().rstrip("*"), {})
        part = detail.get("body_part", {}).get("name", "Right Foot")
        action = {"Ball Receipt*": "touch", "Dribble": "turn"}.get(kind)
        if kind == "Ball Receipt*" and e.get("ball_receipt", {}).get("outcome"):
            continue  # he never got the ball
        if kind == "Shot" and "Foot" in part:
            action = "volley" if "Volley" in detail["technique"]["name"] else "ground_shot"
        if action:
            out.append({"at": seconds(e), "action": action, "foot": part[0] if "Foot" in part else "R"})
    # A first-time shot is logged as receipt + shot at the same moment: keep only the shot.
    shots = [a["at"] for a in out if a["action"] in ("volley", "ground_shot")]
    return [a for a in out if a["action"] != "touch" or all(abs(a["at"] - s) > 0.3 for s in shots)]


def build(match_id, event_id, scenario_id=None, settings=None):
    settings = settings or {}
    events, frames = load_match(match_id)
    event = next((e for e in events if str(event_id) in (e["id"], str(e["index"]))), None)
    if event is None or "player" not in event or "location" not in event:
        raise SystemExit(f"Event {event_id} in match {match_id} does not exist or has no player/location")
    attack, target = event["team"]["name"], settings.get("target", event["player"]["name"])
    end = seconds(event) + (event.get("duration") or 0)
    start = settings.get("start", max(0.0, seconds(event) - LEAD_IN))
    anchors = settings.get("anchors", [])
    nearby = [e for e in events if e["period"] == event["period"]
              and start - 5 <= seconds(e) <= end + 0.05 and e["index"] <= event["index"] + 1]

    tracks = track_players(observations(nearby, frames, attack, anchors, target))
    tracks.sort(key=lambda k: (k.team, k.name != target))  # target becomes a1
    ball = ball_path(nearby, attack, anchors)
    count = round((end + POST_ROLL - start) * FPS) + 1
    times = start + np.arange(count) / FPS
    shown = np.minimum(times, end)  # freeze the picture once the moment is over
    ball_xy = at_times(ball, shown)
    people, number = [], {"attack": 0, "defend": 0}
    for track in tracks:
        number[track.team] += 1
        people.append((f"{track.team[0]}{number[track.team]}", track,
                       player_path(track, shown, ball, track.name == target)))

    frames_out = []
    for i in range(count):
        players = [{"id": pid, "team": k.team, "x": round(float(xy[i, 0]), 1), "y": round(float(xy[i, 1]), 1),
                    "is_target": k.name == target} for pid, k, xy in people]
        frames_out.append({"t": round(i / FPS, 1), "ball": [round(float(v), 1) for v in ball_xy[i]],
                           "players": players})
    actions = settings.get("pro_actions") or auto_pro_actions(nearby, target)
    if not actions:  # e.g. a pass or a tackle: the event itself becomes the action
        kind = "ground_shot" if event["type"]["name"] == "Pass" else "touch"
        actions = [{"at": seconds(event), "action": kind, "foot": "R"}]
    return {
        "id": scenario_id or f"match_{match_id}_{event['index']}",
        "title": settings.get("title", f"{event['player']['name']}, {event['minute']}'"),
        "match": settings.get("match") or match_title(match_id),
        "player": settings.get("player", {"name": target, "team": attack}),
        "duration_s": frames_out[-1]["t"],
        "pitch": {"length": LENGTH, "width": WIDTH},
        "frames": frames_out,
        "pro_actions": [{"t": round(a["at"] - start, 2), "action": a["action"], "foot": a["foot"]}
                        for a in actions if a["at"] >= start],
    }


def list_goals(match_id):
    for e in load_match(match_id)[0]:
        if e["type"]["name"] == "Shot" and e["shot"]["outcome"]["name"] == "Goal" and e["period"] < 5:
            print(f'{e["index"]:>5}  {e["minute"]:>3}:{e["second"]:02}  {e["player"]["name"]}'
                  f'  ({e["shot"]["technique"]["name"]})  {e["id"]}')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--moment", choices=MOMENTS)
    p.add_argument("--match-id", type=int)
    p.add_argument("--event-id", help="StatsBomb event id, or its index from --list-goals")
    p.add_argument("--list-goals", action="store_true")
    args = p.parse_args()
    if args.moment:
        s = MOMENTS[args.moment]
        scenario = build(s["match_id"], s["event_id"], args.moment, s)
    elif args.match_id and args.list_goals:
        return list_goals(args.match_id)
    elif args.match_id and args.event_id:
        scenario = build(args.match_id, args.event_id)
    else:
        p.error("use --moment, or --match-id with --event-id or --list-goals")
    DATA.mkdir(exist_ok=True)
    path = DATA / f"{scenario['id']}.json"
    path.write_text(json.dumps(scenario, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {path} ({len(scenario['frames'])} frames, {scenario['duration_s']} s)")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main()
