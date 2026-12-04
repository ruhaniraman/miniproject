"""One player's attempt: idle -> countdown -> attempt -> result (shared contract, section 5)."""
import asyncio
import math
import time

from backend.live.model import DEFAULT_LEVEL
from backend.scoring.score import score_attempt

COUNTDOWN_S = 3
MERGE_S = 0.5   # detections of the same movement closer than this are one action; tune with the real sensor
SAME_KICK = {"volley": "shot", "ground_shot": "shot"}


class Session:
    """send(message) goes to every browser. save(player, scenario_id, total, level) stores the score."""

    def __init__(self, send, save):
        self.send = send
        self.save = save
        self.state = "idle"
        self.seconds_left = 0
        self.started = 0.0
        self.scenario = None
        self.level = DEFAULT_LEVEL
        self.actions = []
        self.latest = {}   # newest action of each kind, and when it was last detected
        self.task = None

    @property
    def busy(self):
        return self.state in ("countdown", "attempt")

    def start(self, scenario, player, level=DEFAULT_LEVEL):
        """Start an attempt in the background. Returns False if someone is already playing."""
        if self.busy:
            return False
        self.scenario = scenario
        self.level = level
        self.actions = []
        self.latest = {}
        self.started = time.monotonic() + COUNTDOWN_S   # so anything before GO has a negative t
        self._set("countdown", COUNTDOWN_S)
        self.task = asyncio.create_task(self._run(scenario, player))
        return True

    def add_action(self, hit):
        """Takes a detection: either part of a movement we already have, or a new action."""
        if not self.busy:
            return
        kind = SAME_KICK.get(hit["action"], hit["action"])
        last = self.latest.get(kind)
        if last and hit["at"] - last["seen"] <= MERGE_S:
            self._merge(last["action"], hit)
            if last["action"]["t"] >= 0:      # a movement from before GO must not keep absorbing new ones
                last["seen"] = hit["at"]
            return
        t = round(hit["at"] - self.started, 2)
        action = {"t": t, **{k: hit[k] for k in ("foot", "action", "confidence", "power")}}
        self.latest[kind] = {"action": action, "seen": hit["at"]}
        if t >= 0:                            # before GO: remembered above, but not shown or scored
            self.actions.append(action)
            self.send({"type": "action", **action})

    @staticmethod
    def _merge(action, hit):
        """Keep the first time, the most confident label and the highest power."""
        if hit["confidence"] > action["confidence"]:
            action.update(action=hit["action"], confidence=hit["confidence"])
        action["power"] = max((p for p in (action["power"], hit["power"]) if p is not None), default=None)

    def state_message(self):
        return {"type": "state", "state": self.state, "seconds_left": self.seconds_left}

    def _set(self, state, seconds_left=0):
        self.state, self.seconds_left = state, seconds_left
        self.send(self.state_message())

    async def _count_down(self, state, seconds):
        """Send the state once a second. Waits for fixed times, so small delays don't add up."""
        end = time.monotonic() + seconds
        for left in range(math.ceil(seconds), 0, -1):
            if (state, left) != (self.state, self.seconds_left):
                self._set(state, left)
            await asyncio.sleep(max(0, end - (left - 1) - time.monotonic()))

    async def _run(self, scenario, player):
        try:
            await self._count_down("countdown", COUNTDOWN_S)
            self.started = time.monotonic()
            await self._count_down("attempt", scenario["duration_s"])
            result = score_attempt(scenario, self.actions)
            self._set("result")
            self.send({"type": "score", **result})
            self.save(player, scenario["id"], result["total"], self.level)
        finally:
            if self.busy:             # something failed: don't block the next player
                self._set("idle")
