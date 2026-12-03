#!/usr/bin/env python3
"""
fake_foot.py - pretend to be one or both ESP32 foot sensors.

Sends UDP packets in exactly the firmware's format:
  {"foot": "L", "seq": 1042, "samples": [[t_us, ax, ay, az, gx, gy, gz], ...25]}
at 20 packets/s per foot (500 Hz x 25 samples), so the backend, ML and
frontend teammates can work without the hardware.

Examples:
  python tools/fake_foot.py                              # both feet, synthetic
  python tools/fake_foot.py --foot L --kick-every 3
  python tools/fake_foot.py --mode replay --csv data/manosh_..._samples.csv
  python tools/fake_foot.py --mode replay --csv rec.csv --foot R --loop
"""
import argparse
import csv
import heapq
import json
import math
import random
import socket
import sys
import time

FS_HZ = 500
SAMPLES_PER_PACKET = 25
PACKET_PERIOD_S = SAMPLES_PER_PACKET / FS_HZ   # 0.05 s -> 20 packets/s
SAMPLE_PERIOD_US = 1_000_000 // FS_HZ          # 2000 us
U32 = 2 ** 32                                  # micros() wraps here (~71.6 min)


def make_packet(foot, seq, samples):
    # Same layout as the firmware: spaces in the header, compact sample arrays.
    body = ",".join(
        f"[{t},{ax:.3f},{ay:.3f},{az:.3f},{gx:.1f},{gy:.1f},{gz:.1f}]"
        for t, ax, ay, az, gx, gy, gz in samples
    )
    return f'{{"foot": "{foot}", "seq": {seq}, "samples": [{body}]}}'.encode()


# ----------------------------------------------------------------------------
# Mode 1: synthetic data
# ----------------------------------------------------------------------------
class SyntheticFoot:
    """Foot flat on the ground (Z up -> az = +1 g), sensor noise, and a fake
    kick every few seconds: a ~60 ms burst of forward acceleration on X plus a
    fast swing around Y (the axis pointing sideways out of the foot)."""

    ACC_NOISE_G = 0.01
    GYRO_NOISE_DPS = 0.3

    def __init__(self, foot, kick_every_s, rng):
        self.foot = foot
        self.rng = rng
        self.kick_every_s = kick_every_s
        self.seq = 0
        # Each real ESP32 boots at a different time, so their micros() clocks differ.
        self.t_us = rng.randrange(3_000_000, 60_000_000)
        self.t_since_kick = 0.0
        self.next_kick_at = self._next_kick_gap()
        self.kick_t = None          # seconds into current kick, or None
        self.kick_peak_g = 0.0

    def _next_kick_gap(self):
        return self.kick_every_s * self.rng.uniform(0.7, 1.3)

    def _sample(self):
        r = self.rng
        ax = r.gauss(0, self.ACC_NOISE_G)
        ay = r.gauss(0, self.ACC_NOISE_G)
        az = 1.0 + r.gauss(0, self.ACC_NOISE_G)
        gx = r.gauss(0, self.GYRO_NOISE_DPS)
        gy = r.gauss(0, self.GYRO_NOISE_DPS)
        gz = r.gauss(0, self.GYRO_NOISE_DPS)

        dt = 1.0 / FS_HZ
        self.t_since_kick += dt
        if self.kick_t is None and self.t_since_kick >= self.next_kick_at:
            self.kick_t = 0.0
            self.kick_peak_g = r.uniform(6, 14)

        if self.kick_t is not None:
            k = self.kick_t
            # 0-40 ms backswing + forward swing: half-sine on gyro Y
            if k < 0.040:
                gy += -1400 * math.sin(math.pi * k / 0.040)
            # 30-45 ms: ball impact, sharp spike on X and some Z
            if 0.030 <= k < 0.045:
                p = math.sin(math.pi * (k - 0.030) / 0.015)
                ax += self.kick_peak_g * p
                az += 0.4 * self.kick_peak_g * p
            # 45-80 ms: follow-through, decaying rotation
            if 0.045 <= k < 0.080:
                gy += 300 * math.exp(-(k - 0.045) / 0.01)
            self.kick_t += dt
            if self.kick_t >= 0.080:
                self.kick_t = None
                self.t_since_kick = 0.0
                self.next_kick_at = self._next_kick_gap()
                print(f"  [{self.foot}] fake kick sent (peak {self.kick_peak_g:.1f} g)")

        clip = lambda v, m: max(-m, min(m, v))   # real sensor saturates at +/-16 g, +/-2000 dps
        t = self.t_us
        self.t_us = (self.t_us + SAMPLE_PERIOD_US + r.randint(-3, 3)) % U32
        return (t, clip(ax, 16), clip(ay, 16), clip(az, 16),
                clip(gx, 2000), clip(gy, 2000), clip(gz, 2000))

    def next_packet(self):
        samples = [self._sample() for _ in range(SAMPLES_PER_PACKET)]
        pkt = make_packet(self.foot, self.seq, samples)
        self.seq += 1
        return pkt


