"""Recompute the paired playback tail by scene from public trace records."""
import csv
import io
import sys
from pathlib import Path

from transfer import read, p95


def build(folder):
    events = {}
    for row in read(folder, "events"):
        events.setdefault(row["run"], {})[int(row["frame"])] = row
    groups = {}
    for row in read(folder, "paired"):
        run = row["run"]
        peer = run[:3] + {"2": "3", "3": "2"}[run[3]] + run[4:]
        frames = events[run].keys() & events[peer].keys()
        if len(frames) != int(row["paired_frames"]):
            raise ValueError(run)
        for stage, part in (("all", frames), ("early", {f for f in frames if f <= 240}),
                            ("play", {f for f in frames if 240 < f <= 480})):
            if not part or (run[4] == "w" and stage != "all"):
                continue
            data = [events[run][f] for f in part]
            values = [abs(float(e["median_ms"])) for e in data]
            last = [abs(float(e["last_ms"])) for e in data]
            if stage == "all" and (p95(last) != float(row["last95_ms"]) or
                                   p95(values) != float(row["paired95_ms"])):
                raise ValueError(run)
            groups.setdefault((run[4], run[3], stage), []).append(
                (len(part), p95(values), p95(last), sum(x > 50 for x in values), sum(x > 50 for x in last)))
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow("scene mode stage windows frames max95_ms max_last95_ms over50 last_over50".split())
    for key, samples in sorted(groups.items()):
        n, mid, last, over, late = zip(*samples)
        writer.writerow([*key, len(samples), sum(n), max(mid), max(last), sum(over), sum(late)])
    return output.getvalue()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    with (root / "tails.csv").open("x", encoding="utf8", newline="") as f:
        f.write(build(root))
