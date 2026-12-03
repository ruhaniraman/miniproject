#!/usr/bin/env python3
"""
recorder.py - record both foot sensors to CSV, with keyboard labelling.

  python tools/recorder.py --person manosh

Writes (in ./data by default):
  <person>_<date_time>_samples.csv  foot,seq,t_us,ax,ay,az,gx,gy,gz,label,person
  <person>_<date_time>_events.csv   one row per TAP (a single action at one moment)

Keys (no Enter needed, works in the Windows console):
  1 idle  2 run  3 touch  4 turn  5 ground_shot  6 volley
  m  switch mode:
       LABEL mode -> number keys set the CURRENT label written on every sample row
       TAP mode   -> number keys log ONE event at that moment (for short kicks)
                     (the sample rows keep the last LABEL-mode label)
  q  quit (files are flushed and closed)

Live line: packets/s and sample rate per foot, dropped packets (seq gaps),
mode, current label, events logged.
"""
import argparse
import csv
import json
import os
import socket
import sys
import time
from datetime import datetime

LABELS = {"1": "idle", "2": "run", "3": "touch", "4": "turn",
          "5": "ground_shot", "6": "volley"}
SAMPLE_COLS = ["foot", "seq", "t_us", "ax", "ay", "az", "gx", "gy", "gz", "label", "person"]
EVENT_COLS = ["event_id", "pc_time", "pc_time_iso", "label", "person",
              "L_seq", "L_t_us_est", "R_seq", "R_t_us_est"]
U32 = 2 ** 32
NO_DATA_AFTER_S = 2.0


# ----------------------------------------------------------------------------
# Non-blocking single-key reader: msvcrt on Windows, termios elsewhere
# ----------------------------------------------------------------------------
class KeyReader:
    def __init__(self):
        self.windows = os.name == "nt"
        if self.windows:
            import msvcrt
            self.msvcrt = msvcrt
        else:
            import termios, tty, select
            self.termios, self.select = termios, select
            self.fd = sys.stdin.fileno()
            self.old = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)

    def get(self):
        """Return one pressed key (str) or None. Never blocks."""
        if self.windows:
            if not self.msvcrt.kbhit():
                return None
            ch = self.msvcrt.getwch()
            if ch in ("\x00", "\xe0"):      # arrow/function keys send 2 codes; ignore them
                self.msvcrt.getwch()
                return None
            return ch
        r, _, _ = self.select.select([sys.stdin], [], [], 0)
        return sys.stdin.read(1) if r else None

    def close(self):
        if not self.windows:
            self.termios.tcsetattr(self.fd, self.termios.TCSADRAIN, self.old)


# ----------------------------------------------------------------------------
# Per-foot statistics
# ----------------------------------------------------------------------------
class FootStats:
    def __init__(self, name):
        self.name = name
        self.last_seq = None
        self.total_packets = 0
        self.dropped = 0
        self.out_of_order = 0
        self.reboots = 0
        self.win_packets = 0
        self.win_samples = 0
        self.last_rx_pc = None        # laptop time the latest packet arrived
        self.last_t_us = None         # t_us of the latest sample in that packet

    def on_packet(self, seq, n_samples, last_t_us, now):
        note = None
        if self.last_seq is not None:
            if seq == self.last_seq + 1:
                pass
            elif seq > self.last_seq + 1:
                self.dropped += seq - self.last_seq - 1
            elif seq == 0 or self.last_seq - seq > 100:   # firmware restarts seq at 0
                self.reboots += 1
                note = f"{self.name}: seq jumped {self.last_seq} -> {seq} (ESP32 rebooted?)"
            else:
                self.out_of_order += 1     # late/duplicate UDP packet
        if self.last_seq is None or seq > self.last_seq or note:
            self.last_seq = seq
        self.total_packets += 1
        self.win_packets += 1
        self.win_samples += n_samples
        self.last_rx_pc = now
        self.last_t_us = last_t_us
        return note

    def t_us_estimate(self, pc_time):
        """Map a laptop timestamp onto this foot's micros() clock."""
        if self.last_t_us is None:
            return ""
        return int(self.last_t_us + (pc_time - self.last_rx_pc) * 1e6) % U32

    def status(self, now, window_s):
        if self.last_rx_pc is None:
            return f"{self.name}: waiting..."
        if now - self.last_rx_pc > NO_DATA_AFTER_S:
            return f"{self.name}: NO DATA {now - self.last_rx_pc:.0f}s"
        pps = self.win_packets / window_s
        hz = self.win_samples / window_s
        expected = self.total_packets + self.dropped
        pct = 100.0 * self.dropped / expected if expected else 0.0
        return f"{self.name}: {pps:4.1f}pkt/s {hz:5.0f}Hz drop {self.dropped} ({pct:.1f}%)"

    def reset_window(self):
        self.win_packets = 0
        self.win_samples = 0


def local_ips():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))          # no packet is sent; just picks the route
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127."):
                ips.add(ip)
    except OSError:
        pass
    return sorted(ips)


