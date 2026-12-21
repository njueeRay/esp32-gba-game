"""Convert an av68 replay log and board ledger into reviewable, paired records."""
import csv
from pathlib import Path
import sys
import zlib


def rows(path, timed):
    for line in path.read_bytes().splitlines():
        if timed:
            line = line.partition(b' ')[2]
        if line.startswith((b'AVD ', b'PLC ', b'PAD ', b'TIME ', b'VIEW ', b'DSP ', b'RASTER ')):
            yield line.decode("ascii").split()


def write(path, fields, data):
    with path.open("x", newline="", encoding="ascii") as out:
        w = csv.writer(out)
        w.writerow(fields.split())
        w.writerows(data)


def extract(host, ledger, output):
    serial = list(rows(host, True))
    board = list(rows(ledger, False))
    print("ledger crc", f"{zlib.crc32(ledger.read_bytes()):08x}")
    keys = {}
    for line in board:
        key = (line[0], int(line[2 if line[0] == "AVD" else 1]))
        if key in keys:
            raise ValueError(("duplicate", key))
        keys[key] = line
    live = [r for r in serial if r[0] == "AVD"]
    if not live or len(live) % 6:
        raise ValueError("incomplete replay")
    blocks, loops, detail = [], [], []
    rasters = {int(r[1]): r for r in serial if r[0] == "RASTER" and len(r) == 7}
    for i, a in enumerate(live):
        f = (i + 1) * 120
        if len(a) != 15 or a[1:3] != ["3", str(f)] or keys["AVD", f] != a:
            raise ValueError(("host and board", f))
        p, t, v, dsp, pad = (keys[k, f] for k in ("PLC", "TIME", "VIEW", "DSP", "PAD"))
        if (len(p), len(t), len(v), len(dsp), len(pad)) != (6, 6, 3, 8, 4):
            raise ValueError(("malformed board record", f))
        blocks.append([i//6+1, f, *a[3:], v[-1], t[-1], *p[2:], *dsp[4:]])
        # RASTER is serial only. A missing line is not zero wait.
        raster = rasters.get(f, [None, None]+["NA"]*5)
        detail.append([f, *t[2:5], *pad[2:], *raster[2:]])
        if f % 720 == 0:
            group = blocks[-6:]
            us = sum(int(b[2]) for b in group)
            draws = sum(int(b[3]) for b in group)
            fps = 720e6/us
            loops.append([f//720, us, draws, round(fps, 5), round(fps/59.7275*100, 5),
                          round(draws*1e6/us, 5), round(120e8/59.7275/max(int(b[2]) for b in group), 5),
                          sum(int(b[8]) for b in group), p[4]])
    warm = blocks[6:]
    seconds = sum(int(b[2]) for b in warm)/1e6
    if seconds < 1800:
        raise ValueError(("less than 30 minutes after warmup", seconds))
    print("loops, warm seconds, avg %, worst %, LCD, missing, residual", len(loops),
          seconds, len(warm)*12000/59.7275/seconds, min(l[6] for l in loops[1:]),
          sum(int(b[3]) for b in warm)/seconds, sum(int(b[8]) for b in warm), blocks[-1][18])
    write(output/"test68battle.csv", "loop frame us draws p95_us samples peak emitted missing blank_blocks audible errors gaps image view pcm_crc episodes repaired residual uncovered qlo qsum qhi longest", blocks)
    write(output/"test68battleloops.csv", "loop us draws fps pct lcd_hz min_pct missing cumulative_residual", loops)
    write(output/"timing.csv", "frame wait_us core_us sound_us reserve_hits reserve_left lines drains wait_cycles max_pending dma_extra", detail)


if __name__ == "__main__":
    extract(*map(Path, sys.argv[1:]))
