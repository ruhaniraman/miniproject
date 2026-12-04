"""Receive sensor packets over UDP and keep the last 400 ms (shared contract, section 1).

Check the sensor on its own:  python -m backend.live.listener
"""
import asyncio
import json
import time
from collections import deque

import numpy as np

PORT = 5005
WINDOW = 200              # samples the model needs: 400 ms at 500 Hz
SAMPLE_US = 2000
MAX_GAP_US = 110_000      # fill in up to 2 lost packets; beyond that we would be inventing data
RESTART_US = 1_000_000    # a jump this big means an outage or a restarted clock
LATE_PACKETS = 20         # seq going back further than this is a reboot, not a late packet


class FootStream:
    """The newest samples from one foot, plus connection stats."""

    def __init__(self):
        self.rows = deque(maxlen=WINDOW)   # (time in us that never wraps, ax, ay, az, gx, gy, gz)
        self.arrivals = deque(maxlen=100)  # when recent packets arrived, for the packet rate
        self.last_seq = None
        self.last_t_us = 0
        self.received = 0
        self.dropped = 0

    def add(self, seq, samples, now):
        """Store one packet. Returns False if it was too late to be useful."""
        if self.last_seq is not None:
            behind = self.last_seq - seq
            rebooted = behind >= 0 and (behind > LATE_PACKETS or now - self.arrivals[-1] > 1)
            if rebooted:
                self.rows.clear()
            elif behind >= 0:
                return False
            else:
                self.dropped += -behind - 1
        self.last_seq = seq
        self.received += 1
        self.arrivals.append(now)

        for t_us, *values in samples:
            step = (t_us - self.last_t_us) % 2**32   # correct even when micros() wraps to 0
            if step > RESTART_US:
                self.rows.clear()
            t = self.rows[-1][0] + step if self.rows else 0
            self.rows.append((t, *values))
            self.last_t_us = t_us
        return True

    def window(self):
        """Last 400 ms as a (200, 6) array, or None if there isn't enough good data yet."""
        if len(self.rows) < WINDOW:
            return None
        data = np.array(self.rows)
        t = data[:, 0]
        if np.diff(t).max() > MAX_GAP_US:
            return None
        # Resample to exact 2 ms steps, so a lost packet doesn't stretch the window.
        grid = t[-1] - SAMPLE_US * np.arange(WINDOW - 1, -1, -1)
        return np.column_stack([np.interp(grid, t, data[:, c]) for c in range(1, 7)])

    def stats(self, now):
        recent = sum(now - a <= 2 for a in self.arrivals)
        return {"packet_rate": recent / 2, "received": self.received, "dropped": self.dropped,
                "last_packet_age_s": round(now - self.arrivals[-1], 2) if self.arrivals else None}


class SensorListener(asyncio.DatagramProtocol):
    """Parses packets and calls on_packet(foot, stream) after each good one."""

    def __init__(self, on_packet=None):
        self.feet = {"R": FootStream()}   # only the right leg has a sensor; other feet are ignored
        self.on_packet = on_packet
        self.bad_packets = 0

    def datagram_received(self, data, addr):
        try:
            packet = json.loads(data)
            stream = self.feet.get(packet["foot"])
            if stream is None:
                return
            seq = int(packet["seq"])
            samples = [(int(t), *map(float, values)) for t, *values in packet["samples"]]
            if not samples or any(len(s) != 7 for s in samples):
                raise ValueError("expected 7 numbers per sample")
            if not np.isfinite(samples).all():
                raise ValueError("NaN or infinity")
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            self.bad_packets += 1         # anyone on the hotspot can send to this port
            return
        if stream.add(seq, samples, time.monotonic()) and self.on_packet:
            self.on_packet(packet["foot"], stream)


async def start_listener(on_packet=None, host="0.0.0.0", port=PORT):
    """Start listening. Returns (transport, listener); call transport.close() to stop."""
    try:
        return await asyncio.get_running_loop().create_datagram_endpoint(
            lambda: SensorListener(on_packet), local_addr=(host, port))
    except OSError as e:
        raise RuntimeError(f"Can't listen on UDP {port}. Is recorder.py, live_test.py or another "
                           f"backend still running? ({e})") from e


async def main():
    _, listener = await start_listener()
    print(f"Listening on UDP {PORT}. Ctrl+C to stop.")
    while True:
        await asyncio.sleep(1)
        stream = listener.feet["R"]
        window = stream.window()
        peak = "no window yet" if window is None else \
            f"window {window.shape}, peak {np.linalg.norm(window[:, :3], axis=1).max():.1f} g"
        print(stream.stats(time.monotonic()), peak, flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