def run_synthetic(sock, addr, feet, kick_every_s, seed):
    rng = random.Random(seed)
    sims = [SyntheticFoot(f, kick_every_s, rng) for f in feet]
    print(f"Synthetic mode: feet={','.join(feet)} -> {addr[0]}:{addr[1]}, "
          f"20 packets/s per foot, kick every ~{kick_every_s:.1f} s. Ctrl+C to stop.")
    next_t = time.perf_counter()
    sent = 0
    last_report = time.perf_counter()
    while True:
        for sim in sims:
            sock.sendto(sim.next_packet(), addr)
            sent += 1
        # Absolute deadlines: sleep jitter on Windows never accumulates into drift.
        next_t += PACKET_PERIOD_S
        delay = next_t - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        elif delay < -1.0:
            next_t = time.perf_counter()   # we were suspended; don't burst-send
        now = time.perf_counter()
        if now - last_report >= 5:
            print(f"  sent {sent / (now - last_report):.1f} packets/s total")
            sent, last_report = 0, now


# ----------------------------------------------------------------------------
# Mode 2: replay a recorder.py CSV
# ----------------------------------------------------------------------------
def load_csv(path, feet):
    """Returns {foot: [(seq, [samples...]), ...]} grouped by packet, in order."""
    packets = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            foot = row["foot"]
            if foot not in feet:
                continue
            seq = int(row["seq"])
            sample = (int(row["t_us"]),
                      float(row["ax"]), float(row["ay"]), float(row["az"]),
                      float(row["gx"]), float(row["gy"]), float(row["gz"]))
            lst = packets.setdefault(foot, [])
            if lst and lst[-1][0] == seq:
                lst[-1][1].append(sample)
            else:
                lst.append((seq, [sample]))
    return packets


def replay_schedule(packets, seq_offsets):
    """Yield (send_time_s, foot, seq, samples) using each foot's own t_us clock,
    so original timing - including real gaps from dropped packets - is kept."""
    heap = []
    for foot, plist in packets.items():
        t0 = plist[0][1][0][0]
        for seq, samples in plist:
            dt_us = (samples[0][0] - t0) % U32           # handles micros() wrap
            heap.append((dt_us / 1e6, foot, seq + seq_offsets[foot], samples))
    heapq.heapify(heap)
    while heap:
        yield heapq.heappop(heap)


def run_replay(sock, addr, csv_path, feet, loop):
    packets = load_csv(csv_path, feet)
    if not packets:
        sys.exit(f"No rows for foot {feet} in {csv_path}")
    for foot, plist in packets.items():
        dur = ((plist[-1][1][-1][0] - plist[0][1][0][0]) % U32) / 1e6
        print(f"Replay {foot}: {len(plist)} packets, {dur:.1f} s")
    print(f"-> {addr[0]}:{addr[1]}{' (looping)' if loop else ''}. Ctrl+C to stop.")

    seq_offsets = {f: 0 for f in packets}
    loop_index = 0
    while True:
        start = time.perf_counter()
        last_seq = {}
        for t_rel, foot, seq, samples in replay_schedule(packets, seq_offsets):
            delay = start + t_rel - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            sock.sendto(make_packet(foot, seq, samples), addr)
            last_seq[foot] = seq
        if not loop:
            print("Replay finished.")
            return
        # Keep seq increasing across loops so the receiver doesn't think the ESP rebooted.
        # (t_us restarts each loop, like a real reboot of the clock would.)
        for f in seq_offsets:
            seq_offsets[f] = last_seq.get(f, seq_offsets[f]) + 1 - packets[f][0][0]
        loop_index += 1
        print(f"Loop {loop_index} done, restarting.")


def main():
    ap = argparse.ArgumentParser(description="Fake ESP32 foot sensor(s) over UDP.")
    ap.add_argument("--foot", choices=["L", "R", "both"], default="both")
    ap.add_argument("--mode", choices=["synthetic", "replay"], default="synthetic")
    ap.add_argument("--csv", help="recorder.py samples CSV (required for --mode replay)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5005)
    ap.add_argument("--kick-every", type=float, default=4.0, help="seconds between fake kicks (synthetic)")
    ap.add_argument("--seed", type=int, default=None, help="random seed for repeatable synthetic data")
    ap.add_argument("--loop", action="store_true", help="repeat the replay forever")
    args = ap.parse_args()

    feet = ["L", "R"] if args.foot == "both" else [args.foot]
    addr = (args.host, args.port)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        if args.mode == "synthetic":
            run_synthetic(sock, addr, feet, args.kick_every, args.seed)
        else:
            if not args.csv:
                ap.error("--mode replay needs --csv PATH")
            run_replay(sock, addr, args.csv, feet, args.loop)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