def main():
    ap = argparse.ArgumentParser(description="Record foot sensor UDP stream to CSV with labels.")
    ap.add_argument("--person", required=True, help="who is wearing the sensors")
    ap.add_argument("--port", type=int, default=5005)
    ap.add_argument("--outdir", default="data")
    ap.add_argument("--mode", choices=["label", "tap"], default="tap", help="starting key mode")
    ap.add_argument("--pc-time", action="store_true",
                    help="add a pc_time column (laptop receive time) to the samples CSV")
    args = ap.parse_args()

    person = args.person.strip().replace(" ", "_")
    os.makedirs(args.outdir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    samples_path = os.path.join(args.outdir, f"{person}_{stamp}_samples.csv")
    events_path = os.path.join(args.outdir, f"{person}_{stamp}_events.csv")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # Big receive buffer: if Python stalls (disk flush, console), packets queue
    # in the OS instead of being dropped.
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
    try:
        sock.bind(("0.0.0.0", args.port))
    except OSError as e:
        sys.exit(f"Cannot listen on UDP {args.port}: {e}\n"
                 f"Is the backend (or another recorder) already using port {args.port}? Stop it first.")
    sock.settimeout(0.02)

    sf = open(samples_path, "w", newline="")
    ef = open(events_path, "w", newline="")
    sw, ew = csv.writer(sf), csv.writer(ef)
    sw.writerow(SAMPLE_COLS + (["pc_time"] if args.pc_time else []))
    ew.writerow(EVENT_COLS)

    feet = {"L": FootStats("L"), "R": FootStats("R")}
    mode = args.mode
    label = "idle"
    event_id = 0
    rows = 0
    bad_packets = 0

    print(f"Listening on UDP {args.port}. Laptop IP(s): {', '.join(local_ips()) or 'unknown'}")
    print(f"Samples -> {samples_path}\nEvents  -> {events_path}")
    print("Keys: 1 idle 2 run 3 touch 4 turn 5 ground_shot 6 volley | m = LABEL/TAP mode | q = quit\n")

    def say(msg):
        # print a message on its own line without breaking the live status line
        sys.stdout.write("\r" + msg.ljust(118) + "\n")
        sys.stdout.flush()

    keys = KeyReader()
    last_display = last_flush = time.time()
    try:
        while True:
            # ---- network ----
            try:
                data, addr = sock.recvfrom(65535)
            except socket.timeout:
                data = None
            except ConnectionResetError:   # Windows quirk on UDP after ICMP errors
                data = None
            now = time.time()

            if data:
                try:
                    pkt = json.loads(data)
                    foot, seq, samples = pkt["foot"], int(pkt["seq"]), pkt["samples"]
                    stats = feet[foot]
                except (ValueError, KeyError, TypeError):
                    bad_packets += 1
                    samples = None
                if samples:
                    note = stats.on_packet(seq, len(samples), int(samples[-1][0]), now)
                    if note:
                        say("! " + note)
                    for s in samples:
                        row = [foot, seq] + s + [label, person]
                        if args.pc_time:
                            row.append(f"{now:.4f}")
                        sw.writerow(row)
                    rows += len(samples)

            # ---- keyboard ----
            k = keys.get()
            while k is not None:
                k = k.lower()
                if k == "q":
                    raise KeyboardInterrupt
                if k == "m":
                    mode = "label" if mode == "tap" else "tap"
                    say(f"> mode = {mode.upper()}")
                elif k in LABELS:
                    if mode == "label":
                        label = LABELS[k]
                        say(f"> label = {label}")
                    else:
                        t = time.time()
                        event_id += 1
                        ew.writerow([event_id, f"{t:.4f}",
                                     datetime.fromtimestamp(t).isoformat(timespec="milliseconds"),
                                     LABELS[k], person,
                                     feet["L"].last_seq if feet["L"].last_seq is not None else "",
                                     feet["L"].t_us_estimate(t),
                                     feet["R"].last_seq if feet["R"].last_seq is not None else "",
                                     feet["R"].t_us_estimate(t)])
                        ef.flush()     # events are precious: write immediately
                        say(f"* TAP #{event_id}: {LABELS[k]}")
                k = keys.get()

            # ---- display + flush ----
            if now - last_display >= 0.5:
                window = now - last_display
                line = (f"{feet['L'].status(now, window)} | {feet['R'].status(now, window)} | "
                        f"{mode.upper()} label={label} | taps={event_id} rows={rows}")
                if bad_packets:
                    line += f" bad={bad_packets}"
                sys.stdout.write("\r" + line.ljust(118))
                sys.stdout.flush()
                for f in feet.values():
                    f.reset_window()
                last_display = now
            if now - last_flush >= 1.0:
                sf.flush()
                last_flush = now
    except KeyboardInterrupt:
        pass
    finally:
        keys.close()
        sf.close()
        ef.close()
        sock.close()
        print("\n\nSaved:")
        print(f"  {samples_path}  ({rows} sample rows)")
        print(f"  {events_path}  ({event_id} taps)")
        for f in feet.values():
            print(f"  {f.name}: {f.total_packets} packets, {f.dropped} dropped, "
                  f"{f.out_of_order} out-of-order, {f.reboots} reboots")


if __name__ == "__main__":
    main()
