"""Compare actual draw decisions on matched frame numbers. Input must share state and controls."""
import csv
import struct
import sys
from pathlib import Path
from statistics import mean, median

from frame_cost import measure


def paired(root, control, candidate):
    def timing(name):
        list(measure(root, name))  # verify CRC, count, and total core microseconds
        return struct.unpack_from("<16000I", (root / (name + ".bin")).read_bytes(), 768000)
    a, b = timing(control), timing(candidate)
    for old in (0, 1):
        for new in (0, 1):
            frames = [f for f in range(241, 481) if bool(a[f]) == old and bool(b[f]) == new]
            if not frames:
                continue
            costs = [a[14000+f] - b[14000+f] for f in frames]
            yield [control, candidate, old, new, len(frames), sum(costs),
                   round(mean(costs), 4), median(costs), min(costs), max(costs)]


if __name__ == "__main__":
    root = Path(sys.argv[1])
    pairs = [p.split(",") for p in sys.argv[3:]]
    result = [r for a, b in pairs for r in paired(root, a, b)]
    with Path(sys.argv[2]).open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow("control candidate draw_before draw_after frames saved_us mean_us median_us min_us max_us".split())
        w.writerows(result)
