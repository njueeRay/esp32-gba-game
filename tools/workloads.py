"""Rebuild the cross-game timing ledger from shareable counters. No ROM required."""
import csv
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "workloads" / "budget.csv"


def read(file):
    with (DATA / file).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def build():
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow("run draw_n skip_n draw_ms skip_ms draw_share_ms skip_share_ms other_ms wall_ms margin60_ms worst120_pct speed_pct lcd_hz sync95_ms pairs missing".split())
    for v in (68, 79):
        old = v == 68
        rows = read("av68/soak/entry68cost.csv" if old else "workloads/av79cost.csv")
        metrics = {r["log" if old else "run"]: r for r in read(
            "av68/soak/entry68metrics.csv" if old else "av79/metrics.csv")}
        sync = {r["run"]: r for r in read(
            "av68/soak/entry68.csv" if old else "av79/comparison79.csv")}
        names = sorted(set(r["run"] for r in rows))
        if len(names) != (7 if old else 8):
            raise ValueError(names)
        for name in names:
            parts = [r for r in rows if r["run"] == name]
            if sorted(int(r["end"]) for r in parts) != [360, 480]:
                raise ValueError(name)
            for p in parts:
                if (int(p["draw_n"]) + int(p["skip_n"]) != 120 or
                        sum(int(p[k]) for k in ("draw_us", "skip_us", "noncore_us")) != int(p["wall_us"])):
                    raise ValueError(p)
            d, s, dt, st, other, wall = (sum(int(p[k]) for p in parts) for k in
                ("draw_n", "skip_n", "draw_us", "skip_us", "noncore_us", "wall_us"))
            m, a = metrics[name], sync[name]
            if abs(float(m["speed_pct"]) - 240e8 / (59.7275 * wall)) > .02:
                raise ValueError((name, wall, m["speed_pct"]))
            values = [dt/d/1000, st/s/1000, dt/240000, st/240000, other/240000,
                      wall/240000, 1000/(59.7275*.60)-wall/240000,
                      120e8/59.7275/max(int(p["wall_us"]) for p in parts)]
            w.writerow([name, d, s, *(f"{x:.3f}" for x in values), m["speed_pct"], m["lcd_hz"],
                        a["p95" if old else "p95_abs_ms"], a["paired_frames" if old else "shared"],
                        (a if old else m)["missing"]])
    return out.getvalue()


if __name__ == "__main__":
    result = build()
    if sys.argv[1:] == ["--write"]:
        OUT.write_bytes(result.encode())
    elif sys.argv[1:] or OUT.read_text(encoding="utf-8") != result:
        raise SystemExit("Review counters before regenerating with --write")
    print("Verified 15 windows, 3600 simulated frames")
