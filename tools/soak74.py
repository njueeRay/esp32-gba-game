"""Audit an unbroken run using independent Windows and board logs. Run from repository root."""
import csv
from datetime import datetime
import hashlib
from pathlib import Path
import sys

from replay_boundary import records


def collect(root):
    raw = (root/"repeat74.log").read_bytes().splitlines()
    live = [line.split() for line in raw if line.split()[1:2] == [b"AVD"]]
    board = list(records(root/"board74.log"))
    av = [r for r in board if r[0] == "AVD"]
    if [[s.decode() for s in line[1:]] for line in live] != av:
        raise ValueError("UART and retained blocks disagree")
    if len(av) % 6 or len(av) < 12:
        raise ValueError("incomplete replay")
    start = datetime.fromisoformat(live[5][0].decode())
    with open("data/av68/soak/test68battle.csv") as file:
        ref = list(csv.DictReader(file))
    result = []
    for i, a in enumerate(av):
        frame = 120*(i+1)
        if int(a[2]) != frame:
            raise ValueError("unexpected frame counter")
        def get(tag):
            record, = [x for x in board if x[0] == tag and int(x[1]) == frame]
            return record
        wall = datetime.fromisoformat(live[i][0].decode()) - start
        view, pcm = get("VIEW")[2], get("TIME")[-1]
        matches = (a[-1], view, pcm) == tuple(ref[i][k] for k in ("image", "view", "pcm_crc"))
        result.append([frame, round(wall.total_seconds()*1e6), a[3], a[4], a[5], a[9], a[10],
                       a[12], a[13], *get("PLC")[2:], get("FENCES")[2], a[-1], view, pcm, int(matches)])
    return result


if __name__ == "__main__":
    src = Path(sys.argv[1])
    dest = Path("data/av74/soak")
    results = collect(src)
    dest.mkdir(exist_ok=True)
    with (dest/"blocks.csv").open("x", newline="") as out:
        w = csv.writer(out)
        w.writerow("frame elapsed_us wall_us draws p95_us missing short_blocks errors gaps episodes repaired residual longest fences image view pcm matches68".split())
        w.writerows(results)
    with (dest/"interrupted.csv").open("x", newline="") as out:
        w = csv.writer(out)
        w.writerow("frame wall_us draws p95_us missing errors gaps".split())
        for a in records(src/"soak74.log", True):
            if a[0] == "AVD":
                w.writerow([a[i] for i in (2, 3, 4, 5, 9, 12, 13)])
    with (dest/"identity.csv").open("x", newline="") as out:
        w = csv.writer(out)
        w.writerow(["file", "bytes", "sha256"])
        for path in [src/k for k in ("soak74.log", "return1.log", "repeat74.log", "board74.log", "flashsoak74.log", "av74.bin",
                                     "battlebd0cdeba.state", "run63.py", "ledger65.py")] + [dest/"blocks.csv", dest/"interrupted.csv"]:
            w.writerow([path.name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest()])
    warm = results[6:]
    us = sum(int(r[2]) for r in warm)
    draws = sum(int(r[3]) for r in warm)
    print("blocks", len(results), "timer", us, "wall", warm[-1][1], "draws", draws,
          "speed", len(warm)*120e8/us/59.7275, "LCD", draws*1e6/us,
          "minimum", 120e8/max(int(r[2]) for r in warm)/59.7275,
          "lost", sum(int(r[5]) for r in results), "matched", sum(r[-1] for r in results),
          "last", results[-1])
