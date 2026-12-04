"""
live_test.py - print live actions from the real sensor (or fake_foot.py replay).

  python ml/live_test.py                  # Ctrl+C to stop
  python ml/live_test.py --seconds 60
  python ml/live_test.py --level beginner # power scale: beginner | intermediate | advanced

Edit ml/live_config.json to change thresholds: higher = fewer false alarms, more misses.
Only one program can use UDP 5005: close recorder.py and the backend first.
"""
import argparse
import json
import socket
import sys
import time
from pathlib import Path

import numpy as np

from action_model import ActionModel
from power import DEFAULT_LEVEL, LEVELS

ML_DIR = Path(__file__).resolve().parent
ACTIONS = ["touch", "turn", "ground_shot", "volley"]
WINDOW = 200
U32 = 2 ** 32
MAX_STEP_US = 4000                # normal step 2000 us; more = missing samples
OLD_PACKETS = 20                  # a packet up to this many behind is late/duplicate


def load_config(path=ML_DIR / "live_config.json"):
    cfg = json.loads(Path(path).read_text())
    if set(cfg["thresholds"]) != set(ACTIONS):
        raise ValueError(f"{path}: thresholds must list exactly {ACTIONS}")
    if not all(0 <= v <= 1 for v in cfg["thresholds"].values()):
        raise ValueError(f"{path}: thresholds must be between 0 and 1")
    if cfg["refractory_ms"] < 0:
        raise ValueError(f"{path}: refractory_ms must be 0 or more")
    return cfg


class Detector:
    """Packets in, detections out. Uses the sensor clock, so Wi-Fi jitter doesn't matter."""

    def __init__(self, model, cfg, level=DEFAULT_LEVEL):
        self.model, self.cfg, self.level = model, cfg, level
        self.seq = self.last_us = None
        self.buf = np.empty((0, 6))
        self.clock = 0.0          # seconds of sensor time, wrap-safe
        self.quiet_until = -1.0
        self.packets = self.resets = 0

    def reset(self):
        """Never let a window span missing data."""
        self.buf = np.empty((0, 6))
        self.resets += 1

    def on_packet(self, pkt):
        """-> detection dict or None"""
        if pkt["foot"] != "R":
            return None
        seq = int(pkt["seq"])
        rows = np.asarray(pkt["samples"], dtype=float)
        if rows.ndim != 2 or rows.shape[1] != 7 or not np.isfinite(rows).all():
            raise ValueError("bad samples")
        if self.seq is not None:
            behind = self.seq - seq
            if 0 <= behind <= OLD_PACKETS and seq > 0:
                return None       # duplicate or late packet
            if behind != -1:
                self.reset()      # dropped packets or sensor reboot
        self.seq = seq
        t = rows[:, 0].astype(np.int64)
        steps = np.diff(t) % U32
        first = 2000 if self.last_us is None else int((t[0] - self.last_us) % U32)
        if first > MAX_STEP_US or np.any(steps > MAX_STEP_US):
            if len(self.buf):
                self.reset()
            # a reboot restarts micros(): not real elapsed time
            first = first if first < 5_000_000 else 2000
        self.last_us = int(t[-1])
        if np.any(steps > MAX_STEP_US):
            return None           # gap inside the packet: unusable
        self.clock += (first + int(steps.sum())) / 1e6
        self.packets += 1
        self.buf = np.vstack([self.buf, rows[:, 1:]])[-WINDOW:]
        if len(self.buf) < WINDOW or self.clock < self.quiet_until:
            return None
        r = self.model.predict(self.buf, "R", level=self.level)
        if r["action"] not in ACTIONS or r["confidence"] < self.cfg["thresholds"][r["action"]]:
            return None
        self.quiet_until = self.clock + self.cfg["refractory_ms"] / 1000
        return {"t": self.clock, **r}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, help="stop after this long")
    ap.add_argument("--level", choices=LEVELS, default=DEFAULT_LEVEL, help="power scale")
    args = ap.parse_args()
    cfg = load_config()
    det = Detector(ActionModel.load(ML_DIR / "model.joblib"), cfg, args.level)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.5)
    try:
        sock.bind(("0.0.0.0", cfg["port"]))
    except OSError as e:
        sys.exit(f"Cannot open UDP port {cfg['port']} ({e}).\n"
                 "Close recorder.py, the backend or another live_test.py and try again.")
    print(f"Listening on UDP {cfg['port']}. Ctrl+C to stop.", flush=True)
    start = last_rx = time.monotonic()
    warned, bad, seen = False, 0, {a: 0 for a in ACTIONS}
    try:
        while args.seconds is None or time.monotonic() - start < args.seconds:
            try:
                data, _ = sock.recvfrom(65535)
            except socket.timeout:
                if time.monotonic() - last_rx > 2 and not warned:
                    print("... no data from the sensor", flush=True)
                    warned = True
                continue
            except ConnectionResetError:      # Windows quirk on UDP
                continue
            last_rx, warned = time.monotonic(), False
            try:
                hit = det.on_packet(json.loads(data))
            except (ValueError, KeyError, TypeError):
                bad += 1
                continue
            if hit:
                seen[hit["action"]] += 1
                power = f"  power {hit['power']}" if hit["power"] is not None else ""
                print(f"{hit['t']:8.2f} s  {hit['action']:12s} "
                      f"confidence {hit['confidence']:.2f}{power}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()
    print(f"packets {det.packets}, bad {bad}, buffer resets {det.resets}, detections {seen}")


if __name__ == "__main__":
    main()
