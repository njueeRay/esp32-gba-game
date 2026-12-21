"""Compare deterministic neutral video CRCs with one pulse per independent boot."""
import csv
from pathlib import Path
from statistics import median
import sys


def read(root, name):
    lines = [line.split()[1:] for line in (root/(name+".log")).read_bytes().splitlines()]
    lines = lines[max(i for i, r in enumerate(lines) if r[:1] == [b"CORE"]):]
    images = {int(r[1]): (int(r[2]), int(r[3]), r[4].decode("ascii"))
              for r in lines if r[:1] == [b"DISPLAY"]}
    if sorted(images) != list(range(2, max(images)+1, 2)):
        raise ValueError("missing LCD records")
    presses = [list(map(int, r[1:])) for r in lines if r[:1] == [b"PRESS"]]
    return images, presses


if __name__ == "__main__":
    root, output = map(Path, sys.argv[1:3])
    base, p = read(root, "button_base")
    reference, p2 = read(root, "neutral")
    if p or p2 or any(base[k][2] != image[2] for k, image in reference.items()):
        raise ValueError("neutral repeats differ")
    results = []
    for name in sys.argv[3:]:
        frames, presses = read(root, name)
        ((f, edge, poll, sent, level),) = presses
        first = next(k for k in frames if k >= f)
        changed = next((k for k in frames if frames[k][2] != reference[k][2]), None)
        if not changed or changed < f or level != 0:
            raise ValueError((name, f, changed, level))
        row = [name, f, first, changed, sent-edge, frames[first][1]-edge,
               frames[changed][0]-edge, frames[changed][1]-edge, frames[changed][1]-frames[changed][0],
               reference[changed][2], frames[changed][2]]
        results.append(row)
        print(*row)
    for col in (4, 5, 7, 8):
        times = [r[col] for r in results]
        print(col, min(times), median(times), max(times))
    with output.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow("run key_frame first_draw changed_frame to_set_us to_draw_us changed_start_us changed_done_us transfer_us neutral_crc changed_crc".split())
        w.writerows(results)
