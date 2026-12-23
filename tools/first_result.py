"""Recalculate the av99 paired result without hardware or extra packages."""
from pathlib import Path

import scenes
import tails
import transfer


def summarize(folder):
    for name, build in (("paired", transfer.build), ("tails", tails.build), ("scenes", scenes.build)):
        if build(folder) != (folder / (name + ".csv")).read_text(encoding="utf8"):
            raise ValueError(f"av99/{name}.csv differs from trace records")
    pairs = transfer.read(folder, "paired")
    groups = transfer.read(folder, "scenes")
    summary = []
    for mode in "23":
        rows = [r for r in pairs if r["run"][3] == mode]
        runs = {r["run"][4:] for r in rows}
        if len(rows) != 15 or len(runs) != 15:
            raise ValueError("expected 15 different runs per mode")
        if mode == "2":
            reference = runs
        elif runs != reference:
            raise ValueError("unpaired runs")
        total = sum(int(r["paired_frames"]) for r in rows)
        late = sum(int(r["over50"]) for r in rows)
        lost = sum(int(r["missing"]) for r in rows)
        passed = sum(int(r["joint_pass"]) for r in groups if r["mode"] == mode)
        latest = max(float(r["last95_ms"]) for r in rows)
        summary.append(f"av99 mode {mode} | joint {passed}/{len(rows)} | missing {lost} | "
                       f"over 50 ms {late}/{total} | worst last P95 {latest:.3f} ms")
    return summary


if __name__ == "__main__":
    for result in summarize(Path(__file__).resolve().parents[1] / "data" / "av99"):
        print(result)
