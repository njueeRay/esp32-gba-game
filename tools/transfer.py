"""Recheck paired hardware traces from the shared CSVs, without local recordings."""
import csv
import io
import math
import sys
from pathlib import Path


def read(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def p95(values):
    ordered = sorted(abs(float(x)) for x in values)
    if not ordered:
        return "NA"
    x = (len(ordered) - 1) * .95
    lo = math.floor(x)
    return round(ordered[lo] + (x - lo) * (ordered[math.ceil(x)] - ordered[lo]), 3)


def build(folder):
    stats = read(folder, "metrics")
    events = read(folder, "events")
    states = read(folder, "states")
    mic = read(folder, "mic")
    result = io.StringIO()
    out = csv.writer(result, lineterminator="\n")
    out.writerow("run paired_frames paired95_ms last95_ms over50 all95_ms missing same_state states active5 weak5 clipped5".split())
    by_run = {m["run"]: m for m in stats}
    if not by_run or len(by_run) != len(stats):
        raise ValueError("missing or duplicate runs")
    for run, m in sorted(by_run.items()):
        # Pair by build, script and repetition. Do not intersect unrelated rounds.
        pair = sorted(n for n in by_run if (n[:3], n[4:]) == (run[:3], run[4:]))
        if len(pair) != 2:
            raise ValueError(pair)
        def samples(n):
            return {e["frame"]: e for e in events if e["run"] == n}
        def checks(n):
            return {r["frame"]: (r["image"], r["pcm"]) for r in states if r["run"] == n}
        ev = samples(run)
        frames = samples(pair[0]).keys() & samples(pair[1]).keys()
        a, b = map(checks, pair)
        if not a or a.keys() != b.keys() or len(ev) != int(m["active"]):
            raise ValueError((run, "coverage"))
        whole = p95(e["median_ms"] for e in ev.values())
        if str(whole) != m["all95_ms"]:
            raise ValueError((run, whole, m["all95_ms"]))
        v = [ev[f]["median_ms"] for f in frames]
        w = [r for r in mic if r["run"] == run and r["ms"] == "5"]
        audio = [w[0][k] for k in ("active", "weak", "rail_samples")] if w else ["NA"] * 3
        out.writerow([run, len(v), p95(v), p95(ev[f]["last_ms"] for f in frames),
                      sum(abs(float(x)) > 50 for x in v), whole, m["missing"],
                      sum(a[k] == b[k] for k in a), len(a), *audio])
    return result.getvalue()


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    path = folder / "paired.csv"
    body = build(folder)
    if sys.argv[2:] == ["--write"]:
        with path.open("xb") as f:
            f.write(body.encode())
    elif sys.argv[2:] or path.read_text(encoding="utf8") != body:
        raise SystemExit("Mismatch in paired.csv")
    print(folder, len(body.splitlines()) - 1, "windows")
