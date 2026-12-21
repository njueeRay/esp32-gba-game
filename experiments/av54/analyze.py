"""Extract counters from a local lab log or verify a published av54 table."""
import csv
import hashlib
import sys
from pathlib import Path

columns = ("last_frame us draws src_pts src_peak out_pts missing partial nonzero "
           "errors gaps image_crc episodes repaired residual uncovered source_crc "
           "core_us feed_us wait_us").split()


def extract(path):
    records = []
    pending = {}
    for line in path.read_text(errors="replace").splitlines():
        parts = line.split()
        if len(parts) < 3 or parts[1] not in ("AVD", "PLC", "TIME"):
            continue
        _, tag, *row = parts
        if tag != "AVD":
            pending[tag] = row
            continue
        _, frame, us, draws, _, src, peak, out, lost, bad, nz, err, gaps, screen = row
        plc, timing = pending.pop("PLC"), pending.pop("TIME")
        if plc[0] != frame or timing[0] != frame or row[0] != "3":
            raise ValueError(frame)
        records.append([frame, us, draws, src, peak, out, lost, bad, nz, err, gaps,
                        screen, *plc[1:5], timing[4], timing[2], timing[3], timing[1]])
    return records


def summarize(rows, complete=True):
    start = 1920 // 120
    for i, r in enumerate(rows, 1):
        if int(r["last_frame"]) != i * 120 or int(r["draws"]) != 60:
            raise ValueError(f"discontinuous or unexpected draw count at {i}")
    live = rows[start:]
    def total(field):
        return sum(int(x[field]) for x in live)
    def delta(field):
        return int(rows[-1][field]) - int(rows[start - 1][field])
    sec = total("us") / 1e6
    if complete and sec < 1800:
        raise ValueError("incomplete stress run")
    print(f"{len(live)} blocks, {sec:.3f} s, {len(live)*120} frames, "
          f"{len(live)*120/sec:.3f} FPS, {total('out_pts')} playback samples")
    print("missing, partial, repaired, residual, errors, gaps",
          total("missing"), total("partial"), delta("repaired"),
          delta("residual"), delta("errors"), delta("gaps"))
    print("silent blocks, nonzero %, image/source CRC counts",
          sum(int(r["src_peak"]) == 0 for r in live),
          round(100*total("nonzero")/total("out_pts"), 4),
          len({r["image_crc"] for r in live}), len({r["source_crc"] for r in live}))
    print("including warm-up, missing", sum(int(x["missing"]) for x in rows))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with Path("data/av54/blocks.csv").open() as f:
            summarize(list(csv.DictReader(f)))
    else:
        path = Path(sys.argv[1])
        output = extract(path)
        summarize([dict(zip(columns, r)) for r in output], "--preview" not in sys.argv)
        if "--preview" not in sys.argv:
            with Path("data/av54/blocks.csv").open("x", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(columns)
                writer.writerows(output)
            print("input SHA-256", hashlib.sha256(path.read_bytes()).hexdigest())
