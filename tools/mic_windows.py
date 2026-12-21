"""Screen aligned MIC3 windows for strong attenuation relative to active TX.
An engineering proxy, not a perceptual score. Inputs remain local.
"""
import csv
from itertools import groupby
from pathlib import Path
import sys
import wave

import numpy as np


def samples(p):
    with wave.open(str(p), 'rb') as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) != (16000, 1, 2, 192000):
            raise ValueError(p)
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)


def window_rms(a, length, count):
    frames = a[:count*length].reshape(count, length)
    return frames.std(axis=1)


def screen(root, row, length):
    name = row["log"]
    delay = round(float(row["lag_ms"]) * 16)
    x = samples(root/(name+"-tx.wav"))
    y = samples(root/(name+"-mic3.wav"))[delay:]
    count = len(y)//length
    tx = window_rms(x, length, count)
    rx = window_rms(y, length, count)
    active = tx >= 128
    if not active.any() or float(row["corr"]) < .5:
        raise ValueError("no usable reference for "+name)
    ratios = rx[active]/tx[active]
    typical = np.median(ratios)
    if typical <= 0:
        raise ValueError("invalid gain")
    weak = active & (rx < .1*typical*tx)
    run = max((sum(1 for _ in group) for hit, group in groupby(weak) if hit), default=0)
    db = 20*np.log10(np.maximum(ratios/typical, 1e-8))
    return [name, length//16, delay, count, int(active.sum()), int(weak.sum()), run*length//16,
            round(float(typical), 5), round(float(db.min()), 3), int(np.count_nonzero(abs(y)>=32767))]


if __name__ == "__main__":
    root = Path(sys.argv[1])
    data = []
    for version in sys.argv[3:]:
        with (root/f"entry{version}metrics.csv").open() as f:
            for row in csv.DictReader(f):
                for length in (80, 320):
                    data.append(screen(root, row, length))
    with Path(sys.argv[2]).open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow("run ms lag_samples windows active weak longest_ms median_gain min_relative_db rail_samples".split())
        w.writerows(data)
    for ms in (5, 20):
        g = [r for r in data if r[1] == ms]
        print(ms, len(g), sum(r[4] for r in g), sum(r[5] for r in g), max(r[6] for r in g),
              min(r[8] for r in g), sum(r[9] for r in g))
