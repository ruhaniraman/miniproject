"""One player's attempt: idle -> countdown -> attempt -> result (shared contract, section 5)."""
import asyncio
import math
import time

from backend.scoring.score import score_attempt

COUNTDOWN_S = 3


class Session:
    """send(message) goes to every browser. save(player, scenario_id, total) stores the score."""

    def __init__(self, send, save):
        self.send = send
        self.save = save
        self.state = "idle"
        self.seconds_left = 0
        self.started = 0.0
        self.actions = []
        self.task = None

    @property
    def busy(self):
        return self.state in ("countdown", "attempt")

    def start(self, scenario, player):
        """Start an attempt in the background. Returns False if someone is already playing."""
        if self.busy:
            return False
        self.actions = []
        self._set("countdown", COUNTDOWN_S)
        self.task = asyncio.create_task(self._run(scenario, player))
        return True

    def add_action(self, hit):
        """Takes an action from the Detector. Anything outside the attempt doesn't count."""
        t = round(hit["at"] - self.started, 2)
        if self.state != "attempt" or t < 0:
            return
        action = {"t": t, **{k: hit[k] for k in ("foot", "action", "confidence", "power")}}
        self.actions.append(action)
        self.send({"type": "action", **action})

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
            self.save(player, scenario["id"], result["total"])
        finally:
            if self.busy:             # something failed: don't block the next player
                self._set("idle")
