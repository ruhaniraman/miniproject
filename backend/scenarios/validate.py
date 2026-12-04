"""Check scenario files against the shared contract: python -m backend.scenarios.validate [file ...]"""
import json
import math
import sys
from pathlib import Path

DATA = Path(__file__).parent / "data"
ACTIONS = {"touch", "turn", "ground_shot", "volley"}
MAX_SPEED = 12.0  # yards per second; faster means the player "teleports"


def validate(s):
    """Return a list of problems (empty = valid)."""
    bad = []
    for key in ("id", "title", "match", "player", "duration_s", "pitch", "frames", "pro_actions"):
        if key not in s:
            bad.append(f"missing {key}")
    if bad:
        return bad
    if s["pitch"] != {"length": 120, "width": 80}:
        bad.append("pitch must be 120 x 80")
    if not s["frames"]:
        return bad + ["no frames"]
    if abs(s["frames"][-1]["t"] - s["duration_s"]) > 0.05:
        bad.append("last frame does not match duration_s")
    inside = lambda x, y: 0 <= x <= 120 and 0 <= y <= 80
    previous, target = {}, None
    for i, f in enumerate(s["frames"]):
        t = f["t"]
        if abs(t - i / 10) > 0.001:
            bad.append(f"frame {i}: t={t}, expected {i / 10}")
        if not inside(*f["ball"]):
            bad.append(f"t={t}: ball off the pitch")
        targets = [p["id"] for p in f["players"] if p["is_target"]]
        if len(targets) != 1 or (target and targets != target):
            bad.append(f"t={t}: needs exactly one is_target, always the same player")
        target = target or targets
        if len({p["id"] for p in f["players"]}) != len(f["players"]):
            bad.append(f"t={t}: duplicate player id")
        for p in f["players"]:
            if p["team"] not in ("attack", "defend") or not inside(p["x"], p["y"]):
                bad.append(f"t={t}: {p['id']} has a bad team or is off the pitch")
            if p["id"] in previous:
                speed = math.dist(previous[p["id"]], (p["x"], p["y"])) * 10
                if speed > MAX_SPEED + 1.5:  # 1.5 allows for rounding to 0.1 yards
                    bad.append(f"t={t}: {p['id']} moves at {speed:.0f} yd/s")
        previous = {p["id"]: (p["x"], p["y"]) for p in f["players"]}
    times = [a["t"] for a in s["pro_actions"]]
    if not times:
        bad.append("no pro_actions")
    if times != sorted(times) or any(not 0 <= t <= s["duration_s"] for t in times):
        bad.append("pro_actions out of order or outside the scenario")
    if any(a["action"] not in ACTIONS or a["foot"] not in ("L", "R") for a in s["pro_actions"]):
        bad.append("pro_actions has an unknown action or foot")
    return bad


def main():
    paths = [Path(a) for a in sys.argv[1:]] or sorted(DATA.glob("*.json"))
    failed = not paths
    for path in paths:
        problems = validate(json.loads(path.read_text(encoding="utf-8")))
        print(f"{'FAIL' if problems else 'OK  '} {path.name}")
        for line in problems[:15]:
            print("     ", line)
        failed = failed or bool(problems)
    sys.exit(failed)


if __name__ == "__main__":
    main()
