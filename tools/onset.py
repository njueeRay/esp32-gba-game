"""Recompute phase metrics from sanitized captures. Run from the repository root."""
import csv
import io
import sys
from pathlib import Path

from transfer import p95, read


def build(folder):
    intervals = {(r["run"], int(r["end"])): r for r in read(folder, "intervals")}
    frames, events = {}, {}
    for r in read(folder, "work"):
        frames.setdefault(r["run"], []).append(r)
    for r in read(folder, "events"):
        events.setdefault(r["run"], {})[int(r["frame"])] = r
    if set(frames) != {r["run"] for r in read(folder, "paired")}:
        raise ValueError("run coverage")
    result = io.StringIO()
    w = csv.writer(result, lineterminator="\n")
    w.writerow("run end speed_pct draws draw_ms skip_ms core_pct wait_ms sound_ms missing paired p95_ms last95_ms".split())
    for name, samples in sorted(frames.items()):
        peer = name[:3] + {"2": "3", "3": "2"}[name[3]] + name[4:]
        if [int(r["frame"]) for r in samples] != list(range(1, len(samples)+1)) or len(samples) % 120:
            raise ValueError(name)
        common = events.get(name, {}).keys() & events.get(peer, {}).keys()
        for end in range(120, len(samples)+1, 120):
            part = samples[end-120:end]
            b = intervals[name, end]
            duration = int(b["wall_us"])
            work = sum(int(r["core_us"]) for r in part)
            draws = sum(int(r["drawn"]) for r in part)
            if draws != int(b["draws"]) or work != int(b["core_us"]):
                raise ValueError((name, end))
            def cost(paint):
                values = [int(r["core_us"]) for r in part if int(r["drawn"]) == paint]
                return round(sum(values)/len(values)/1000, 3) if values else "NA"
            matched = [events[name][i] for i in common if end-120 < i <= end]
            w.writerow([name, end, round(120e8/59.7275/duration, 3), draws, cost(1), cost(0),
                        round(work*100/duration, 3), round(int(b["wait_us"])/120000, 3),
                        round(int(b["sound_us"])/120000, 3), b["missing"], len(matched),
                        p95(r["median_ms"] for r in matched), p95(r["last_ms"] for r in matched)])
    return result.getvalue()


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    target = folder / "phases.csv"
    if sys.argv[2:] == ["--write"]:
        with target.open("xb") as out:
            out.write(build(folder).encode())
    elif sys.argv[2:] or target.read_text(encoding="utf8") != build(folder):
        raise SystemExit("Mismatch in phases.csv")
