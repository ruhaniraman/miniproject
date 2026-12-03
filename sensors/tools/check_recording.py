#!/usr/bin/env python3
"""
check_recording.py - verify a recorder.py CSV: true sample rate, timing jitter,
gaps, dropped packets and sensor saturation, per foot.

  python tools/check_recording.py data/manosh_20261203_101500_samples.csv
"""
import csv
import statistics
import sys

U32 = 2 ** 32


def main(path):
    feet = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            d = feet.setdefault(r["foot"], {"t": [], "seq": [], "acc": [], "gyr": []})
            d["t"].append(int(r["t_us"]))
            d["seq"].append(int(r["seq"]))
            d["acc"].append(max(abs(float(r[k])) for k in ("ax", "ay", "az")))
            d["gyr"].append(max(abs(float(r[k])) for k in ("gx", "gy", "gz")))

    for foot in sorted(feet):
        d = feet[foot]
        dts = [((b - a) % U32) for a, b in zip(d["t"], d["t"][1:])]   # wrap-safe
        span_s = sum(dts) / 1e6
        rate = (len(d["t"]) - 1) / span_s if span_s else 0
        within = sum(1 for x in dts if 1900 <= x <= 2100) / len(dts) * 100
        gaps = [x for x in dts if x > 3000]
        seqs = sorted(set(d["seq"]))
        missing = (seqs[-1] - seqs[0] + 1) - len(seqs)
        sat_a = sum(1 for a in d["acc"] if a >= 15.9)
        sat_g = sum(1 for g in d["gyr"] if g >= 1999)

        print(f"=== Foot {foot} ===")
        print(f"  samples        : {len(d['t'])}  over {span_s:.1f} s")
        print(f"  sample rate    : {rate:.2f} Hz   (target 500.00)")
        print(f"  dt mean/std    : {statistics.mean(dts):.1f} / {statistics.pstdev(dts):.1f} us  "
              f"(min {min(dts)}, max {max(dts)})")
        print(f"  dt in 1.9-2.1ms: {within:.2f} %")
        print(f"  gaps > 3 ms    : {len(gaps)}  (longest {max(gaps) / 1000 if gaps else 0:.1f} ms)")
        print(f"  packets missing: {missing} of {seqs[-1] - seqs[0] + 1} "
              f"({100 * missing / (seqs[-1] - seqs[0] + 1):.2f} %)  [seq gaps]")
        print(f"  saturated      : accel {sat_a} samples, gyro {sat_g} samples")
    if len(feet) < 2:
        print("\nNOTE: only one foot in this file.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
