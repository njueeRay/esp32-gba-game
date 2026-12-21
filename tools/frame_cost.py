"""Separate measured runFrame + rasterSync time from the rest of the wall clock."""
import csv
import math
from pathlib import Path
import struct
import sys
import zlib


def measure(root, name):
    raw = (root / (name + ".bin")).read_bytes()
    rows = [line.split() for line in (root / (name + ".log")).read_bytes().splitlines()]
    rows = rows[max(i for i, line in enumerate(rows) if line[:1] == [b"CORE"]):]
    card = next(line for line in rows if line[:1] == [b"CARD"])
    if len(raw) != 832000 or zlib.crc32(raw) != int(card[4], 16):
        raise ValueError(name + " capture")
    m = struct.unpack_from("<16000I", raw, 768000)
    for end in (360, 480):
        av, tm = (next(r for r in rows if r[:1] == [tag] and int(r[col]) == end)
                  for tag, col in ((b"AVD", 2), (b"TIME", 1)))
        frames = range(end - 119, end + 1)
        draw, skip = ([m[14000 + f] for f in frames if bool(m[f]) == flag] for flag in (True, False))
        if (len(draw) != int(av[4]) or min(draw + skip) <= 0
                or sum(draw + skip) != int(tm[3]) or not draw or not skip):
            raise ValueError((name, end, len(draw), av[4], sum(draw + skip), tm[3]))
        def p95(times):
            return sorted(times)[math.ceil(.95 * len(times)) - 1]
        yield [name, end, int(av[3]), len(draw), len(skip), sum(draw), sum(skip),
               p95(draw), p95(skip), int(tm[2]), int(tm[4]), int(av[3]) - int(tm[3])]


def main(root, output, names):
    rows = [r for n in names for r in measure(root, n)]
    with output.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow("run end wall_us draw_n skip_n draw_us skip_us draw_p95_us skip_p95_us wait_us sound_us noncore_us".split())
        w.writerows(rows)
    for key in sorted({r[0][:-1] for r in rows}):
        block = [r for r in rows if r[0][:-1] == key]
        wall, d, s, dt, st = (sum(r[i] for r in block) for i in range(2, 7))
        print(key, d, s, *(round(v/1000, 4) for v in
              [dt/d, st/s, dt/d-st/s, (dt+st)/(d+s), (wall-dt-st)/(d+s), wall/(d+s)]))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
