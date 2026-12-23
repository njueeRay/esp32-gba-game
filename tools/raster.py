"""Recompute rendering costs in the measured 240-frame interval."""
import csv
import io
import sys
from pathlib import Path

from transfer import read


def build(folder):
    blocks = read(folder, "blocks")
    rgb = {(r["run"], int(r["frame"])): r["rgb565_crc"] for r in read(folder, "rgb")}
    work = read(folder, "render")
    states = {(r["run"], int(r["frame"])): r["image"] for r in read(folder, "states")}
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow("run paired_rgb matched_rgb writes queued drains wait_ms core_ms wall_ms min120_pct".split())
    for row in read(folder, "metrics"):
        name = row["run"]
        peer = name[:3] + {"2":"3", "3":"2"}[name[3]] + name[4:]
        parts = [b for b in blocks if b["run"] == name]
        end = max(int(b["end"]) for b in parts)
        checks = list(range(24, end+1, 24))
        if any(rgb[name, i] != states[name, i] for i in checks if i % 120 == 0):
            raise ValueError((name, "RGB and block CRC disagree"))
        matched = sum(rgb[name, i] == rgb[peer, i] for i in checks)
        render = [r for r in work if r["run"] == name and end-240 < int(r["end"]) <= end]
        if len(parts) != 2 or sorted(int(r["end"]) for r in render) != [end-120, end]:
            raise ValueError(name)
        def total(k):
            return sum(int(r[k]) for r in render)
        w.writerow([name, len(checks), matched, total("palettes"), total("deferred"),
                    total("drains"), round(total("cycles")/57600000, 4),
                    round(sum(int(b["core_us"]) for b in parts)/240000, 4),
                    round(sum(int(b["wall_us"]) for b in parts)/240000, 4),
                    round(120e8/59.7275/max(int(b["wall_us"]) for b in parts), 3)])
    return out.getvalue()


if __name__ == "__main__":
    d = Path(sys.argv[1])
    target = d / "raster.csv"
    if sys.argv[2:] == ["--write"]:
        with target.open("xb") as f:
            f.write(build(d).encode())
    elif sys.argv[2:] or target.read_text(encoding="utf8") != build(d):
        raise SystemExit("Mismatch in raster.csv")
